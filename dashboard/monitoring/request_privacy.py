"""Which Bridge requests, alerts and failures this dashboard may describe, decided on the server.

The gateway shows a shared viewer (the dashboard's tokens) every account's
records, marked with `owner_ref`: a short hash of the connection they belong to.
This dashboard is EG's. A record of any other account, or with no mark, keeps
its ids, states, times and counts so totals stay true, but none of its words
leave this process. What is kept is a list of allowed fields, so a new free-text
field at the gateway is hidden until someone allows it here.
"""
from __future__ import annotations

import functools
import json
import os
import re
from pathlib import Path
from typing import Any

#: Their work touches mail, notes or another person's computer: their words stay off Agent Progress.
PRIVATE_AGENTS = {'dad-codex', 'dad-email', 'dad-notes', 'dad-computer', 'cashy-dad', 'shiori', 'yolanda',
                  'notes', 'chatgpt-relay', 'android-photos', 'cashy', 'cashy-bati', 'cashy-r46', 'statement-specialist',
                  'dad-chatgpt-bridge'}

#: EG's own connections, as the gateway's RequestWatch marks them. Hashes, not ids or secrets.
EG_OWNER_REFS = frozenset({
    '3f051fd2bf16',   # EG's ChatGPT
    'bb6731c93cb9',   # this dashboard
    '0e6dd7a9d457',   # request supervisor
    '5b47f7172e76',   # Toyota
    '173dbf6d6df5',   # Sydney
    '3ed4b7b9cf1a',   # Sheila
})



#: Where agent_comms gives each agent the display name its alerts use.
REGISTRY = Path(os.environ.get('AGENT_BLOCKS_DIR') or '~/agent_blocks').expanduser() / 'lancedb_memory/agent_comms/agents.json'
#: Ordinary words too, so these count only as the whole name ("notes", "the notes agent"), not inside a phrase.
COMMON_WORDS = frozenset({'notes', "dad's computer"})


def _plain(text: str) -> str:
    return ' '.join(re.sub('[\u2018\u2019\u02bc]', "'", text).lower().split())


@functools.lru_cache(maxsize=4)
def _private_names(path: Path, _stamp: tuple[int, int]) -> re.Pattern[str]:
    names = []
    for row in json.loads(path.read_text(encoding='utf-8'))['agents']:
        display = row.get('display_name')
        if row['name'] in PRIVATE_AGENTS and display:
            names.append(re.escape(_plain(display).removeprefix('the ')))
    for agent in PRIVATE_AGENTS - COMMON_WORDS:
        first, *rest = agent.split('-')
        owned = "(?:'s)?" if first == 'dad' and rest != ['computer'] else ''
        names.append('[-_ ]'.join([first + owned, *rest]))
    return re.compile(r'(?<!\w)(?:' + '|'.join(sorted(names, key=len, reverse=True)) + r')(?!\w)')


def is_private_agent(name: Any) -> bool:
    """Whether ``name`` is, or mentions, a private agent, by id or display name: 'dad-email', "Dad\u2019s Email",
    'the dad-email worker (task t_1, running)'. Anything is private while the registry cannot be read."""
    if not isinstance(name, str) or not name.strip():
        return False
    try:
        stat = REGISTRY.stat()
        private = _private_names(REGISTRY, (stat.st_mtime_ns, stat.st_size))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return True
    text = _plain(name)
    if private.search(text) or re.search(r'\bthe notes (?:agent|worker)\b', text):
        return True
    parts = re.split(r'\s*[/,;+&]\s*|\s+(?:and|or)\s+', re.sub(r'\([^)]*\)?', ' ', text))
    return any(re.sub(r'^the | (?:agent|worker)$', '', part.strip()) in COMMON_WORDS for part in parts)


TITLE = 'Private request (details withheld)'
WITHHELD = 'Details withheld (private request).'
#: Alerts about the Bridge itself, which no account owns.
SYSTEM_KINDS = frozenset({'worker_silent', 'request_watch_error'})

_KEPT = ('request_id', 'state', 'phase', 'timer', 'owner_ref', 'created_at', 'updated_at', 'last_progress_at',
         'since_progress_seconds', 'since_progress', 'deadline_at', 'recovery_attempts', 'child_task_count',
         'child_tasks_omitted', 'closed_at', 'escalations')
_KEPT_DELIVERABLE = ('agent', 'operation', 'status', 'task_id')
_KEPT_CHILD = ('task_id', 'agent', 'operation', 'state', 'attempts')
_KEPT_ALERT = ('alert_id', 'kind', 'task_id', 'owner_ref', 'severity', 'duration', 'acknowledged', 'raised_at')
_KEPT_FAILURE = ('kind', 'task_id', 'owner_ref', 'agent', 'operation', 'attempts', 'created_at', 'failed_at', 'in_request')


def own_refs() -> frozenset[str]:
    configured = os.environ.get('BRIDGE_OWN_OWNER_REFS', '')
    return frozenset(ref.strip() for ref in configured.split(',') if ref.strip()) or EG_OWNER_REFS


def is_own(record: dict) -> bool:
    """False for another account's record and for one that does not say, readably, whose it is."""
    owner = record.get('owner_ref')
    return isinstance(owner, str) and owner in own_refs()


def _parts(request: dict, key: str) -> list[dict]:
    return [part for part in request.get(key) or [] if isinstance(part, dict)]


def _agents(request: dict) -> set[str]:
    return {str(part['agent']) for key in ('deliverables', 'child_tasks') for part in _parts(request, key)
            if part.get('agent')}


def names_private_agent(request: dict) -> bool:
    """Whether a private agent owns it, holds it or did any step of it: a failed step's error becomes its blocker."""
    return any(is_private_agent(name) for name in (*_agents(request), request.get('responsible'), request.get('blocked_owner')))


def shield(request: dict) -> dict:
    """The same request with only what is safe to show about someone else's work."""
    known = _agents(request) | PRIVATE_AGENTS   # owners can be free text; keep one only if it is an agent

    def owner(key: str) -> str:
        value = request.get(key)
        return value if isinstance(value, str) and value in known else ''

    out: dict[str, Any] = {key: request[key] for key in _KEPT if key in request}
    out.update(
        title=TITLE, client='', private=True, responsible=owner('responsible'), blocked_owner=owner('blocked_owner'),
        blocked_on=WITHHELD if request.get('blocked_on') else None,   # that it is blocked still counts
        next_action='', progress_note='', outcome='', pending=[], completion_evidence=[],
        deliverables=[{'key': f'd{n}', 'label': '', **{k: d.get(k) for k in _KEPT_DELIVERABLE}}
                      for n, d in enumerate(_parts(request, 'deliverables'), 1)],
        child_tasks=[{k: c.get(k) for k in _KEPT_CHILD} for c in _parts(request, 'child_tasks')])
    return out


def for_dashboard(request: dict) -> dict:
    """Worker Activity: EG's own requests in full, everyone else's shielded."""
    return request if is_own(request) else shield(request)


def for_agent_progress(request: dict) -> dict:
    """Agent Progress also withholds EG's own requests when a private agent works on them."""
    return shield(request) if not is_own(request) or names_private_agent(request) else request


def shield_alert(alert: dict) -> dict:
    """An alert quotes the request or task it is about. Its words stay only when the gateway says that is
    EG's, or when it is about the Bridge itself and so nobody's."""
    details = alert.get('details') if isinstance(alert.get('details'), dict) else {}
    if is_own(alert) or (str(alert.get('kind')) in SYSTEM_KINDS and not alert.get('owner_ref')
                         and not alert.get('task_id') and not details.get('request_id')):
        return alert
    out = {key: alert[key] for key in _KEPT_ALERT if key in alert}
    out['details'] = {key: details[key] for key in ('request_id', 'human_action') if key in details}
    return {**out, 'problem': WITHHELD, 'recommended_action': 'Its own account can read it.'}


def shield_failure(failure: dict) -> dict:
    """A failed task's error quotes the work. Another account's keeps when, where and which agent."""
    if is_own(failure):
        return failure
    out = {key: failure[key] for key in _KEPT_FAILURE if key in failure}
    return {**out, 'error': WITHHELD if failure.get('error') else ''}
