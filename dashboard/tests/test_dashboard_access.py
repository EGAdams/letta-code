"""Real HTTP acceptance at the protection proxy, before any route executes."""
import hashlib
import http.client
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from http_app.access_gate import DashboardAccessMixin
from http_app.access_policy import AccessSettings, DashboardAccessPolicy

KEY = 'acceptance-key-with-no-production-value'


def policy():
    return DashboardAccessPolicy(AccessSettings(trusted_peers=['100.80.49.10'],
        token_sha256=hashlib.sha256(KEY.encode()).hexdigest()))


@pytest.mark.parametrize('peer,headers,allowed', [
    ('127.0.0.1', {'Host': 'localhost:8765'}, True),
    ('::ffff:127.0.0.1', {'Host': '127.0.0.1:8765'}, True),
    ('100.80.49.10', {'Host': '100.102.209.100:8765'}, True),
    ('100.100.229.107', {'Host': 'localhost:8765'}, False),
    ('100.100.229.107', {'Host': '100.102.209.100', 'Tailscale-User-Login': 'owner'}, False),
    ('127.0.0.1', {'Host': 'private.example', 'X-Forwarded-For': '100.80.49.10'}, False),
    ('127.0.0.1', {'Host': 'localhost', 'CF-Connecting-IP': '100.80.49.10'}, False),
    ('127.0.0.1', {'Host': 'localhost', 'Origin': 'https://attacker.example'}, False),
    ('100.100.229.107', {'Host': 'private.example', 'Authorization': 'Bearer wrong'}, False),
    ('127.0.0.1', {'Host': 'private.example', 'Authorization': 'Bearer ' + KEY}, True),
    ('127.0.0.1', {'Host': 'private.example', 'Cookie': 'dashboard_access=' + KEY}, True),
    ('127.0.0.1', {'Host': 'private.example', 'Cookie': 'dashboard_access=' + KEY,
        'Origin': 'https://attacker.example'}, False),
    ('100.80.49.10', {'Host': '100.102.209.100', 'Sec-Fetch-Site': 'cross-site'}, False),
])
def test_identity(peer, headers, allowed):
    for method in ('GET', 'POST', 'HEAD', 'OPTIONS', 'DELETE'):
        assert policy().allows(peer, headers, method) is allowed


@pytest.fixture
def gated_server(tmp_path, monkeypatch):
    config = tmp_path / 'access.json'
    config.write_text(policy().settings.model_dump_json())
    config.chmod(0o600)
    monkeypatch.setenv('DASHBOARD_ACCESS_FILE', str(config))
    reached = []

    class Handler(DashboardAccessMixin, BaseHTTPRequestHandler):
        def do_GET(self):
            reached.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'owner-private-data')
        do_HEAD = do_POST = do_OPTIONS = do_GET
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def call(method, path, headers=None, body=None):
        conn = http.client.HTTPConnection(*server.server_address)
        conn.request(method, path, body=body, headers={'Host': 'private.example', **(headers or {})})
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        conn.close()
        return result
    yield call, reached, config
    server.shutdown()
    server.server_close()
    thread.join()


def test_all_routes_and_methods_guarded(gated_server):
    call, reached, _ = gated_server
    for path in ('/api/notes', '/api/notes?filename=private.md', '/dashboard.html',
                 '/agent-block/api/tree', '/api/terminal', '/api/live-activity', '/api/save-note',
                 '/api/notes-bridge/v1/notes', '/api/scanner-scan', '/api/server-action'):
        for method in ('GET', 'HEAD', 'POST', 'OPTIONS'):
            status, headers, body = call(method, path, {'X-Forwarded-For': '100.80.49.10'})
            assert status == 401
            assert b'owner-private-data' not in body
    assert reached == []


def test_local_owner_and_agent_still_work(gated_server):
    call, reached, _ = gated_server
    assert call('GET', '/api/notes', {'Host': 'localhost'})[0] == 200
    assert call('POST', '/api/notes-bridge/v1/notes',
                {'Host': '127.0.0.1:8765', 'Authorization': 'Bearer existing-notes-service-token'})[0] == 200
    assert len(reached) == 2


def test_remote_login_and_owner_cookie(gated_server):
    call, reached, _ = gated_server
    assert call('GET', '/dashboard-access/login')[0] == 200
    assert call('POST', '/dashboard-access/login', body='key=wrong')[0] == 401
    status, headers, _ = call('POST', '/dashboard-access/login', body='key=' + KEY)
    assert status == 303
    assert all(flag in headers['Set-Cookie'] for flag in ('HttpOnly', 'Secure', 'SameSite=Strict'))
    assert call('GET', '/api/notes', {'Cookie': 'dashboard_access=' + KEY})[0] == 200
    assert reached == ['/api/notes']


def test_invalid_config_fails_closed(gated_server):
    call, reached, config = gated_server
    config.write_text('broken')
    assert call('GET', '/api/notes', {'Host': 'localhost'})[0] == 401
    assert reached == []


def test_tailnet_owner_proxy_requires_identity_and_authorized_machine():
    settings = AccessSettings(trusted_peers=['100.80.49.10'],
        tailscale_proxy_host='owner.tailnet.ts.net', tailscale_owner_logins=['owner@example.test'])
    access = DashboardAccessPolicy(settings)
    headers = {'Host': 'owner.tailnet.ts.net', 'X-Forwarded-Host': 'owner.tailnet.ts.net',
        'X-Forwarded-Proto': 'https', 'X-Forwarded-For': '100.80.49.10',
        'Tailscale-User-Login': 'owner@example.test', 'Sec-Fetch-Site': 'same-origin'}
    assert access.allows('127.0.0.1', headers, 'GET')
    assert access.allows('::1', headers, 'POST')
    for changed in (
        {'X-Forwarded-For': '100.100.229.107'},
        {'X-Forwarded-For': '100.80.49.10, 100.100.229.107'},
        {'Tailscale-User-Login': ''}, {'Tailscale-User-Login': 'dad@example.test'},
        {'Host': 'public.example'}, {'X-Forwarded-Host': 'public.example'},
        {'X-Forwarded-Proto': 'http'}, {'CF-Connecting-IP': '100.80.49.10'},
        {'CF-Ray': 'untrusted-public-proxy'}, {'Forwarded': 'for=100.80.49.10'},
        {'Origin': 'https://attacker.example'}, {'Sec-Fetch-Site': 'cross-site'},
    ):
        assert not access.allows('127.0.0.1', {**headers, **changed}, 'GET'), changed
    assert not access.allows('100.100.229.107', headers, 'GET')
    assert not policy().allows('127.0.0.1', headers, 'GET')


def test_browser_navigation_has_signin_path_but_api_stays_unauthorized(gated_server):
    call, reached, _ = gated_server
    for path in ('/', '/dashboard.html'):
        status, headers, body = call('GET', path, {'Accept': 'text/html', 'Sec-Fetch-Mode': 'navigate'})
        assert status == 303
        assert headers['Location'] == '/dashboard-access/login'
        assert b'owner-private-data' not in body
    assert call('GET', '/api/notes', {'Accept': 'text/html'})[0] == 401
    assert call('GET', '/dashboard.html', {'Accept': 'application/json'})[0] == 401
    assert reached == []


def test_authenticated_serve_owner_reaches_http_routes(gated_server):
    call, reached, config = gated_server
    settings = policy().settings.model_copy(update={
        'tailscale_proxy_host': 'owner.tailnet.ts.net',
        'tailscale_owner_logins': ['owner@example.test']})
    config.write_text(settings.model_dump_json())
    headers = {'Host': 'owner.tailnet.ts.net', 'X-Forwarded-Host': 'owner.tailnet.ts.net',
        'X-Forwarded-Proto': 'https', 'X-Forwarded-For': '100.80.49.10',
        'Tailscale-User-Login': 'owner@example.test', 'Sec-Fetch-Site': 'same-origin'}
    for method, path in [('GET', '/dashboard.html'), ('GET', '/api/notes'),
                         ('POST', '/api/save-note')]:
        assert call(method, path, headers)[0] == 200
    assert reached == ['/dashboard.html', '/api/notes', '/api/save-note']
    assert call('GET', '/api/notes', {**headers, 'X-Forwarded-For': '100.100.229.107'})[0] == 401
    assert call('GET', '/api/notes', {**headers, 'Tailscale-User-Login': ''})[0] == 401
    assert call('GET', '/api/notes', {**headers, 'CF-Ray': 'public'})[0] == 401
    assert len(reached) == 3
