"""The dashboard's request handler, composed from its transport and routes.

`DashboardHandler` used to be a single 1,380-line class in server.py. Nothing
about its behaviour changed here — it was split along the seams that were
already implicit in it:

    DocumentationProxyMixin the embedded Agent Blocks page and API
    HttpTransportMixin       how bytes leave the socket
    TerminalWebSocketMixin   a shell over a long-lived socket
    LiveWebSocketMixin       changes pushed to an open page over another
    GetRoutesMixin           the read-side route ladder  (do_GET)
    PostRoutesMixin          the write-side route ladder (do_POST)

The documentation gateway delegates all other requests to the dashboard routes.
MRO order matters: the route mixins call into transport helpers, so transport
sits after them and SimpleHTTPRequestHandler last (it supplies send_response,
send_header, and the static-file fallback both ladders delegate to).
"""
from http.server import SimpleHTTPRequestHandler

from .access_gate import DashboardAccessMixin
from .documentation_proxy import DocumentationProxyMixin, LoopbackDocumentationUpstream
from .get_routes import GetRoutesMixin
from .live_ws import LiveWebSocketMixin
from .post_routes import PostRoutesMixin
from .terminal_ws import TerminalWebSocketMixin
from .transport import HttpTransportMixin


class DashboardHandler(
    DashboardAccessMixin,
    DocumentationProxyMixin,
    GetRoutesMixin,
    PostRoutesMixin,
    TerminalWebSocketMixin,
    LiveWebSocketMixin,
    HttpTransportMixin,
    SimpleHTTPRequestHandler,
):
    """Serves dashboard.html plus the /api/* surface. See the mixins for routes."""

    documentation_upstream = LoopbackDocumentationUpstream()
