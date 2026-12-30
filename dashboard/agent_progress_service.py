"""Agent Progress's three operations, wired to this host: board, console, assign.

Assignment goes through the Bridge's ordinary task queue with the dashboard's own
client token, so the gateway's policy decides it. This module only narrows what
may be asked. That client owns no other client's requests, so a named request is
written into the instructions, not linked in the ledger.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from monitoring import agent_availability
from monitoring import agent_progress as board_builder
from monitoring import agent_progress_sources as sources
from monitoring import task_truth
from monitoring import worker_activity

STATE_PATH = Path(os.path.expanduser('~/.cache/agent_bridge/agent_progress_assignments.json'))
#: Agents that take plain-language work. The rest take fixed JSON commands, and
#: Dad's agents are reserved for Dad's own connection (account isolation).
ASSIGNABLE = {'claude-opus', 'claude-sonnet', 'codex', 'codex-writer', 'sheila'}
KEPT_ASSIGNMENTS = 100


class Assignment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    agent: str = Field(min_length=1, max_length=64)
    operation: str = Field(min_length=1, max_length=32)
    workspace: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field(min_length=1, max_length=12000)
    request_id: str = Field(default='', pattern=r'^(rq_[0-9a-f]{24})?$')
    form_key: str = Field(pattern=r'^[A-Za-z0-9-]{8,64}$')


def refusal_for(agent: dict | None) -> str:
    """Why this agent cannot be assigned from the dashboard; '' when it can."""
    if agent is None or not agent.get('on_bridge'):
        return 'Not reachable through the Bridge.'
    if agent['name'].startswith('dad-'):
        return "Reserved for Dad's own connection."
    if agent['name'] not in ASSIGNABLE:
        return 'Takes fixed commands, not written instructions.'
    return ''


class AgentProgressService:
    def __init__(self, gateway: sources.CachedGatewaySources, reader: sources.GatewayReader,
                 state_path: Path = STATE_PATH, clock=time.time,
                 ledger=worker_activity._snapshot, supervisor=worker_activity._escalation,
                 local_agents=sources.local_registry, machines=sources.machine_registry,
                 opener=urllib.request.urlopen, availability=lambda _cards: {}):
        self._gateway = gateway
        self._reader = reader
        self._state_path = state_path
        self._clock = clock
        self._ledger = ledger
        self._supervisor = supervisor
        self._local_agents = local_agents
        self._machines = machines
        self._opener = opener
        self._availability = availability
        self._lock = threading.Lock()

    def _rows(self) -> list | None:
        rows, _error, _at, stale = self._ledger()
        return None if rows is None or stale else task_truth.reconcile(rows, self._gateway.read)

    def _inputs(self) -> board_builder.Inputs:
        local = self._local_agents()
        read = {name: self._gateway.read(name) for name in sources.GATEWAY_SOURCES}
        return board_builder.Inputs(ledger=self._rows(), supervisor=self._supervisor(),
                                    local_agents=local, machines=self._machines(),
                                    availability=self._availability(local), **read)

    def board(self) -> dict:
        board = board_builder.build_board(self._inputs(), self._clock())
        for card in board['agents']:
            card['assign_refusal'] = refusal_for(card)
        board['assignments'] = self._load()[-10:][::-1]
        return board

    def console(self, agent: str, after: str = '') -> dict:
        try:
            since = float(after or 0)
        except ValueError:
            since = 0.0
        listed = board_builder.listed_names(self._gateway.read('agents').get('value'), self._local_agents())
        return board_builder.console(self._rows(), self._gateway.read('failures').get('value') or [], agent, since, listed=listed)

    def _load(self) -> list:
        value = sources.read_json(self._state_path)
        return value if isinstance(value, list) else []

    def _save(self, rows: list) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._state_path.with_suffix('.tmp')
        tmp.write_text(json.dumps(rows[-KEPT_ASSIGNMENTS:]), encoding='utf-8')
        os.replace(tmp, self._state_path)

    def assign(self, data: dict) -> dict:
        request = Assignment.model_validate(data)
        registry = self._gateway.read('agents').get('value')
        if registry is None:
            return {'ok': False, 'error': 'The agent registry cannot be read, so nothing was sent.'}
        agent = next((dict(a, on_bridge=True) for a in registry if a['name'] == request.agent), None)
        refusal = refusal_for(agent)
        if refusal:
            return {'ok': False, 'error': refusal}
        if request.operation not in agent.get('operations', []):
            return {'ok': False, 'error': f'{request.agent} does not do "{request.operation}".'}
        if request.workspace not in agent.get('workspaces', []):
            return {'ok': False, 'error': f'{request.agent} may not work in "{request.workspace}".'}
        if request.operation == 'implement' and request.workspace not in agent.get('write_workspaces', []):
            return {'ok': False, 'error': f'{request.agent} may not change files in "{request.workspace}".'}
        seen = self._gateway.read('workers')
        workers = seen.get('value')
        if workers is None or seen.get('stale'):
            return {'ok': False, 'error': 'Worker check-ins cannot be read, so availability is unknown.'}
        heartbeat = board_builder.heartbeat_of(board_builder.machine_of(request.agent, self._machines()), workers)
        if heartbeat is None or self._clock() - heartbeat > board_builder.WORKER_QUIET_SECONDS:
            return {'ok': False, 'error': f'The worker for {request.agent} is not checking in.'}

        related = f'Related request: {request.request_id}\n' if request.request_id else ''
        prompt = f'{request.title}\n{related}\n{request.instructions}'
        digest = hashlib.sha256(json.dumps(
            [request.form_key, request.agent, request.operation, request.workspace, prompt]).encode()).hexdigest()
        key = 'agent-progress-' + digest[:40]
        with self._lock:
            rows = self._load()
            existing = next((r for r in rows if r['key'] == key), None)
            if existing:
                return {'ok': True, 'already_submitted': True, **existing}
            body = {'schema_version': '1.0', 'task_type': 'agent_task', 'agent': request.agent,
                    'workspace': request.workspace, 'operation': request.operation,
                    'prompt': prompt, 'idempotency_key': key}
            result = self._post('/tasks', body)
            if 'task_id' not in result:
                return {'ok': False, 'error': result.get('error') or 'The Bridge did not accept it.'}
            row = {'key': key, 'task_id': result['task_id'], 'state': result.get('state') or 'queued',
                   'agent': request.agent, 'title': board_builder.redact(request.title, 160),
                   'request_id': request.request_id, 'submitted_at': self._clock()}
            self._save(rows + [row])
        return {'ok': True, 'already_submitted': False, **row}

    def _post(self, path: str, body: dict) -> dict:
        try:
            token = (self._reader.config_dir / 'client_token').read_text(encoding='utf-8').strip()
            request = urllib.request.Request(
                self._reader.base_url + path, data=json.dumps(body).encode('utf-8'), method='POST',
                headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                         'User-Agent': sources.USER_AGENT})
            with self._opener(request, timeout=sources.TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            return {'error': f'The Bridge refused it (HTTP {exc.code}).'}
        except (OSError, ValueError):
            # Unknown whether it arrived; the same form key makes a retry safe.
            return {'error': 'No answer from the Bridge. Press Assign again: it will not be sent twice.'}

    def assignment_status(self) -> dict:
        """The Bridge's own state for what was assigned here: queued, running, succeeded or failed."""
        with self._lock:
            rows = self._load()
            for row in rows[-10:]:
                if row['state'] in task_truth.FINISHED:
                    continue
                try:
                    row['state'] = self._reader.get(f"/tasks/{row['task_id']}", 'client_token')['state']
                except Exception:  # noqa: BLE001 -- keep the last state the Bridge gave
                    pass
            self._save(rows)
        return {'ok': True, 'assignments': rows[-10:][::-1]}


_service: AgentProgressService | None = None


def service() -> AgentProgressService:
    """The composition root: the one place that names this host's concretes."""
    global _service
    if _service is None:
        _service = AgentProgressService(sources.shared(), sources.GatewayReader(),
                                        availability=agent_availability.checker(sources.AGENT_BLOCKS))
    return _service
