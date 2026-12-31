"""Which object satisfies each port, resolved per call.

`current_ports()` is the one place the HTTP layer is allowed to know that
`server` exists. A route asks for a port; this module decides what answers it.

Late binding is not optional
----------------------------
`server` is resolved out of `sys.modules` on every call, and a fresh `Ports`
bundle is built on every call, for the same reason `http_app/services.py` uses
a module `__getattr__`: `server.py` imports `http_app` from its own tail, so a
module-scope `import server` in a route mixin is a cycle, and — more
importantly — the whole test suite monkeypatches `server.<name>` and expects
the routes to see it. Cache the bundle at import and every one of those
monkeypatches starts lying while still looking exactly like it works.

`tests/test_http_app_ports.py` pins that behaviour. Do not "optimise" it.

Adapters, and how they retire
-----------------------------
`_ServerScannerPort` reads its collaborators off the `server` module by name,
which is still a service locator — but a service locator confined to one file
with eight known names in it, instead of one spread across two 600-line route
ladders with ~170. When round 22 moves the scanner hardware into its own
module, this adapter is what changes: the routes do not.
"""
import importlib
import os
import sys
from dataclasses import dataclass
from typing import Optional

from .ports import (
    AgentsPort, CategoryPort, ExpensePort, IntakePort, ReportsPort, ScannerPort,
    ServersPort,
)


def _server():
    """The live `server` module. Never captured — see the module docstring."""
    return sys.modules.get('server') or importlib.import_module('server')


class _ServerScannerPort:
    """`ScannerPort` backed by the scanner names still living in server.py.

    Every attribute is fetched at call time rather than bound in `__init__`,
    so `monkeypatch.setattr(server, 'run_scanner', ...)` is honoured even by a
    port instance that was constructed before the patch.
    """

    @property
    def image_url_prefix(self) -> str:
        return _server().SCANNER_IMAGE_URL_PREFIX

    def image_path(self, key: str) -> Optional[str]:
        # Round 13 moved `SCANNERS` to hardware/scanners.py, where it is now a
        # derived view of typed `ScannerSpec`s. This adapter is where that would
        # have been felt — and it is the whole argument for round 12 that only
        # this file could feel it, because the route asks "where is this
        # scanner's image?" and never learned that a spec is a dict.
        #
        # It kept the dict read rather than switching to the spec: ~10 tests
        # monkeypatch `server.SCANNERS` with plain dicts to drive unknown and
        # misconfigured scanners, and reading the typed specs directly would
        # make those patches stop landing while still looking green. Round 22
        # owns that switch, along with the call sites in server.py.
        module = _server()
        spec = module.SCANNERS.get(key)
        if not spec:
            return None
        output = spec.get('output')
        if not output:
            return None
        return os.path.join(module.SCAN_TOOLS_DIR, output)

    def status(self, key: str) -> dict:
        return _server().scanner_status(key)

    def diagnostics(self, key: str) -> dict:
        return _server().scanner_diagnostics(key)

    def run(self, key: str) -> dict:
        """The dashboard button, recorded as a durable scan job (same result plus
        a scan_id). If the job layer cannot even be built, scan the old way."""
        try:
            from scan_jobs import composition
            jobs = composition.service()
        except Exception:  # noqa: BLE001
            return _server().run_scanner(key)
        return jobs.run_recorded(key)

    def clear_verification_lock(self, key: str) -> dict:
        return _server().clear_scanner_verification_lock(key)

    def fix_printer(self) -> dict:
        return _server().fix_deskjet_printer()


class _ServerReportsPort:
    """`ReportsPort`'s round-13 half: the month tabs and the report cards.

    Everything is read off `server` at call time, not bound in `__init__` —
    ~15 tests drive the report paths by monkeypatching
    `server.ROL_FINANCE_REPORTS` / `server.ROL_FINANCES_REPORTS_MONTHS`, and a
    port that captured the registry module's own globals instead would ignore
    every one of them while looking exactly like it worked.
    """

    @property
    def url_prefix(self) -> str:
        return _server().ROL_FINANCES_REPORTS_URL_PREFIX

    @property
    def recently_stored_path(self) -> str:
        return _server().RECENTLY_STORED_PATH

    def recently_stored_html(self) -> str:
        return _server().build_recently_stored_html()

    def resolve_month_key(self, requested: Optional[str]) -> str:
        module = _server()
        months = module.ROL_FINANCES_REPORTS_MONTHS
        default = module.ROL_FINANCES_REPORTS_DEFAULT_MONTH
        return requested if requested in months else default

    def cards_for_month(self, month_key: str) -> list:
        return _server()._rol_finance_reports_for_month(month_key)


class _ServerServersPort:
    """`ServersPort`'s round-13 half: the registry the tab is drawn from."""

    def all(self) -> list:
        return _server().SERVERS

    def restartable_keys(self) -> frozenset:
        return frozenset(_server().RESTARTABLE_KEYS)


class _ServerAgentsPort:
    """`AgentsPort`'s round-13 half: resolving the receptionist."""

    #: Toyota is the receptionist the voice path routes through. The name is
    #: the roster key, so it lives with the code that looks it up rather than
    #: being spelled again in a route.
    RECEPTIONIST_NAME = 'Toyota'

    def receptionist(self) -> Optional[dict]:
        module = _server()
        cfg = next((a for a in module.LETTA_AGENTS
                    if a['name'] == self.RECEPTIONIST_NAME), None)
        if cfg is None:
            return None
        agent_id = module.get_letta_id(cfg)
        if not agent_id:
            return None
        return {'name': self.RECEPTIONIST_NAME, 'agent_id': agent_id}


class _ServerIntakePort:
    """`IntakePort`'s single populated method, ahead of round 15: the Recent
    Report poll loop's change-token."""

    def intake_state_token(self) -> str:
        return _server().intake_state_token()


class _ServerCategoryPort:
    """The category-dialog commands still composed by server.py."""

    def mark_human_verified(self, request: object) -> object:
        return _server().mark_expense_human_verified(request)


class _ServerExpensePort:
    """`ExpensePort`'s single populated method, ahead of round 21: the Add
    Expense page's Save All (see finance/manual_expense_intake.py)."""

    def submit_manual_expense_entry(self, data: object) -> dict:
        return _server().submit_manual_expense_entry(data)

    def neighbor_stored_expense(self, data: object) -> dict:
        return _server().neighbor_stored_expense(data)

    def _category_catalog(self):
        from finance.expense_categories import ExpenseCategoryCatalog
        module = _server()
        return ExpenseCategoryCatalog(
            lambda: module._get_category_taxonomy(), module.taxonomy_category_namer())

    def categories(self) -> dict:
        return {'ok': True, 'categories': self._category_catalog().options()}

    def create_category_vendor(self, data: object) -> dict:
        from finance import category_creation, vendor_lookup
        from finance.category_creation_repository import MySqlCategoryCreator
        module = _server()
        return category_creation.create_category_vendor(
            data, creator=MySqlCategoryCreator(lambda: module._rol_get_connection()),
            lookup_factory=vendor_lookup.vendor_category_lookup,
            catalog=self._category_catalog(),
            invalidate=lambda: module._get_category_taxonomy().invalidate())

    def edit_stored_expense(self, data: object) -> dict:
        return _server().edit_stored_expense(data, namer=self._category_catalog())


@dataclass(frozen=True)
class Ports:
    """Everything the route ladders are allowed to depend on.

    One field per *populated* port. Fields are added by the round that
    populates their port — an empty adapter for a port nobody calls yet would
    be thirteen objects built per request to answer no question. The reserved
    names and their worklists live in `ports.py`.
    """

    scanner: ScannerPort
    reports: ReportsPort
    servers: ServersPort
    agents: AgentsPort
    intake: IntakePort
    category: CategoryPort
    expense: ExpensePort


def current_ports() -> Ports:
    """Build the port bundle for this call. Never cache the result."""
    return Ports(
        scanner=_ServerScannerPort(),
        reports=_ServerReportsPort(),
        servers=_ServerServersPort(),
        agents=_ServerAgentsPort(),
        intake=_ServerIntakePort(),
        category=_ServerCategoryPort(),
        expense=_ServerExpensePort(),
    )
