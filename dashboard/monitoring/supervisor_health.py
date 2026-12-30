"""Read-only per-supervisor health for "What We're Working On".

Each machine supervisor (agent_blocks/adws/machine_supervisor) answers a status
read with a ``health`` field: one colour and the reasons for it, decided by
``machine_supervisor/health.py`` -- never here. This module only runs that read
for every machine, in parallel, and caches the answers so a page open never
becomes four SSH round trips:

    green         healthy, or the work is verified complete
    yellow        working, waiting or recovering
    yellow_blink  waiting on another agent (a handoff not yet carried or answered)
    red           a failure or a blocker a person must look at

A read that fails is shown as red with its reason (an always-on machine that
does not answer is a blocker), never as an empty, healthy-looking list.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

MACHINES = ("BATI", "SQMC", "R46", "DAD")
LABELS = {"BATI": "BATI", "SQMC": "SQMC", "R46": "R46 (Mom's computer)", "DAD": "Dad's computer"}
PYTHON = os.path.expanduser("~/agent_blocks/lancedb_memory/.venv/bin/python")
SCRIPT = os.path.expanduser("~/agent_blocks/adws/adw_machine_mailbox.py")
CACHE_SECONDS = 60
READ_TIMEOUT = 120
COLOURS = ("green", "yellow", "yellow_blink", "red")

_cache: dict = {"at": 0.0, "value": None, "refreshing": False}
_lock = threading.Lock()


def _last_json(text: str) -> dict | None:
    for line in reversed((text or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                return None
            return value if isinstance(value, dict) else None
    return None


def _count(value) -> int | None:
    """A count the read gave, or None: one it left out is not zero."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def read_one(machine: str, runner=subprocess.run) -> dict:
    """One machine's status read, reduced to what the panel shows. Never raises."""
    base = {"machine": machine, "label": LABELS.get(machine, machine)}
    try:
        done = runner([PYTHON, SCRIPT, "status", "--machine", machine, "--json"],
                      capture_output=True, text=True, timeout=READ_TIMEOUT)
        said = _last_json(done.stdout)
    except subprocess.TimeoutExpired:
        return dict(base, colour="red", line=f"the status read took longer than {READ_TIMEOUT}s",
                    reasons=["the status read did not finish"])
    except OSError as exc:
        return dict(base, colour="red", line=f"the status read could not start: {exc}",
                    reasons=["the status read could not start"])
    if said is None:
        tail = (done.stderr or done.stdout or "").strip().splitlines()[-1:] or ["no output"]
        return dict(base, colour="red", line=f"no answer: {tail[0][:200]}", reasons=["no answer from the status read"])
    data = said.get("data") or {}
    health = data.get("health") or {}
    colour = health.get("colour") if health.get("colour") in COLOURS else "red"
    reasons = [str(r) for r in health.get("reasons") or []] or ["the supervisor gave no health"]
    watchdog = data.get("watchdog") or {}
    return dict(base, colour=colour, line=str(said.get("line", "")), reasons=reasons,
                state=data.get("state") or said.get("state") or "",
                # Whether her run lock is held: the only evidence of work in this read. `state` is the read's own.
                awake=data["supervisor_awake"] if isinstance(data.get("supervisor_awake"), bool) else None,
                # "unreachable" also covers a read that failed on a machine that answered, so it needs this mark.
                offline=data.get("connection_failed") is True,
                failing=list(data.get("failing") or []),
                queued_todos=_count(data.get("queued_todos")),
                outbox=_count(data.get("outbox")),
                held_mail=_count(data.get("held_mail")),
                watchdog_last_run=watchdog.get("last_run"))


def read_all(runner=subprocess.run, machines=MACHINES) -> dict:
    with ThreadPoolExecutor(max_workers=len(machines)) as pool:
        rows = list(pool.map(lambda m: read_one(m, runner), machines))
    return {"available": True, "machines": rows, "fetched_at": time.time()}


def _refresh(runner) -> None:
    try:
        value = read_all(runner)
    except Exception as exc:  # noqa: BLE001 -- the panel must never break the page
        value = {"available": False, "reason": f"supervisor health could not be read: {type(exc).__name__}",
                 "fetched_at": time.time()}
    with _lock:
        _cache.update(at=time.time(), value=value, refreshing=False)


def payload(now: float | None = None, runner=subprocess.run, wait: bool | None = None) -> dict:
    """The cached answers. A stale cache is returned at once while a fresh read runs in the background;
    only the very first read (nothing cached) is waited for."""
    now = time.time() if now is None else now
    with _lock:
        value, age, busy = _cache["value"], now - _cache["at"], _cache["refreshing"]
        stale = value is None or age >= CACHE_SECONDS
        if stale and not busy:
            _cache["refreshing"] = True
    if stale and not busy:
        should_wait = (value is None) if wait is None else wait
        if should_wait:
            _refresh(runner)
        else:
            threading.Thread(target=_refresh, args=(runner,), daemon=True).start()
    with _lock:
        current = _cache["value"]
    if current is None:
        return {"available": False, "reason": "the first status read is still running", "machines": []}
    return dict(current, refreshing=_cache["refreshing"])
