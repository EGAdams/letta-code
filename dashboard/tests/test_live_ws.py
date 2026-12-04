"""GET /api/live over a real socket: hello, then one message for each change, and nothing for other files."""
import base64
import json
import os
import socket

import pytest

from http_app import live_ws
from http_app.websocket import ws_read_frame
from monitoring.live_topics import FileTopics
from tests.http_app_harness import start_server


@pytest.fixture
def page(tmp_path, monkeypatch):
    (tmp_path / 'notes').mkdir()
    monkeypatch.setattr(live_ws, '_topics', FileTopics({
        'worker': [tmp_path / 'worker.json'], 'notes': [tmp_path / 'notes'],
        'absent': [tmp_path / 'no-such-folder' / 'x']}))
    server = start_server()
    server = server[0] if isinstance(server, tuple) else server
    sock = socket.create_connection(server.server_address[:2], timeout=5)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((f'GET /api/live HTTP/1.1\r\nHost: 127.0.0.1:{server.server_address[1]}\r\nUpgrade: websocket\r\n'
                  f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
    stream = sock.makefile('rb')
    assert b'101' in stream.readline()
    while stream.readline().strip():
        pass
    yield tmp_path, lambda: json.loads(ws_read_frame(stream)[1])
    sock.close()
    server.shutdown()


def test_changes_are_pushed_as_they_happen(page):
    folder, read = page
    assert read() == {'type': 'hello', 'topics': ['notes', 'worker']}
    (folder / 'unrelated.json').write_text('1')
    (folder / 'worker.tmp').write_text('1')
    os.replace(folder / 'worker.tmp', folder / 'worker.json')      # how the snapshot is written
    assert read() == {'type': 'changed', 'topics': ['worker']}
    (folder / 'notes' / 'plan.md').write_text('x')
    assert read() == {'type': 'changed', 'topics': ['notes']}
