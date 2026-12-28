"""Can an agent the Bridge does not list take work right now, and how do we know?

These agents live only in this machine's post office. None has a standing worker
that checks in: delivery runs in the sender's process. So each kind has its own
evidence -- a health answer, or the program it starts being present -- and an
agent nobody can check stays unknown. "ready" is not "idle": it says work can
start, not that none is under way.
"""
from __future__ import annotations

import http.client
import json
import shutil
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

HEALTH_TIMEOUT_SECONDS = 2
CACHE_SECONDS = 30
DAD = 'dad-chatgpt-bridge'
#: Agents whose own service is not named on their registry card.
SERVICES = {'cashy': 'http://127.0.0.1:8770'}
#: The program a runtime starts, when the card does not name it.
RUNTIME_SCRIPTS = {'mechanic': 'adws/adw_toyota_mechanic.py'}
#: A service may answer and still need a person first.
WAITING_STATES = {'awaiting_user_login': 'It is waiting for EG to sign in.'}


@dataclass(frozen=True)
class Availability:
    status: str   # ready | restricted | offline
    why: str


class IAvailabilityRule(Protocol):
    def check(self, card: dict) -> Availability | None:
        """None when this rule has nothing to say about this agent."""


def fetch_health(url: str) -> dict:
    with urllib.request.urlopen(url + '/health', timeout=HEALTH_TIMEOUT_SECONDS) as response:
        value = json.loads(response.read().decode('utf-8'))
    return value if isinstance(value, dict) else {}


class ReservedForDad:
    def check(self, card: dict) -> Availability | None:
        if list(card.get('accepts_from') or []) != [DAD]:
            return None
        return Availability('restricted', "Reserved for Dad's connection. This dashboard cannot use or check it.")


class OwnService:
    def __init__(self, health: Callable[[str], dict] = fetch_health):
        self._health = health

    def check(self, card: dict) -> Availability | None:
        url = (card.get('settings') or {}).get('url') or SERVICES.get(card.get('name', ''))
        if not url:
            return None
        try:
            value = self._health(str(url).rstrip('/'))
        except (OSError, ValueError, http.client.HTTPException):
            return Availability('offline', 'Its own service did not answer.')
        if value.get('ok') is not True:
            return Availability('offline', 'Its own service answered that it is not well.')
        waiting = WAITING_STATES.get(str(value.get('state')), '')
        return Availability('ready', ' '.join(x for x in ('Its own service answers.', waiting) if x))


class StartedOnDemand:
    """No service to ask: the evidence is that what it runs is installed."""

    def __init__(self, root: Path, find_claude: Callable[[], str | None] | None = None):
        self._root = root
        self._find_claude = find_claude or _claude

    def check(self, card: dict) -> Availability | None:
        if card.get('runtime') == 'claude_sdk':
            present = bool(self._find_claude())
        else:
            script = (card.get('settings') or {}).get('script') or RUNTIME_SCRIPTS.get(str(card.get('runtime')))
            if not script:
                return None
            present = (self._root / script).is_file()
        if not present:
            return Availability('offline', 'The program it runs is missing on this machine.')
        senders = card.get('accepts_from')
        limit = f" Takes work only from {', '.join(senders)}." if senders else ''
        return Availability('ready', 'Starts when it is given work; nothing runs in between.' + limit)


def _claude() -> str | None:
    beside = Path('~/.local/bin/claude').expanduser()
    return shutil.which('claude') or (str(beside) if beside.exists() else None)


class AvailabilityChecker:
    """The first rule that knows an agent answers for it; results are reused for CACHE_SECONDS."""

    def __init__(self, rules: list[IAvailabilityRule], clock: Callable[[], float] = time.time):
        self._rules = rules
        self._clock = clock
        self._lock = threading.Lock()
        self._cached: tuple[float, dict[str, Availability]] | None = None

    def _answer(self, card: dict) -> Availability | None:
        return next((a for a in (rule.check(card) for rule in self._rules) if a), None)

    def __call__(self, cards: list[dict]) -> dict[str, Availability]:
        with self._lock:
            now = self._clock()
            if self._cached and now - self._cached[0] < CACHE_SECONDS:
                return self._cached[1]
            named = [card for card in cards if card.get('name')]
            with ThreadPoolExecutor(max_workers=8) as pool:   # one slow service must not add to the others' wait
                answers = list(pool.map(self._answer, named))
            found = {card['name']: answer for card, answer in zip(named, answers) if answer}
            self._cached = (now, found)
            return found


def checker(root: Path) -> AvailabilityChecker:
    return AvailabilityChecker([ReservedForDad(), OwnService(), StartedOnDemand(root)])
