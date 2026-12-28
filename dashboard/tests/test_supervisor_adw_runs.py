"""n8n-started ADW runs reach the supervisor through the bridge's ledger, and a silent bridge is a stalled task."""
import json
import os

from monitoring import adw_supervisor as sup
from monitoring.supervisor_contracts import LedgerObservation, TaskObservation
from monitoring.supervisor_policy import Thresholds
from monitoring.supervisor_sources import AdwRunLedgerReader


class Inner:
    def read(self, now):
        return LedgerObservation(tasks=[TaskObservation(id='po-1', status='succeeded')], source='local-post-office',
                                 updated_at=now, coverage_reason='Local only.')


def _ledger(tmp_path, rows, written_at):
    path = tmp_path / 'runs_ledger.json'
    path.write_text(json.dumps(rows))
    os.utime(path, (written_at, written_at))
    return path


RUN = {'id': 'n8n-adw:demo-1', 'status': 'failed', 'attempts': 1, 'queued_at': 990.0, 'started_at': 990.0,
       'last_update': 995.0, 'last_progress_at': 995.0, 'completed_at': 995.0, 'agent': 'mazda',
       'operation': 'finance_intake', 'lane': 'n8n', 'adw_id': 'ab12cd34', 'correlation_id': 'demo-1',
       'error': 'ended failed with 1 problem(s); see run ab12cd34'}


def test_bridge_runs_join_the_inner_ledger(tmp_path):
    seen = AdwRunLedgerReader(Inner(), _ledger(tmp_path, [RUN], 1000.0)).read(1000.0)
    assert [t.id for t in seen.tasks] == ['po-1', 'n8n-adw:demo-1']
    assert seen.tasks[1].model_dump()['adw_id'] == 'ab12cd34'


def test_a_failed_bridge_run_is_an_incident_on_the_supervisor(tmp_path):
    reader = AdwRunLedgerReader(Inner(), _ledger(tmp_path, [RUN], 1000.0))
    snapshot = sup.run_cycle(ledger_path=tmp_path / 'unused.json', state_path=tmp_path / 'state.json',
                             thresholds=Thresholds(), now=1000.0, reader=reader)
    alert = next(a for a in snapshot['alerts'] if a['task_id'] == 'n8n-adw:demo-1')
    assert alert['tier'] == 'incident' and 'see run ab12cd34' in alert['failure']['error']


def test_a_silent_bridge_is_a_stalled_task_that_climbs_the_tiers(tmp_path):
    reader = AdwRunLedgerReader(Inner(), _ledger(tmp_path, [], 1000.0))
    assert AdwRunLedgerReader.HEARTBEAT_ID not in [t.id for t in reader.read(1030.0).tasks]
    snapshot = sup.run_cycle(ledger_path=tmp_path / 'unused.json', state_path=tmp_path / 'state.json',
                             thresholds=Thresholds(), now=1000.0 + 700, reader=reader)
    beat = snapshot['tasks'][AdwRunLedgerReader.HEARTBEAT_ID]
    assert beat['tier'] == 'diagnose'


def test_a_missing_bridge_ledger_is_a_coverage_gap_not_lost_tasks(tmp_path):
    seen = AdwRunLedgerReader(Inner(), tmp_path / 'absent.json').read(1000.0)
    assert [t.id for t in seen.tasks] == ['po-1']
    assert seen.coverage_complete is False and 'n8n bridge runs are not visible' in seen.coverage_reason


def test_a_ledger_rewritten_during_the_cycle_is_a_live_bridge(tmp_path):
    """The exact false alarm of 2026-12-28: the post office read took over 5 s, the bridge beat meanwhile."""
    running = {**RUN, 'status': 'running', 'last_update': 1012.0, 'last_progress_at': 1012.0, 'completed_at': None,
               'error': None}
    reader = AdwRunLedgerReader(Inner(), _ledger(tmp_path, [running], 1012.0))
    snapshot = sup.run_cycle(ledger_path=tmp_path / 'unused.json', state_path=tmp_path / 'state.json',
                             thresholds=Thresholds(), now=1000.0, reader=reader)
    assert AdwRunLedgerReader.HEARTBEAT_ID not in snapshot['tasks']
    assert snapshot['unknown_task_ids'] == [] and snapshot['ok'] is True
