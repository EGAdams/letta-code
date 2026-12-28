"""Read-only ledger Adapter strategies. None claims work; the gateway one only lists the queue."""
from __future__ import annotations

import importlib
import json
import sys
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from monitoring.supervisor_contracts import ITaskLedgerReader, LedgerObservation, TaskObservation


class FileLedgerReader:
    def __init__(self, path: Path, stale_seconds: float = 60) -> None:
        self.path = path
        self.stale_seconds = stale_seconds

    def read(self, now: float) -> LedgerObservation:
        try:
            stat = self.path.stat()
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return LedgerObservation(error=f"worker task ledger not present at {self.path}")
        except (OSError, ValueError):
            return LedgerObservation(error="worker task ledger could not be read")
        if not isinstance(raw, list):
            return LedgerObservation(error="worker task ledger has an invalid shape", updated_at=stat.st_mtime)
        try:
            tasks = [TaskObservation.model_validate(row) for row in raw]
        except ValidationError:
            return LedgerObservation(error="worker task ledger has invalid task fields", updated_at=stat.st_mtime)
        if len({task.id for task in tasks}) != len(tasks):
            return LedgerObservation(error="worker task ledger has duplicate task IDs", updated_at=stat.st_mtime)
        stale = now - stat.st_mtime > self.stale_seconds or stat.st_mtime > now + 5
        return LedgerObservation(tasks=tasks, updated_at=stat.st_mtime, stale=stale,
                                 source="local-snapshot", error="worker task ledger is stale or clock-skewed" if stale else None)


class PostOfficeLedgerReader:
    """Rebuild from durable envelopes/events ourselves, even if the worker is dead.

    Reuses the existing row builder without invoking its snapshot writer. The
    imported module's concrete directories stay at this composition boundary.
    """
    def __init__(self, package_root: Path) -> None:
        self.package_root = package_root

    def read(self, now: float) -> LedgerObservation:
        if str(self.package_root) not in sys.path:
            sys.path.insert(0, str(self.package_root))
        try:
            source = importlib.import_module("agent_bridge_worker.activity_snapshot")
            if not source.MAILBOX_ROOT.is_dir():
                return LedgerObservation(error="local post office is not present")
            # build_rows normally truncates for the dashboard. This observer
            # must not silently lose queued tasks behind a display limit.
            rows = source.build_rows(root=source.MAILBOX_ROOT, workspaces_file=source.WORKSPACES_FILE, now=datetime.fromtimestamp(now, timezone.utc), limit=10001,
                                     notes_log=source.NOTES_LOG)
            truncated = len(rows) > 10000
            return LedgerObservation(
                tasks=[TaskObservation.model_validate(row.model_dump()) for row in rows[:10000]],
                source="local-post-office", updated_at=now, stale=False,
                error="local task limit (10000) reached; coverage truncated" if truncated else None,
            )
        except (ImportError, OSError, ValueError, TypeError):
            return LedgerObservation(error="local post office could not be read; check package path and environment")


class GatewayAwareLedgerReader:
    """Decorator: add every task waiting at the gateway, in every lane, which no local file can show.

    A task nobody has claimed exists only on the gateway. `inventory` is its read-only list of
    queued and running tasks (GET /monitor/queue), including the lanes pinned to one machine, so a
    task waiting for a machine that is down is seen here too. Running tasks are left to the
    gateway's own watch: it holds their leases. If the gateway can't be asked, coverage says so
    rather than claiming an empty queue.
    """

    def __init__(self, inner: ITaskLedgerReader, inventory: Callable[[], dict]) -> None:
        self._inner = inner
        self._inventory = inventory

    def read(self, now: float) -> LedgerObservation:
        observation = self._inner.read(now)
        try:
            raw = self._inventory()
            queued = [task for task in raw["tasks"] if task["state"] == "queued"]
            waiting = [self._observe(task) for task in queued]
            complete, lanes = raw["complete"] is True, len(raw["lanes"])
        except Exception as error:  # noqa: BLE001 -- an unreachable gateway is a finding, not a crash
            return observation.model_copy(update={
                "coverage_complete": False,
                "coverage_reason": f"Gateway queue could not be checked ({type(error).__name__}); queue health is unknown."})
        by_lane = ", ".join(f"{lane} {count}" for lane, count in sorted(Counter(task["lane"] for task in queued).items()))
        coverage = {
            "coverage": "gateway-queue+local-post-office",
            "coverage_complete": complete and observation.tasks is not None and not observation.error,
            "coverage_reason": f"All {lanes} gateway lanes checked, the machine-pinned ones included; waiting: {by_lane or 'none'}."
            if complete else f"Only part of the gateway queue could be read; waiting in that part: {by_lane or 'none'}.",
        }
        if observation.tasks is None:
            return observation.model_copy(update=coverage)
        known = {task.id for task in observation.tasks}
        tasks = [*observation.tasks, *(task for task in waiting if task.id not in known)]
        return observation.model_copy(update={"tasks": tasks, **coverage})

    @staticmethod
    def _observe(task: dict) -> TaskObservation:
        # A retried task has been waiting since it was put back, not since it was first asked for.
        since = float(task["updated_at"] if task["attempts"] else task["created_at"])
        return TaskObservation(id=task["task_id"], status="queued", attempts=task["attempts"], queued_at=since,
                               last_update=since, agent=task["agent"], lane=task["lane"])


class AdwRunLedgerReader:
    """Decorator: add the runs n8n started through the ADW bridge, and say when the bridge stops beating.

    The bridge (agent_blocks adws/n8n_bridge) rewrites its ledger every 15 s with one task per ADW run:
    running, succeeded or failed, its phase and its last progress. Those rows join the inner ledger's, so a
    stalled or failed n8n-started run escalates like any other task. A ledger that stops being rewritten
    means the bridge is down while runs may be mid-way, so a synthetic heartbeat task stands still from the
    last write and climbs the same tiers a stalled task does. An unreadable ledger is a coverage gap, said
    in coverage_reason; it never hides the inner ledger's tasks.
    """

    HEARTBEAT_ID = "n8n-adw-bridge:heartbeat"

    def __init__(self, inner: ITaskLedgerReader, path: Path, stale_seconds: float = 60) -> None:
        self._inner = inner
        self._bridge = FileLedgerReader(path, stale_seconds)

    def read(self, now: float) -> LedgerObservation:
        observation = self._inner.read(now)
        bridge = self._bridge.read(now)
        if bridge.tasks is None:
            return observation.model_copy(update={
                "coverage_complete": False,
                "coverage_reason": f"{observation.coverage_reason} n8n bridge runs are not visible: {bridge.error}."})
        tasks = list(bridge.tasks)
        # Silence only. `now` was taken before the slower readers ran, so a ledger rewritten since then
        # has an mtime ahead of it: that is a live bridge, not a skewed one.
        if now - bridge.updated_at > self._bridge.stale_seconds:
            tasks.append(TaskObservation(
                id=self.HEARTBEAT_ID, status="running", started_at=bridge.updated_at,
                last_update=bridge.updated_at, last_progress_at=bridge.updated_at, agent="n8n-bridge",
                operation="heartbeat", error="the n8n bridge has not rewritten its ledger since this time; "
                                             "runs it started are not being followed"))
        if observation.tasks is None:
            return observation
        known = {task.id for task in observation.tasks}
        return observation.model_copy(update={"tasks": [*observation.tasks, *(t for t in tasks if t.id not in known)]})
