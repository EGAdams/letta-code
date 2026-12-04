"""End-to-end proof that "Execute agent" really reaches the Bridge REST task
queue, not just that remediation_dispatch.py and remediation_runner.py pass
their own unit tests in isolation (test_remediation_dispatch.py,
test_remediation_runner.py mock at the module boundary; the route tests in
test_http_app_routes.py mock remediation_dispatch itself).

This drives a real socket (http_app_harness.start_server) through the real
route ladder (http_app/post_routes.py, http_app/get_routes.py), the real
RemediationDispatchService.from_environment(), and the real
BridgeRestRemediationRunner. The only thing faked is
remediation_runner.urllib.request.urlopen -- the actual HTTPS call to
bridge.americansjewelry.com, which is the one boundary nothing in a test run
can cross for real. Nothing here claims a dispatch succeeded by mocking
remediation_dispatch/remediation_runner themselves.
"""
import json

import pytest

import remediation_runner as rr
from monitoring import model_registry
from tests.http_app_harness import DashboardClient, start_server

TASK_ID = 't_' + 'ab12cd' * 4


@pytest.fixture(scope='module')
def live():
    httpd, thread, port = start_server()
    yield DashboardClient(port)
    httpd.shutdown()
    httpd.server_close()


class _FakeBridgeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def read(self):
        return self._body


#: RemediationDispatchService.registry_path defaults to model_registry.CONFIG_PATH
#: bound once at remediation_dispatch's import time, so monkeypatching CONFIG_PATH
#: afterwards is invisible to from_environment() -- model_registry.registry() itself
#: is looked up fresh on every call, so stubbing the function is what actually
#: reaches the route.
def _fake_registry(*_args, **_kwargs):
    return [{'id': 'claude-sonnet', 'label': 'Claude Sonnet', 'task_capabilities': ['diagnose', 'write'],
             'can_write': True, 'cost_tier': 'low', 'dispatch_strategy': 'primary', 'available': False,
             'status': 'configured', 'configured': True, 'verification': 'runtime-unverified',
             'detail': 'test fixture', 'checked_at': 0.0}]


@pytest.fixture
def bridge_env(monkeypatch, tmp_path):
    """Isolates the route -> dispatch -> runner chain from this host's real
    Bridge token and model registry, and from any other test's ledger file,
    without faking anything the dispatch/runner code itself decides."""
    token_path = tmp_path / 'client_token'
    token_path.write_text('bridge-secret-token-for-integration-test')
    monkeypatch.delenv('REMEDIATION_ADW_SCRIPT', raising=False)
    monkeypatch.setattr(rr, 'BRIDGE_TOKEN_PATH', token_path)
    monkeypatch.setenv('REMEDIATION_DISPATCH_STATE_PATH', str(tmp_path / 'dispatch_state.json'))
    monkeypatch.setattr(model_registry, 'registry', _fake_registry)
    return token_path


class TestExecuteAgentReachesTheRealBridgeQueue:
    def test_dispatch_route_posts_to_the_bridge_and_returns_the_real_task(
            self, live, bridge_env, monkeypatch):
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append({'url': request.full_url, 'method': request.get_method(),
                          'body': json.loads(request.data), 'auth': request.get_header('Authorization')})
            return _FakeBridgeResponse({'task_id': TASK_ID, 'state': 'queued'})

        monkeypatch.setattr(rr.urllib.request, 'urlopen', fake_urlopen)

        resp = live.post('/api/alert-remediation/dispatch', {
            'alert_key': 'integration:alert-1', 'model_id': 'claude-sonnet',
            'prompt': 'diagnose and fix the failed task', 'title': 'T', 'agent': 'sydney',
        })

        assert resp.status == 200
        assert resp.json == {'ok': True, 'already_submitted': False, 'status': 'queued',
                              'task_id': TASK_ID, 'model_id': 'claude-sonnet', 'run_id': None}
        assert len(calls) == 1
        assert calls[0]['url'] == f'{rr.BRIDGE_BASE_URL}/tasks'
        assert calls[0]['method'] == 'POST'
        assert calls[0]['auth'] == 'Bearer bridge-secret-token-for-integration-test'
        # Sonnet, the fixed workspace and "implement", not caller-chosen escalation.
        assert calls[0]['body']['agent'] == 'claude-sonnet'
        assert calls[0]['body']['workspace'] == rr.BRIDGE_WORKSPACE
        assert calls[0]['body']['operation'] == rr.BRIDGE_OPERATION
        assert calls[0]['body']['idempotency_key'] == 'integration:alert-1'

    def test_a_second_dispatch_for_the_same_alert_key_never_submits_again(
            self, live, bridge_env, monkeypatch):
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request.get_method())
            return _FakeBridgeResponse({'task_id': TASK_ID, 'state': 'queued'})

        monkeypatch.setattr(rr.urllib.request, 'urlopen', fake_urlopen)

        body = {'alert_key': 'integration:alert-2', 'model_id': 'claude-sonnet', 'prompt': 'fix it'}
        first = live.post('/api/alert-remediation/dispatch', body)
        second = live.post('/api/alert-remediation/dispatch', body)

        assert first.json['ok'] is True and first.json['already_submitted'] is False
        assert second.json == {'ok': True, 'already_submitted': True, 'status': 'queued',
                                'task_id': TASK_ID, 'model_id': 'claude-sonnet', 'run_id': None}
        assert calls == ['POST', 'GET']  # submitted once; the second click only reads how it ended

    def test_status_route_polls_the_real_bridge_for_the_dispatched_task(
            self, live, bridge_env, monkeypatch):
        posts = []
        gets = []

        def fake_urlopen(request, timeout=None):
            if request.get_method() == 'POST':
                posts.append(1)
                return _FakeBridgeResponse({'task_id': TASK_ID, 'state': 'queued'})
            gets.append(request.full_url)
            if request.full_url.endswith(f'/tasks/{TASK_ID}'):
                return _FakeBridgeResponse({'task_id': TASK_ID, 'state': 'succeeded'})
            return _FakeBridgeResponse({'task_id': TASK_ID, 'state': 'succeeded', 'ready': True,
                                        'ok': True, 'summary': 'remediation applied'})

        monkeypatch.setattr(rr.urllib.request, 'urlopen', fake_urlopen)

        dispatch_resp = live.post('/api/alert-remediation/dispatch', {
            'alert_key': 'integration:alert-3', 'model_id': 'claude-sonnet', 'prompt': 'fix it'})
        assert dispatch_resp.json['task_id'] == TASK_ID

        status_resp = live.get('/api/alert-remediation/status?alert_key=integration%3Aalert-3')
        assert status_resp.status == 200
        assert status_resp.json == {'ok': True, 'task_id': TASK_ID, 'state': 'succeeded',
                                     'terminal': True, 'succeeded': True,
                                     'summary': 'remediation applied', 'detail': ''}
        assert len(posts) == 1
        assert gets  # the status route really asked the Bridge, not the ledger alone

    def test_dispatch_route_refuses_a_model_outside_the_registry_without_calling_the_bridge(
            self, live, bridge_env, monkeypatch):
        calls = []
        monkeypatch.setattr(rr.urllib.request, 'urlopen', lambda *a, **k: calls.append(1) or None)

        resp = live.post('/api/alert-remediation/dispatch', {
            'alert_key': 'integration:alert-4', 'model_id': 'claude-opus', 'prompt': 'fix it',
        })
        assert resp.status == 200
        assert resp.json['ok'] is False
        assert resp.json['error'] == 'unknown_model'
        assert calls == []  # policy rejects it before the runner ever touches the Bridge

    def test_dispatch_falls_back_to_unwired_without_a_bridge_token_and_never_claims_success(
            self, live, tmp_path, monkeypatch):
        monkeypatch.delenv('REMEDIATION_ADW_SCRIPT', raising=False)
        monkeypatch.setattr(rr, 'BRIDGE_TOKEN_PATH', tmp_path / 'no_token_on_this_host')
        monkeypatch.setenv('REMEDIATION_DISPATCH_STATE_PATH', str(tmp_path / 'state2.json'))
        monkeypatch.setattr(model_registry, 'registry', _fake_registry)

        resp = live.post('/api/alert-remediation/dispatch', {
            'alert_key': 'integration:alert-5', 'model_id': 'claude-sonnet', 'prompt': 'fix it'})
        assert resp.status == 200
        assert resp.json['ok'] is False
        assert resp.json['error'] == 'dispatch_unsupported'
