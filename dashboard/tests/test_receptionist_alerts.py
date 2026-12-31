"""Failure alerts from Toyota's and Sydney's sidecars reach the dashboard."""
import io
import json
import urllib.error

import pytest
import receptionist_alerts
from receptionist_sidecar import ReceptionistAlertAckRequest, SidecarBridge


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener(payload, seen):
    def opener(request, timeout=None):
        seen.append(request if isinstance(request, str) else (request.full_url, request.data))
        return _Response(json.dumps(payload).encode())
    return opener


def _down(request, timeout=None):
    raise urllib.error.URLError('connection refused')


def _bridge(name='Sydney'):
    return SidecarBridge(name, 'http://127.0.0.1:8769', 'sydney-receptionist', 'X', 60)


def test_alerts_reads_the_sidecar():
    seen = []
    out = _bridge().alerts(opener=_opener({'ok': True, 'alerts': [{'id': 'a1', 'spoken': 'x'}]}, seen))
    assert seen == ['http://127.0.0.1:8769/alerts']
    assert out['ok'] and out['reachable'] and out['alerts'][0]['id'] == 'a1'


def test_alerts_from_a_down_sidecar_never_raise():
    out = _bridge().alerts(opener=_down)
    assert out == {'ok': False, 'reachable': False, 'alerts': [], 'error': 'connection refused'}


def test_acknowledge_posts_the_ids():
    seen = []
    out = _bridge().acknowledge_alerts(['a1'], opener=_opener({'ok': True, 'acknowledged': 1}, seen))
    assert seen == [('http://127.0.0.1:8769/alerts/ack', b'{"ids": ["a1"]}')]
    assert out == {'ok': True, 'acknowledged': 1}


class _Fake:
    def __init__(self, name, state):
        self.name, self._state, self.acked = name, state, []

    def alerts(self):
        return self._state

    def acknowledge_alerts(self, ids):
        self.acked.append(ids)
        return {'ok': True, 'acknowledged': len(ids or [])}


def test_collect_tags_alerts_and_reports_unreadable_boards_but_not_down_ones():
    bridges = {
        'toyota': _Fake('Toyota', {'ok': False, 'reachable': False, 'alerts': [], 'error': 'down'}),
        'sydney': _Fake('Sydney', {'ok': True, 'alerts': [{'id': 'a1', 'spoken': 'plan failed'}]}),
        'other': _Fake('Other', {'ok': False, 'reachable': True, 'alerts': [], 'error': 'PermissionError'}),
    }
    out = receptionist_alerts.collect(bridges)
    assert out['alerts'] == [{'id': 'a1', 'spoken': 'plan failed', 'agent': 'sydney', 'name': 'Sydney'}]
    assert out['errors'] == [{'agent': 'other', 'name': 'Other', 'error': 'PermissionError'}]


def test_acknowledge_goes_to_the_named_receptionist():
    sydney = _Fake('Sydney', {'ok': True, 'alerts': []})
    out = receptionist_alerts.acknowledge(
        ReceptionistAlertAckRequest(agent='sydney', ids=['a1']), {'sydney': sydney})
    assert out['acknowledged'] == 1 and sydney.acked == [['a1']]


def test_default_sources_are_the_three_sidecars():
    assert sorted(receptionist_alerts.sources()) == [
        'adw_tasks', 'bridge', 'cashy', 'factory', 'liz', 'sydney', 'toyota', 'yolanda']


class _Holds:
    def cleared(self, alert_keys):
        self.over = alert_keys

    def __init__(self, reasons):
        self.reasons, self.asked = reasons, None

    def holds(self, texts, request_ids=None):
        self.asked = texts
        return {k: v for k, v in self.reasons.items() if k in texts}


def test_collect_says_which_alerts_need_their_owner_and_keeps_them_listed():
    bridges = {
        'adw_tasks': _Fake('ADW', {'ok': True, 'alerts': [
            {'id': 'x1', 'task_id': 't_1', 'spoken': 's', 'diagnostics': 'why'},
            {'id': 'x2', 'task_id': 't_2', 'spoken': 'done', 'kind': 'task_completed'}]}),
        'sydney': _Fake('Sydney', {'ok': True, 'alerts': [{'id': 'a1', 'spoken': 'plan failed'}]}),
        'bridge': _Fake('Bridge', {'ok': False, 'reachable': True, 'alerts': [], 'error': 'timed out'}),
    }
    holds = _Holds({'task:t_1': 'a repair', 'task:t_2': 'never asked', 'bridge:unreadable': 'network'})
    out = receptionist_alerts.collect(bridges, holds)
    assert holds.asked == {'task:t_1': 'why', 'sydney:a1': 'plan failed', 'bridge:unreadable': 'timed out'}
    assert [a.get('needs_owner') for a in out['alerts']] == ['a repair', None, None]
    assert out['errors'][0]['needs_owner'] == 'network'
    assert holds.over == ['adw_tasks:unreadable', 'sydney:unreadable']      # read fine, unlike the bridge


@pytest.mark.parametrize('recipient', [
    'the statement specialist', "Codex on Dad's computer", 'Cashy on Dad\u2019s computer', 'Shiori, Dad\u2019s librarian',
    "Dad's Email", "Dad's authenticated email route"])
def test_a_private_agents_display_name_withholds_its_words(recipient):
    alert = {'id': 'a', 'task_id': 't_1', 'recipient': recipient, 'error': 'dear Ann', 'diagnostics': 'dear Ann',
             'spoken': 'Task failed.', 'speech': 'Task failed.'}
    out = receptionist_alerts.collect({'toyota': _Fake('Toyota', {'ok': True, 'alerts': [alert]})})
    assert 'Ann' not in str(out)


def test_alerts_still_show_when_the_repair_record_breaks():
    class Broken(_Holds):
        def holds(self, texts, request_ids=None):
            raise TypeError('boom')
    out = receptionist_alerts.collect({
        'sydney': _Fake('Sydney', {'ok': True, 'alerts': [{'id': 'a1', 'spoken': 'plan failed'}]}),
        'toyota': _Fake('Toyota', {'ok': False, 'reachable': True, 'alerts': [], 'error': 'PermissionError'})}, Broken({}))
    assert out['alerts'][0]['spoken'] == 'plan failed' and out['errors']
    assert out['alerts'][0]['needs_owner'] and out['errors'][0]['needs_owner']


def test_a_receptionists_alert_withholds_a_private_recipients_error_and_credentials():
    def one(recipient, error):
        alert = {'id': 'a', 'task_id': 't_1', 'recipient': recipient, 'error': error, 'diagnostics': error,
                 'spoken': 'Task failed.', 'speech': 'Task failed.'}
        return receptionist_alerts.collect({'toyota': _Fake('Toyota', {'ok': True, 'alerts': [alert]})})['alerts'][0]
    assert 'Ann' not in str(one('Yolanda', 'dear Ann')) and 't_1' in one('Yolanda', 'dear Ann')['diagnostics']
    assert 'zz9' not in str(one('sonnet', 'https://me:zz9@host failed'))
    assert one('sonnet', 'boom')['diagnostics'] == 'boom'
    assert one('sonnet', 'boom')['speech'] == 'Task failed.'


def test_collect_passes_the_request_an_alert_is_about():
    class Asked(_Holds):
        def holds(self, texts, request_ids=None):
            self.request_ids = request_ids
            return {}
    asked = Asked({})
    receptionist_alerts.collect({'bridge': _Fake('B', {'ok': True, 'alerts': [
        {'id': 'al_1', 'spoken': 's', 'request_id': 'rq_1'}, {'id': 'al_2', 'spoken': 's'}]})}, asked)
    assert asked.request_ids == {'bridge:al_1': 'rq_1'}


def test_a_bridge_alert_is_for_its_owner_and_keeps_its_words():
    out = receptionist_alerts.collect({
        'bridge': _Fake('Bridge', {'ok': True, 'alerts': [{'id': 'al_1', 'spoken': 'stalled'}]}),
        'sydney': _Fake('Sydney', {'ok': True, 'alerts': [{'id': 'a1', 'spoken': 'plan failed'}]})})
    bridge, sydney = out['alerts']
    assert bridge['needs_owner'] == receptionist_alerts.OWNER_ONLY and bridge['spoken'] == 'stalled'
    assert 'needs_owner' not in sydney
