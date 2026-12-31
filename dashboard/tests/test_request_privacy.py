"""Another account's requests keep their counts and lose their words, before they leave the server."""
import io
import json

import gateway_alerts
import pytest

from monitoring import agent_progress_sources as sources
from monitoring import request_privacy as privacy

EG, DAD = '3f051fd2bf16', 'e51f7109dcc8'
SECRET = 'SECRET words'
OWN_ID, DAD_ID = 'rq_' + 'a' * 24, 'rq_' + 'b' * 24


def request(owner=EG, agent='codex', **changes):
    return {'request_id': OWN_ID, 'owner_ref': owner, 'title': SECRET, 'phase': 'open', 'state': 'blocked',
            'client': SECRET, 'responsible': 'codex', 'blocked_on': SECRET, 'blocked_owner': SECRET,
            'next_action': SECRET, 'progress_note': SECRET, 'outcome': SECRET, 'pending': [SECRET],
            'completion_evidence': [{'note': SECRET}], 'a_field_added_later': SECRET, 'child_task_count': 1,
            'deliverables': [{'key': SECRET, 'label': SECRET, 'agent': agent, 'status': 'met', 'task_id': 't_1'}],
            'child_tasks': [{'task_id': 't_1', 'agent': agent, 'state': 'failed', 'error': SECRET}], **changes}


def test_a_shielded_request_keeps_counts_and_no_words():
    out = privacy.shield(request(DAD))
    assert SECRET not in json.dumps(out)
    assert out['blocked_on'] and out['responsible'] == 'codex' and out['blocked_owner'] == ''
    assert out['deliverables'][0]['key'] == 'd1' and out['deliverables'][0]['status'] == 'met'
    assert out['child_tasks'][0]['state'] == 'failed' and out['private'] is True
    assert privacy.shield(request(DAD, blocked_on=None))['blocked_on'] is None


def test_only_a_known_owner_mark_is_eg():
    for row in (request(DAD), request(None), request('unheard-of'), request('')):
        assert SECRET not in json.dumps(privacy.for_dashboard(row))
    unmarked = request()
    del unmarked['owner_ref']
    assert SECRET not in json.dumps(privacy.for_dashboard(unmarked))
    assert privacy.for_dashboard(request())['title'] == SECRET


def test_agent_progress_also_withholds_egs_requests_with_a_private_agent():
    assert privacy.for_agent_progress(request())['title'] == SECRET
    for row in (request(agent='dad-email'), request(responsible='yolanda'), request(blocked_owner='notes'),
                request(blocked_owner='Cashy on R46'), request(responsible='the dad-email worker (task t_1, running)')):
        assert SECRET not in json.dumps(privacy.for_agent_progress(row))
        assert privacy.for_dashboard(row)['title'] == SECRET


def test_the_owner_list_can_be_configured(monkeypatch):
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'abc, def')
    assert privacy.is_own(request('def')) and not privacy.is_own(request(EG))


def alert(owner=EG, kind='request_blocked', **changes):
    return {'alert_id': 'al_1', 'kind': kind, 'owner_ref': owner, 'severity': 'warning', 'problem': SECRET,
            'recommended_action': SECRET, 'details': {'error': SECRET}, 'a_field_added_later': SECRET, **changes}


def test_alerts_keep_their_words_only_when_the_gateway_says_they_are_egs():
    def hidden(value):
        return SECRET not in json.dumps(privacy.shield_alert(value))
    unmarked = alert(kind='task_failed', task_id='t_1')
    del unmarked['owner_ref']
    for value in (alert(DAD), alert(DAD, 'device_task_failed', task_id='t_1'), alert('', 'task_failed'), unmarked,
                  alert([EG]), alert({'a': EG}), alert('', 'a_kind_added_later'), alert(DAD, 'worker_silent'),
                  alert('', 'worker_silent', task_id='t_1'),
                  alert('', 'request_watch_error', details={'request_id': DAD_ID})):
        assert hidden(value), value
    for value in (alert(), alert(kind='task_failed', task_id='t_1'), alert('', 'worker_silent'),
                  alert('', 'request_watch_error', details=None)):
        assert not hidden(value), value
    kept = privacy.shield_alert(alert(DAD, details={'request_id': DAD_ID, 'human_action': True, 'title': SECRET}))
    assert kept['alert_id'] == 'al_1' and kept['details'] == {'request_id': DAD_ID, 'human_action': True}


def failure(owner=DAD):
    return {'kind': 'task_failed', 'task_id': 't_1', 'owner_ref': owner, 'agent': 'codex', 'error': SECRET,
            'problem': SECRET, 'recommended_action': SECRET, 'client': SECRET, 'workspace': SECRET, 'failed_at': 5}


def test_a_foreign_failure_reaches_neither_page_with_its_words():
    class Reader:
        def get(self, path, token):
            return {'failures': [failure(), failure(None), failure(EG)]}
    foreign, unmarked, own = sources.GATEWAY_SOURCES['failures'][1](Reader())
    assert SECRET not in json.dumps([foreign, unmarked]) and own['error'] == SECRET
    assert (foreign['agent'], foreign['failed_at'], foreign['error']) == ('codex', 5, privacy.WITHHELD)


def test_the_reader_behind_agent_progress_never_holds_foreign_words():
    class Reader:
        def get(self, path, token):
            return {'requests': [request(DAD), request(agent='dad-notes')], 'next_cursor': ''}
    assert SECRET not in json.dumps(sources.GATEWAY_SOURCES['requests'][1](Reader()))


def test_the_alert_strip_and_supervision_are_shielded(tmp_path):
    payload = {'alerts': [alert(DAD, 'device_task_failed', task_id='t_1'), alert(alert_id='al_2', details={'request_id': OWN_ID})],
               'requests': {'open': [request(DAD, request_id=DAD_ID), request(title='EG work', next_action='')],
                            'recently_closed': [request(DAD, request_id=DAD_ID)]}}
    (tmp_path / 'token').write_text('x')
    source = gateway_alerts.GatewayAlertSource('https://gw.example/v1/', tmp_path / 'token', tmp_path / 'token')

    def opener(_request, timeout=None):
        return io.BytesIO(json.dumps(payload).encode())
    foreign, own = source.alerts(opener=opener)['alerts']
    assert SECRET not in json.dumps(foreign) and SECRET in json.dumps(own)
    supervised = source.supervision(opener=opener)
    assert supervised['open'][1]['title'] == 'EG work'
    assert SECRET not in json.dumps([supervised['open'][0], supervised['recently_closed']])


def test_a_malformed_reply_is_survived(tmp_path):
    (tmp_path / 'token').write_text('x')
    source = gateway_alerts.GatewayAlertSource('https://gw.example/v1/', tmp_path / 'token', tmp_path / 'token')
    for payload in ({'alerts': [], 'requests': {'open': 5}}, {'alerts': 5, 'requests': {'open': 'x'}},
                    {'alerts': [alert([1])], 'requests': {'open': [request(['x']), request({'a': 1}), 7]}}):
        def opener(_request, timeout=None, body=payload):
            return io.BytesIO(json.dumps(body).encode())
        source.alerts(opener=opener)
        assert SECRET not in json.dumps(source.supervision(opener=opener))


PRIVATE_NAMES = [
    'the statement specialist', "Codex on Dad's computer", 'Codex on Dad\u2019s computer', 'Cashy on Dad\u2019s computer',
    "Cashy on Dad's computer", 'Shiori, Dad\u2019s librarian', "Shiori, Dad's librarian", "Dad's Email", 'DAD\u2019S EMAIL',
    "Dad's authenticated email route", 'the dad-email worker (task t_0123456789ab, running)',
    'the notes agent (handoff in new)', 'the notes worker (task t_0123456789ab, queued)', 'Cashy on R46', 'dad_email',
    'EG / notes', 'EG and Yolanda', 'EG, once the notes agent has replied', 'the android-photos worker (task t_1, running)', 'the chatgpt-relay agent (handoff in new)']


@pytest.mark.parametrize('name', PRIVATE_NAMES)
def test_every_way_a_private_agent_is_named_is_recognised(name):
    assert privacy.is_private_agent(name)


@pytest.mark.parametrize('name', [
    'EG', 'codex', 'Codex', 'the browser recorder', 'SQMC supervisor maintainer', 'oauth: ChatGPT', 'Notes maintainer',
    'whoever wrote the release notes', 'EG reads the notes and decides', "EG at Dad's computer", 'the codex-writer worker (task t_1, running)',
    'Sheila acceptance team / code reviewer / EG', '', None])
def test_ordinary_owners_are_not_private(name):
    assert not privacy.is_private_agent(name)


@pytest.mark.parametrize('content', [None, '{', '[]', '{}', '{"agents": [1]}', '{"agents": null}'])
def test_everything_is_private_while_the_registry_cannot_be_read(tmp_path, monkeypatch, content):
    path = tmp_path / 'agents.json'
    if content is not None:
        path.write_text(content)
    monkeypatch.setattr(privacy, 'REGISTRY', path)
    assert privacy.is_private_agent('Codex')
