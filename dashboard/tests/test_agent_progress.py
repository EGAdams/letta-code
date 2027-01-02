"""Agent Progress: states from evidence, redaction, assignment limits."""
import json
import urllib.error

import pytest
from pydantic import ValidationError

import agent_progress_service as service_module
from monitoring import agent_progress as ap
from monitoring import agent_progress_sources as sources
from monitoring import task_truth

NOW = 1_800_000_000.0


def src(value, stale=False, error=''):
    return {'value': value, 'fetched_at': NOW, 'stale': stale, 'error': error}


def agent(name, operations=('inspect',), workspaces=('agent_blocks',), write=()):
    return {'name': name, 'display_name': name.title(), 'description': '', 'operations': list(operations),
            'workspaces': list(workspaces), 'write_workspaces': list(write)}


MACHINES = {'desktop-shdbati': {'agent': 'bati-desktop', 'post_office_agents': ['sheila']},
            'dadscomputer': {'agent': 'dad-computer', 'post_office_agents': ['dad-codex']}}


def worker(name, ago=5):
    return {'worker': f"Worker '{name}' (takes every task)", 'last_contact': NOW - ago}


WORKERS = [worker('wsl-desktop-2obsqmc'), worker('bati-machine'), worker('wsl-dadscomputer-machine', 9999)]


def task(task_id, name, state='running'):
    return {'task_id': task_id, 'agent': name, 'state': state, 'operation': 'inspect', 'workspace': 'agent_blocks',
            'attempts': 1, 'created_at': NOW - 100, 'claimed_at': NOW - 90}


LISTED = {'codex', 'sheila', 'dad-codex'}


def inputs(tasks=(), agents=None, rows=(), open_requests=(), **changes):
    fields = dict(
        agents=src(agents or [agent('codex'), agent('sheila'), agent('dad-codex')]),
        queue=src({'tasks': list(tasks), 'complete': True}), workers=src(WORKERS),
        requests=src({'rows': list(open_requests), 'complete': True}), alerts=src({'open': 4}), failures=src([]),
        ledger=list(rows), machines=MACHINES)
    fields.update(changes)
    return ap.Inputs(**fields)


def cards(board):
    return {c['name']: c for c in board['agents']}


def test_inventory_joins_bridge_and_post_office_without_clients():
    board = ap.build_board(inputs(local_agents=[
        {'name': 'toyota', 'runtime': 'sidecar'}, {'name': 'chatgpt-bridge', 'runtime': 'none'}]), NOW)
    assert set(cards(board)) == {'codex', 'sheila', 'dad-codex', 'toyota'}
    assert cards(board)['toyota']['status'] == 'unknown'


def test_machines_and_offline_versus_idle():
    by_name = cards(ap.build_board(inputs(), NOW))
    assert [by_name[n]['machine_label'] for n in ('codex', 'sheila', 'dad-codex')] == ['SQMC', 'BATI', "Dad's computer"]
    assert by_name['codex']['status'] == 'idle'
    assert by_name['dad-codex']['status'] == 'offline'


def test_running_and_queued_assignments_stay_separate():
    board = ap.build_board(inputs([task('t_a', 'codex'), task('t_b', 'codex', 'queued'), task('t_c', 'sheila')]), NOW)
    by_name = cards(board)
    assert [t['task_id'] for t in by_name['codex']['running']] == ['t_a']
    assert [t['task_id'] for t in by_name['codex']['queued']] == ['t_b']
    assert by_name['sheila']['running'][0]['task_id'] == 't_c'
    assert board['summary']['running'] == 2 and board['summary']['queued_tasks'] == 1


def test_finished_at_the_bridge_is_not_shown_running_from_a_stale_local_record():
    row = {'id': 't_old', 'agent': 'sheila', 'status': 'running', 'last_update': '2026-12-26T14:22:03-05:00'}
    rows = task_truth.reconcile([row], {'queue': src({'tasks': [], 'complete': True}), 'failures': src([])}.get)
    sheila = cards(ap.build_board(inputs(rows=rows), NOW))['sheila']
    assert sheila['status'] == 'idle' and sheila['running'] == []
    assert sheila['history'][0]['state'] == 'ended'


@pytest.mark.parametrize('queue', [src(None, True, 'no'), src({'tasks': [], 'complete': False}),
                                   src({'tasks': [], 'complete': True}, True)])
def test_no_complete_fresh_queue_means_unknown_never_idle(queue):
    board = ap.build_board(inputs(queue=queue), NOW)
    assert {c['status'] for c in board['agents']} == {'unknown'}
    assert board['summary']['idle'] is None


def test_unread_sources_are_unknown_not_zero():
    board = ap.build_board(inputs(requests=src(None, True, 'x'), alerts=src(None, True, 'x'), ledger=None), NOW)
    assert board['summary']['blocked_requests'] is None
    assert board['summary']['active_alerts'] is None
    assert any(s['name'] == 'execution events' and s['stale'] for s in board['sources'])


def test_stall_comes_from_the_supervisor_or_a_silent_worker():
    supervised = inputs([task('t_a', 'codex')], supervisor={'available': True, 'tasks': {'t_a': {'tier': 'incident'}}})
    assert cards(ap.build_board(supervised, NOW))['codex']['status'] == 'stalled'
    silent = inputs([task('t_a', 'dad-codex')])
    assert cards(ap.build_board(silent, NOW))['dad-codex']['status'] == 'stalled'


@pytest.mark.parametrize('name', ['bati-desktop', 'cashy-r46', 'cashy-dad', 'cash'])
def test_only_exact_cashy_bati_is_bati_cash_identity(name):
    assert service_module._cashy_bati_name([name]) is None
    assert service_module._cashy_bati_name([name, 'cashy-bati']) == 'cashy-bati'


def seen(machine='BATI', **changes):
    """A machine supervisor as the service passes it on: a real, finished status read unless changed."""
    return {'name': f'supervisor:{machine}', 'machine': machine, 'label': f'{machine} supervisor', 'colour': 'green',
            'line': f'{machine}: 17/17 checks passing', 'reasons': ['every check passing'], 'state': 'completed',
            'awake': False, 'queued_todos': 0, 'read_at': NOW - 30, **changes}


def supervisor_card(**changes):
    row = seen(**changes)
    return cards(ap.build_board(inputs(supervisors=[row]), NOW))[row['name']]


def test_a_failing_check_or_held_mail_is_attention_and_never_work():
    card = supervisor_card(colour='yellow', line='BATI: 16/17 checks passing; failing: sheila', reasons=['sheila failing'])
    assert (card['status'], card['color'], card['attention']) == ('idle', 'yellow', True)
    assert '16/17 checks passing' in card['why'] and 'sheila failing' in card['why']
    held = supervisor_card(machine='DAD', colour='yellow', reasons=['40 mails held'])
    assert held['status'] == 'idle' and '40 mails held' in held['why']
    assert supervisor_card(colour='yellow', awake=None)['status'] == 'unknown', 'no evidence either way is not idle'


def test_only_a_held_run_lock_shows_a_supervisor_running():
    assert supervisor_card(awake=True, colour='yellow', reasons=['the supervisor is working'])['status'] == 'running'
    healthy = supervisor_card()
    assert (healthy['status'], healthy['color'], healthy['attention']) == ('idle', 'gray', False)


def test_red_gives_its_reason_and_is_offline_only_when_the_machine_did_not_answer():
    gave_up = supervisor_card(colour='red', reasons=['sheila: the supervisor gave up; it needs a person'])
    assert (gave_up['status'], gave_up['color'], gave_up['attention']) == ('idle', 'red', True)
    assert 'gave up' in gave_up['why']
    away = supervisor_card(colour='red', state='unreachable', offline=True, awake=None, reasons=['the machine does not answer'])
    assert (away['status'], away['color']) == ('offline', 'red') and 'does not answer' in away['why']
    for mark in ({}, {'offline': False}):
        failed = supervisor_card(colour='red', state='unreachable', awake=None, reasons=['no answer'], **mark)
        assert (failed['status'], failed['attention']) == ('unknown', True), 'only a failed connection is offline'
    unread = supervisor_card(colour='red', state='', awake=None, line='the status read could not start: x', reasons=[])
    assert unread['status'] == 'unknown' and 'could not start' in unread['why']


def test_an_old_status_read_is_not_evidence_of_work_now():
    card = supervisor_card(awake=True, queued_todos=2, read_at=NOW - 3600)
    assert (card['status'], card['awake'], card['queued_todos']) == ('unknown', None, None)
    assert '60 minutes old' in card['why']
    assert supervisor_card(awake=True, read_at=NOW - 119)['status'] == 'running'
    assert supervisor_card(awake=True, read_at=NOW - 130)['status'] == 'unknown'
    assert supervisor_card(read_at=NOW - 130)['status'] == 'idle'


def test_queued_todos_are_a_count_and_an_unread_count_is_not_zero():
    assert supervisor_card()['queued_todos'] == 0
    assert supervisor_card(queued_todos=3)['queued_todos'] == 3 and supervisor_card(queued_todos=3)['status'] == 'idle'
    assert supervisor_card(queued_todos=None)['queued_todos'] is None


def test_supervisors_are_not_counted_as_agents_and_share_the_agents_machine_names():
    alone = ap.build_board(inputs(), NOW)
    board = ap.build_board(inputs(supervisors=[seen(), seen('R46', awake=True), seen('DAD', awake=None)]), NOW)
    assert board['summary'] == alone['summary'] and len(board['agents']) == len(alone['agents']) + 3
    assert cards(board)['supervisor:R46']['machine_label'] == 'R46'
    assert cards(board)['supervisor:DAD']['machine_label'] == cards(board)['dad-codex']['machine_label']


@pytest.mark.parametrize('row', [
    seen(reasons=['watchdog: unit:cashy-agent failed: reading the letter from Bob']),
    seen('DAD', reasons=['watchdog: watch failed: reading the letter from Bob']),
    seen(awake=None, line='no answer: cashy-agent: the letter from Bob', reasons=['no answer from the status read']),
    seen('DAD', awake=None, line='no answer: reading the letter from Bob', reasons=['no answer from the status read'])])
def test_a_supervisors_reason_does_not_quote_private_work(row):
    card = cards(ap.build_board(inputs(supervisors=[dict(row, colour='red')]), NOW))[row['name']]
    assert 'Bob' not in json.dumps(card) and card['why']


def test_a_supervisors_reason_is_redacted():
    card = supervisor_card(line='BATI: x', reasons=['watchdog: watch failed: password=zzz999', 'mail to x@y.com'])
    assert 'zzz999' not in json.dumps(card) and 'x@y.com' not in json.dumps(card)


def test_a_status_nobody_has_named_sorts_last_and_breaks_nothing(monkeypatch):
    monkeypatch.setattr(ap, '_status', lambda agent, *_rest: ('stuck' if agent['name'] == 'codex' else 'idle', 'gray', ''))
    assert ap.build_board(inputs(), NOW)['agents'][-1]['name'] == 'codex'


def test_blocked_request_flags_the_owner_without_calling_the_agent_blocked():
    request = {'request_id': 'rq_1', 'title': 'T', 'phase': 'blocked', 'blocked_owner': 'codex',
               'child_tasks': [], 'recovery_attempts': 2, 'deliverables': [{'status': 'met'}, {'status': 'missing'}]}
    codex = cards(ap.build_board(inputs(open_requests=[request]), NOW))['codex']
    assert codex['status'] == 'idle' and codex['attention'] and codex['blocker_count'] == 1
    assert codex['blockers'][0]['recovery_attempts'] == 2
    assert codex['blockers'][0]['checklist'] == {'met': 1, 'total': 2}


def test_blockers_owned_by_nobody_listed_are_still_shown():
    request = {'request_id': 'rq_2', 'title': 'T', 'phase': 'blocked', 'blocked_owner': 'EG', 'child_tasks': []}
    board = ap.build_board(inputs(open_requests=[request]), NOW)
    assert [r['request_id'] for r in board['other_blocked']] == ['rq_2']


def test_progress_is_the_request_checklist_and_never_a_task_percentage():
    request = {'request_id': 'rq_1', 'title': 'T', 'phase': 'working', 'child_tasks': [{'task_id': 't_a'}],
               'deliverables': [{'status': 'met'}]}
    card = cards(ap.build_board(inputs([task('t_a', 'codex')], open_requests=[request]), NOW))['codex']
    assert card['running'][0]['request']['checklist'] == {'met': 1, 'total': 1}
    assert not any('percent' in key for key in card['running'][0])


def event(second, phase, message):
    return {'timestamp': f'2026-12-26T10:00:{second:02d}.500-05:00', 'phase': phase, 'message': message}


def test_console_is_ordered_incremental_bounded_and_redacted():
    rows = [{'id': 't_a', 'agent': 'codex', 'events': [
        event(2, 'progress', 'token=abc123 mail x@y.com acct 123456789012'), event(1, 'claimed', 'claimed')]}]
    lines = ap.console(rows, [], 'codex', listed=LISTED)['lines']
    assert [line['phase'] for line in lines] == ['claimed', 'progress']
    assert not any(leak in lines[1]['message'] for leak in ('abc123', 'x@y.com', '123456789012'))
    assert ap.console(rows, [], 'codex', lines[-1]['at'] + ap.CONSOLE_OVERLAP_SECONDS, listed=LISTED)['lines'] == []
    many = [{'id': 't', 'agent': 'codex', 'events': [event(i % 60, 'progress', 'm') for i in range(500)]}]
    assert len(ap.console(many, [], 'codex', listed=LISTED)['lines']) == ap.CONSOLE_LINES


def test_private_agents_show_no_step_text():
    rows = [{'id': 't_a', 'agent': 'dad-codex', 'events': [event(1, 'progress', 'reading the letter from Bob')]}]
    assert 'Bob' not in ap.console(rows, [], 'dad-codex', listed=LISTED)['lines'][0]['message']
    board = ap.build_board(inputs([task('t_a', 'dad-codex')], rows=rows), NOW)
    assert 'Bob' not in json.dumps(board)


def test_cashy_bati_is_private_even_when_registered():
    rows = [{'id': 't_a', 'agent': 'cashy-bati', 'events': [event(1, 'progress', 'reading the letter from Bob')]}]
    assert 'Bob' not in json.dumps(ap.console(rows, [], 'cashy-bati', listed={'cashy-bati'}))
    board = ap.build_board(inputs([task('t_a', 'cashy-bati')], agents=[agent('cashy-bati')], rows=rows), NOW)
    assert 'Bob' not in json.dumps(board) and cards(board)['cashy-bati']['private'] is True


@pytest.mark.parametrize('phase', ['tool', 'tool_error', 'session', 'error', 'progress'])
def test_every_step_phase_is_hidden_for_private_agents(phase):
    rows = [{'id': 't_a', 'agent': 'dad-codex', 'status': 'failed', 'error': 'Bob lab result',
             'events': [event(1, phase, "search 'Bob' Mail")]}]
    assert 'Bob' not in json.dumps(ap.console(rows, [], 'dad-codex', listed=LISTED))
    assert 'Bob' not in json.dumps(ap.build_board(inputs([task('t_a', 'dad-codex')], rows=rows), NOW))
    assert 'Bob' not in json.dumps(ap.build_board(inputs(rows=rows), NOW))


@pytest.mark.parametrize('text', [
    'Authorization: Bearer abcdefgh1234', 'access_token=zzz999', 'CLIENT_SECRET=zzz999', 'DB_PASSWORD: zzz999',
    '{"password": "zzz999"}', 'card 4111 1111 1111 1111', 'card 3782-822463-10005',
    'token ' + 'a1' * 32, 'mysql --password zzz999', 'password zzz999'])
def test_credentials_and_card_numbers_never_pass(text):
    out = ap.redact(text)
    assert not any(leak in out for leak in ('abcdefgh1234', 'zzz999', '1111', '822463'))


@pytest.mark.parametrize('text', [
    'clone https://user:zzz999@host/repo', 'postgres://:zzz999@db/x', 'https://zzz999abcdefghijk@github.com/x',
    'the password is zzz999', 'Password was "zzz999"', 'api key is zzz999', 'passphrase is correct-zzz999'])
def test_logins_in_urls_and_credentials_said_in_words_never_pass(text):
    assert 'zzz999' not in ap.redact(text)


@pytest.mark.parametrize('text', [
    'The OAuth token is expired.', 'password is wrong', 'the token was rejected, sign in again',
    'see https://host:8765/path', 'the secret is not set'])
def test_a_credentials_state_stays_readable(text):
    assert ap.redact(text) == text


def test_ordinary_lines_with_dates_stay_readable():
    assert ap.redact('ran 2026-12-26 14:22 ok') == 'ran 2026-12-26 14:22 ok'


def test_stale_check_ins_never_turn_agents_offline_or_stalled():
    board = ap.build_board(inputs([task('t_a', 'dad-codex')], workers=src(WORKERS, True, 'x')), NOW)
    assert cards(board)['dad-codex']['status'] == 'running'
    assert cards(board)['codex']['status'] == 'unknown'


def test_a_withheld_error_is_classed_by_what_it_said():
    failure = {'agent': 'codex', 'task_id': 't_f', 'failed_at': 5, 'error': 'connection refused, password=zzz999'}
    item = cards(ap.build_board(inputs(failures=src([failure])), NOW))['codex']['history'][0]
    assert item['error'] == ap.WITHHELD and item['error_class'] == 'Machine unavailable'


@pytest.mark.parametrize('error, label', [
    ('COMPLETED WITHOUT CHANGES: the login check is right as it is', 'Finished, changed nothing'),
    ('BLOCKED: the release was not reachable, please authorize it', 'Agent stopped, needs something'),
    ('the worker lost its lease after BLOCKED: was written', 'Expired lease / worker lost'),
    ('boom', 'Execution failure')])
def test_an_agents_own_verdict_names_the_failure(error, label):
    failure = {'agent': 'codex', 'task_id': 't_f', 'failed_at': 5, 'error': error}
    item = cards(ap.build_board(inputs(failures=src([failure])), NOW))['codex']['history'][0]
    assert (item['error_class'], item['state']) == (label, 'failed')


def test_unread_requests_leave_the_waiting_list_unknown():
    assert ap.build_board(inputs(requests=src(None, True, 'x')), NOW)['other_blocked'] is None


def test_failures_are_dated_when_they_failed():
    failure = {'agent': 'codex', 'task_id': 't_f', 'created_at': 10, 'failed_at': 500, 'error': 'boom'}
    board = ap.build_board(inputs(failures=src([failure])), NOW)
    assert cards(board)['codex']['history'][0]['at'] == 500
    assert ap.console([], [failure], 'codex', 400.0, listed=LISTED)['lines'][0]['at'] == 500


def test_a_later_success_on_another_computer_replaces_an_older_failure():
    failure = {'agent': 'codex', 'task_id': 't_f', 'failed_at': 500, 'error': 'boom'}
    done = [{'agent': 'codex', 'task_id': 't_ok', 'completed_at': 900},
            {'agent': 'notes', 'task_id': 't_other', 'completed_at': 950}]
    history = cards(ap.build_board(inputs(failures=src([failure]), successes=src(done)), NOW))['codex']['history']
    assert [(row['task_id'], row['state']) for row in history] == [('t_ok', 'succeeded'), ('t_f', 'failed')]


def test_an_older_success_does_not_hide_a_newer_failure():
    failure = {'agent': 'codex', 'task_id': 't_f', 'failed_at': 500, 'error': 'boom'}
    done = [{'agent': 'codex', 'task_id': 't_ok', 'completed_at': 100}]
    history = cards(ap.build_board(inputs(failures=src([failure]), successes=src(done)), NOW))['codex']['history']
    assert history[0]['state'] == 'failed'


def test_a_failed_read_keeps_the_last_good_value_marked_stale():
    clock = [0.0]
    answers = [['a'], OSError('down')]

    def fetch(_reader):
        value = answers.pop(0)
        if isinstance(value, Exception):
            raise value
        return value
    cached = sources.CachedGatewaySources(None, {'x': (10, fetch)}, lambda: clock[0])
    assert cached.read('x')['value'] == ['a']
    clock[0] = 5.0
    assert cached.read('x')['stale'] is False   # inside the TTL: not fetched again
    clock[0] = 20.0
    entry = cached.read('x')
    assert entry['value'] == ['a'] and entry['stale'] and entry['fetched_at'] == 0.0


def test_requests_are_paged_until_the_end():
    class Reader:
        def get(self, path, token):
            return {'requests': [{'request_id': path, 'owner_ref': '3f051fd2bf16'}], 'next_cursor': '' if 'cursor' in path else 'n'}
    read = sources.GATEWAY_SOURCES['requests'][1](Reader())
    assert [row['request_id'] for row in read['rows']] == ['/requests', '/requests?cursor=n'] and read['complete']


class FakeGateway:
    def __init__(self, **values):
        self.values = values

    def read(self, name):
        return src(self.values.get(name))


def make_service(tmp_path, posted, workers=WORKERS):
    gateway = FakeGateway(agents=[agent('codex'), agent('codex-writer', ('implement',), ('letta_code',), ('letta_code',)),
                                  agent('dad-codex', ('implement',), ('dad-codex',), ('dad-codex',)),
                                  agent('printer', ('print',), ('printers',))], workers=workers)
    service = service_module.AgentProgressService(
        gateway, None, state_path=tmp_path / 's.json', clock=lambda: NOW, machines=lambda: MACHINES)
    service._post = lambda path, body: posted.append(body) or {'task_id': 't_new', 'state': 'queued'}
    return service


def service_board(tmp_path, health, adw=None, listed=('codex',)):
    asked = []
    service = service_module.AgentProgressService(
        FakeGateway(agents=None if listed is None else [agent(n) for n in listed], workers=WORKERS), None,
        state_path=tmp_path / 's.json', clock=lambda: NOW, ledger=lambda: ([], None, NOW, False),
        supervisor=lambda: asked.append(1) or adw or {'available': False, 'reason': 'no state file'},
        local_agents=lambda: [], machines=lambda: MACHINES, health=lambda: health)
    return cards(service.board()), asked


def test_before_the_first_read_a_supervisor_is_unknown_and_not_offline(tmp_path):
    by_name, _ = service_board(tmp_path, {'available': False, 'reason': 'the first status read is still running', 'machines': []})
    for machine in ('BATI', 'SQMC', 'R46', 'DAD'):
        card = by_name[f'supervisor:{machine}']
        assert (card['status'], card['color'], card['attention']) == ('unknown', 'gray', False)
        assert 'still running' in card['why'] and 'only reports status' in card['assign_refusal'] and card['queued_todos'] is None


def test_the_service_passes_on_a_real_status_read_and_asks_the_adw_supervisor_once(tmp_path):
    row = {k: v for k, v in seen(colour='yellow', reasons=['sheila failing'], queued_todos=2).items() if k not in ('name', 'read_at')}
    by_name, asked = service_board(tmp_path, {'available': True, 'machines': [row], 'fetched_at': NOW - 30})
    card = by_name['supervisor:BATI']
    assert (card['status'], card['queued_todos'], card['heartbeat_at']) == ('idle', 2, NOW - 30)
    assert 'sheila failing' in card['why'] and by_name['supervisor:SQMC']['status'] == 'unknown'
    assert len(asked) == 1


def test_the_adw_supervisor_is_judged_by_its_heartbeat(tmp_path):
    fresh = service_board(tmp_path, {}, {'available': True, 'stale': False, 'heartbeat_at': NOW - 5})[0]['supervisor:adw']
    assert (fresh['status'], fresh['attention']) == ('idle', False)
    stale = service_board(tmp_path, {}, {'available': True, 'stale': True, 'reason': 'old heartbeat', 'heartbeat_at': NOW - 9999})[0]['supervisor:adw']
    assert (stale['status'], stale['attention'], stale['why']) == ('unknown', True, 'old heartbeat')


def test_cashy_bati_has_one_card_and_is_called_unregistered_only_by_a_registry_that_was_read(tmp_path):
    assert 'not registered' in service_board(tmp_path, {})[0]['agent:bati-cash']['why']
    assert 'could not be read' in service_board(tmp_path, {}, listed=None)[0]['agent:bati-cash']['why']
    registered = service_board(tmp_path, {}, listed=('codex', 'cashy-bati'))[0]
    assert 'cashy-bati' in registered and 'agent:bati-cash' not in registered


def ask(**changes):
    data = dict(agent='codex', operation='inspect', workspace='agent_blocks', title='Look', instructions='Read only',
                request_id='rq_' + 'a' * 24, form_key='k' * 24)
    data.update(changes)
    return data


def test_assignment_is_sent_once_and_reported_as_queued_not_done(tmp_path):
    posted = []
    service = make_service(tmp_path, posted)
    first = service.assign(ask())
    again = service.assign(ask())
    assert first['ok'] and first['state'] == 'queued' and again['already_submitted']
    assert len(posted) == 1
    assert 'rq_' + 'a' * 24 in posted[0]['prompt'] and 'approval_mode' not in posted[0]


@pytest.mark.parametrize('changes', [
    {'agent': 'dad-codex', 'operation': 'implement', 'workspace': 'dad-codex'},
    {'agent': 'printer', 'operation': 'print', 'workspace': 'printers'},
    {'agent': 'nobody'}, {'operation': 'implement'}, {'workspace': 'digi'},
])
def test_unauthorised_assignments_are_refused_before_the_bridge(tmp_path, changes):
    posted = []
    assert make_service(tmp_path, posted).assign(ask(**changes))['ok'] is False
    assert posted == []


def test_offline_worker_refuses_and_bad_input_is_rejected(tmp_path):
    posted = []
    service = make_service(tmp_path, posted, workers=[worker('wsl-desktop-2obsqmc', 999)])
    assert service.assign(ask())['ok'] is False and posted == []
    with pytest.raises(ValidationError):
        service.assign(ask(request_id='rq_bad'))


def test_a_refusal_from_the_bridge_is_not_recorded_as_sent(tmp_path):
    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, 'no', {}, None)
    (tmp_path / 'client_token').write_text('x')
    service = make_service(tmp_path, [])
    service._reader = sources.GatewayReader(config_dir=tmp_path, opener=refuse)
    service._opener = refuse
    service._post = service_module.AgentProgressService._post.__get__(service)
    assert service.assign(ask())['ok'] is False
    assert service._load() == []


def ledger_row(status, phases, at=NOW - 60, agent_name='codex'):
    return {'id': 't_a', 'agent': agent_name, 'status': status, 'last_update': at, 'queue_age': 5, 'run_duration': None,
            'events': [event(second, phase, phase) for second, phase in phases]}


def judged(row, state, queue=None):
    """The board as the service builds it: the local row goes through task_truth.reconcile first."""
    queue = queue or src({'tasks': [task('t_a', row['agent'], state)] if state else [], 'complete': True})
    read = {'queue': queue, 'failures': src([])}
    rows = task_truth.reconcile([row], lambda name: read[name])
    return rows[0], ap.build_board(inputs(rows=rows, queue=queue), NOW)


def test_a_sent_task_is_queued_and_a_claimed_one_is_running():
    row, board = judged(ledger_row('queued', [(1, 'sent')]), 'queued')
    card = cards(board)['codex']
    assert (row['status'], card['status'], len(card['queued']), card['running']) == ('queued', 'queued', 1, [])
    row, board = judged(ledger_row('running', [(1, 'sent'), (2, 'claimed')]), 'running')
    card = cards(board)['codex']
    assert (row['status'], card['status'], len(card['running']), card['queued']) == ('running', 'running', 1, [])


def test_events_out_of_order_never_move_a_claimed_task_back():
    row, board = judged(ledger_row('queued', [(2, 'claimed'), (1, 'sent')]), 'running')
    assert row['status'] == 'running' and cards(board)['codex']['status'] == 'running'
    row, board = judged(ledger_row('running', [(2, 'claimed'), (1, 'sent')]), None)
    card = cards(board)['codex']
    assert row['status'] == 'ended' and (card['running'], card['queued']) == ([], []), 'over before its claim was read'


@pytest.mark.parametrize('queue', [src({'tasks': [], 'complete': True}, stale=True), src({'tasks': [], 'complete': False})])
def test_a_stale_or_cut_off_queue_changes_no_row_and_calls_nobody_idle(queue):
    row, board = judged(ledger_row('running', [(2, 'claimed')]), None, queue)
    assert row['status'] == 'running' and cards(board)['codex']['status'] == 'unknown'


def test_a_task_for_an_agent_nobody_lists_is_still_shown():
    row, board = judged(ledger_row('queued', [(1, 'sent')], agent_name='brand-new'), 'queued')
    assert board['summary']['queued_tasks'] == 1 and row['status'] == 'queued'
    card = cards(board)['brand-new']
    assert (card['status'], card['queued'][0]['task_id']) == ('queued', 't_a')
    assert service_module.refusal_for(card), 'seen in the queue is not registered: nothing may be assigned to it'


def unlisted_board(**changes):
    row = ledger_row('running', [(1, 'sent'), (2, 'claimed'), (3, 'progress')], agent_name='brand-new')
    row['events'][-1]['message'] = 'reading the letter from Bob'
    old = {**ledger_row('failed', []), 'id': 't_old', 'agent': 'brand-new', 'error': 'no reply from Bob'}
    given = inputs(tasks=[task('t_a', 'brand-new', 'running')], rows=[row, old])
    for name, value in changes.items():
        setattr(given, name, value)
    return [row, old], ap.build_board(given, NOW)


def test_an_unlisted_agents_work_is_private_on_the_card_and_in_the_console(tmp_path):
    rows, board = unlisted_board()
    card = cards(board)['brand-new']
    assert card['private'] is True and card['running'][0]['current_step'] == 'details hidden (private work)'
    assert card['history'][0]['error'] == 'details hidden (private work)'
    assert 'Bob' not in json.dumps(card)
    failure = {'agent': 'brand-new', 'task_id': 't_f', 'failed_at': 500, 'error': 'Bob again'}
    assert 'Bob' not in json.dumps(ap.console(rows, [failure], 'brand-new', listed=LISTED))
    assert cards(ap.build_board(inputs(), NOW))['codex']['private'] is False


def test_the_service_tells_the_console_who_is_listed():
    class Gateway:
        def read(self, name):
            return src([agent('codex')] if name == 'agents' else [])
    rows = [{**ledger_row('running', [(3, 'progress')], agent_name=name), 'id': name} for name in ('codex', 'brand-new')]
    for row in rows:
        row['events'][-1]['message'] = 'about Bob'
    service = service_module.AgentProgressService.__new__(service_module.AgentProgressService)
    service._gateway, service._rows, service._local_agents = Gateway(), lambda: rows, lambda: []
    assert 'Bob' in json.dumps(service.console('codex'))
    assert 'Bob' not in json.dumps(service.console('brand-new'))


def test_an_unlisted_agent_is_not_counted_as_registered():
    _, board = unlisted_board()
    assert board['summary']['registered'] == 3 and len(board['agents']) == 4 and board['summary']['running'] == 1


def test_no_computers_check_in_vouches_for_an_unlisted_agent_or_against_it():
    for workers in (src(WORKERS), src([])):
        card = cards(unlisted_board(workers=workers)[1])['brand-new']
        assert (card['machine_label'], card['heartbeat_at'], card['status']) == ('unknown computer', None, 'running')


def test_an_unread_registry_is_not_called_a_missing_entry():
    _, board = unlisted_board(agents=src(None))
    card = cards(board)['brand-new']
    assert 'could not be read' in card['role'] and 'Not in either' not in card['role'] and card['private'] is True
    assert board['summary']['registered'] is None
    assert cards(unlisted_board()[1])['brand-new']['role'] == 'Not in either agent registry.'
