"""One copy of the Bridge's GET /alerts reply for the whole dashboard.

The failure cards, Worker Activity and Agent Progress each asked for the same 150 KB reply on their own clock,
about 750 times an hour. When the Bridge's web host restarted, the asks that gave up were repeated at once while
the host was still working on the old ones, and the site stayed slow for ten minutes (2027-01-02). Here one read
answers everybody for a few seconds, and after a failure the next ask waits, longer each time.

A failure is never hidden: it is raised again to everyone who asks while waiting.
"""
from __future__ import annotations

import functools
import random
import threading
import time
from typing import Any, Callable

KEEP_SECONDS = 20
FIRST_WAIT_SECONDS = 15
LONGEST_WAIT_SECONDS = 60


class SharedReply:
    def __init__(self, keep: float = KEEP_SECONDS, clock: Callable[[], float] = time.monotonic,
                 spread: Callable[[], float] = random.random) -> None:
        self._keep = keep
        self._clock = clock
        self._spread = spread
        self._lock = threading.Lock()
        self._value: Any = None
        self._error: Exception | None = None
        self._failures = 0
        self._good_until = float('-inf')

    def get(self, fetch: Callable[[], Any]) -> Any:
        """The reply, read with ``fetch`` only when the last one is too old. Raises what ``fetch`` raised."""
        with self._lock:   # whoever asks meanwhile waits for this one read instead of starting another
            if self._clock() >= self._good_until:
                self._read(fetch)
            if self._error is not None:
                raise self._error.with_traceback(None)
            return self._value

    def forget(self) -> None:
        """An alert was acknowledged, so the kept reply is out of date. A wait after a failure still holds."""
        with self._lock:
            if self._error is None:
                self._good_until = float('-inf')

    def _read(self, fetch: Callable[[], Any]) -> None:
        try:
            self._value, self._error, self._failures = fetch(), None, 0
            wait = self._keep
        except FileNotFoundError as exc:   # no token here: nothing was asked, so there is nothing to spare
            self._error, wait = exc, 0
        except Exception as exc:  # noqa: BLE001 -- kept and raised again by get()
            self._error = exc
            wait = min(LONGEST_WAIT_SECONDS, FIRST_WAIT_SECONDS * 2 ** min(self._failures, 5))
            wait *= 1 + self._spread() / 4   # so that several programs do not all come back together
            self._failures += 1
        self._good_until = self._clock() + wait   # from the end of the read, which may itself have been slow


@functools.cache
def shared() -> SharedReply:
    return SharedReply()
