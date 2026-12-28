"""Agents with no check-in: each status has evidence, or stays unknown."""
import http.client
import threading

import pytest

from monitoring import agent_availability as av
from monitoring import agent_progress as ap

ROOT_SCRIPT = 'adws/adw_x.py'


@pytest.fixture
def root(tmp_path):
    (tmp_path / 'adws').mkdir()
    (tmp_path / ROOT_SCRIPT).write_text('')
    return tmp_path


def check(root, card, health=lambda url: {'ok': True}, claude='/bin/claude'):
    rules = [av.ReservedForDad(), av.OwnService(health), av.StartedOnDemand(root, lambda: claude)]
    return av.AvailabilityChecker(rules)([{'name': 'x', **card}]).get('x')


def refuse(url):
    raise OSError('refused')


def test_a_service_is_ready_only_when_it_says_so(root):
    card = {'runtime': 'sidecar', 'settings': {'url': 'http://127.0.0.1:1'}}
    assert check(root, card).status == 'ready'
    assert check(root, card, refuse).status == 'offline'
    assert check(root, card, lambda url: {}).status == 'offline'
    waiting = check(root, card, lambda url: {'ok': True, 'state': 'awaiting_user_login'})
    assert waiting.status == 'ready' and 'sign in' in waiting.why


def test_on_demand_agents_need_their_program(root):
    assert check(root, {'runtime': 'claude_sdk'}).status == 'ready'
    assert check(root, {'runtime': 'claude_sdk'}, claude=None).status == 'offline'
    limited = check(root, {'runtime': 'adw', 'settings': {'script': ROOT_SCRIPT}, 'accepts_from': ['toyota']})
    assert limited.status == 'ready' and 'only from toyota' in limited.why
    assert check(root, {'runtime': 'mechanic'}).status == 'offline'


def test_dads_agents_are_reserved_and_never_contacted(root):
    def never(url):
        raise AssertionError('contacted')
    card = {'runtime': 'sidecar', 'settings': {'url': 'http://x'}, 'accepts_from': [av.DAD]}
    assert check(root, card, never).status == 'restricted'


def test_an_agent_no_rule_knows_stays_unknown(root):
    assert check(root, {'runtime': 'something-new'}) is None


def test_checks_are_reused_for_a_while(root):
    now, calls = [0.0], []
    checker = av.AvailabilityChecker([av.OwnService(lambda url: calls.append(url) or {'ok': True})], lambda: now[0])
    for now[0] in (0, 29, 31):
        checker([{'name': 'cashy'}])
    assert len(calls) == 2


def test_the_board_shows_ready_and_reserved_without_claiming_idle():
    def src(value):
        return {'value': value, 'fetched_at': 1.0, 'stale': False, 'error': ''}
    board = ap.build_board(ap.Inputs(
        agents=src([]), queue=src({'tasks': [], 'complete': True}), workers=src([]),
        requests=src({'rows': [], 'complete': True}), alerts=src({'open': 0}), failures=src([]), ledger=[],
        local_agents=[{'name': n, 'runtime': 'sidecar'} for n in ('toyota', 'shiori', 'odd')],
        availability={'toyota': av.Availability('ready', 'answers'),
                      'shiori': av.Availability('restricted', 'reserved')}), 1.0)
    assert {c['name']: c['status'] for c in board['agents']} == {
        'toyota': 'ready', 'shiori': 'restricted', 'odd': 'unknown'}
    summary = board['summary']
    assert (summary['ready'], summary['restricted'], summary['offline_or_unknown']) == (1, 1, 1)


def test_a_service_that_talks_nonsense_is_offline(root):
    def garbled(url):
        raise http.client.BadStatusLine('x')
    assert check(root, {'settings': {'url': 'http://127.0.0.1:1'}}, garbled).status == 'offline'


def test_services_are_asked_at_the_same_time():
    together = threading.Barrier(4, timeout=5)

    def health(url):
        together.wait()
        return {'ok': True}
    cards = [{'name': f's{n}', 'settings': {'url': f'http://x{n}'}} for n in range(4)]
    assert len(av.AvailabilityChecker([av.OwnService(health)])(cards)) == 4
