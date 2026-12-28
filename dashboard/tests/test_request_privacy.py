"""Another account's requests keep their counts and lose their words, before they leave the server."""
import io
import json

import gateway_alerts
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
    for row in (request(agent='dad-email'), request(responsible='yolanda'), request(blocked_owner='notes')):
        assert SECRET not in json.dumps(privacy.for_agent_progress(row))
        assert privacy.for_dashboard(row)['title'] == SECRET


def test_the_owner_list_can_be_configured(monkeypatch):
    monkeypatch.setenv('BRIDGE_OWN_OWNER_REFS', 'abc, def')
    assert privacy.is_own(request('def')) and not privacy.is_own(request(EG))


def alert(kind='request_blocked', problem='p', **details):
    return {'kind': kind, 'problem': f'{SECRET} {problem}', 'recommended_action': SECRET, 'details': details}


def test_alerts_keep_their_words_only_for_egs_requests():
    def hidden(value):
        return SECRET not in json.dumps(privacy.shield_alert(value, {OWN_ID}))
    assert not hidden(alert(request_id=OWN_ID))
    assert hidden(alert(request_id=DAD_ID))
    assert hidden(alert(request_id=OWN_ID, problem=f'see {DAD_ID}'))
    assert hidden(alert())                                      # a request alert that names none
    assert hidden(alert(kind='task_failed', problem=DAD_ID))
    assert not hidden(alert(kind='request_watch_error'))
    assert not hidden({'kind': 'task_failed', 'problem': SECRET, 'details': None})


def test_the_reader_behind_agent_progress_never_holds_foreign_words():
    class Reader:
        def get(self, path, token):
            return {'requests': [request(DAD), request(agent='dad-notes')], 'next_cursor': ''}
    assert SECRET not in json.dumps(sources.GATEWAY_SOURCES['requests'][1](Reader()))


def test_the_alert_strip_and_supervision_are_shielded(tmp_path):
    payload = {'alerts': [{'alert_id': 'al_1', 'severity': 'warning', **alert(request_id=DAD_ID)},
                          {'alert_id': 'al_2', 'severity': 'warning', **alert(request_id=OWN_ID)}],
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
