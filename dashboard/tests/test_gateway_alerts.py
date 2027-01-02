"""The gateway's queue-watch alerts reach the dashboard's failure cards, and "Got it" acknowledges them there."""
import io
import json
import urllib.error

import pytest
import receptionist_alerts
from gateway_alerts import GatewayAlertSource


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _source(tmp_path):
    (tmp_path / 'w').write_text('worker-secret\n')
    (tmp_path / 'c').write_text('client-secret\n')
    return GatewayAlertSource('https://gw.example/v1/', tmp_path / 'w', tmp_path / 'c')


SNAPSHOT = {'alerts': [
    {'alert_id': 'al_1', 'kind': 'task_queued_too_long', 'task_id': 't_1', 'severity': 'escalated', 'owner_ref': '3f051fd2bf16',
     'problem': 'Print job t_1 has waited 20 min.', 'recommended_action': 'Do not resend the print.', 'acknowledged': False},
    {'alert_id': 'al_2', 'kind': 'worker_silent', 'task_id': None, 'severity': 'notice',
     'problem': 'quiet', 'recommended_action': 'check', 'acknowledged': True}]}


def test_unacknowledged_alerts_become_cards_read_with_the_worker_token(tmp_path):
    seen = []

    def opener(request, timeout=None):
        seen.append((request.full_url, request.get_method(), request.headers['Authorization']))
        return _Response(json.dumps(SNAPSHOT).encode())

    out = _source(tmp_path).alerts(opener=opener)
    assert seen == [('https://gw.example/v1/alerts', 'GET', 'Bearer worker-secret')]
    assert out['ok'] and [a['id'] for a in out['alerts']] == ['al_1'], 'an acknowledged alert is not re-shown'
    card = out['alerts'][0]
    assert card['title'] == 'Star Trek Bridge: a task is stuck in the queue (ESCALATED)'
    assert card['spoken'] == 'Print job t_1 has waited 20 min. Do not resend the print.'
    assert card['speech'] == 'Bridge alert: a task is stuck in the queue.'
    assert 'secret' not in json.dumps(out)


def test_spoken_request_mentions_human_input_only_when_required():
    details = {'request_id': 'rq_123456789012345678901234', 'human_action': False}
    alert = {'alert_id': 'al_3', 'kind': 'request_blocked', 'details': details,
             'problem': 'Full diagnostics here', 'recommended_action': 'Detailed next step'}
    assert GatewayAlertSource._card(alert)['speech'] == 'Request 123456 is blocked.'
    details['human_action'] = True
    card = GatewayAlertSource._card(alert, {details['request_id']: {'deliverables': [], 'child_tasks': []}})
    assert card['speech'] == 'Request 123456 is blocked and needs your input.'
    assert card['spoken'] == 'Full diagnostics here Detailed next step'


def test_an_unreachable_gateway_is_reported_not_raised(tmp_path):
    def down(request, timeout=None):
        raise urllib.error.URLError('Name or service not known')

    out = _source(tmp_path).alerts(opener=down)
    assert out['ok'] is False and out['reachable'] is True and 'Name or service not known' in out['error']


def test_no_token_on_this_machine_is_quiet(tmp_path):
    out = GatewayAlertSource('https://gw', tmp_path / 'none', tmp_path / 'none').alerts()
    assert out == {'ok': False, 'reachable': False, 'alerts': [], 'error': 'no worker token on this machine'}


def test_got_it_acknowledges_each_id_with_the_client_credential(tmp_path):
    seen = []

    def opener(request, timeout=None):
        seen.append((request.full_url, request.get_method(), request.headers['Authorization'], request.data))
        return _Response(b'{}')

    out = _source(tmp_path).acknowledge_alerts(['al_1', 'al_3'], opener=opener)
    assert out == {'ok': True, 'acknowledged': 2}
    assert seen[0] == ('https://gw.example/v1/alerts/al_1/ack', 'POST', 'Bearer client-secret',
                       b'{"note": "Got it, on the dashboard"}')
    assert _source(tmp_path).acknowledge_alerts(None)['ok'] is False, 'no blanket acknowledgement'


def test_collect_tags_gateway_alerts_as_the_bridge(tmp_path):
    class Fake:
        name = 'Star Trek Bridge'

        def alerts(self):
            return {'ok': True, 'alerts': [{'id': 'al_1', 'title': 't', 'spoken': 's'}]}

        def acknowledge_alerts(self, ids):
            return {'ok': True}

    out = receptionist_alerts.collect({'bridge': Fake()})
    assert out['alerts'] == [{'id': 'al_1', 'title': 't', 'spoken': 's', 'agent': 'bridge',
                              'name': 'Star Trek Bridge', 'needs_owner': receptionist_alerts.OWNER_ONLY}]


def test_supervision_carries_open_requests_and_watch_health(tmp_path):
    snap = dict(SNAPSHOT, checked_at=100, now=130, unacknowledged=1,
                alerts=SNAPSHOT['alerts'] + [{'alert_id': 'al_9', 'kind': 'request_stalled', 'acknowledged': False}],
                watch={'refresh_seconds': 30, 'checked_seconds_ago': 30, 'requests_supervised': True},
                requests={'open': [{'request_id': 'rq_1', 'phase': 'blocked', 'blocked_on': 'EG has not finalized the deed'}],
                          'recently_closed': [], 'thresholds': {'warn_seconds': 300}})
    out = _source(tmp_path).supervision(opener=lambda request, timeout=None: _Response(json.dumps(snap).encode()))
    assert out['available'] and out['open'][0]['phase'] == 'blocked'
    assert out['watch']['checked_seconds_ago'] == 30 and out['watch']['request_alerts'] == ['al_9']
    assert out['thresholds'] == {'warn_seconds': 300}


def test_supervision_from_an_older_gateway_is_unavailable_not_empty(tmp_path):
    out = _source(tmp_path).supervision(opener=lambda request, timeout=None: _Response(json.dumps(SNAPSHOT).encode()))
    assert out['available'] is False and 'does not supervise' in out['reason']


def test_supervision_without_a_token_says_so(tmp_path):
    out = GatewayAlertSource('https://gw.example/v1', tmp_path / 'missing', tmp_path / 'c').supervision()
    assert out == {'available': False, 'reason': 'no worker token on this machine'}


def test_failure_speech_uses_only_visible_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'mine')
    alert = dict(alert_id='a', kind='task_crashed', owner_ref='mine', task_id='t_1234567890abcdef',
                 problem='Full error', details=dict(operation='inspect', agent='codex', machine='lab',
                 error='lease expired\ntrace', adw_id='adw-123456789', n8n_execution_id='987654321'))
    def opener(request, timeout=None):
        return _Response(json.dumps({'alerts': [alert]}).encode())

    source = _source(tmp_path)
    card = source.alerts(opener=opener)['alerts'][0]
    assert card['speech'] == 'Bridge, inspect failed. Agent codex, host lab. Reason lease expired. Task ID ending abcdef.'
    assert card['task_id'] == alert['task_id']
    assert alert['task_id'] in card['spoken']
    assert 'adw-123456789' in card['spoken'] and '987654321' in card['spoken']
    alert['owner_ref'] = 'other'
    private = source.alerts(opener=opener)['alerts'][0]
    assert 'Agent unknown, host unknown' in private['speech']
    assert 'adw-123456789' not in str(private)


def test_a_long_id_is_named_whole(tmp_path, monkeypatch):
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'mine')
    long_id = 'run-' + 'ab-' * 40 + 'end'
    alert = dict(alert_id='a', kind='task_crashed', owner_ref='mine', task_id='t_1', problem='p',
                 details=dict(adw_id=long_id))
    card = _source(tmp_path).alerts(opener=lambda request, timeout=None: _Response(
        json.dumps({'alerts': [alert]}).encode()))['alerts'][0]
    assert f'adw_id={long_id}' in json.dumps(card)


def test_an_odd_task_id_is_held_to_the_same_limit_as_the_other_ids():
    def card(task_id):
        return GatewayAlertSource._card(dict(alert_id='a', kind='task_failed', task_id=task_id, problem='p'))
    assert 'task_id=t_123456' in card('t_123456')['spoken']
    for odd in ('x' * 129, 't_1 and more words', 't_1\nsecond line', ['t_1']):
        assert 'task_id=' not in card(odd)['spoken'], odd


def test_what_the_page_is_given_is_what_the_browser_test_speaks(tmp_path, monkeypatch):
    """js/tests/receptionist-failure-alert.test.js polls this same file, so the two halves cannot drift apart."""
    import receptionist_alerts
    from pathlib import Path
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'mine')
    alert = dict(alert_id='a', kind='task_crashed', owner_ref='mine', task_id='t_1234567890abcdef',
                 problem='Full error', details=dict(operation='inspect', agent='codex', machine='lab',
                 error='lease expired\ntrace', adw_id='adw-123456789', n8n_execution_id='987654321'))
    source = _source(tmp_path)

    class Bridge:
        name = 'Star Trek Bridge'

        def alerts(self):
            return source.alerts(opener=lambda request, timeout=None: _Response(
                json.dumps({'alerts': [alert]}).encode()))

    served = receptionist_alerts.collect({'bridge': Bridge()})
    fixture = Path(__file__).parents[1] / 'js' / 'tests' / 'fixtures' / 'gateway-failure-alert.json'
    assert json.loads(json.dumps(served)) == json.loads(fixture.read_text(encoding='utf-8'))


def test_missing_failure_fields_and_worker_silence():
    speech = GatewayAlertSource._card(dict(alert_id='a', kind='task_failed'))['speech']
    assert 'Reason unknown. Task ID ending unknown.' in speech
    silent = dict(alert_id='b', kind='worker_silent', details={'worker': "Worker 'lab' (takes every task)"})
    assert GatewayAlertSource._card(silent)['speech'] == "Bridge, worker lab stopped checking in."


def test_a_card_about_a_request_names_it_so_a_repair_can_be_joined_to_its_owner():
    alert = {'alert_id': 'al_1', 'kind': 'request_stalled', 'problem': 'p', 'details': {'request_id': 'rq_abc123'}}
    assert GatewayAlertSource._card(alert)['request_id'] == 'rq_abc123'
    assert 'request_id' not in GatewayAlertSource._card({**alert, 'details': {}})


def _failed(**details):
    alert = dict(alert_id='a', kind='task_failed', task_id='t_1234567890abcdef',
                 details=dict(dict(operation='inspect', agent='codex', machine='lab'), **details))
    return GatewayAlertSource._card(alert)['speech']


def test_the_words_of_an_error_are_never_spoken():
    for error in ('password=FAKE-ONE for the database', 'sk-FAKEFAKEFAKE was refused', 'dear Ann, about the loan',
                  'https://user:FAKE-ONE@example.test/ failed', 'timed out with password=FAKE-ONE'):
        speech = _failed(error=error)
        assert not any(word in speech for word in ('FAKE', 'Ann', 'loan', 'user', 'password'))
    assert 'Reason see the dashboard.' in _failed(error='dear Ann, about the loan')
    assert 'Reason timed out.' in _failed(error='timed out with password=FAKE-ONE')


def test_a_private_agents_failure_gives_no_title_and_no_reason():
    speech = _failed(agent='yolanda', operation='send', task_name='Letter to Ann', request_title='The loan',
                     error='timed out writing to Ann')
    assert speech == 'Bridge, send failed. Agent yolanda, host lab. Reason withheld. Task ID ending abcdef.'


def test_titles_are_never_spoken_and_neither_is_a_name_shaped_like_a_key():
    for title in ('password FAKEhunter2', 'Reply to Ann about her diagnosis', 'Tidy the notes'):
        assert _failed(task_name=title, request_title=title).startswith('Bridge, inspect failed.')
    assert _failed(operation='sk-FAKEabc123', agent='').startswith('Bridge, a task failed. Agent unknown')
    assert 'withheld' in _failed(agent='Yolanda', error='timed out')
    assert 'host SQMC worker.' in _failed(machine='SQMC worker')
    odd = dict(alert_id='b', kind='worker_silent', details={'worker': "Worker 'sk-FAKEabc123'"})
    assert GatewayAlertSource._card(odd)['speech'] == 'Bridge, a worker stopped checking in.'


def test_names_ids_and_odd_kinds():
    silent = dict(alert_id='b', kind='worker_silent', details={'worker': "Worker 'adw-n8n-bridge' (one lane)"})
    assert GatewayAlertSource._card(silent)['speech'] == "Bridge, worker adw-n8n-bridge stopped checking in."
    long = dict(alert_id='c', kind='task_failed', details={'adw_id': 'x' * 50_000})
    assert len(GatewayAlertSource._card(long)['spoken']) < 200
    assert GatewayAlertSource._card(dict(alert_id='d', kind=['task_failed']))['speech']
    refused = dict(alert_id='e', kind='task_rejected', details=dict(operation='inspect', error='refused by the worker: no'))
    assert GatewayAlertSource._card(refused)['speech'].count('refused') == 1


def _task_card(problem, **details):
    return GatewayAlertSource._card(dict(alert_id='a', kind='task_failed', task_id='t_1234567890abcdef', problem=problem,
                                         recommended_action='Tell EG.', details=details))


def test_a_private_agents_words_are_on_neither_card_nor_prompt():
    for agent in ('yolanda', 'Yolanda', 'Dad Email'):
        card = _task_card('send failed: dear Ann, about the loan', agent=agent, error='dear Ann')
        assert 'Ann' not in str(card)
        assert 'get_agent_task_result (t_1234567890abcdef)' in card['spoken']


def test_a_request_waiting_on_private_work_is_withheld_too():
    for details, problem in (({'responsible': 'Yolanda'}, 'Letter to Ann is stuck'),
                             ({'responsible': 'EG'}, 'Letter to Ann is blocked: x (waiting on yolanda); no progress')):
        card = GatewayAlertSource._card(dict(alert_id='a', kind='request_blocked', problem=problem,
                                             recommended_action='Clear the blocker: Ann',
                                             details={'request_id': 'rq_1', **details}))
        assert 'Ann' not in str(card) and 'request_status (rq_1)' in card['spoken']


def test_credentials_are_withheld_and_the_card_still_says_where_to_read_it():
    for secret in ('https://user:FAKE1x@host/ refused', 'the password is FAKE1x', 'token=FAKE1x', 'pull https://FAKE1x7890abcdefgh@host/'):
        card = _task_card(f'inspect failed: {secret}', agent='codex')
        assert 'FAKE1x' not in str(card)
        assert 'get_agent_task_result (t_1234567890abcdef)' in card['spoken'] and 'Tell EG.' in card['spoken']
        assert 'prompt_text' not in card


def test_work_nobody_is_named_for_reaches_the_card_but_not_the_prompt():
    card = _task_card('send failed: dear Ann')
    assert 'dear Ann' in card['spoken']
    assert 'Ann' not in card['prompt_text'] and 't_1234567890abcdef' in card['prompt_text']
    silent = GatewayAlertSource._card(dict(alert_id='b', kind='worker_silent', problem='Worker lab is silent', details={}))
    assert 'prompt_text' not in silent                             # the Bridge's own trouble is nobody's work


def test_an_id_shaped_like_text_is_left_off():
    assert 'dear' not in str(_task_card('x', agent='codex', adw_id='dear Ann'))


@pytest.mark.parametrize('owner', ['the dad-email worker (task t_0123456789ab, running)', 'the notes agent (handoff in new)',
                                   'Cashy on R46', 'Dad\u2019s Email'])
def test_no_words_of_a_request_held_by_private_work_leave_by_any_door(owner):
    for responsible, waiting in ((owner, ''), ('EG', f' (waiting on {owner})')):
        card = GatewayAlertSource._card(dict(
            alert_id='a', kind='request_blocked', recommended_action='Clear the blocker: dear Ann',
            problem=f'Request rq_1 "Letter to Ann" is blocked: dear Ann{waiting}; no progress for 3 min.',
            details={'request_id': 'rq_1', 'responsible': responsible, 'spoken': 'Letter to Ann blocked.'}))
        assert 'Ann' not in str(card)              # card, notification and prompt text, title and speech
        assert 'request_status (rq_1)' in card['spoken']


def test_a_display_name_is_private_in_speech_too():
    assert 'Reason withheld' in _failed(agent="Dad's Email", error='timed out')


def test_the_bridges_own_trouble_is_shown_even_without_a_registry(tmp_path, monkeypatch):
    from monitoring import request_privacy
    monkeypatch.setattr(request_privacy, 'REGISTRY', tmp_path / 'none.json')
    card = GatewayAlertSource._card(dict(alert_id='b', kind='worker_silent', problem='Worker lab is silent', details={}))
    assert card['spoken'] == 'Worker lab is silent' and 'prompt_text' not in card
    assert 'boom' not in str(_task_card('boom', agent='codex'))


RQ = 'rq_0123456789abcdef01234567'
BLOCKER = 'Send the letter: task t_0123456789abcdef01234567 failed: dear Ann, about the loan'
MISSING = object()


def _open_request(agent='codex', children=(), **changes):
    return {'request_id': RQ, 'owner_ref': 'mine', 'phase': 'blocked', 'responsible': 'oauth: ChatGPT', 'blocked_on': BLOCKER,
            'deliverables': [{'key': 'd1', 'agent': 'codex', 'status': 'met'}, {'key': 'd2', 'agent': agent, 'status': 'failed'}],
            'child_tasks': [{'task_id': 't_1', 'agent': a} for a in children], **changes}


def _blocked_card(tmp_path, monkeypatch, requests, kind='request_blocked'):
    """Through alerts(), as the gateway sends it: the alert names only the client as responsible."""
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'mine')
    payload = {'alerts': [{'alert_id': 'al_1', 'kind': kind, 'owner_ref': 'mine', 'severity': 'urgent',
                           'problem': f'Request {RQ} "Letters" is blocked: {BLOCKER}; no progress for 3 min.',
                           'recommended_action': f'Clear the blocker: {BLOCKER}',
                           'details': {'request_id': RQ, 'responsible': 'oauth: ChatGPT', 'phase': 'blocked', 'pending': [BLOCKER]}}]}
    if requests is not MISSING:
        payload['requests'] = requests
    out = _source(tmp_path).alerts(opener=lambda request, timeout=None: _Response(json.dumps(payload).encode()))
    assert out['ok'] and len(out['alerts']) == 1            # whatever is withheld, the alert is there
    return out['alerts'][0]


def _assert_withheld(card):
    assert 'Ann' not in str(card) and 'loan' not in str(card)
    assert f'request_status ({RQ})' in card['spoken'] and card['request_id'] == RQ
    assert card['speech'] == 'Request 012345 is blocked.'


@pytest.mark.parametrize('request_row', [
    _open_request('yolanda'), _open_request('dad-email'), _open_request(children=['codex', 'notes']),
    _open_request(blocked_owner='Cashy on R46'), _open_request(responsible='the dad-email worker (task t_1, running)')])
def test_a_private_steps_error_never_leaves_inside_its_requests_blocker(tmp_path, monkeypatch, request_row):
    _assert_withheld(_blocked_card(tmp_path, monkeypatch, {'open': [request_row]}))


@pytest.mark.parametrize('requests', [
    MISSING, None, 5, {}, {'open': None}, {'open': 'x'}, {'open': []}, {'open': [7]},
    {'open': [_open_request(request_id='rq_other')]}, {'open': [], 'recently_closed': [_open_request()]},
    {'open': [_open_request(deliverables=None)]}, {'open': [_open_request(child_tasks=5)]},
    {'open': [_open_request(deliverables=['x'])]}, {'open': [_open_request(deliverables=[{'key': 'd1'}])]}])
def test_a_blocker_is_withheld_when_the_bridge_does_not_say_whose_work_it_is(tmp_path, monkeypatch, requests):
    _assert_withheld(_blocked_card(tmp_path, monkeypatch, requests))


def test_an_ordinary_request_keeps_its_blocker_and_its_next_step(tmp_path, monkeypatch):
    for kind in ('request_blocked', 'request_stalled'):
        card = _blocked_card(tmp_path, monkeypatch, {'open': [_open_request(children=['codex', 'claude-sonnet'])]}, kind)
        assert BLOCKER in card['spoken'] and f'Clear the blocker: {BLOCKER}' in card['spoken']
        assert 'prompt_text' not in card


def test_another_accounts_alert_still_says_who_can_read_it(tmp_path, monkeypatch):
    card = _blocked_card(tmp_path, monkeypatch, {'open': [_open_request('yolanda')]})
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'else')
    from monitoring import request_privacy
    foreign = GatewayAlertSource._card(request_privacy.shield_alert(
        {'alert_id': 'a', 'kind': 'request_blocked', 'owner_ref': 'mine', 'problem': BLOCKER, 'details': {'request_id': RQ}}))
    assert 'Ann' not in str(foreign) and 'Its own account can read it.' in foreign['spoken'] and card


def test_a_computer_is_called_by_its_everyday_name():
    for reported, spoken in {'wsl-desktop-2obsqmc': 'SQMC', 'wsl-desktop-2obsqmc-express': 'SQMC', 'bati-machine': 'BATI',
                             'wsl-rosemary46': "Mom's computer", 'wsl-dadscomputer-machine': "Dad's computer"}.items():
        assert f'host {spoken}.' in _failed(machine=reported)
        silent = {'alert_id': 'al_1', 'kind': 'worker_silent', 'details': {'worker': f"Worker '{reported}'"}}
        assert GatewayAlertSource._card(silent)['speech'] == f'Bridge, the worker on {spoken} stopped checking in.'
    assert 'host sqmcx.' in _failed(machine='sqmcx')


def test_two_common_failures_are_said_plainly():
    assert 'Reason ran out of turns before finishing.' in _failed(error='claude stopped with error_max_turns: no answer')
    assert 'Reason the sender is not approved.' in _failed(error='refused by the worker: gateway sender is not approved')
