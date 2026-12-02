"""Service-boundary authorization Strategy shared by every HTTP method and route."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
from typing import Mapping, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field


class AccessSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trusted_peers: list[str] = Field(default_factory=list)
    local_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1", "::1"])
    tailscale_proxy_host: str = ""
    tailscale_owner_logins: list[str] = Field(default_factory=list)
    token_sha256: str = Field(default="", pattern=r"^(?:[0-9a-f]{64})?$")


class IAccessPolicy(Protocol):
    def allows(self, peer: str, headers: Mapping[str, str], method: str) -> bool: ...
    def token_matches(self, token: str) -> bool: ...


class DashboardAccessPolicy:
    def __init__(self, settings: AccessSettings):
        self.settings = settings

    def token_matches(self, token: str) -> bool:
        return bool(self.settings.token_sha256 and token and len(token) < 300 and
                    hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), self.settings.token_sha256))

    def _owner_serve_request(self, address, headers: Mapping[str, str]) -> bool:
        """Serve overwrites identity headers; Funnel supplies no user identity.

        Only the configured local Serve route may assert identity, and both
        the authenticated owner and the originating machine must be authorized.
        Cloudflare is a separate public ingress and cannot assert Serve identity.
        """
        host = self.settings.tailscale_proxy_host
        if not host or not address.is_loopback:
            return False
        if any(k == "forwarded" or k.startswith("cf-") for k in headers):
            return False
        try:
            source = ipaddress.ip_address(headers.get("x-forwarded-for", ""))
            source = getattr(source, "ipv4_mapped", None) or source
        except ValueError:
            return False
        return bool(headers.get("host") == host and
                    headers.get("x-forwarded-host") == host and
                    headers.get("x-forwarded-proto") == "https" and
                    headers.get("tailscale-user-login") in self.settings.tailscale_owner_logins and
                    str(source) in self.settings.trusted_peers)

    def allows(self, peer: str, headers: Mapping[str, str], method: str) -> bool:
        h = {k.lower(): v for k, v in headers.items()}
        try:
            address = ipaddress.ip_address(peer)
            address = getattr(address, "ipv4_mapped", None) or address
        except ValueError:
            return False
        authority = h.get("host", "")
        host = urlsplit("//" + authority).hostname
        # Generic forwarding headers never grant identity. Serve has its own
        # narrow authenticated-owner AND authorized-machine check below.
        forwarded = any(k in h for k in ("forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto",
                                         "tailscale-user-login", "cf-connecting-ip"))
        local = address.is_loopback and host in self.settings.local_hosts and not forwarded
        trusted = str(address) in self.settings.trusted_peers and not forwarded
        auth = h.get("authorization", "")
        bearer = auth.startswith("Bearer ") and self.token_matches(auth[7:])
        cookie = next((p.strip()[len("dashboard_access="):] for p in h.get("cookie", "").split(";")
                       if p.strip().startswith("dashboard_access=")), "")
        session = self.token_matches(cookie)
        # Browsers cannot turn ambient local/session credentials into cross-site writes or reads.
        origin = h.get("origin", "")
        if origin and urlsplit(origin).netloc != authority:
            return False
        if h.get("sec-fetch-site") in ("cross-site", "same-site"):
            return False
        return bool(local or trusted or bearer or session or self._owner_serve_request(address, h))


def configured_policy() -> IAccessPolicy:
    path = Path(os.environ.get("DASHBOARD_ACCESS_FILE", Path.home() / ".config/letta-code/dashboard-access.json"))
    try:
        if path.stat().st_mode & 0o077:
            return DashboardAccessPolicy(AccessSettings(local_hosts=[]))
        return DashboardAccessPolicy(AccessSettings.model_validate_json(path.read_text()))
    except FileNotFoundError:
        return DashboardAccessPolicy(AccessSettings())
    except (OSError, ValueError):
        return DashboardAccessPolicy(AccessSettings(local_hosts=[]))
