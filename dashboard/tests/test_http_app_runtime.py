"""The socket server takes a whole page load's connections at once."""
import http.client
import threading
import time
from http.server import BaseHTTPRequestHandler

from http_app.runtime import ReusableHTTPServer


class _Ok(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '2')
        self.end_headers()
        self.wfile.write(b'ok')

    def log_message(self, *args):
        pass


def test_connections_made_before_the_server_accepts_are_all_kept():
    """Nothing accepts yet, so every connection has to fit in the waiting line."""
    server = ReusableHTTPServer(('127.0.0.1', 0), _Ok)
    clients = [http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5) for _ in range(60)]
    try:
        started = time.monotonic()
        for client in clients:
            client.connect()
            client.request('GET', '/')
        assert time.monotonic() - started < 1   # an overflow costs a 1 s retry
        threading.Thread(target=server.serve_forever, daemon=True).start()
        assert [client.getresponse().status for client in clients] == [200] * 60
        server.shutdown()
    finally:
        for client in clients:
            client.close()
        server.server_close()
