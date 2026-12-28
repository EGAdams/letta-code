"""One answer to "is this task still open?", shared by Worker Activity and Agent Progress.

This machine's ledger is a local copy: a task finished by another machine's
worker, or failed by the gateway, can stay "running" or "queued" here for ever.
The Bridge's queue is the authority on what is open. A local row it no longer
lists is over: failed if the Bridge lists the failure, otherwise "ended", because
nothing here says it succeeded.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

OPEN = {'queued', 'pending', 'running'}
FINISHED = {'succeeded', 'failed', 'cancelled', 'completed', 'ended'}
#: A row this close to the queue read may be newer than it, so it is left alone.
MARGIN_SECONDS = 10
ENDED_NOTE = 'The Bridge no longer lists it; this machine never recorded how it ended.'

#: Reads one named gateway source: CachedGatewaySources.read's shape.
ReadSource = Callable[[str], dict]


def epoch(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()


def is_open(row: dict) -> bool:
    """Any other state, even one not known here, is the row's own last word and is kept."""
    return str(row.get('status')) in OPEN


def queue_is_authoritative(queue: dict) -> bool:
    """Only a fresh and complete queue can prove a task is no longer open."""
    value = queue.get('value')
    return bool(value and value.get('complete') and not queue.get('stale') and queue.get('fetched_at') is not None)


def _corrected(row: dict, live: dict[str, str], failed: dict[str, dict]) -> dict:
    task_id = str(row.get('id'))
    if task_id in live:
        state = live[task_id]
        return row if state == row.get('status') else {**row, 'status': state}
    failure = failed.get(task_id)
    ended_at = (failure or {}).get('failed_at')
    return {**row, 'status': 'failed' if failure else 'ended', 'current': None,
            'queue_age': None, 'run_duration': None,   # both were still counting up
            'completed_at': datetime.fromtimestamp(ended_at, timezone.utc).isoformat() if ended_at else None,
            'error': str(failure.get('error') or '') if failure else ENDED_NOTE}


def reconcile(rows: list[dict], read: ReadSource) -> list[dict]:
    """The rows with every out-of-date open state replaced. Unchanged when the Bridge cannot say.

    The gateway is asked only when some row is open, so an idle page costs it nothing."""
    if not any(is_open(row) for row in rows):
        return rows
    queue = read('queue')
    if not queue_is_authoritative(queue):
        return rows
    settled = queue['fetched_at'] - MARGIN_SECONDS

    def outdated(row: dict) -> bool:
        at = epoch(row.get('last_update'))
        return is_open(row) and str(row.get('id', '')).startswith('t_') and at is not None and at < settled

    if not any(outdated(row) for row in rows):
        return rows
    live = {task['task_id']: str(task['state']) for task in queue['value']['tasks']}
    failed = {failure['task_id']: failure for failure in read('failures').get('value') or []}
    return [_corrected(row, live, failed) if outdated(row) else row for row in rows]
