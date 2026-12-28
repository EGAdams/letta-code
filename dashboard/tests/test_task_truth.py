"""The Bridge's queue decides what is open; this machine's old "running" does not."""
import copy
import threading

import pytest

from monitoring import agent_progress_sources, task_truth, worker_activity

NOW = 1_800_000_000.0


def reader(tasks=(), failures=(), complete=True, stale=False, asked=None):
    def read(name):
        if asked is not None:
            asked.append(name)
        value = {'tasks': list(tasks), 'complete': complete} if name == 'queue' else list(failures)
        return {'value': value, 'fetched_at': NOW, 'stale': stale, 'error': ''}
    return read


def row(task_id='t_1', status='running', at=NOW - 3600):
    return {'id': task_id, 'status': status, 'last_update': at, 'current': True, 'queue_age': 5, 'run_duration': 9}


def test_a_row_the_bridge_dropped_is_ended_not_succeeded():
    rows = [row()]
    before = copy.deepcopy(rows)
    [out] = task_truth.reconcile(rows, reader())
    assert out['status'] == 'ended' and 'never recorded' in out['error']
    assert out['run_duration'] is None and out['queue_age'] is None and not out['current']
    assert rows == before


def test_a_failure_the_bridge_lists_is_shown_as_failed_with_its_reason():
    [out] = task_truth.reconcile([row(status='queued')], reader(
        failures=[{'task_id': 't_1', 'error': 'no worker', 'failed_at': NOW - 60}]))
    assert (out['status'], out['error']) == ('failed', 'no worker') and out['completed_at'].startswith('2027-')


def test_a_task_the_bridge_still_holds_takes_its_state():
    [out] = task_truth.reconcile([row(status='queued')], reader([{'task_id': 't_1', 'state': 'running'}]))
    assert out['status'] == 'running' and out['current']


def test_nothing_changes_without_proof():
    recent, local, done = row(at=NOW - 2), row('local-1'), row(status='succeeded')
    undated = row(at=None)
    rows = [recent, local, done, undated]
    assert task_truth.reconcile(rows, reader()) == rows
    assert task_truth.reconcile([row()], reader(complete=False)) == [row()]
    assert task_truth.reconcile([row()], reader(stale=True)) == [row()]


def test_the_bridge_is_not_asked_when_nothing_is_open():
    asked = []
    task_truth.reconcile([row(status='failed')], reader(asked=asked))
    assert asked == []


def test_worker_activity_counts_only_what_the_bridge_still_holds(monkeypatch):
    rows = [row('t_1', 'queued'), row('t_2', 'queued'), row('t_3', 'running')]
    monkeypatch.setattr(worker_activity, '_snapshot', lambda: (rows, None, NOW, False))
    monkeypatch.setattr(worker_activity, '_bridge_source', reader([{'task_id': 't_1', 'state': 'queued'}]))
    out = worker_activity.payload()
    assert out['queue_depth'] == 1
    assert [t['status'] for t in out['tasks']] == ['queued', 'ended', 'ended']


def test_a_dead_gateway_is_not_asked_again_on_every_poll():
    now, calls = [0.0], []

    class Down:
        def get(self, path, token):
            calls.append(path)
            raise OSError('down')
    cache = agent_progress_sources.CachedGatewaySources(Down(), clock=lambda: now[0])
    for now[0] in (0, 5, 10, 14):
        assert cache.read('queue')['stale']
    assert len(calls) == 1
    now[0] = 20
    cache.read('queue')
    assert len(calls) == 2


def test_a_state_that_is_not_open_keeps_its_own_ending():
    rows = [{**row(status=s), 'error': 'original'} for s in ('timed_out', 'refused', 'unknown', 'blocked')]
    assert task_truth.reconcile(rows, reader()) == rows


@pytest.mark.parametrize('later, waits', [(40, False), (3600, True)])
def test_a_slow_read_holds_up_only_a_reader_whose_answer_is_old(later, waits):
    now, started, release = [0.0], threading.Event(), threading.Event()

    class Slow:
        def get(self, path, token):
            if now[0]:
                started.set()
                release.wait(5)
            return {'tasks': [], 'next_cursor': '', 'open': 0, 'workers': []}
    cache = agent_progress_sources.CachedGatewaySources(Slow(), clock=lambda: now[0])
    first = cache.read('alerts')
    now[0] = later
    slow = threading.Thread(target=cache.read, args=('alerts',))
    slow.start()
    assert started.wait(5)
    seen = []
    other = threading.Thread(target=lambda: seen.append(cache.read('alerts')))
    other.start()
    other.join(0.3 if waits else 5)
    assert seen == ([] if waits else [first]), 'an old answer is never passed off as current'
    release.set()
    slow.join(5)
    other.join(5)
    assert seen[0]['fetched_at'] == (later if waits else 0)
    assert cache.read('alerts')['fetched_at'] == later
