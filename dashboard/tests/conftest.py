"""Make the dashboard package importable from tests (so `import voice` works)."""
import json
import os
import sys

import pytest

DASHBOARD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DASHBOARD_DIR not in sys.path:
    sys.path.insert(0, DASHBOARD_DIR)

# Claim the name `tests` now. Some tests put another project's folder on the path, and its own `tests`
# package would then be found first, so `from tests.http_app_harness import ...` failed in a full run.
import tests  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _no_live_notes_activity(tmp_path, monkeypatch):
    """The Notes tests send bad requests on purpose; each one became a row on the live Worker Activity page."""
    monkeypatch.setenv('NOTES_ACTIVITY_LOG', str(tmp_path / 'notes_activity.jsonl'))


@pytest.fixture(autouse=True)
def _agent_names(tmp_path_factory, monkeypatch):
    """Display names as agent_comms/agents.json gives them; without a registry every alert counts as private."""
    from monitoring import request_privacy
    path = tmp_path_factory.mktemp('registry') / 'agents.json'
    path.write_text(json.dumps({'agents': [{'name': name, 'display_name': display} for name, display in {
        'codex': 'Codex', 'sonnet': 'Sonnet', 'yolanda': 'Yolanda', 'cashy': 'Cashy', 'browser-recorder': 'the browser recorder',
        'statement-specialist': 'the statement specialist', 'dad-codex': "Codex on Dad's computer",
        'shiori': 'Shiori, Dad\u2019s librarian', 'cashy-dad': 'Cashy on Dad\u2019s computer', 'dad-email': "Dad's Email",
        'dad-chatgpt-bridge': "Dad's authenticated email route"}.items()]}))
    monkeypatch.setattr(request_privacy, 'REGISTRY', path)


@pytest.fixture(autouse=True)
def _no_report_auditor(monkeypatch):
    """Report tabs get a second opinion from the rol_finances auditor, which
    reads the PDF beside each report. Tests build one-line fake report.html
    files in tmp_path with no PDF at all, so the real auditor would fail every
    one of them and no badge test could say anything. Tests that care about the
    auditor inject their own source explicitly."""
    import server
    from finance.report_verdict import NullReportVerdictSource
    monkeypatch.setattr(server, 'REPORT_VERDICT_SOURCE', NullReportVerdictSource())


@pytest.fixture(autouse=True)
def _isolate_intake_side_effects(tmp_path, monkeypatch):
    """Keep intake-pipeline tests from leaking into the live dashboard.

    - RECENT_REPORT_POINTER_FILE: process_scanned_document/process_pdf_document
      write an intake record; without isolation a pytest run overwrites the
      LIVE recent_report.json and /recent_report.html shows a phantom test
      intake.
    - TRAINER_ENABLED: tests that don't mock _notify_trainer_of_scan would
      spawn a REAL Trainer agent (a paid ~25-minute Claude session) per run —
      this happened on 2026-07-12: a pytest run's trainer ("Window Scanner",
      the test's fake staged path) polled Mazda for 16 minutes and filed a
      misleading STALLED report for a scan that never existed.
    - _scan_dispatch_claims: the one-dispatch-per-image guard is module state;
      clear it so tests never inherit a claim from an earlier test.
    - _create_mazda_conversation: intake tests must not create live Letta
      conversations unless they explicitly replace this stub.
    - EXECUTION_MODE: the default mode, resolved once at import time from
      MAZDA_DECISION_MODE, so a developer's shell exporting human_only would
      otherwise silently change what every dispatch test exercises. Tests for
      human_only itself override this explicitly.
    - _MAZDA_MODE_SERVICE: the operator's switch (intake/mazda_mode.py) beats
      EXECUTION_MODE, and its real store is a file in the operator's home. Left
      alone, a test run would both read whichever mode EG last chose on this
      box and write to that file. An in-memory store with nothing chosen puts
      the monkeypatched EXECUTION_MODE back in charge, which is what every
      existing dispatch test already assumes.
    """
    import server
    from finance.expense_edit_audit import NullExpenseEditAuditLog
    from intake.mazda_mode import InMemoryMazdaModeStore, MazdaModeService
    from intake.trainer_escalation import NullTrainerEscalationService
    monkeypatch.setattr(
        server, 'RECENT_REPORT_POINTER_FILE',
        str(tmp_path / 'recent_report_pointer.json'))
    monkeypatch.setattr(server, 'TRAINER_ENABLED', False)
    monkeypatch.setattr(
        server, '_trainer_escalation_service', NullTrainerEscalationService())
    monkeypatch.setattr(server, '_create_mazda_conversation',
                        lambda: 'conv-test-isolated')
    monkeypatch.setattr(server, 'EXECUTION_MODE', 'auto')
    monkeypatch.setattr(
        server, '_expense_edit_audit_log', NullExpenseEditAuditLog())
    monkeypatch.setattr(
        server, '_MAZDA_MODE_SERVICE',
        MazdaModeService(InMemoryMazdaModeStore(),
                         default_mode=lambda: server.EXECUTION_MODE))
    server._scan_dispatch_claims.clear()
    yield
    server._scan_dispatch_claims.clear()


@pytest.fixture(autouse=True)
def _isolate_scan_jobs(tmp_path, monkeypatch):
    """Scan jobs (scan_jobs/composition.py) keep a database, artifacts and the
    bridge client list under the operator's home. Every dashboard scan now goes
    through them, so without this a test run would write job rows and image
    copies into the live store and read the live token list."""
    from scan_jobs import composition
    monkeypatch.setenv('SCAN_JOBS_DIR', str(tmp_path / 'scan_jobs_data'))
    monkeypatch.setenv('SCAN_BRIDGE_CONFIG_DIR', str(tmp_path / 'scan_bridge_config'))
    composition.reset()
    yield
    composition.reset()


@pytest.fixture(autouse=True)
def _no_gateway_request_supervision(monkeypatch):
    """Worker Activity's payload asks the live gateway for its supervised requests.
    Tests never reach the network; the ones about that panel inject a source."""
    from monitoring import worker_activity
    monkeypatch.setattr(worker_activity, '_requests_cache',
                        {'at': float('inf'), 'value': {'available': False, 'reason': 'test: gateway not asked'}})
    monkeypatch.setattr(worker_activity, '_bridge_source',
                        lambda name: {'value': None, 'fetched_at': None, 'stale': True, 'error': 'test: not asked'})
