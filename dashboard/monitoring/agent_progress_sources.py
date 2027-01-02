"""Where Agent Progress gets its evidence. Reads only; nothing here decides a state.

The Bridge gateway is authoritative for the agent registry, the live task queue,
worker check-ins, requests and alerts. This machine's post-office ledger and the
ADW supervisor's state file (both already read by Worker Activity) add execution
events and the stall tiers. A source that cannot be read says so: its last good
value is served marked stale, or nothing at all -- never an empty "all clear".

Tokens are read per call and never logged or returned.
"""
from __future__ import annotations

import functools
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Protocol

from monitoring import bridge_alerts_reply, request_privacy

BASE_URL = 'https://bridge.americansjewelry.com/api/agent-bridge/v1'
CONFIG_DIR = Path('~/.config/agent_bridge').expanduser()
USER_AGENT = 'rol-dashboard/1'   # the host's mod_security refuses urllib's default
TIMEOUT_SECONDS = 8
RETRY_SECONDS = 15               # after a failed read, so a dead gateway cannot hold up every poll
MAX_REQUEST_PAGES = 10           # 50 per page; past this the list is reported incomplete


class IGatewayReader(Protocol):
    def get(self, path: str, token_name: str) -> Any: ...


class GatewayReader:
    def __init__(self, base_url: str = BASE_URL, config_dir: Path = CONFIG_DIR,
                 opener: Callable = urllib.request.urlopen,
                 alerts_reply: bridge_alerts_reply.SharedReply | None = None):
        self.base_url = base_url
        self.config_dir = config_dir
        self._opener = opener
        self._alerts_reply = alerts_reply

    def get(self, path: str, token_name: str) -> Any:
        if path == '/alerts' and self._alerts_reply is not None:
            return self._alerts_reply.get(lambda: self._read(path, token_name))
        return self._read(path, token_name)

    def _read(self, path: str, token_name: str) -> Any:
        token = (self.config_dir / token_name).read_text(encoding='utf-8').strip()
        request = urllib.request.Request(self.base_url + path, headers={
            'Authorization': 'Bearer ' + token, 'User-Agent': USER_AGENT, 'Accept': 'application/json'})
        with self._opener(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode('utf-8'))


def _agents(reader: IGatewayReader) -> list:
    return list(reader.get('/agents', 'client_token')['agents'])


def _queue(reader: IGatewayReader) -> dict:
    value = reader.get('/monitor/queue', 'monitor_token')
    return {'tasks': list(value['tasks']), 'complete': bool(value.get('complete'))}


def _workers(reader: IGatewayReader) -> list:
    return list(reader.get('/alerts', 'worker_token')['workers'])


def _alerts(reader: IGatewayReader) -> dict:
    value = reader.get('/monitor/watch', 'monitor_token')
    return {'open': int(value['open'])}


def _failures(reader: IGatewayReader) -> list:
    return [request_privacy.shield_failure(f) for f in reader.get('/monitor/failures', 'monitor_token')['failures']]


def _successes(reader: IGatewayReader) -> list:
    """Each agent's newest finished job: agent, id and time. A Bridge that does not say yet gives none."""
    return list(reader.get('/monitor/failures?limit=1', 'monitor_token').get('latest_success') or [])


def _requests(reader: IGatewayReader) -> dict:
    rows: list = []
    cursor = ''
    for _ in range(MAX_REQUEST_PAGES):
        query = '?cursor=' + urllib.parse.quote(cursor) if cursor else ''
        value = reader.get('/requests' + query, 'client_token')
        rows.extend(request_privacy.for_agent_progress(r) for r in value['requests'])   # words withheld here
        cursor = value.get('next_cursor') or ''
        if not cursor:
            return {'rows': rows, 'complete': True}
    return {'rows': rows, 'complete': False}


# name -> (seconds a good value is reused, how to read it). The page polls every
# 5 s; these keep that from becoming a 5 s gateway poll.
GATEWAY_SOURCES: dict[str, tuple[float, Callable]] = {
    'agents': (300, _agents),
    'queue': (5, _queue),
    'workers': (15, _workers),
    'alerts': (30, _alerts),
    'requests': (30, _requests),
    'failures': (60, _failures),
    'successes': (60, _successes),
}


def _failure_reason(exc: Exception) -> str:
    if isinstance(exc, FileNotFoundError):
        return 'no access token for it on this machine'
    if isinstance(exc, urllib.error.HTTPError):
        return f'the Bridge answered HTTP {exc.code}'
    if isinstance(exc, (urllib.error.URLError, TimeoutError, OSError)):
        return 'the Bridge could not be reached'
    return f'unreadable reply ({type(exc).__name__})'


class CachedGatewaySources:
    def __init__(self, reader: IGatewayReader, sources=GATEWAY_SOURCES, clock: Callable[[], float] = time.time):
        self._reader = reader
        self._sources = sources
        self._clock = clock
        self._cache: dict[str, dict] = {}
        self._locks = {name: threading.Lock() for name in sources}

    def read(self, name: str) -> dict:
        """{value, fetched_at, stale, error}; value is None when it was never read."""
        ttl, fetch = self._sources[name]
        lock, known = self._locks[name], self._cache.get(name)
        # One fetch at a time per source. A slow one holds up nobody whose answer is only just out of
        # date; an older one is not passed off as current, so its reader waits for the new one.
        recent = known is not None and self._clock() - known['tried_at'] < ttl + RETRY_SECONDS
        if not lock.acquire(blocking=not recent):
            return known
        try:
            now = self._clock()
            cached = self._cache.get(name)
            wait = max(ttl, RETRY_SECONDS) if cached and cached['stale'] else ttl
            if cached and now - cached['tried_at'] < wait:
                return cached
            try:
                entry = {'value': fetch(self._reader), 'fetched_at': now, 'stale': False, 'error': ''}
            except Exception as exc:  # noqa: BLE001 -- one bad source never takes the page down
                entry = {'value': cached['value'] if cached else None,
                         'fetched_at': cached['fetched_at'] if cached else None,
                         'stale': True, 'error': _failure_reason(exc)}
            entry['tried_at'] = now
            self._cache[name] = entry
            return entry
        finally:
            lock.release()


@functools.cache
def shared() -> CachedGatewaySources:
    """One cache for this process, so Worker Activity and Agent Progress judge by the same read."""
    return CachedGatewaySources(GatewayReader(alerts_reply=bridge_alerts_reply.shared()))


AGENT_BLOCKS = Path(os.environ.get('AGENT_BLOCKS_DIR') or '~/agent_blocks').expanduser()


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def local_registry(root: Path = AGENT_BLOCKS) -> list:
    value = read_json(root / 'lancedb_memory/agent_comms/agents.json')
    return list(value.get('agents') or []) if isinstance(value, dict) else []


def machine_registry(root: Path = AGENT_BLOCKS) -> dict:
    value = read_json(root / 'lancedb_memory/agent_bridge_worker/machines.json')
    return value if isinstance(value, dict) else {}
