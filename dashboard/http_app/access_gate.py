"""Protection Proxy before routing, including HEAD, WebSocket and documentation requests."""
import json
from urllib.parse import parse_qs, urlsplit

from .access_policy import configured_policy

LOGIN = b"""<!doctype html><meta name="viewport" content="width=device-width"><title>Owner sign-in</title>
<h1>Owner sign-in</h1><form method="post" action="/dashboard-access/login">
<label>Access key <input type="password" name="key" autocomplete="current-password" required></label>
<button>Sign in</button></form>"""


class DashboardAccessMixin:
    def parse_request(self):
        if not super().parse_request():
            return False
        policy = configured_policy()
        path = urlsplit(self.path).path
        if path == "/dashboard-access/login":
            if self.command == "GET":
                self._access_reply(200, LOGIN, "text/html")
                return False
            if self.command == "POST":
                origin = self.headers.get("Origin", "")
                if origin and urlsplit(origin).netloc != self.headers.get("Host", ""):
                    self._access_reply(403)
                    return False
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 1024:
                        raise ValueError()
                    token = parse_qs(self.rfile.read(length).decode()).get("key", [""])[0]
                except (ValueError, UnicodeError):
                    token = ""
                if policy.token_matches(token):
                    self._access_reply(303, headers=(("Location", "/dashboard.html"),
                        ("Set-Cookie", "dashboard_access=" + token + "; Path=/; HttpOnly; Secure; SameSite=Strict")))
                else:
                    self._access_reply(401)
                return False
        if not policy.allows(self.client_address[0], dict(self.headers), self.command):
            if (self.command == "GET" and path in ("/", "/dashboard.html") and
                    "text/html" in self.headers.get("Accept", "")):
                self._access_reply(303, headers=(("Location", "/dashboard-access/login"),))
            else:
                self._access_reply(401)
            return False
        return True

    def _access_reply(self, status, body=None, kind="application/json", headers=()):
        body = body if body is not None else json.dumps({"error": "owner_authentication_required"}).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.close_connection = True
        if self.command != "HEAD":
            self.wfile.write(body)
