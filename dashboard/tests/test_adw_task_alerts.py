"""The independent ADW task supervisor's per-task problems reach the failure cards."""
import json

import receptionist_alerts
from adw_task_alerts import AdwTaskAlertSource
from monitoring import adw_supervisor
from monitoring.supervisor_contracts import LedgerObservation, TaskObservation
from monitoring.supervisor_policy import Thresholds

NOW = 1_800_000_000.0


def _source(tmp_path, alerts, heartbeat=NOW - 10, clock=NOW, generated_at=None):
    state = {'heartbeat_at': heartbeat, 'generated_at': generated_at if generated_at is not None else heartbeat,
             'alerts': alerts}
    path = tmp_path / 'adw_supervisor_state.json'
    path.write_text(json.dumps(state))
    return AdwTaskAlertSource(path, tmp_path / 'acks.json', clock=lambda: clock)


STALL = {'task_id': 't_1', 'tier': 'diagnose', 'observation_error': None, 'failure': None,
         'recent_events': [{'message': 'No recorded task progress past the diagnose threshold.'}]}
WARN = {'task_id': 't_warn', 'tier': 'warn', 'observation_error': None, 'failure': None,
        'recent_events': [{'message': 'No recorded task progress past the warn threshold. '
                                       'No action taken; continue observing.'}]}
FAILURE = {'task_id': 't_2', 'tier': 'incident', 'observation_error': None,
           'failure': {'status': 'failed', 'ended_at': NOW - 30, 'error': 'boom',
                       'message': 'The task ended failed. RECOMMENDATION: tell the person who asked for it.'}}
UNREADABLE = {'task_id': 't_3', 'tier': 'warn', 'observation_error': 'No valid queue/progress timestamp; task health is unknown.',
              'failure': None}
OK = {'task_id': 't_4', 'tier': 'ok', 'observation_error': None, 'failure': None}


def test_a_stalled_task_becomes_a_card(tmp_path):
    out = _source(tmp_path, [STALL]).alerts()
    assert out['ok'] and len(out['alerts']) == 1
    card = out['alerts'][0]
    assert card['id'] == 'adw-t_1-diagnose'
    assert card['task_id'] == 't_1'
    assert card['severity'] == 'escalated'
    assert 'needs independent diagnosis' in card['title']
    assert card['spoken'] == 'No recorded task progress past the diagnose threshold.'


def test_a_failed_task_becomes_an_urgent_card(tmp_path):
    out = _source(tmp_path, [FAILURE]).alerts()
    assert len(out['alerts']) == 1
    card = out['alerts'][0]
    assert card['id'] == f'adw-t_2-failed-{int(NOW - 30)}'
    assert card['severity'] == 'urgent'
    assert 't_2 failed' in card['title'] and '(URGENT)' in card['title']
    assert card['spoken'].startswith('The task ended failed.')


def test_unreadable_telemetry_becomes_a_notice_card_not_a_tier_card(tmp_path):
    out = _source(tmp_path, [UNREADABLE]).alerts()
    assert len(out['alerts']) == 1
    card = out['alerts'][0]
    assert card['kind'] == 'task_unreadable'
    assert card['severity'] == 'notice'
    assert card['spoken'] == UNREADABLE['observation_error']


def test_a_warn_tier_card_is_marked_not_actionable(tmp_path):
    # supervisor_policy.py's own text for 'warn' is "No action taken; continue
    # observing." -- the dashboard must not offer to dispatch a remediation
    # agent against a notice the supervisor itself says needs no action yet.
    out = _source(tmp_path, [WARN]).alerts()
    assert len(out['alerts']) == 1
    card = out['alerts'][0]
    assert card['kind'] == 'task_warn'
    assert card['actionable'] is False


def test_tiers_past_warn_remain_actionable(tmp_path):
    for tier in ('recommend', 'diagnose', 'incident'):
        out = _source(tmp_path, [{**WARN, 'tier': tier}]).alerts()
        assert out['alerts'][0]['actionable'] is True, tier


def test_an_ok_tier_entry_produces_no_card(tmp_path):
    assert _source(tmp_path, [OK]).alerts() == {'ok': True, 'reachable': True, 'alerts': []}


def test_a_recent_successful_task_becomes_a_completion_card(tmp_path):
    source = _source(tmp_path, [], clock=NOW)
    state = json.loads((tmp_path / 'adw_supervisor_state.json').read_text())
    state['tasks'] = {'t_done': {'last_status': 'completed', 'completed_at': NOW - 5}}
    (tmp_path / 'adw_supervisor_state.json').write_text(json.dumps(state))
    out = source.alerts()
    assert len(out['alerts']) == 1
    card = out['alerts'][0]
    assert card['kind'] == 'task_completed'
    assert card['severity'] == 'notice'
    assert card['title'] == 'ADW supervisor: task t_done completed'


def test_old_successful_task_is_not_presented_as_new(tmp_path):
    source = _source(tmp_path, [], clock=NOW)
    state = json.loads((tmp_path / 'adw_supervisor_state.json').read_text())
    state['tasks'] = {'t_old': {'last_status': 'succeeded', 'completed_at': NOW - 86401}}
    (tmp_path / 'adw_supervisor_state.json').write_text(json.dumps(state))
    assert source.alerts()['alerts'] == []


def test_a_resolved_task_simply_stops_appearing(tmp_path):
    # The supervisor itself drops a cleared task from its published `alerts`
    # list; this source has no memory of its own to fight that signal.
    assert _source(tmp_path, []).alerts() == {'ok': True, 'reachable': True, 'alerts': []}


def test_got_it_hides_the_card_until_it_escalates(tmp_path):
    source = _source(tmp_path, [STALL])
    card_id = source.alerts()['alerts'][0]['id']
    assert source.acknowledge_alerts([card_id]) == {'ok': True, 'acknowledged': 1}
    assert source.alerts()['alerts'] == []
    worse = _source(tmp_path, [{**STALL, 'tier': 'incident'}])
    cards = worse.alerts()['alerts']
    assert [c['severity'] for c in cards] == ['urgent'], 'a new tier is a new card id, shown again'


def test_blanket_got_it_is_refused(tmp_path):
    assert _source(tmp_path, [STALL]).acknowledge_alerts(None)['ok'] is False


def test_no_supervisor_state_on_this_host_is_quiet(tmp_path):
    missing = AdwTaskAlertSource(tmp_path / 'none.json', tmp_path / 'acks.json')
    out = missing.alerts()
    assert out == {'ok': False, 'reachable': False, 'alerts': [], 'error': out['error']}
    assert 'may not be running' in out['error']


def test_malformed_state_is_reported_not_raised(tmp_path):
    path = tmp_path / 'adw_supervisor_state.json'
    path.write_text('{not json')
    out = AdwTaskAlertSource(path, tmp_path / 'acks.json').alerts()
    assert out['ok'] is False and out['reachable'] is True
    assert 'could not be read' in out['error']


def test_a_state_that_is_not_an_object_is_reported(tmp_path):
    path = tmp_path / 'adw_supervisor_state.json'
    path.write_text('[1, 2, 3]')
    out = AdwTaskAlertSource(path, tmp_path / 'acks.json').alerts()
    assert out['ok'] is False and 'not an object' in out['error']


def test_a_stale_heartbeat_is_reported_not_shown_as_current(tmp_path):
    out = _source(tmp_path, [STALL], heartbeat=NOW - 600).alerts()
    assert out['ok'] is False and out['reachable'] is True
    assert 'stale' in out['error']


def test_entries_missing_a_task_id_are_skipped(tmp_path):
    out = _source(tmp_path, [{'tier': 'incident'}]).alerts()
    assert out == {'ok': True, 'reachable': True, 'alerts': []}


def test_collect_tags_adw_task_cards_with_the_source_name(tmp_path):
    out = receptionist_alerts.collect({'adw_tasks': _source(tmp_path, [STALL])})
    assert [(a['agent'], a['name']) for a in out['alerts']] == [('adw_tasks', 'ADW Supervisor')]


def _failed(tmp_path, **failure):
    alert = {**FAILURE, 'failure': {**FAILURE['failure'], **failure}}
    return _source(tmp_path, [alert]).alerts()['alerts'][0]['diagnostics']


def test_a_failed_task_card_carries_the_real_reason_not_only_the_advice(tmp_path):
    assert _failed(tmp_path, agent='codex', operation='inspect') == (
        'codex inspect ended failed: boom Read the full error with get_agent_task_result (t_2).')
    assert 'no reason was recorded' in _failed(tmp_path, error=None)


def test_the_reason_withholds_credentials_and_private_agents_words(tmp_path):
    assert 'hunter22' not in _failed(tmp_path, agent='codex', error='login failed: password=hunter22')
    assert 'a private letter' not in _failed(tmp_path, agent='dad-email', error='a private letter')


def test_a_private_or_unnamed_agents_error_stays_out_of_the_prompt_and_says_where_to_read_it(tmp_path):
    for agent in ('Yolanda', 'Dad Email', 'DAD-EMAIL'):
        text = _failed(tmp_path, agent=agent, error='dear Ann')
        assert 'Ann' not in text and 't_2' in text and 'get_agent_task_result' in text
    alert = {**FAILURE, 'failure': {**FAILURE['failure'], 'error': 'dear Ann'}}
    card = _source(tmp_path, [alert]).alerts()['alerts'][0]
    assert 'dear Ann' in card['diagnostics']                       # EG may see it
    assert 'Ann' not in card['prompt_text'] and 't_2' in card['prompt_text']   # a coding agent may not


def test_unreadable_telemetry_text_is_redacted(tmp_path):
    alert = {**UNREADABLE, 'observation_error': 'could not open https://user:hunter22@host/x'}
    assert 'hunter22' not in _source(tmp_path, [alert]).alerts()['alerts'][0]['spoken']


class _Ledger:
    def __init__(self):
        self.row = {}

    def read(self, now):
        return LedgerObservation(tasks=[TaskObservation(**self.row)], updated_at=now, source='test')


def test_stall_failure_and_completion_go_from_the_supervisor_to_the_card(tmp_path, monkeypatch):
    """The real supervisor cycle writes the state the card source reads; no hand-written state."""
    monkeypatch.setattr(adw_supervisor, '_worker_lanes', lambda now: [])
    monkeypatch.setattr(adw_supervisor, '_worker_diagnostic', lambda tasks, now: {})
    ledger, state = _Ledger(), tmp_path / 'state.json'

    def cards(now, **row):
        ledger.row = {'id': 't_abc123', 'agent': 'x', **row}
        adw_supervisor.run_cycle(ledger_path=tmp_path / 'ledger.json', state_path=state,
                                 thresholds=Thresholds(), now=now, reader=ledger)
        source = AdwTaskAlertSource(state, tmp_path / 'acks.json', clock=lambda: now)
        return [c['stage'] for c in source.alerts()['alerts']]

    running = {'status': 'running', 'started_at': NOW, 'last_progress_at': NOW}
    assert cards(NOW + 60, **running) == []
    assert cards(NOW + 121, **running) == ['task_warn']
    assert cards(NOW + 301, **running) == ['task_recommend']
    assert cards(NOW + 601, **running) == ['task_diagnose']
    done = {'status': 'succeeded', 'completed_at': NOW + 620}
    assert cards(NOW + 640, **done) == ['task_completed']
    assert cards(NOW + 660, **done) == ['task_completed']
    assert cards(NOW + 700, status='failed', completed_at=NOW + 690, error='boom') == ['task_failed']
    assert cards(NOW + 720, status='cancelled', completed_at=NOW + 710) == []
