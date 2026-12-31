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

An incident is one Bridge request where the alert names one, otherwise one alert. It has at most one
repair running and ``MAX_FAILED`` failed ones; after that it needs its owner. A ledger that cannot be
read is set aside as ``<name>.damaged-<time>.json``, and nothing is dispatched while such a file is there.
To resume, a person repairs or restores the ledger and moves the damaged file out of this folder.

Rolling back past this version: reload any open dashboard page. A page from this version retries once
without ``request_id``, which older code refuses, but its cards still follow the newer rules.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from monitoring import model_registry
from remediation_runner import IRemediationRunner, IRemediationStatusReader, RemediationStatus, default_runner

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
#: The one alert that is only about reaching the Bridge. A sidecar, database or service on this machine that
#: refuses or times out is a real fault, whatever its error text says.
BRIDGE_UNREADABLE = 'bridge:unreadable'

#: Failed repairs one incident may have before it goes to its owner.
MAX_FAILED = 2
#: The repair agent itself could not run: its account hit a limit or was signed out. Matched at the start
#: only, because a repair that ran may well report somebody else's sign-in problem.
AGENT_COULD_NOT_RUN = re.compile(
    r"^(?!\W*blocked)(?:[^\n]{0,80}: )?(?:You've hit your (?:[\w-]+ )?limit|Claude (?:AI )?usage limit|Not logged in"
    r"|Invalid API key|Failed to authenticate|OAuth token has expired|API Error: 401)", re.I)

log = logging.getLogger(__name__)


class LedgerUnusable(Exception):
    """The repair ledger exists but could not be read or set aside."""


def _is_sound(entry: Any) -> bool:
    """Whether every field this module reads has a type it can use; older entries simply lack some."""
    if not isinstance(entry, dict):
        return False
    text, number = (str, type(None)), (int, float)
    kinds = {'status': str, 'task_id': text, 'request_id': text, 'same_as': text, 'title': text, 'task_state': text,
             'submitted_at': number, 'attempt': int, 'outcomes': dict, 'previous_task_ids': list, 'cleared_at': number}
    return (all(isinstance(entry[key], kind) and not isinstance(entry[key], bool)
                for key, kind in kinds.items() if key in entry)
            and all(isinstance(value, str) for value in (entry.get('outcomes') or {}).values())
            and all(isinstance(value, text) for value in entry.get('previous_task_ids') or []))


class RemediationDispatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    alert_key: str = Field(min_length=1, max_length=200)
    model_id: str = Field(default='claude-sonnet', min_length=1, max_length=100)
    prompt: str = Field(min_length=1, max_length=20000)
    title: str = Field(default='', max_length=500)
    agent: str = Field(default='', max_length=100)
    task_id: str = Field(default='', max_length=200)
    request_id: str = Field(default='', max_length=100)


#: A task id inside a card id ("adw-t_…-failed-…").
TASK_ID = re.compile(r't_[0-9a-f]{24}')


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
            raw = self._state_path.read_text(encoding='utf-8')
        except FileNotFoundError:
            return {}
        except UnicodeDecodeError:
            raw = ''
        except OSError as exc:
            raise LedgerUnusable(f'The repair record {self._state_path} cannot be read ({type(exc).__name__})') from exc
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if isinstance(data, dict) and all(_is_sound(entry) for entry in data.values()):
            return data
        aside = self._state_path.with_suffix(f'.damaged-{int(self._clock())}{self._state_path.suffix}')
        try:
            if aside.exists():
                raise FileExistsError(aside)
            os.replace(self._state_path, aside)
        except OSError as exc:
            raise LedgerUnusable(f'The repair record {self._state_path} is damaged and could not be set aside') from exc
        log.error('repair ledger was damaged; set aside as %s, and no repairs are dispatched until it is dealt with', aside)
        return {}

    def _read(self) -> tuple[dict[str, Any], str]:
        """The ledger, and why nothing may be dispatched on it (empty when it is sound)."""
        with _STATE_LOCK:
            try:
                state = self._load()
            except LedgerUnusable as exc:
                return {}, f'{exc}. No repairs are sent until a person has looked at it.'
        aside = sorted(self._state_path.parent.glob(f'{self._state_path.stem}.damaged-*'))
        if aside:
            return state, (f'The repair record was damaged and is set aside as {aside[-1]}. No repairs are sent until a '
                           'person has restored the record and moved that file away.')
        return state, ''

    def _save(self, state: dict[str, Any]) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._state_path.with_suffix('.tmp')
        tmp.write_text(json.dumps(state))
        os.replace(tmp, self._state_path)

    def _record(self, alert_key: str, entry: dict[str, Any]) -> None:
        """Re-reads before writing, so a status refresh during the Bridge call is not lost."""
        with _STATE_LOCK:
            try:
                state = self._load()
            except LedgerUnusable:
                log.error('repair %s for %s was sent but could not be recorded', entry.get('task_id'), alert_key)
                return
            state[alert_key] = entry
            self._save(state)

    def _observe(self, alert_key: str, live: RemediationStatus) -> None:
        """Remembers a task's state, and once it is over how it ended, so a card need not ask the Bridge."""
        with _STATE_LOCK:
            try:
                state = self._load()
            except LedgerUnusable:
                return
            entry = state.get(alert_key)
            if not isinstance(entry, dict) or entry.get('task_id') != live.task_id:
                return
            before = json.dumps(entry)
            entry['task_state'] = live.state
            if live.terminal:
                could_not_run = any(AGENT_COULD_NOT_RUN.match(text.strip()) for text in (live.detail, live.summary))
                ended = 'succeeded' if live.succeeded else 'not_run' if could_not_run else 'failed'
                entry['outcomes'] = {**(entry.get('outcomes') or {}), live.task_id: ended}
            if json.dumps(entry) != before:
                self._save(state)

    @staticmethod
    def _incident(state: dict[str, Any], alert_key: str, request_id: str) -> dict[str, dict]:
        """Every alert in the ledger that is about the same problem."""
        request_id = request_id or str(state.get(alert_key, {}).get('request_id') or '')
        return {key: entry for key, entry in state.items()
                if key == alert_key or (request_id and entry.get('request_id') == request_id)}

    @classmethod
    def _failed(cls, state: dict[str, Any], alert_key: str, request_id: str) -> int:
        """Repairs that ran and failed since the last one that worked."""
        entries = [e for e in cls._incident(state, alert_key, request_id).values() if 'cleared_at' not in e]
        worked = max((e.get('submitted_at', 0) for e in entries
                      if (e.get('outcomes') or {}).get(e.get('task_id')) == 'succeeded'), default=-1)
        return sum(list((e.get('outcomes') or {}).values()).count('failed') for e in entries
                   if e.get('submitted_at', 0) > worked)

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

    def _hold(self, state: dict[str, Any], alert_key: str, text: str, request_id: str = '') -> dict[str, Any] | None:
        """Why this alert needs a person or an owner instead of a coding agent, or None."""
        origin = self._origin(state, alert_key)
        if origin is not None:
            first = state[origin]
            request_id = first.get('request_id')
            where = f' Its owner is in the supervisor recovery record for {request_id}.' if request_id else ''
            return {'error': 'repair_needs_owner', 'origin_key': origin,
                    'detail': f'This task was already a repair, for "{first.get("title") or origin}" ({origin}). '
                              f'A repair is not repaired again: the original problem needs its owner.{where}'}
        failed = self._failed(state, alert_key, request_id)
        if failed >= MAX_FAILED:
            where = f' for {request_id} (its owner is in the supervisor recovery record)' if request_id else ''
            return {'error': 'repair_needs_owner', 'origin_key': alert_key,
                    'detail': f'{failed} repairs{where} have failed, so no more are sent. It needs its owner.'}
        if alert_key == BRIDGE_UNREADABLE and NETWORK_OUTAGE.search(text):
            return {'error': 'network_outage', 'origin_key': alert_key,
                    'detail': 'The network was unreachable, which no code change here can fix. This clears by itself '
                              'when the connection returns; if it stays, this machine\'s network needs its owner.'}
        return None

    def holds(self, texts: dict[str, str], request_ids: dict[str, str] | None = None) -> dict[str, str]:
        """``{alert_key: alert text}`` in, the reason out for each alert that must not be dispatched."""
        state, trouble = self._read()
        if trouble:
            return {key: trouble for key in texts}
        found = {key: self._hold(state, key, text, (request_ids or {}).get(key, '')) for key, text in texts.items()}
        return {key: hold['detail'] for key, hold in found.items() if hold}

    def cleared(self, alert_keys: list[str]) -> None:
        """Marks the repairs of alerts that are over. They stay on record, but no longer answer for, or count
        against, the same key when it comes back."""
        with _STATE_LOCK:
            try:
                state = self._load()
            except LedgerUnusable:
                return
            over = [state[key] for key in alert_keys if key in state and 'cleared_at' not in state[key]]
            for entry in over:
                entry['cleared_at'] = self._clock()
            if over:
                self._save(state)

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
            state, trouble = self._read()
            if trouble:
                return {'ok': False, 'already_submitted': False, 'needs_owner': True,
                        'error': 'repair_record_damaged', 'detail': trouble}
            running = self._running(state, request.alert_key, request.request_id)
            state, trouble = self._read()      # with what was just learned about earlier repairs
            if trouble:
                return {'ok': False, 'already_submitted': False, 'needs_owner': True,
                        'error': 'repair_record_damaged', 'detail': trouble}
            existing = state.get(request.alert_key)
            submitted = isinstance(existing, dict) and existing.get('status') == 'submitted'
            attempt = existing.get('attempt', 1) if submitted else 1
            ended = (existing.get('outcomes') or {}).get(existing.get('task_id')) if submitted else None
            cleared = submitted and 'cleared_at' in existing and running != request.alert_key
            if cleared or (submitted and ended not in (None, 'succeeded')):
                attempt += 1  # e.g. it hit a model usage limit: the alert may be tried again
            elif submitted:
                return {'ok': True, 'already_submitted': True,
                        'status': existing.get('task_state') or existing.get('status'),
                        'task_id': existing.get('task_id'), 'model_id': existing.get('model_id'),
                        'run_id': existing.get('run_id')}

            if running is not None and running != request.alert_key:
                other = state[running]
                # So this card can follow the repair that is already under way.
                mine = existing if submitted else {'status': 'linked', 'submitted_at': self._clock(),
                                                   'request_id': request.request_id}
                self._record(request.alert_key, {**mine, 'same_as': running})
                return {'ok': True, 'already_submitted': True, 'status': other.get('task_state') or other.get('status'),
                        'task_id': other.get('task_id'), 'model_id': other.get('model_id'), 'run_id': other.get('run_id')}

            hold = self._hold(state, request.alert_key, request.prompt, request.request_id)
            named = TASK_ID.search(request.task_id)
            if hold is None and named:   # the card may name its task only in its own id
                hold = self._hold(state, f'task:{named[0]}', '')
            if hold is not None:
                return {'ok': False, 'already_submitted': False, 'needs_owner': True, **hold}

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
                    'outcomes': (existing.get('outcomes') or {}) if attempt > 1 and not cleared else {},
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

    def _running(self, state: dict[str, Any], alert_key: str, request_id: str) -> str | None:
        """The alert whose repair of this incident is not known to be over. One that cannot be read counts as running."""
        running = None
        for key, entry in self._incident(state, alert_key, request_id).items():
            task_id = str(entry.get('task_id') or '')
            if entry.get('status') != 'submitted' or task_id in (entry.get('outcomes') or {}):
                continue
            live = self._status_reader.status(task_id) if self._status_reader is not None else None
            if live is not None and live.ok:
                self._observe(key, replace(live, task_id=task_id))
                if live.terminal:
                    continue
            running = key
        return running

    def status(self, alert_key: str) -> dict[str, Any]:
        """The live state of the one task this dashboard submitted for ``alert_key``.

        Looked up by alert key, never by a caller-supplied task id, so the route
        can only ever report on tasks this ledger itself dispatched. Never raises."""
        state, trouble = self._read()
        existing = state.get(alert_key)
        if existing is None and trouble:
            return {'ok': False, 'error': 'not_submitted', 'detail': trouble}
        request_id = str((existing or {}).get('request_id') or '')
        if isinstance(existing, dict) and existing.get('same_as'):
            alert_key = str(existing['same_as'])
            existing = state.get(alert_key)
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
        self._observe(alert_key, replace(live, task_id=task_id))
        out = {'ok': True, 'task_id': task_id, 'state': live.state, 'terminal': live.terminal,
               'succeeded': live.succeeded, 'summary': live.summary, 'detail': live.detail}
        if live.terminal and not live.succeeded:
            hold = self._hold(self._read()[0], alert_key, '', request_id)
            if hold is not None:
                out['needs_owner'] = hold['detail']
        return out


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
