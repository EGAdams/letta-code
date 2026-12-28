"""Which Bridge requests this dashboard may describe, decided on the server.

The gateway shows a shared viewer (the dashboard's tokens) every account's
requests, marked with `owner_ref`: a short hash of the connection that made it.
This dashboard is EG's. A request from any other account, or with no mark, keeps
its ids, states, times and counts so totals stay true, but none of its words
leave this process. What is kept is a list of allowed fields, so a new free-text
field at the gateway is hidden until someone allows it here.
"""
from __future__ import annotations

import os
import re
from typing import Any, Iterable

#: Their work touches mail, notes or another person's computer: their words stay off Agent Progress.
PRIVATE_AGENTS = {'dad-codex', 'dad-email', 'dad-notes', 'dad-computer', 'cashy-dad', 'shiori', 'yolanda',
                  'notes', 'chatgpt-relay', 'android-photos', 'cashy', 'cashy-r46', 'statement-specialist'}

#: EG's own connections, as the gateway's RequestWatch marks them. Hashes, not ids or secrets.
EG_OWNER_REFS = frozenset({
    '3f051fd2bf16',   # EG's ChatGPT
    'bb6731c93cb9',   # this dashboard
    '0e6dd7a9d457',   # request supervisor
    '5b47f7172e76',   # Toyota
    '173dbf6d6df5',   # Sydney
    '3ed4b7b9cf1a',   # Sheila
})

TITLE = 'Private request (details withheld)'
WITHHELD = 'Details withheld (private request).'
REQUEST_KINDS = ('request_stalled', 'request_blocked', 'status_loop')
_REQUEST_ID = re.compile(r'\brq_[0-9a-f]{24}\b')

_KEPT = ('request_id', 'state', 'phase', 'timer', 'owner_ref', 'created_at', 'updated_at', 'last_progress_at',
         'since_progress_seconds', 'since_progress', 'deadline_at', 'recovery_attempts', 'child_task_count',
         'child_tasks_omitted', 'closed_at', 'escalations')
_KEPT_DELIVERABLE = ('agent', 'operation', 'status', 'task_id')
_KEPT_CHILD = ('task_id', 'agent', 'operation', 'state', 'attempts')


def own_refs() -> frozenset[str]:
    configured = os.environ.get('BRIDGE_OWN_OWNER_REFS', '')
    return frozenset(ref.strip() for ref in configured.split(',') if ref.strip()) or EG_OWNER_REFS


def is_own(request: dict) -> bool:
    """False for another account's request and for one that does not say whose it is."""
    return request.get('owner_ref') in own_refs()


def _parts(request: dict, key: str) -> list[dict]:
    return [part for part in request.get(key) or [] if isinstance(part, dict)]


def _agents(request: dict) -> set[str]:
    return {str(part['agent']) for key in ('deliverables', 'child_tasks') for part in _parts(request, key)
            if part.get('agent')}


def names_private_agent(request: dict) -> bool:
    people = {str(request.get('responsible')), str(request.get('blocked_owner'))}
    return bool((_agents(request) | people) & PRIVATE_AGENTS)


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


def own_request_ids(requests: Iterable[Any]) -> set[str]:
    return {str(r['request_id']) for r in requests if isinstance(r, dict) and r.get('request_id') and is_own(r)}


def shield_alert(alert: dict, own_ids: set[str]) -> dict:
    """An alert quotes its request's title. It keeps its words only if every request it is about is EG's."""
    details = alert.get('details') if isinstance(alert.get('details'), dict) else {}
    about = set(_REQUEST_ID.findall(f"{alert.get('problem')} {alert.get('recommended_action')}"))
    if details.get('request_id'):
        about.add(str(details['request_id']))
    if about <= own_ids and (about or alert.get('kind') not in REQUEST_KINDS):
        return alert
    return {**alert, 'problem': WITHHELD, 'recommended_action': 'Its own account can read it.'}
