"""One Bridge /alerts read serves every dashboard part, and a struggling Bridge is asked less, not more."""
import io
import json
import urllib.error

import pytest

from gateway_alerts import GatewayAlertSource
from monitoring.agent_progress_sources import GatewayReader
from monitoring.bridge_alerts_reply import KEEP_SECONDS, SharedReply


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def _shared():
    clock = Clock()
    return clock, SharedReply(clock=clock, spread=lambda: 0.0)


def test_cards_worker_activity_and_agent_progress_share_one_read(tmp_path):
    for name in ('worker_token', 'c'):
        (tmp_path / name).write_text('x')
    clock, reply = _shared()
    asked = []

    def opener(request, timeout=None):
        asked.append(request.get_method())
        return io.BytesIO(json.dumps({'alerts': [], 'workers': [{'worker': 'w'}], 'requests': {'open': []}}).encode())

    source = GatewayAlertSource('https://gw', tmp_path / 'worker_token', tmp_path / 'c', reply)
    reader = GatewayReader('https://gw', tmp_path, opener, reply)
    assert source.alerts(opener=opener)['ok'] and source.supervision(opener=opener)['available']
    assert reader.get('/alerts', 'worker_token')['workers'] == [{'worker': 'w'}]
    assert asked == ['GET']
    clock.now += KEEP_SECONDS
    source.alerts(opener=opener)
    assert asked == ['GET', 'GET']
    source.acknowledge_alerts(['al_1'], opener=opener)
    source.alerts(opener=opener)
    assert asked == ['GET', 'GET', 'POST', 'GET'], 'an acknowledged alert is read afresh'


def test_each_failure_waits_longer_and_is_still_reported():
    clock, reply = _shared()
    tries = []

    def fail():
        tries.append(clock.now)
        raise urllib.error.URLError('timed out')

    for _ in range(240):
        with pytest.raises(urllib.error.URLError):
            reply.get(fail)
        reply.forget()   # an acknowledgement does not cut the wait short
        clock.now += 1
    assert [b - a for a, b in zip(tries, tries[1:])] == [15, 30, 60, 60, 60]
    clock.now += 60
    assert reply.get(lambda: 'back') == 'back'
    clock.now += KEEP_SECONDS
    with pytest.raises(urllib.error.URLError):
        reply.get(fail)
    clock.now += 15
    assert reply.get(lambda: 'again') == 'again', 'one good read starts the waits over'


def test_a_missing_token_is_looked_for_again_at_once():
    _, reply = _shared()
    with pytest.raises(FileNotFoundError):
        reply.get(lambda: (_ for _ in ()).throw(FileNotFoundError('token')))
    assert reply.get(lambda: 1) == 1


def test_the_supervisor_loop_reads_afresh_but_waits_after_a_failure(tmp_path, monkeypatch):
    from monitoring import adw_supervisor
    (tmp_path / 't').write_text('x')
    asked, up = [], [True]

    def urlopen(request, timeout=None):
        asked.append(request.full_url)
        if not up[0]:
            raise urllib.error.URLError('timed out')
        return io.BytesIO(b'{}')

    monkeypatch.setattr(adw_supervisor.urllib.request, 'urlopen', urlopen)
    read = adw_supervisor.gateway_json('https://gw', '/monitor/watch', tmp_path / 't')
    assert read() == {} and read() == {} and len(asked) == 2
    up[0] = False
    for _ in range(3):
        with pytest.raises(urllib.error.URLError):
            read()
    assert len(asked) == 3
