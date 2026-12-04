"""GET /api/live: a WebSocket that tells an open page which of its topics just changed.

    { "type": "hello", "topics": [...] }     first; every topic this connection will announce
    { "type": "changed", "topics": [...] }   read these again

The access gate has already checked the caller and its Origin before any route runs. A page that connects, or
connects again, reads everything once, so a change it missed while away is not lost.
"""
import json
import threading
import time

from monitoring import live_topics

from .websocket import ws_accept_key, ws_encode_frame, ws_read_frame

MAX_LIVE = 24
BEAT_SECONDS = 20
SETTLE_SECONDS = 0.15     # several files often change together; one message covers them
_places = threading.BoundedSemaphore(MAX_LIVE)
_lock = threading.Lock()
_topics = None


def topics():
    global _topics
    with _lock:
        if _topics is None:
            _topics = live_topics.FileTopics(live_topics.dashboard_topics())
        return _topics


class LiveWebSocketMixin:
    def handle_live_ws(self):
        key = self.headers.get('Sec-WebSocket-Key')
        if not key or (self.headers.get('Upgrade') or '').lower() != 'websocket':
            return self.error_response('expected a websocket upgrade', 400)
        try:
            source = topics()
        except OSError as exc:
            return self.error_response(f'live changes are off: {exc}', 503)
        if not _places.acquire(blocking=False):
            return self.error_response('too many live pages', 503)
        self.close_connection = True
        try:
            self._live(source, key)
        except (OSError, ConnectionError):
            pass                              # the page has gone
        finally:
            _places.release()

    def _live(self, source, key):
        sock = self.connection
        sock.settimeout(BEAT_SECONDS * 4)     # a page that answers no ping for this long is gone
        sock.sendall(('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                      f'Sec-WebSocket-Accept: {ws_accept_key(key)}\r\n\r\n').encode('ascii'))
        closed = threading.Event()

        def listen():
            try:
                while ws_read_frame(self.rfile)[0] != 0x8:
                    pass
            except (OSError, ConnectionError, ValueError):
                pass
            closed.set()

        threading.Thread(target=listen, name='live-page', daemon=True).start()
        seen = source.wait({}, 0)
        sock.sendall(ws_encode_frame(json.dumps({'type': 'hello', 'topics': sorted(seen)}).encode(), 0x1))
        beat = time.monotonic()
        while not closed.is_set():
            now = source.wait(seen, 1.0)
            if now != seen:
                time.sleep(SETTLE_SECONDS)
                now = source.wait({}, 0)
                changed = sorted(t for t in now if now[t] != seen.get(t))
                seen = now
                sock.sendall(ws_encode_frame(json.dumps({'type': 'changed', 'topics': changed}).encode(), 0x1))
            if time.monotonic() - beat >= BEAT_SECONDS:
                beat = time.monotonic()
                sock.sendall(ws_encode_frame(b'', 0x9))
