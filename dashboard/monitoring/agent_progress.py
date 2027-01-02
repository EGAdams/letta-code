"""Agent Progress: one card per agent, built from evidence other services own.

build_board() is pure. It invents no percentage (a task has no measured
denominator; only a request's deliverable checklist does), keeps no stall or
retry policy of its own (stall tiers come from the ADW supervisor), and calls an
agent idle only when the Bridge's complete queue says it has no task.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from monitoring.agent_availability import Availability
from monitoring.request_privacy import PRIVATE_AGENTS, is_private_agent
from monitoring.task_truth import epoch, is_open

WORKER_QUIET_SECONDS = 120
CONSOLE_LINES = 100
HISTORY_ROWS = 8
SUPERVISOR_WORKING_SECONDS = 120   # work is over sooner than health changes
SUPERVISOR_OLD_SECONDS = 300   # a health read is refreshed each minute the page is open; an older one is not evidence

#: machines.json key -> (label, how that machine's worker names itself)
MACHINES = {
    'sqmc': ('SQMC', ('2obsqmc',)),
    'desktop-shdbati': ('BATI', ('bati-machine', 'desktop-shdbati')),
    'rosemary46': ('R46', ('rosemary46',)),
    'dadscomputer': ("Dad's computer", ('dadscomputer',)),
}
#: r46-terminal is served by Rosemary46's worker but is not listed in machines.json.
EXTRA_MACHINE_AGENTS = {'r46-terminal': 'rosemary46'}
UNKNOWN_MACHINE = 'unknown computer'
#: What the machine supervisors call each machine -> the label its agents' cards use.
SUPERVISED_MACHINES = {'SQMC': 'SQMC', 'BATI': 'BATI', 'R46': 'R46', 'DAD': "Dad's computer"}
#: Registry entries that are clients or plumbing, not agents that run assignments.
NOT_AGENTS = {'request-supervisor', 'claude-code', 'toyota-bridge', 'sydney-bridge', 'chatgpt-bridge',
              'dad-chatgpt-bridge', 'dad-chatgpt', 'post-office'}
#: Phases that only say where a task is. Any other phase carries what the agent did.
LIFECYCLE = {'sent', 'queued', 'claimed', 'executing', 'running', 'executed', 'succeeded', 'failed', 'replied',
             'cancelled', 'timed_out', 'retried', 'woken', 'completed'}
CONSOLE_OVERLAP_SECONDS = 90   # events can be recorded late; the page drops the repeats

#: A line that may carry a credential is withheld whole: cutting out "the secret part" misses some.
CREDENTIAL = re.compile(
    r'(?i)bearer\s+\S{6,}'
    r'|(token|passwd|password|passphrase|secret|api[_-]?key|authorization|cookie)[\w-]*["\']?\s*[:=]\s*\S'
    r'|\b(sk|ghp|gho|xox[abp])[-_][A-Za-z0-9_-]{10,}'
    r'|--?(?:password|passwd|token|secret|api[_-]?key)[ =]\S+'
    r'|(?:token|passwd|password|passphrase|secret|api[_-]?key)\s+(?=[^\s]*\d)[^\s]{6,}'
    r'|-----BEGIN [A-Z ]*PRIVATE KEY'
    r'|://[^\s/:@]*:[^\s@]+@|://[^\s/:@]{16,}@'                       # a login inside a URL
    r'|\b(?:token|passwd|password|pwd|passcode|passphrase|secret|api[ _-]?key)\s+(?:is|was)\s+'
    r'(?!(?:not|no|now|too|expired|invalid|missing|wrong|incorrect|required|empty|unset|rejected|refused|revoked'
    r'|unavailable|unknown|stale|needed|valid)(?:[\s.,;:)]|$))\S')      # said in words, unless it only says its state
WITHHELD = '[line withheld: it may contain a credential]'
MASKS = [
    (re.compile(r'\b[0-9a-fA-F]{32,}\b'), '[redacted]'),
    (re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'), '[email]'),
    (re.compile(r'\b(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}\b'),
     '[redacted]'),
    (re.compile(r'\b\d{9,19}\b|\b\d{4}(?:[ -]\d{4}){2,3}(?:[ -]\d{1,4})?\b|\b\d{4}[ -]\d{6}[ -]\d{5}\b'),
     '[number]'),   # account and card numbers
]

ERROR_CLASSES = [
    # An agent's own verdict opens its answer, and wins over any word further in.
    ('Finished, changed nothing', r'\A\s*completed[ _]without[ _]changes'),
    ('Agent stopped, needs something', r'\A\s*blocked:'),
    ('Authentication', r'auth|401|403|login|credential|oauth|token expired'),
    ('Expired lease / worker lost', r'lease|worker lost|abandon'),
    ('Machine unavailable', r'unreachable|timed? ?out|connection (refused|reset)|offline|no route|404'),
    ('Missing implementation artifact', r'completed_without_changes|no changes|not found in|missing file|no such file'),
    ('Permission restriction', r'permission|not allowed|refused|read.?only|sandbox|denied'),
]


def redact(text: Any, limit: int = 300) -> str:
    out = str(text or '')
    if CREDENTIAL.search(out):
        return WITHHELD
    for pattern, replacement in MASKS:
        out = pattern.sub(replacement, out)
    return out if len(out) <= limit else out[:limit - 1] + '…'


def classify_error(text: str) -> str:
    for label, pattern in ERROR_CLASSES:
        if re.search(pattern, text or '', re.I):
            return label
    return 'Execution failure'


def adw_ids(*texts: str) -> list[str]:
    found: list[str] = []
    for text in texts:
        for match in re.findall(r'\badw[ _:]*(?:id[ :=]*)?([0-9a-f]{8})\b', str(text or ''), re.I):
            if match not in found:
                found.append(match)
    return found


@dataclass
class Inputs:
    """Each gateway field is CachedGatewaySources.read()'s shape."""
    agents: dict
    queue: dict
    workers: dict
    requests: dict
    alerts: dict
    failures: dict
    ledger: list | None = None            # Worker Activity's rows, already checked by task_truth
    supervisor: dict = field(default_factory=dict)   # the ADW supervisor's published state
    local_agents: list = field(default_factory=list)
    machines: dict = field(default_factory=dict)
    availability: dict = field(default_factory=dict)   # name -> agent_availability.Availability
    supervisors: list[dict] = field(default_factory=list)  # published supervisor observations
    successes: dict = field(default_factory=dict)    # each agent's newest finished job, from the gateway


def machine_of(name: str, machines: dict, otherwise: str = 'sqmc') -> str:
    for key, spec in machines.items():
        if name == spec.get('agent') or name in (spec.get('post_office_agents') or []) or name == spec.get('notes_agent'):
            return key
    return EXTRA_MACHINE_AGENTS.get(name, otherwise)


def heartbeat_of(machine: str, workers: list) -> float | None:
    marks = MACHINES.get(machine, ('', (machine,)))[1]
    seen = [epoch(w.get('last_contact')) for w in workers
            if any(mark in str(w.get('worker', '')) for mark in marks)]
    return max((s for s in seen if s), default=None)


def listed_names(agents: list | None, local_agents: list) -> set[str]:
    """The names a registry vouches for. Nothing is known about any other, so its work is shown as private."""
    return {a['name'] for a in agents or []} | {a['name'] for a in local_agents if a.get('name') and a['name'] not in NOT_AGENTS}


def is_private(name: str, listed: set[str]) -> bool:
    return name in PRIVATE_AGENTS or name not in listed


def inventory(inputs: Inputs) -> list[dict]:
    """The gateway's registry plus this machine's post office, one row per name; then any other name with queued work."""
    rows: dict[str, dict] = {}
    for agent in inputs.agents.get('value') or []:
        rows[agent['name']] = {
            'name': agent['name'], 'display_name': agent.get('display_name') or agent['name'],
            'role': agent.get('description') or '', 'operations': agent.get('operations') or [],
            'workspaces': agent.get('workspaces') or [],
            'write_workspaces': agent.get('write_workspaces') or [], 'on_bridge': True, 'model': ''}
    for agent in inputs.local_agents:
        name = agent.get('name')
        if not name or name in NOT_AGENTS:
            continue
        row = rows.setdefault(name, {
            'name': name, 'display_name': agent.get('display_name') or name,
            'role': '; '.join(c.get('description', '') for c in agent.get('capabilities') or []),
            'operations': [], 'workspaces': [], 'write_workspaces': [], 'on_bridge': False, 'model': ''})
        model = (agent.get('settings') or {}).get('model')
        runtime = agent.get('runtime')
        row['model'] = ' · '.join(x for x in (runtime, model) if x and x != 'none') + (' (configured)' if model else '')
    unlisted = ('Not in either agent registry.' if inputs.agents.get('value') is not None else
                'The agent registry could not be read, so nothing is known about this agent.')
    for task in (inputs.queue.get('value') or {}).get('tasks') or []:     # work for a name neither registry knows yet
        rows.setdefault(task['agent'], {
            'name': task['agent'], 'display_name': task['agent'], 'role': unlisted,
            'operations': [], 'workspaces': [], 'write_workspaces': [], 'on_bridge': False, 'model': ''})
    return list(rows.values())


def _ledger_by_agent(ledger: list | None) -> dict[str, list]:
    out: dict[str, list] = {}
    for row in ledger or []:
        out.setdefault(str(row.get('agent')), []).append(row)
    return out


def _request_links(rows: list) -> dict[str, dict]:
    return {child['task_id']: request for request in rows for child in request.get('child_tasks') or []}


def _request_brief(request: dict) -> dict:
    deliverables = request.get('deliverables') or []
    met = sum(1 for d in deliverables if d.get('status') == 'met')
    return {'request_id': request['request_id'], 'title': redact(request.get('title'), 160),
            'phase': request.get('phase'), 'blocked_on': redact(request.get('blocked_on')),
            'blocked_owner': request.get('blocked_owner') or request.get('responsible') or '',
            'next_action': redact(request.get('next_action')), 'since_progress': request.get('since_progress') or '',
            'recovery_attempts': request.get('recovery_attempts') or 0,   # the gateway sends a count
            'checklist': {'met': met, 'total': len(deliverables)} if deliverables else None}


def _task_card(task: dict, row: dict | None, request: dict | None, tier: str, private: bool, now: float) -> dict:
    events = (row or {}).get('events') or []
    steps = [e for e in events if e.get('phase') not in LIFECYCLE]
    moves = steps or [e for e in events if e.get('phase') in ('claimed', 'executing', 'executed')]
    last = moves[-1] if moves else None
    started = epoch(task.get('claimed_at')) or epoch((row or {}).get('started_at'))
    step = ''
    if last:
        step = 'details hidden (private work)' if private else redact(last.get('message'))
    return {
        'task_id': task['task_id'], 'state': task['state'], 'operation': task.get('operation'),
        'workspace': task.get('workspace'), 'attempts': task.get('attempts'),
        'queued_at': epoch(task.get('created_at')), 'started_at': started,
        'elapsed_seconds': int(now - started) if started and task['state'] == 'running' else None,
        'last_progress_at': epoch(last.get('timestamp')) if last else None, 'current_step': step,
        'stall_tier': tier, 'request': _request_brief(request) if request else None,
        'adw_ids': adw_ids(*[e.get('message', '') for e in events]),
    }


def failed_at(failure: dict) -> float | None:
    return epoch(failure.get('failed_at')) or epoch(failure.get('created_at'))


def _history(name: str, rows: list, failures: list, live: set, private: bool, successes: list = ()) -> list[dict]:
    history: dict[str, dict] = {}
    # A job another computer ran is in no ledger here. Without this its success is missing and an older failure
    # stands as the agent's last job.
    for done in successes:
        if done.get('agent') == name and done.get('task_id') not in live:
            history[done['task_id']] = {'task_id': done['task_id'], 'state': 'succeeded',
                                        'at': epoch(done.get('completed_at')), 'error': '', 'adw_ids': []}
    for row in rows:
        task_id, status = row.get('id'), row.get('status')
        if task_id in live or is_open(row):
            continue
        error = str(row.get('error') or '')
        history[task_id] = {'task_id': task_id, 'state': status, 'at': epoch(row.get('completed_at') or row.get('last_update')),
                            'error': error, 'adw_ids': adw_ids(row.get('error'))}
    for failure in failures:
        if failure.get('agent') != name or failure.get('task_id') in live:
            continue
        history[failure['task_id']] = {'task_id': failure['task_id'], 'state': 'failed',
                                       'at': failed_at(failure), 'error': str(failure.get('error') or ''),
                                       'adw_ids': adw_ids(failure.get('error'))}
    ordered = sorted(history.values(), key=lambda h: h['at'] or 0, reverse=True)[:HISTORY_ROWS]
    for item in ordered:
        item['error_class'] = classify_error(item['error']) if item['state'] == 'failed' else ''
        item['error'] = redact(item['error']) if item['error'] else ''
        if private and item['error']:
            item['error'] = 'details hidden (private work)'
    return ordered


def _status(agent: dict, tasks: list, queue_known: bool, heartbeat: float | None, workers_known: bool,
            now: float, availability: Availability | None = None) -> tuple[str, str, str]:
    """(status, colour, plain explanation)."""
    reachable = heartbeat is not None and now - heartbeat <= WORKER_QUIET_SECONDS
    running = [t for t in tasks if t['state'] == 'running']
    if not queue_known:
        return 'unknown', 'gray', 'The Bridge task queue could not be read.'
    if any(t['stall_tier'] not in ('', 'ok') for t in tasks):
        return 'stalled', 'red', 'The ADW supervisor reports no recent progress.'
    if running:
        if workers_known and not reachable:
            return 'stalled', 'red', 'Marked running, but the worker has stopped checking in.'
        return 'running', 'green', 'Executing an assignment.'
    if tasks:
        note = '' if reachable or not workers_known else ' The worker has not checked in.'
        return 'queued', 'yellow', 'Waiting to start.' + note
    if not agent['on_bridge']:
        if availability:
            return availability.status, 'gray', availability.why
        return 'unknown', 'gray', 'The dashboard\'s Bridge access does not list it, so its availability is not known.'
    if not workers_known:
        return 'unknown', 'gray', 'Worker check-ins could not be read.'
    if not reachable:
        return 'offline', 'gray', 'The worker on its machine has not checked in.'
    return 'idle', 'gray', 'No assignment. Worker reachable; provider login not checked.'


def _supervisor_reason(text: Any, private: bool) -> str:
    """A watchdog finding quotes what it found; about private work only its target and state are kept."""
    out = str(text or '')
    parts = out.split(': ', 2)
    if len(parts) == 3 and parts[0] == 'watchdog' and (private or is_private_agent(out)):
        return f'{parts[0]}: {parts[1]}: details hidden (private work)'
    return redact(out)


def _supervisor_card(observed: dict, now: float) -> dict:
    """Health says how a supervisor is, never that it is working: only `awake`, its held run lock, says that."""
    colour, read_at = observed.get('colour'), epoch(observed.get('read_at'))
    private = observed.get('machine') == 'DAD'
    awake = observed.get('awake')
    line = str(observed.get('line') or '')
    if awake is None and (private or is_private_agent(line)):
        line = ''    # not her own summary but the failed read's error output
    reasons = [_supervisor_reason(r, private) for r in observed.get('reasons') or []]
    why = '. '.join(x for x in (redact(line), '; '.join(reasons)) if x) or redact(observed.get('reason')) or 'Its state is not known.'
    old = read_at is not None and now - read_at > (SUPERVISOR_WORKING_SECONDS if awake else SUPERVISOR_OLD_SECONDS)
    if old:
        status, color, awake = 'unknown', 'gray', None
        why = f'The last status read is {int((now - read_at) // 60)} minutes old, so its state now is not known. It said: {why}'
    else:
        status = ('running' if awake is True else 'idle' if awake is False
                  else 'offline' if observed.get('offline') is True else 'unknown')
        color = {'red': 'red', 'yellow': 'yellow', 'yellow_blink': 'yellow'}.get(colour, 'green' if awake else 'gray')
    return {
        'name': observed['name'], 'display_name': observed['label'], 'role': observed.get('role') or 'Supervisor',
        'operations': [], 'workspaces': [], 'write_workspaces': [], 'on_bridge': False, 'model': '',
        'machine': observed.get('machine') or UNKNOWN_MACHINE,
        'machine_label': SUPERVISED_MACHINES.get(observed.get('machine'), UNKNOWN_MACHINE),
        'private': private, 'status': status, 'color': color, 'why': why, 'heartbeat_at': read_at,
        'running': [], 'queued': [], 'blockers': [], 'blocker_count': 0, 'history': [],
        'attention': color in ('red', 'yellow'), 'supervisor': True, 'awake': awake,
        'queued_todos': None if old else observed.get('queued_todos'), 'source': observed.get('source') or 'unknown',
    }


ORDER = {'stalled': 0, 'running': 1, 'queued': 2, 'ready': 3, 'idle': 4, 'offline': 5, 'restricted': 6, 'unknown': 7}


def build_board(inputs: Inputs, now: float) -> dict:
    queue = inputs.queue.get('value')
    # A cut-off queue cannot prove anyone idle, so it counts as unread.
    queue_known = bool(queue is not None and not inputs.queue.get('stale') and queue['complete'])
    live_tasks = queue['tasks'] if queue else []
    live_ids = {t['task_id'] for t in live_tasks}
    workers = inputs.workers.get('value') or []
    workers_known = inputs.workers.get('value') is not None and not inputs.workers.get('stale')
    requests = (inputs.requests.get('value') or {}).get('rows') or []
    links = _request_links(requests)
    failures = inputs.failures.get('value') or []
    supervised = inputs.supervisor.get('tasks') or {} if not inputs.supervisor.get('stale') else {}
    by_agent = _ledger_by_agent(inputs.ledger)

    listed = listed_names(inputs.agents.get('value'), inputs.local_agents)
    cards = []
    for agent in inventory(inputs):
        name = agent['name']
        private = is_private(name, listed)
        rows = by_agent.get(name, [])
        indexed = {r.get('id'): r for r in rows}
        tasks = [_task_card(t, indexed.get(t['task_id']), links.get(t['task_id']),
                            str((supervised.get(t['task_id']) or {}).get('tier') or ''), private, now)
                 for t in sorted(live_tasks, key=lambda t: t.get('created_at', 0)) if t['agent'] == name]
        # Nobody says where an unlisted agent runs, so no computer's check-in may vouch for it, or against it.
        machine = machine_of(name, inputs.machines, 'sqmc' if name in listed else UNKNOWN_MACHINE)
        placed = machine != UNKNOWN_MACHINE
        heartbeat = heartbeat_of(machine, workers) if placed else None
        status, color, why = _status(agent, tasks, queue_known, heartbeat, workers_known and placed, now,
                                     inputs.availability.get(name))
        blockers = [_request_brief(r) for r in requests if r.get('phase') == 'blocked'
                    and name in (r.get('blocked_owner'), r.get('responsible'))]
        history = _history(name, rows, failures, live_ids, private, inputs.successes.get('value') or [])
        cards.append({
            **agent, 'role': redact(agent['role'], 260), 'machine': machine,
            'machine_label': MACHINES.get(machine, (machine,))[0], 'private': private, 'listed': name in listed,
            'status': status, 'color': color, 'why': why, 'heartbeat_at': heartbeat,
            'running': [t for t in tasks if t['state'] == 'running'],
            'queued': [t for t in tasks if t['state'] != 'running'],
            'blockers': blockers[:10], 'blocker_count': len(blockers), 'history': history,
            'attention': status == 'stalled' or bool(blockers) or bool(history and history[0]['state'] == 'failed'),
        })
    # Supervisors are not agents that take tasks, so the counts and owners below leave them out.
    shown = cards + [_supervisor_card(observed, now) for observed in inputs.supervisors]
    shown.sort(key=lambda c: (ORDER.get(c['status'], len(ORDER)), not c['attention'], c['display_name'].lower()))

    requests_known = inputs.requests.get('value') is not None
    blocked = [r for r in requests if r.get('phase') == 'blocked']
    known = inputs.agents.get('value') is not None

    def count(*statuses: str) -> int | None:
        return sum(1 for c in cards if c['status'] in statuses) if known and queue_known else None

    summary = {
        'registered': sum(1 for c in cards if c.get('listed')) if known else None,
        'available': count('idle', 'ready'), 'running': count('running'), 'idle': count('idle'),
        'queued_tasks': sum(1 for t in live_tasks if t['state'] != 'running') if queue_known else None,
        'blocked_requests': len(blocked) if requests_known else None,
        'open_requests': len(requests) if requests_known else None,
        'stalled_tasks': sum(1 for c in cards for t in c['running'] + c['queued']
                             if t['stall_tier'] not in ('', 'ok')) if queue_known else None,
        'ready': count('ready'), 'restricted': count('restricted'),
        'offline_or_unknown': count('offline', 'unknown'),
        'active_alerts': (inputs.alerts.get('value') or {}).get('open'),
        'failed_tasks_7d': len(failures) if inputs.failures.get('value') is not None else None,
    }
    sources = [{'name': name, 'fetched_at': entry.get('fetched_at'), 'stale': bool(entry.get('stale')),
                'error': entry.get('error') or ''}
               for name, entry in (('agents', inputs.agents), ('queue', inputs.queue), ('workers', inputs.workers),
                                   ('requests', inputs.requests), ('alerts', inputs.alerts),
                                   ('failures', inputs.failures))]
    sources.append({'name': 'execution events', 'fetched_at': None, 'stale': inputs.ledger is None,
                    'error': '' if inputs.ledger is not None else 'this machine\'s worker ledger is not readable'})
    sources.append({'name': 'stall supervisor', 'fetched_at': inputs.supervisor.get('heartbeat_at'),
                    'stale': not inputs.supervisor.get('available') or bool(inputs.supervisor.get('stale')),
                    'error': inputs.supervisor.get('reason') or ''})
    waiting_people = [_request_brief(r) for r in blocked
                      if (r.get('blocked_owner') or r.get('responsible') or '') not in {c['name'] for c in cards}]
    return {'ok': True, 'generated_at': now, 'summary': summary, 'sources': sources, 'agents': shown,
            'requests_complete': bool((inputs.requests.get('value') or {}).get('complete')),
            'other_blocked': waiting_people if requests_known else None}


def console(inputs_ledger: list | None, failures: list, agent: str, after: float = 0.0, *, listed: set[str]) -> dict:
    """This agent's recorded events newer than `after`, oldest first, bounded. `listed` is listed_names()."""
    private = is_private(agent, listed)
    since = after - CONSOLE_OVERLAP_SECONDS if after else 0.0
    lines = []
    for row in inputs_ledger or []:
        if row.get('agent') != agent:
            continue
        for event in row.get('events') or []:
            at = epoch(event.get('timestamp'))
            if at is None or at <= since:
                continue
            phase = event.get('phase')
            message = redact(event.get('message'), 400)
            if private and phase not in LIFECYCLE:
                message = 'step recorded (details hidden: private work)'
            lines.append({'at': at, 'task_id': row.get('id'), 'phase': phase, 'message': message})
    # Failures arrive through a slower cache, so they are sent every time.
    for failure in failures:
        at = failed_at(failure)
        if failure.get('agent') == agent and at is not None:
            message = 'failed (details hidden: private work)' if private else redact(failure.get('error'), 400)
            lines.append({'at': at, 'task_id': failure.get('task_id'), 'phase': 'failed', 'message': message})
    lines.sort(key=lambda line: line['at'])
    return {'ok': inputs_ledger is not None, 'agent': agent, 'lines': lines[-CONSOLE_LINES:],
            'note': '' if inputs_ledger is not None else 'Execution events cannot be read on this machine.'}
