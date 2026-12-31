import json

import pytest
from pydantic import ValidationError

import remediation_dispatch as rd
from remediation_runner import RemediationOutcome, RemediationStatus


class FakeRunner:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = []

    def run(self, alert_key, model_id, prompt):
        self.calls.append((alert_key, model_id, prompt))
        return self.outcome


def _registry(tmp_path):
    """A registry whose 'configured' state never depends on the host running the test."""
    cred = tmp_path / 'cred.json'
    cred.write_text('{}')
    registry_path = tmp_path / 'registry.json'
    registry_path.write_text(json.dumps([
        {'id': 'good-model', 'label': 'Good', 'task_capabilities': ['diagnose', 'write'], 'can_write': True,
         'cost_tier': 'low', 'dispatch_strategy': 'primary', 'verify_kind': 'credentials', 'verify_arg': str(cred)},
        {'id': 'review-only', 'label': 'Review only', 'task_capabilities': ['review'], 'can_write': False,
         'cost_tier': 'low', 'dispatch_strategy': 'secondary', 'verify_kind': 'credentials', 'verify_arg': str(cred)},
        {'id': 'unconfigured-model', 'label': 'Unconfigured', 'task_capabilities': ['diagnose', 'write'],
         'can_write': True, 'cost_tier': 'low', 'dispatch_strategy': 'primary', 'verify_kind': 'none',
         'verify_arg': 'not wired in this deployment'},
    ]))
    return registry_path


def _service(tmp_path, outcome):
    runner = FakeRunner(outcome)
    service = rd.RemediationDispatchService(
        tmp_path / 'state.json', runner, registry_path=_registry(tmp_path), clock=lambda: 1000.0)
    return service, runner


def test_dispatch_rejects_a_model_outside_the_registry(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='t', status='queued'))
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'made-up-model', 'prompt': 'p'})
    assert result == {'ok': False, 'already_submitted': False, 'error': 'unknown_model',
                       'detail': '"made-up-model" is not a registered model'}
    assert runner.calls == []


def test_dispatch_rejects_a_registered_model_without_diagnose_or_write_capability(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='t', status='queued'))
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'review-only', 'prompt': 'p'})
    assert result['ok'] is False
    assert result['error'] == 'model_not_capable'
    assert runner.calls == []


def test_dispatch_rejects_an_unconfigured_model_even_with_the_right_capabilities(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='t', status='queued'))
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'unconfigured-model', 'prompt': 'p'})
    assert result['ok'] is False
    assert result['error'] == 'model_unavailable'
    assert runner.calls == []


def test_dispatch_runs_the_runner_for_a_capable_configured_model_and_persists_the_ledger(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='remediate-1', status='queued'))
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'the prompt',
                                'title': 'T', 'agent': 'sydney', 'task_id': 'src-1'})
    assert result == {'ok': True, 'already_submitted': False, 'status': 'queued',
                       'task_id': 'remediate-1', 'model_id': 'good-model', 'run_id': None}
    assert runner.calls == [('a1', 'good-model', 'the prompt')]
    state = json.loads((tmp_path / 'state.json').read_text())
    assert state['a1']['status'] == 'submitted'
    assert state['a1']['task_id'] == 'remediate-1'


def test_a_second_dispatch_for_the_same_alert_key_returns_the_first_result_without_rerunning(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='remediate-1', status='queued'))
    service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p1'})
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p2 (resubmit attempt)'})
    assert result == {'ok': True, 'already_submitted': True, 'status': 'queued',
                       'task_id': 'remediate-1', 'model_id': 'good-model', 'run_id': None}
    assert len(runner.calls) == 1  # never rerun once an alert key is already submitted


def test_dispatch_passes_through_a_run_id_the_runner_reported_and_remembers_it_on_resubmit(tmp_path):
    """An instrumented ADW script can name its own SSSF run id in the result;
    the dispatch route must carry it through verbatim, on the first response
    and (since a duplicate click never re-runs the runner) on a resubmit."""
    service, runner = _service(tmp_path, RemediationOutcome(
        ok=True, task_id='remediate-1', status='queued', run_id='adw-run-42'))
    first = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p1'})
    assert first['run_id'] == 'adw-run-42'
    second = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p2'})
    assert second == {'ok': True, 'already_submitted': True, 'status': 'queued',
                       'task_id': 'remediate-1', 'model_id': 'good-model', 'run_id': 'adw-run-42'}
    state = json.loads((tmp_path / 'state.json').read_text())
    assert state['a1']['run_id'] == 'adw-run-42'


def test_a_failed_runner_outcome_is_recorded_and_can_be_retried(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(
        ok=False, task_id='t', status='failed', error='runner_failed', detail='boom'))
    result = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})
    assert result['ok'] is False
    assert result['error'] == 'runner_failed'
    assert result['detail'] == 'boom'
    state = json.loads((tmp_path / 'state.json').read_text())
    assert state['a1']['status'] == 'failed'
    # a failure is not idempotent-locked; a retry is allowed to run the runner again
    service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})
    assert len(runner.calls) == 2


def test_malformed_request_bodies_are_rejected_before_touching_the_runner(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='t', status='queued'))
    with pytest.raises(ValidationError):
        service.dispatch({'alert_key': '', 'model_id': 'good-model', 'prompt': 'p'})
    with pytest.raises(ValidationError):
        service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p', 'extra': 'nope'})
    with pytest.raises(ValidationError):
        service.dispatch({'alert_key': 'a1', 'model_id': 'good-model'})  # missing prompt
    assert runner.calls == []


def test_from_environment_reads_the_configured_state_path(monkeypatch, tmp_path):
    custom = tmp_path / 'custom_state.json'
    monkeypatch.setenv('REMEDIATION_DISPATCH_STATE_PATH', str(custom))
    service = rd.from_environment()
    assert service._state_path == custom


class FakeStatusReader:
    def __init__(self, status):
        self._status = status
        self.calls = []

    def status(self, task_id):
        self.calls.append(task_id)
        return self._status


def _submitted(tmp_path, reader):
    runner = FakeRunner(RemediationOutcome(ok=True, task_id='t_1', status='queued'))
    service = rd.RemediationDispatchService(tmp_path / 'state.json', runner, registry_path=_registry(tmp_path),
                                            clock=lambda: 1000.0, status_reader=reader)
    service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})
    return service


def test_status_reports_the_live_task_state_and_remembers_it(tmp_path):
    reader = FakeStatusReader(RemediationStatus(ok=True, task_id='t_1', state='running', terminal=False))
    service = _submitted(tmp_path, reader)
    result = service.status('a1')
    assert result == {'ok': True, 'task_id': 't_1', 'state': 'running', 'terminal': False,
                       'succeeded': None, 'summary': '', 'detail': ''}
    assert reader.calls == ['t_1']
    assert json.loads((tmp_path / 'state.json').read_text())['a1']['task_state'] == 'running'
    # a duplicate click now reports the remembered live state
    again = service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})
    assert again['status'] == 'running'


def test_status_only_reports_alert_keys_this_ledger_dispatched(tmp_path):
    reader = FakeStatusReader(RemediationStatus(ok=True, task_id='x', state='running', terminal=False))
    service = _submitted(tmp_path, reader)
    assert service.status('someone-else')['error'] == 'not_submitted'
    assert reader.calls == []


def test_status_says_so_when_the_runner_cannot_report_progress(tmp_path):
    service = _submitted(tmp_path, None)
    result = service.status('a1')
    assert result['ok'] is False
    assert result['error'] == 'status_unsupported'
    assert result['state'] == 'queued'


def test_from_environment_wires_the_bridge_runner_as_its_status_reader(monkeypatch, tmp_path):
    import remediation_runner as rr
    monkeypatch.delenv('REMEDIATION_ADW_SCRIPT', raising=False)
    token = tmp_path / 'client_token'
    token.write_text('tok')
    monkeypatch.setattr(rr, 'BRIDGE_TOKEN_PATH', token)
    monkeypatch.setenv('REMEDIATION_DISPATCH_STATE_PATH', str(tmp_path / 's.json'))
    service = rd.from_environment()
    assert isinstance(service._status_reader, rr.BridgeRestRemediationRunner)


@pytest.mark.parametrize(('state', 'succeeded', 'retried'), [
    ('failed', False, True), ('succeeded', True, False), ('running', None, False)])
def test_only_a_task_that_ended_without_success_can_be_dispatched_again(tmp_path, state, succeeded, retried):
    service, runner = _repairs(tmp_path, FakeStatusReader(RemediationStatus(
        ok=True, task_id='', state=state, terminal=succeeded is not None, succeeded=succeeded)))
    for _ in range(6):
        result = _click(service, 'a1')
    assert result['already_submitted'] is not retried
    assert runner.calls == (['a1', 'a1:retry2'] if retried else ['a1'])


def test_a_retry_the_bridge_refuses_keeps_the_next_click_on_a_fresh_key(tmp_path):
    service, runner = _service(tmp_path, RemediationOutcome(ok=True, task_id='t1', status='queued'))
    service._status_reader = FakeStatusReader(RemediationStatus(
        ok=True, task_id='t1', state='failed', terminal=True, succeeded=False))
    service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})
    runner.outcome = RemediationOutcome(ok=False, task_id=None, status='failed', error='bridge_unreachable')
    for _ in range(2):
        assert service.dispatch({'alert_key': 'a1', 'model_id': 'good-model', 'prompt': 'p'})['ok'] is False
    assert [c[0] for c in runner.calls] == ['a1', 'a1:retry2', 'a1:retry2']


class SequenceRunner:
    """A new task id for every run, as the Bridge gives."""

    def __init__(self):
        self.calls = []

    def run(self, alert_key, model_id, prompt):
        self.calls.append(alert_key)
        return RemediationOutcome(ok=True, task_id=f't_{len(self.calls)}', status='queued')


FAILED = RemediationStatus(ok=True, task_id='', state='failed', terminal=True, succeeded=False)


def _repairs(tmp_path, reader=None):
    runner = SequenceRunner()
    service = rd.RemediationDispatchService(tmp_path / 'state.json', runner, registry_path=_registry(tmp_path),
                                            clock=lambda: 1000.0, status_reader=reader)
    return service, runner


def _click(service, key, prompt='boom', **extra):
    return service.dispatch({'alert_key': key, 'model_id': 'good-model', 'prompt': prompt, **extra})


def test_a_failed_repair_is_linked_to_its_incident_and_never_repaired(tmp_path):
    service, runner = _repairs(tmp_path, FakeStatusReader(FAILED))
    _click(service, 'bridge:al_1', title='a request stalled', request_id='rq_1')
    before = (tmp_path / 'state.json').read_text()
    result = _click(service, 'task:t_1')
    assert result['ok'] is False and result['error'] == 'repair_needs_owner'
    assert result['origin_key'] == 'bridge:al_1'
    assert 'a request stalled' in result['detail'] and 'rq_1' in result['detail']
    assert runner.calls == ['bridge:al_1']
    assert (tmp_path / 'state.json').read_text() == before


def test_a_chain_already_in_the_ledger_leads_back_to_the_first_incident(tmp_path):
    (tmp_path / 'state.json').write_text(json.dumps({
        'bridge:al_1': {'status': 'submitted', 'task_id': 't_a', 'title': 'the first'},
        'task:t_a': {'status': 'submitted', 'task_id': 't_b'},
        'task:t_b': {'status': 'submitted', 'task_id': 't_c'}}))
    service, runner = _repairs(tmp_path, FakeStatusReader(FAILED))
    for key in ('task:t_a', 'task:t_b', 'task:t_c'):   # two were dispatched before; a retry of them is refused too
        assert _click(service, key)['origin_key'] == 'bridge:al_1'
    assert runner.calls == []


def test_a_ledger_that_names_itself_does_not_loop(tmp_path):
    (tmp_path / 'state.json').write_text(json.dumps({
        'task:t_a': {'status': 'submitted', 'task_id': 't_b'}, 'task:t_b': {'status': 'submitted', 'task_id': 't_a'}}))
    service, _ = _repairs(tmp_path)
    assert isinstance(service.holds({'task:t_a': 'x'}), dict)


def test_the_repair_a_retry_replaced_is_still_known_as_a_repair(tmp_path):
    service, runner = _repairs(tmp_path, FakeStatusReader(FAILED))
    _click(service, 'bridge:al_1')
    _click(service, 'bridge:al_1')
    assert runner.calls == ['bridge:al_1', 'bridge:al_1:retry2']
    assert _click(service, 'task:t_1')['error'] == 'repair_needs_owner'
    assert _click(service, 'task:t_2')['error'] == 'repair_needs_owner'


@pytest.mark.parametrize('error', [
    "the gateway could not be asked for its alerts ([Errno 101] Network is unreachable)",
    'the gateway could not be asked for its alerts ([Errno -3] Temporary failure in name resolution)',
    'TimeoutError'])
def test_a_network_outage_is_not_a_coding_task(tmp_path, error):
    service, runner = _repairs(tmp_path)
    assert _click(service, 'bridge:unreadable', error)['error'] == 'network_outage'
    assert runner.calls == [] and not (tmp_path / 'state.json').exists()


@pytest.mark.parametrize(('key', 'error'), [
    ('toyota:unreadable', 'TimeoutError: timed out'), ('sydney:unreadable', '[Errno 111] Connection refused'),
    ('factory:fw-db', "Can't connect to MySQL server on '127.0.0.1' ([Errno 111] Connection refused)"),
    ('factory:fw-unit', 'systemctl timed out after 10 s'), ('toyota:unreadable', 'PermissionError'), ('bridge:unreadable', 'malformed gateway alerts reply'),
    ('task:t_other', 'the test timed out waiting for a lock')])
def test_other_failures_can_still_be_dispatched(tmp_path, key, error):
    service, runner = _repairs(tmp_path)
    assert _click(service, key, error)['ok'] is True
    assert runner.calls == [key]
    assert service.holds({key: error}) == {}


def test_a_status_refresh_during_a_dispatch_is_not_lost(tmp_path):
    service, runner = _repairs(tmp_path)
    _click(service, 'a1')
    real = runner.run

    def run(*args):
        service._status_reader = FakeStatusReader(RemediationStatus(ok=True, task_id='t_1', state='running', terminal=False))
        service.status('a1')
        return real(*args)
    runner.run = run
    _click(service, 'a2')
    state = json.loads((tmp_path / 'state.json').read_text())
    assert state['a1']['task_state'] == 'running' and state['a2']['status'] == 'submitted'


def test_two_clicks_at_once_through_separate_services_dispatch_once(tmp_path):
    import threading
    import time
    runner = SequenceRunner()
    real = runner.run

    def slow(*args):
        time.sleep(0.05)
        return real(*args)
    runner.run = slow
    registry = _registry(tmp_path)

    def click():
        _click(rd.RemediationDispatchService(tmp_path / 'state.json', runner, registry_path=registry), 'a1')
    threads = [threading.Thread(target=click) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert runner.calls == ['a1']


class States:
    """What the Bridge says about each repair; anything not named is still running."""

    def __init__(self, **ended):
        self.ended = ended

    def status(self, task_id):
        detail = self.ended.get(task_id)
        if detail is None:
            return RemediationStatus(ok=True, task_id=task_id, state='running', terminal=False)
        worked = detail == 'worked'
        return RemediationStatus(ok=True, task_id=task_id, state='succeeded' if worked else 'failed', terminal=True,
                                 succeeded=worked, detail='' if worked else detail)


def test_new_alerts_for_one_request_share_one_running_repair(tmp_path):
    service, runner = _repairs(tmp_path, States())
    _click(service, 'bridge:al_1', request_id='rq_1')
    second = _click(service, 'bridge:al_2', request_id='rq_1')
    assert second['already_submitted'] is True and second['task_id'] == 't_1'
    assert service.status('bridge:al_2')['task_id'] == 't_1'     # its card follows the same repair
    _click(service, 'bridge:al_3', request_id='rq_other')
    assert runner.calls == ['bridge:al_1', 'bridge:al_3']


def test_an_alert_whose_own_repair_failed_follows_the_one_now_running(tmp_path):
    service, runner = _repairs(tmp_path, States(t_1='boom'))
    _click(service, 'bridge:al_1', request_id='rq_1')
    _click(service, 'bridge:al_2', request_id='rq_1')
    assert runner.calls == ['bridge:al_1', 'bridge:al_2']
    assert _click(service, 'bridge:al_1', request_id='rq_1')['task_id'] == 't_2'
    assert service.status('bridge:al_1')['task_id'] == 't_2'


def test_two_failed_repairs_of_a_request_send_it_to_its_owner(tmp_path):
    service, runner = _repairs(tmp_path, States(t_1='boom', t_2='boom'))
    _click(service, 'bridge:al_1', request_id='rq_1')
    _click(service, 'bridge:al_2', request_id='rq_1')
    assert 'needs its owner' in service.status('bridge:al_2')['needs_owner']
    refused = _click(service, 'bridge:al_3', request_id='rq_1')
    assert refused['error'] == 'repair_needs_owner' and refused['needs_owner'] is True and 'rq_1' in refused['detail']
    assert len(runner.calls) == 2
    # an alert never clicked says so on its card, without asking the Bridge
    service._status_reader = None
    assert 'rq_1' in service.holds({'bridge:al_9': 'x'}, {'bridge:al_9': 'rq_1'})['bridge:al_9']
    assert service.holds({'bridge:al_9': 'x'}, {'bridge:al_9': 'rq_2'}) == {}


def test_a_repair_that_worked_starts_the_count_again(tmp_path):
    clock = iter(range(1000, 2000))
    service, runner = _repairs(tmp_path, States(t_1='boom', t_2='worked', t_3='boom'))
    service._clock = lambda: float(next(clock))
    for n in range(1, 5):
        assert _click(service, f'bridge:al_{n}', request_id='rq_1')['ok'] is True
    assert len(runner.calls) == 4


@pytest.mark.parametrize('stopped', [
    "ResultError: Claude Code returned an error result: You've hit your session limit \u00b7 resets 11pm (exit code: 1)",
    "claude stopped with success: You've hit your weekly limit \u00b7 resets 3am", 'Not logged in \u00b7 Please run /login'])
def test_a_repair_agent_that_could_not_run_does_not_use_up_an_attempt(tmp_path, stopped):
    service, runner = _repairs(tmp_path, States(t_1=stopped, t_2=stopped, t_3='boom', t_4='boom'))
    for _ in range(6):
        result = _click(service, 'a1')
    assert len(runner.calls) == 4 and result['error'] == 'repair_needs_owner'


@pytest.mark.parametrize('report', ['BLOCKED: Not logged in on tty2, EG must sign in',
                                    'the test shows the user gets Invalid API key'])
def test_a_repair_that_reports_a_sign_in_problem_still_counts(tmp_path, report):
    service, runner = _repairs(tmp_path, States(t_1=report, t_2=report))
    for _ in range(4):
        _click(service, 'a1')
    assert len(runner.calls) == 2


@pytest.mark.parametrize('damage', [b'{"bridge:al_1": {"status": "subm', b'[]', b'{"a": 1}', b'', b'\xff\xfe'])
def test_a_damaged_ledger_is_set_aside_and_stops_dispatch_until_someone_looks(tmp_path, damage):
    ledger = tmp_path / 'state.json'
    ledger.write_bytes(damage)
    service, runner = _repairs(tmp_path)
    for _ in range(2):                                   # the second click finds no ledger at all
        result = _click(service, 'a1')
        assert result['error'] == 'repair_record_damaged' and result['needs_owner'] is True
    [aside] = tmp_path.glob('state.damaged-*')
    assert aside.read_bytes() == damage and str(aside) in result['detail']
    assert str(aside) in service.holds({'a1': 'x'})['a1']
    assert runner.calls == []
    aside.rename(tmp_path / 'looked-at.json')            # a person dealt with it
    assert _click(service, 'a1')['ok'] is True


def test_a_ledger_that_cannot_be_read_is_left_alone_and_stops_dispatch(tmp_path):
    (tmp_path / 'state.json').mkdir()                    # any OSError but "not there"
    service, runner = _repairs(tmp_path)
    assert _click(service, 'a1')['error'] == 'repair_record_damaged'
    assert service.holds({'a1': 'x'}) and service.status('a1')['ok'] is False
    assert (tmp_path / 'state.json').is_dir() and runner.calls == []


def test_a_repair_sent_as_the_ledger_breaks_is_still_recorded(tmp_path):
    service, runner = _repairs(tmp_path)
    _click(service, 'a0')
    real = runner.run

    def run(*args):
        (tmp_path / 'state.json').write_text('{')
        return real(*args)
    runner.run = run
    assert _click(service, 'a1')['ok'] is True
    assert json.loads((tmp_path / 'state.json').read_text())['a1']['task_id'] == 't_2'
    assert _click(service, 'a2')['error'] == 'repair_record_damaged'


@pytest.mark.parametrize('wrong', [
    {'submitted_at': None, 'outcomes': {'t_1': 'failed'}}, {'outcomes': []}, {'outcomes': {'t_1': 3}}, {'attempt': '2'},
    {'request_id': 5}, {'previous_task_ids': 't_0'}, {'previous_task_ids': [[]]}, {'task_id': ['t_1']}, {'same_as': {}}])
def test_a_ledger_with_a_wrong_field_is_damaged_and_every_alert_still_shows(tmp_path, wrong):
    import receptionist_alerts
    (tmp_path / 'state.json').write_text(json.dumps(
        {'bridge:al_1': {'status': 'submitted', 'task_id': 't_1', 'submitted_at': 1.0, **wrong}}))
    service, runner = _repairs(tmp_path)

    class Source:
        name = 'Bridge'

        def alerts(self):
            return {'ok': True, 'alerts': [{'id': 'al_1', 'spoken': 'one'}, {'id': 'al_2', 'spoken': 'two'}]}
    out = receptionist_alerts.collect({'bridge': Source()}, service)
    assert [a['spoken'] for a in out['alerts']] == ['one', 'two']
    assert all('damaged' in a['needs_owner'] for a in out['alerts'])
    assert _click(service, 'bridge:al_2')['error'] == 'repair_record_damaged' and runner.calls == []


def test_the_live_ledgers_older_entries_are_sound():
    assert rd._is_sound({'status': 'submitted', 'task_state': 'queued', 'task_id': 't_1', 'model_id': 'm',
                         'submitted_at': 1.5, 'title': '', 'agent': '', 'task_ref': '', 'run_id': None})
    assert rd._is_sound({'status': 'failed', 'error': 'x', 'model_id': 'm', 'submitted_at': 1.0})


@pytest.mark.parametrize('ends', [{'t_1': 'worked'}, {'t_1': 'boom', 't_2': 'boom'}])
def test_an_alert_that_cleared_and_came_back_is_a_new_problem(tmp_path, ends):
    service, runner = _repairs(tmp_path, States(**ends))
    key = 'toyota:unreadable'
    for _ in range(4):
        last = _click(service, key, 'PermissionError')
    assert last.get('already_submitted') or last['error'] == 'repair_needs_owner'
    sent = len(runner.calls)
    service.cleared([key, 'sydney:unreadable'])
    assert service.holds({key: 'PermissionError'}) == {}
    assert _click(service, key, 'PermissionError')['already_submitted'] is False
    assert len(set(runner.calls)) == len(runner.calls) == sent + 1       # a key the Bridge has not seen
    assert _click(service, key, 'PermissionError')['already_submitted'] is True
    assert _click(service, 'task:t_1')['error'] == 'repair_needs_owner'  # still known as a repair


def test_a_repair_still_running_when_its_alert_clears_is_not_doubled(tmp_path):
    states = States()
    service, runner = _repairs(tmp_path, states)
    _click(service, 'toyota:unreadable', 'x')
    service.cleared(['toyota:unreadable'])
    assert _click(service, 'toyota:unreadable', 'x')['task_id'] == 't_1'
    states.ended['t_1'] = 'worked'
    assert _click(service, 'toyota:unreadable', 'x')['task_id'] == 't_2'
    assert len(runner.calls) == 2


def test_clearing_nothing_writes_nothing(tmp_path):
    service, _ = _repairs(tmp_path)
    service.cleared(['toyota:unreadable'])
    assert not (tmp_path / 'state.json').exists()


def test_a_repair_named_only_by_a_card_id_is_not_repaired(tmp_path):
    repair = 't_' + 'a' * 24
    (tmp_path / 'state.json').write_text(json.dumps({'task:x': {'status': 'submitted', 'task_id': repair}}))
    service, runner = _repairs(tmp_path)
    for extra in ({}, {'task_id': f'adw-{repair}-failed-1'}):
        key = 'bridge:al_1' if extra else f'task:{repair}'
        assert _click(service, key, **extra)['error'] == 'repair_needs_owner'
    assert runner.calls == []
