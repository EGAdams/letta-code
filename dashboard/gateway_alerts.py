"""The Star Trek Bridge gateway's own alerts, as one more source for the dashboard's failure cards.

The gateway watches its queue from off this machine (agent_blocks'
agent_bridge/gateway/src/AlertWatch.php): a print stuck in the queue, a worker
that stopped polling, a failed or unconfirmed print, a crashed task. This reads
its GET /alerts with the worker token, which may only read, and acknowledges
with a client credential bound on the gateway, so "Got it" here is the same
acknowledgement ChatGPT's bridge_alert_acknowledge records.

Shaped like a receptionist sidecar's alerts so ReceptionistFailureAlert shows,
speaks and notifies them on whatever tab is open, with no front-end change.
Never raises; tokens are read per call and never logged or returned.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from alert_text import alert_text, where_to_read
from monitoring import bridge_alerts_reply, request_privacy

DEFAULT_URL = 'https://bridge.americansjewelry.com/api/agent-bridge/v1'
CONFIG_DIR = Path('~/.config/agent_bridge').expanduser()

KIND_TITLES = {
    'task_queued_too_long': 'a task is stuck in the queue',
    'worker_silent': 'a worker stopped checking in',
    'task_running_too_long': 'a task has run too long',
    'task_worker_lost': 'a running task lost its worker',
    'task_retried': 'a task is being retried',
    'task_failed': 'a task failed',
    'task_rejected': 'a worker refused a task',
    'task_crashed': 'a task crashed',
    'device_task_failed': 'a print or scan failed',
    'print_unconfirmed': 'a print was never confirmed',
    'print_ambiguous': 'a print may or may not have printed',
    'request_stalled': 'a request has stopped making progress',
    'request_blocked': 'a request is waiting on a blocker',
    'status_loop': 'status checks are repeating with no action taken',
    'request_watch_error': 'request supervision hit an error',
}


#: Alerts that quote nobody's work, so there is no agent to name.
BRIDGE_KINDS = request_privacy.SYSTEM_KINDS | {'status_loop'}


#: What a failure is called out loud. The error itself is free text that may hold a credential or somebody's
#: private words, and speech goes to an online voice service, so only these fixed phrases are ever spoken.
SPOKEN_REASONS = tuple((re.compile(pattern, re.I), phrase) for pattern, phrase in (
    (r"\berror_max_turns\b|\bmax(imum)? turns\b", "ran out of turns before finishing"),
    (r"\bsender is not approved\b", "the sender is not approved"),
    (r"\blease\b.*\b(expired|lost)|\blost (its|the) (lease|worker)\b", "lease expired"),
    (r"\busage limit|\brate limit|\bquota\b", "usage limit reached"),
    (r"\btimed? ?out\b|\btimeout\b", "timed out"),
    (r"\bunauthori[sz]ed\b|\bsign.?in\b|\blog.?in\b|\bauthentication\b|\b401\b", "sign-in problem"),
    (r"\bpermission denied\b|\bforbidden\b|\bnot allowed\b|\b403\b", "permission denied"),
    (r"\bnetwork is unreachable\b|\bconnection (refused|reset)\b|\bname resolution\b", "network problem"),
    (r"^\W*blocked\b", "blocked, waiting for someone"),
    (r"\bwithout changes\b|\bno.changes\b", "finished without changes"),
))


#: What people call each computer. Workers report a network name ("wsl-desktop-2obsqmc-express") nobody says aloud.
SPOKEN_COMPUTERS = tuple((re.compile(rf'(?:wsl-)?(?:{names})(?:-[a-z]+)?', re.I), spoken) for names, spoken in (
    ('desktop-2obsqmc|sqmc', 'SQMC'),
    ('desktop-shdbati|bati', 'BATI'),
    ('rosemary46|r46', "Mom's computer"),
    ('dadscomputer', "Dad's computer"),
))


KEY_SHAPED = re.compile(r'^(sk|pk|gh[a-z]|xox[a-z]|AKIA)[-_A-Z0-9]|(?=\w*\d)(?=\w*[A-Za-z])\w{16,}')


def _label(value: Any, words: int = 1) -> str:
    """An agent, operation, worker or computer name: a word or two, never a sentence and nothing shaped like a key."""
    named = isinstance(value, str) and len(value) <= 40 and re.fullmatch(
        r'[A-Za-z][\w.-]*(?: [A-Za-z][\w.-]*){0,%d}' % (words - 1), value)
    return value if named and not KEY_SHAPED.search(value) else ''


def _computer(name: str) -> str:
    """The everyday name of one of EG's computers, or '' for a name not listed."""
    return next((spoken for pattern, spoken in SPOKEN_COMPUTERS if pattern.fullmatch(name)), '')


def _spoken_reason(error: Any) -> str:
    if not isinstance(error, str) or not error.strip() or error.strip() == 'no reason recorded':
        return 'unknown'
    return next((phrase for pattern, phrase in SPOKEN_REASONS if pattern.search(error[:400])), 'see the dashboard')


def _failure_speech(alert: dict, details: dict) -> str:
    """Names and a fixed reason. A task's title is somebody's free text, so it is on the card and not in the voice."""
    agent, operation = _label(details.get('agent')), _label(details.get('operation'))
    private = request_privacy.is_private_agent(details.get('agent'))
    host = _label(details.get('machine'), 2) or _label(details.get('host'), 2) or 'unknown'
    host = _computer(host) or host
    match = re.fullmatch(r't_([0-9a-f]{6,24})', str(alert.get('task_id')))
    suffix = match[1][-6:] if match else 'unknown'
    refused = alert['kind'] == 'task_rejected'
    reason = 'withheld' if private else _spoken_reason(details.get('error'))
    said = '' if refused and reason == 'see the dashboard' else f'Reason {reason}. '
    return (f"Bridge, {operation or 'a task'} {'refused' if refused else 'failed'}. Agent {agent or 'unknown'}, host {host}. "
            f'{said}Task ID ending {suffix}.')


def _open_requests(payload: dict) -> dict[str, dict]:
    """The reply's open requests by id. One whose steps cannot be read is left out, so it counts as unknown."""
    requests = payload.get('requests')
    return {row['request_id']: row for row in _rows(requests.get('open') if isinstance(requests, dict) else None)
            if isinstance(row.get('request_id'), str)
            and all(isinstance(row.get(key), list) and all(isinstance(part, dict) and part.get('agent') for part in row[key])
                    for key in ('deliverables', 'child_tasks'))}


def _withheld(alert: dict, details: dict, requests: dict[str, dict]) -> str:
    """Why the words of an alert about a request may not be shown, or ''. A step's error becomes the request's
    blocker while the alert names only the client, so the request itself says whose words these may be."""
    if not details.get('request_id') and not alert['kind'].startswith('request_'):
        return ''
    if alert['kind'] in BRIDGE_KINDS or alert.get('problem') == request_privacy.WITHHELD:
        return ''
    request = requests.get(str(details.get('request_id')))
    if request is None:
        return 'What it waits for is withheld here: the Bridge did not say whose work is in this request.'
    if request_privacy.names_private_agent(request):
        return 'What it waits for is withheld here: private work is part of this request.'
    return ''


def _shown(alert: dict, details: dict, requests: dict[str, dict]) -> tuple[str, str]:
    """(card text, prompt text) for one alert. The gateway's advice is its own wording; the problem quotes the work."""
    withheld = _withheld(alert, details, requests)
    if withheld:
        withheld = f"{withheld} {where_to_read(alert.get('task_id'), details.get('request_id'))}"
        return withheld, withheld
    problem, action = str(alert.get('problem') or ''), str(alert.get('recommended_action') or '')
    waiting = re.findall(r'\(waiting on ([^)]+)\)', problem)
    agents = [details.get('agent'), details.get('responsible'), *waiting]
    if alert['kind'] in BRIDGE_KINDS:
        agents = None
    where = where_to_read(alert.get('task_id'), details.get('request_id'))
    problem, prompt = alert_text(agents, problem, where)
    # A stalled request's advice repeats its blocker, so it is checked too.
    advice, prompt_advice = alert_text(agents, action, where) if action else ('', '')
    if prompt != problem or any(request_privacy.is_private_agent(agent) for agent in agents or []):
        prompt_advice = ''
        advice = '' if prompt == problem else advice
    return f'{problem} {advice}'.strip(), f'{prompt} {prompt_advice}'.strip()


def _rows(value: Any) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


class GatewayAlertSource:
    """Satisfies receptionist_alerts.IAlertSource."""

    name = 'Star Trek Bridge'

    def __init__(self, base_url: str, read_token_file: Path, ack_token_file: Path,
                 reply: bridge_alerts_reply.SharedReply | None = None) -> None:
        # Without a shared reply every call asks the gateway.
        self._reply = reply
        self.base_url = base_url.rstrip('/')
        self._read_token_file = read_token_file
        self._ack_token_file = ack_token_file

    def _request(self, path: str, token_file: Path, body: dict | None = None) -> urllib.request.Request:
        headers = {'Authorization': 'Bearer ' + token_file.read_text(encoding='utf-8').strip(),
                   'Accept': 'application/json', 'User-Agent': 'rol-dashboard/1'}
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode('utf-8')
        return urllib.request.Request(self.base_url + path, data=data, headers=headers,
                                      method='POST' if body is not None else 'GET')

    def _payload(self, timeout: float, opener: Callable) -> Any:
        def fetch() -> Any:
            with opener(self._request('/alerts', self._read_token_file), timeout=timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        return self._reply.get(fetch) if self._reply is not None else fetch()

    def alerts(self, timeout: float = 8, opener=urllib.request.urlopen) -> dict[str, Any]:
        """Unacknowledged gateway alerts as failure cards. An acknowledged one is gone from here
        even while its condition lasts; the gateway keeps it until it clears."""
        try:
            payload = self._payload(timeout, opener)
        except FileNotFoundError:
            return {'ok': False, 'reachable': False, 'alerts': [], 'error': 'no worker token on this machine'}
        except urllib.error.URLError as exc:
            return {'ok': False, 'reachable': True, 'alerts': [],
                    'error': f'the gateway could not be asked for its alerts ({exc.reason})'}
        except Exception as exc:  # noqa: BLE001 -- a broken reply is reported, never raised
            return {'ok': False, 'reachable': True, 'alerts': [], 'error': f'{type(exc).__name__}'}
        if not isinstance(payload, dict) or not isinstance(payload.get('alerts'), list):
            return {'ok': False, 'reachable': True, 'alerts': [], 'error': 'malformed gateway alerts reply'}
        requests = _open_requests(payload)
        cards = [self._card(request_privacy.shield_alert(a), requests) for a in payload['alerts']
                 if isinstance(a, dict) and a.get('alert_id') and not a.get('acknowledged')]
        return {'ok': True, 'reachable': True, 'alerts': cards}

    def supervision(self, timeout: float = 6, opener=urllib.request.urlopen) -> dict[str, Any]:
        """The gateway's supervised requests and its watch's health, for Worker Activity and
        All Monitors. Read-only, with the worker token. Never raises; unavailable is said, never
        shown as "no requests"."""
        try:
            payload = self._payload(timeout, opener)
        except FileNotFoundError:
            return {'available': False, 'reason': 'no worker token on this machine'}
        except urllib.error.URLError as exc:
            return {'available': False, 'reason': f'the gateway could not be asked ({exc.reason})'}
        except Exception as exc:  # noqa: BLE001
            return {'available': False, 'reason': f'{type(exc).__name__}'}
        if not isinstance(payload, dict):
            return {'available': False, 'reason': 'malformed gateway alerts reply'}
        requests = payload.get('requests')
        watch = payload.get('watch') if isinstance(payload.get('watch'), dict) else {}
        alerts = _rows(payload.get('alerts'))
        out: dict[str, Any] = {
            'available': isinstance(requests, dict),
            'reason': '' if isinstance(requests, dict) else 'this gateway does not supervise requests yet',
            'open': [], 'recently_closed': [], 'thresholds': {},
            'watch': {'checked_at': payload.get('checked_at'), 'now': payload.get('now'),
                      'checked_seconds_ago': watch.get('checked_seconds_ago'),
                      'refresh_seconds': watch.get('refresh_seconds'),
                      'unacknowledged': payload.get('unacknowledged'),
                      'request_alerts': [a.get('alert_id') for a in alerts
                                         if str(a.get('kind', '')).startswith(('request_', 'status_loop'))]},
        }
        if isinstance(requests, dict):
            for key in ('open', 'recently_closed'):
                out[key] = [request_privacy.for_dashboard(r) for r in _rows(requests.get(key))]
            out['thresholds'] = requests.get('thresholds') if isinstance(requests.get('thresholds'), dict) else {}
        return out

    @staticmethod
    def _card(alert: dict, requests: dict[str, dict] | None = None) -> dict[str, Any]:
        alert = {**alert, 'kind': str(alert.get('kind'))}
        what = KIND_TITLES.get(str(alert.get('kind')), 'something needs attention')
        severity = str(alert.get('severity') or 'notice')
        details = alert.get('details') if isinstance(alert.get('details'), dict) else {}
        subject = details.get('request_id') or alert.get('task_id') or ''
        short_id = re.fullmatch(r'(rq|t)_([0-9a-f]{6,24})', str(subject))
        speech = f'Bridge alert: {what}.'
        diagnostic, prompt_text = _shown(alert, details, requests or {})
        if alert.get('kind') in ('task_failed', 'task_rejected', 'task_crashed', 'device_task_failed'):
            speech = _failure_speech(alert, details)
            named = {'task_id': alert.get('task_id'),
                     **{key: details.get(key) for key in ('adw_id', 'n8n_id', 'n8n_execution_id')}}
            ids = [f'{key}={value}' for key, value in named.items()
                   if re.fullmatch(r'[\w.:-]{1,128}', str(value or ''))
                   and not (key == 'task_id' and str(value) in diagnostic)]
            if ids:
                diagnostic += ' ' + ' '.join(ids)
                prompt_text += ' ' + ' '.join(ids)
        elif alert.get('kind') == 'worker_silent':
            quoted = re.match(r"Worker '([^']*)'", str(details.get('worker')))
            worker = _label(quoted[1]) if quoted else ''
            computer = _computer(worker)
            named = f'the worker on {computer}' if computer else f'worker {worker}' if worker else 'a worker'
            speech = f'Bridge, {named} stopped checking in.'
        elif short_id:
            label = 'Request' if short_id[1] == 'rq' else 'Task'
            spoken_id = f'{label} {short_id[2][:6]}'
            if details.get('human_action') is True:
                speech = f'{spoken_id} is blocked and needs your input.'
            elif alert.get('kind') in {'request_stalled', 'request_blocked'}:
                condition = 'is stalled' if alert['kind'] == 'request_stalled' else 'is blocked'
                speech = f'{spoken_id} {condition}.'
        return {'id': alert['alert_id'], 'task_id': alert.get('task_id'), 'kind': alert.get('kind'),
                'severity': severity,
                'title': f'Star Trek Bridge: {what}' + ('' if severity == 'notice' else f' ({severity.upper()})'),
                'speech': speech,
                'spoken': diagnostic,
                **({'prompt_text': prompt_text} if prompt_text != diagnostic else {}),
                **({'request_id': details['request_id']} if details.get('request_id') else {})}

    def acknowledge_alerts(self, ids: list[str] | None, timeout: float = 8,
                           opener=urllib.request.urlopen) -> dict[str, Any]:
        """Acknowledges each id on the gateway. All ids are required: a blanket "Got it" for
        every Bridge alert is not offered."""
        if not ids:
            return {'ok': False, 'error': 'name the Bridge alert ids to acknowledge'}
        done, errors = 0, []
        for alert_id in ids:
            try:
                request = self._request(f'/alerts/{alert_id}/ack', self._ack_token_file,
                                        {'note': 'Got it, on the dashboard'})
                with opener(request, timeout=timeout) as response:
                    response.read()
                done += 1
            except FileNotFoundError:
                return {'ok': False, 'acknowledged': done, 'error': 'no client credential to acknowledge with'}
            except Exception as exc:  # noqa: BLE001
                errors.append(f'{alert_id}: {getattr(exc, "code", type(exc).__name__)}')
        if done and self._reply is not None:
            self._reply.forget()
        return {'ok': not errors, 'acknowledged': done, **({'error': '; '.join(errors)} if errors else {})}


def from_environment() -> GatewayAlertSource:
    """The one place that names this machine's gateway URL and credential files."""
    return GatewayAlertSource(
        os.environ.get('BRIDGE_GATEWAY_URL', DEFAULT_URL),
        Path(os.environ.get('BRIDGE_WORKER_TOKEN_FILE', str(CONFIG_DIR / 'worker_token'))).expanduser(),
        Path(os.environ.get('BRIDGE_ALERT_ACK_TOKEN_FILE', str(CONFIG_DIR / 'toyota_client_token'))).expanduser(),
        bridge_alerts_reply.shared())
