"""Idempotent dispatch of an "Execute agent" remediation request from an alert card.

The card (js/implementation/receptionist-failure-alert.js) builds a redacted,
copy-paste-ready prompt from the alert's own metadata and posts it here once.
This module's job is policy only: look the chosen model up in the registry
(monitoring/model_registry.py) -- the same registry Worker Activity already
renders as disabled buttons for anything unconfigured, so Claude Opus is
refused here for the identical reason it shows disabled there -- then hand a
configured model's request to the one IRemediationRunner Strategy
(remediation_runner.py). A small on-disk ledger, shaped like
adw_task_alerts.py's ack file, remembers which alert_key has already been
submitted so a duplicate click (or a second browser tab) gets back the first
attempt's result instead of dispatching twice -- including the ``run_id`` a
runner may have reported (remediation_runner.RemediationOutcome.run_id), so a
reload of the "already submitted" branch still carries it. ``run_id`` is
``None`` whenever the runner's outcome did not report one (e.g. the Bridge
REST runner, whose tasks are not SSSF/ADW runs); the card uses its presence
to decide whether anything can be shown on the ADW sequence diagram.

Two alerts are never handed to a coding agent (``_hold``): one about a task that was
itself a repair, which is linked back to the incident it was for, and one that only says
the network was down. Both stay on screen, saying who has to act. This ledger records
repair attempts and what each was for. It does not decide who owns a Bridge request:
that is the machine supervisor's recovery record, and ``request_id`` is the link to it.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from monitoring import model_registry
from remediation_runner import IRemediationRunner, IRemediationStatusReader, default_runner

DEFAULT_STATE_PATH = Path(os.path.expanduser('~/.cache/agent_bridge/remediation_dispatch_state.json'))

#: Dispatch is refused for a model picked that cannot do this kind of work,
#: even if some other capability later gets added to its registry row.
REQUIRED_CAPABILITIES = {'diagnose', 'write'}

#: The server handles requests on threads and builds a service for each, so the locks live here.
#: Dispatching holds the first one across the Bridge call; the second only guards the file.
_DISPATCH_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()

#: The network was down. Nothing in this workspace can be changed to fix that.
NETWORK_OUTAGE = re.compile(
    r'\[Errno (?:-2|-3|101|104|110|111|113)\]|network is unreachable|no route to host|timed out|TimeoutError'
    r'|connection (?:refused|reset)|name or service not known|temporary failure in name resolution', re.I)
#: Only alerts about reading or watching something. A failed task may mention a timeout and still be a bug.
WATCH_KEY = re.compile(r'^(?:factory:.*|.*:unreadable)$')


class RemediationDispatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    alert_key: str = Field(min_length=1, max_length=200)
    model_id: str = Field(default='claude-sonnet', min_length=1, max_length=100)
    prompt: str = Field(min_length=1, max_length=20000)
    title: str = Field(default='', max_length=500)
    agent: str = Field(default='', max_length=100)
    task_id: str = Field(default='', max_length=200)
    request_id: str = Field(default='', max_length=100)


class RemediationDispatchService:
    def __init__(self, state_path: Path, runner: IRemediationRunner,
                registry_path: Path = model_registry.CONFIG_PATH, clock=time.time,
                status_reader: IRemediationStatusReader | None = None):
        self._state_path = state_path
        self._runner = runner
        self._status_reader = status_reader
        self._registry_path = registry_path
        self._clock = clock

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._state_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, state: dict[str, Any]) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._state_path.with_suffix('.tmp')
        tmp.write_text(json.dumps(state))
        os.replace(tmp, self._state_path)

    def _record(self, alert_key: str, entry: dict[str, Any]) -> None:
        """Re-reads before writing, so a status refresh during the Bridge call is not lost."""
        with _STATE_LOCK:
            state = self._load()
            state[alert_key] = entry
            self._save(state)

    @staticmethod
    def _origin(state: dict[str, Any], alert_key: str) -> str | None:
        """The alert whose repair, or repair of a repair, this alert's task was. None for any other task."""
        repairs = {task_id: key for key, entry in state.items() if isinstance(entry, dict)
                   for task_id in [entry.get('task_id'), *(entry.get('previous_task_ids') or [])] if task_id}
        origin, seen = alert_key, set()
        while origin not in seen and origin.removeprefix('task:') in repairs and origin.startswith('task:'):
            seen.add(origin)
            origin = repairs[origin.removeprefix('task:')]
        return origin if origin != alert_key else None

    def _hold(self, state: dict[str, Any], alert_key: str, text: str) -> dict[str, Any] | None:
        """Why this alert needs a person or an owner instead of a coding agent, or None."""
        origin = self._origin(state, alert_key)
        if origin is not None:
            first = state[origin]
            request_id = first.get('request_id')
            where = f' Its owner is in the supervisor recovery record for {request_id}.' if request_id else ''
            return {'error': 'repair_needs_owner', 'origin_key': origin,
                    'detail': f'This task was already a repair, for "{first.get("title") or origin}" ({origin}). '
                              f'A repair is not repaired again: the original problem needs its owner.{where}'}
        if WATCH_KEY.match(alert_key) and NETWORK_OUTAGE.search(text):
            return {'error': 'network_outage', 'origin_key': alert_key,
                    'detail': 'The network was unreachable, which no code change here can fix. This clears by itself '
                              'when the connection returns; if it stays, this machine\'s network needs its owner.'}
        return None

    def holds(self, texts: dict[str, str]) -> dict[str, str]:
        """``{alert_key: alert text}`` in, the reason out for each alert that must not be dispatched."""
        with _STATE_LOCK:
            state = self._load()
        found = {key: self._hold(state, key, text) for key, text in texts.items()}
        return {key: hold['detail'] for key, hold in found.items() if hold}

    def _model(self, model_id: str) -> dict | None:
        for row in model_registry.registry(self._registry_path):
            if row['id'] == model_id:
                return row
        return None

    def dispatch(self, data: dict) -> dict[str, Any]:
        """Never raises except on a malformed request body (pydantic ValidationError,
        left to the caller to turn into a 400); every policy/runner outcome is a
        normal ``{"ok": ...}`` dict so one bad alert can't take the route down."""
        request = RemediationDispatchRequest.model_validate(data)
        with _DISPATCH_LOCK:
            with _STATE_LOCK:
                state = self._load()
            existing = state.get(request.alert_key)
            submitted = isinstance(existing, dict) and existing.get('status') == 'submitted'
            attempt = existing.get('attempt', 1) if submitted else 1
            if submitted and self._ended_without_success(existing):
                attempt += 1  # e.g. it hit a model usage limit: the alert may be tried again
            elif submitted:
                return {'ok': True, 'already_submitted': True,
                        'status': existing.get('task_state') or existing.get('status'),
                        'task_id': existing.get('task_id'), 'model_id': existing.get('model_id'),
                        'run_id': existing.get('run_id')}

            hold = self._hold(state, request.alert_key, request.prompt)
            if hold is not None:
                return {'ok': False, 'already_submitted': False, **hold}

            entry = self._model(request.model_id)
            if entry is None:
                return {'ok': False, 'already_submitted': False, 'error': 'unknown_model',
                        'detail': f'"{request.model_id}" is not a registered model'}
            if not REQUIRED_CAPABILITIES.intersection(entry['task_capabilities']):
                return {'ok': False, 'already_submitted': False, 'error': 'model_not_capable',
                        'detail': f'"{request.model_id}" is not registered for diagnosis or writes'}
            if not entry['configured']:
                return {'ok': False, 'already_submitted': False, 'error': 'model_unavailable',
                        'detail': entry['detail']}

            # The Bridge returns the old task for a key it has seen, so a retry needs its own.
            run_key = request.alert_key if attempt == 1 else f'{request.alert_key}:retry{attempt}'
            outcome = self._runner.run(run_key, request.model_id, request.prompt)
            now = self._clock()
            if outcome.ok:
                earlier = [*(existing.get('previous_task_ids') or []), existing.get('task_id')] if attempt > 1 else []
                self._record(request.alert_key, {
                    'status': 'submitted', 'task_state': outcome.status,
                    'task_id': outcome.task_id, 'model_id': request.model_id,
                    'submitted_at': now, 'title': request.title, 'agent': request.agent,
                    'task_ref': request.task_id, 'run_id': outcome.run_id, 'attempt': attempt,
                    'request_id': request.request_id, 'previous_task_ids': earlier,
                })
                return {'ok': True, 'already_submitted': False, 'status': outcome.status,
                        'task_id': outcome.task_id, 'model_id': request.model_id, 'run_id': outcome.run_id}

            if attempt > 1:  # keep the finished attempt, so the next click gets a fresh key too
                return {'ok': False, 'already_submitted': False, 'error': outcome.error,
                        'detail': outcome.detail, 'status': outcome.status}
            self._record(request.alert_key, {
                'status': 'failed', 'error': outcome.error, 'model_id': request.model_id, 'submitted_at': now,
            })
            return {'ok': False, 'already_submitted': False, 'error': outcome.error,
                    'detail': outcome.detail, 'status': outcome.status}

    def _ended_without_success(self, entry: dict[str, Any]) -> bool:
        """True only when the runner says the task is over and did not succeed."""
        if self._status_reader is None:
            return False
        live = self._status_reader.status(str(entry.get('task_id') or ''))
        return live.ok and live.terminal and not live.succeeded

    def status(self, alert_key: str) -> dict[str, Any]:
        """The live state of the one task this dashboard submitted for ``alert_key``.

        Looked up by alert key, never by a caller-supplied task id, so the route
        can only ever report on tasks this ledger itself dispatched. Never raises."""
        with _STATE_LOCK:
            existing = self._load().get(alert_key)
        if not isinstance(existing, dict) or existing.get('status') != 'submitted':
            return {'ok': False, 'error': 'not_submitted',
                    'detail': 'no task has been dispatched for this alert'}
        task_id = str(existing.get('task_id') or '')
        if self._status_reader is None:
            return {'ok': False, 'error': 'status_unsupported', 'task_id': task_id,
                    'state': existing.get('task_state') or 'submitted',
                    'detail': 'this host\'s runner cannot report task progress'}
        live = self._status_reader.status(task_id)
        if not live.ok:
            return {'ok': False, 'error': live.error, 'detail': live.detail, 'task_id': task_id,
                    'state': existing.get('task_state') or 'submitted'}
        if live.state != existing.get('task_state'):
            with _STATE_LOCK:
                state = self._load()
                if isinstance(state.get(alert_key), dict) and state[alert_key].get('task_id') == task_id:
                    state[alert_key]['task_state'] = live.state
                    self._save(state)
        return {'ok': True, 'task_id': task_id, 'state': live.state, 'terminal': live.terminal,
                'succeeded': live.succeeded, 'summary': live.summary, 'detail': live.detail}


def from_environment() -> RemediationDispatchService:
    """The one place that names this host's dispatch-state file and runner."""
    state = Path(os.environ.get('REMEDIATION_DISPATCH_STATE_PATH', str(DEFAULT_STATE_PATH))).expanduser()
    runner = default_runner()
    reader = runner if callable(getattr(runner, 'status', None)) else None
    return RemediationDispatchService(state, runner, status_reader=reader)


def dispatch(data: dict) -> dict[str, Any]:
    """POST /api/alert-remediation/dispatch, routed from http_app/post_routes.py."""
    return from_environment().dispatch(data)


def status(alert_key: str) -> dict[str, Any]:
    """GET /api/alert-remediation/status?alert_key=..., routed from http_app/get_routes.py."""
    if not alert_key or len(alert_key) > 200:
        return {'ok': False, 'error': 'invalid_alert_key', 'detail': 'alert_key is required'}
    return from_environment().status(alert_key)
