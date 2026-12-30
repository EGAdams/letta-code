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


def test_unread_requests_leave_the_waiting_list_unknown():
    assert ap.build_board(inputs(requests=src(None, True, 'x')), NOW)['other_blocked'] is None


def test_failures_are_dated_when_they_failed():
    failure = {'agent': 'codex', 'task_id': 't_f', 'created_at': 10, 'failed_at': 500, 'error': 'boom'}
    board = ap.build_board(inputs(failures=src([failure])), NOW)
    assert cards(board)['codex']['history'][0]['at'] == 500
    assert ap.console([], [failure], 'codex', 400.0, listed=LISTED)['lines'][0]['at'] == 500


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
