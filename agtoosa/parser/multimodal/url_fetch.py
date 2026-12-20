"""Validated URL fetching that keeps fetched bodies apart from URL metadata (DEV-274 AC-3)."""

from __future__ import annotations

import ipaddress
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, List, Optional
from urllib.parse import urljoin, urlparse

MAX_BODY_BYTES = 500_000
MAX_REDIRECTS = 3
ALLOWED_SCHEMES = ("http", "https")

FETCHED, METADATA_ONLY, ERROR = "fetched", "metadata_only", "error"

# opener(url, max_bytes) -> (status, location_header_or_None, body)
Opener = Callable[[str, int], "tuple[int, Optional[str], bytes]"]


@dataclass
class FetchOutcome:
    url: str
    status: str  # fetched | metadata_only | error
    body: str = ""
    final_url: str = ""
    truncated: bool = False
    diagnostics: List[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.status == FETCHED and not self.truncated


def validate_url(url: str) -> Optional[str]:
    """Return a problem description, or None when the URL is acceptable."""
    parts = urlparse(url)
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        return f"scheme '{parts.scheme or 'none'}' is not allowed; use http or https"
    if parts.username or parts.password:
        return "URLs with embedded credentials are refused"
    host = parts.hostname or ""
    if not host:
        return "URL has no host"
    if host.lower() in ("localhost",) or host.endswith(".local"):
        return f"host '{host}' is local and is refused"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return None
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
        return f"address '{host}' is private or reserved and is refused"
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # surface redirects so each hop is validated
        return None


def _default_opener(url: str, max_bytes: int):
    req = urllib.request.Request(url, headers={"User-Agent": "Agtoosa-Multimodal-Ingester/0.6.0"})
    op = urllib.request.build_opener(_NoRedirect)
    try:
        with op.open(req, timeout=10) as resp:
            return resp.status, None, resp.read(max_bytes + 1)
    except urllib.error.HTTPError as err:
        if err.code in (301, 302, 303, 307, 308):
            return err.code, err.headers.get("Location"), b""
        return err.code, None, b""


def fetch_url(url: str, opener: Optional[Opener] = None, max_bytes: int = MAX_BODY_BYTES) -> FetchOutcome:
    """Fetch with scheme, host, redirect and size validation. Never raises."""
    opener = opener or _default_opener
    current = url
    for hop in range(MAX_REDIRECTS + 1):
        problem = validate_url(current)
        if problem:
            return FetchOutcome(url, ERROR, final_url=current, diagnostics=[problem])
        try:
            status, location, body = opener(current, max_bytes)
        except Exception as exc:  # network errors are reported, not raised
            return FetchOutcome(url, ERROR, final_url=current, diagnostics=[f"{type(exc).__name__}: {exc}"])
        if status in (301, 302, 303, 307, 308):
            if not location:
                return FetchOutcome(url, ERROR, final_url=current, diagnostics=["redirect without Location"])
            current = urljoin(current, location)
            continue
        if status != 200:
            return FetchOutcome(url, ERROR, final_url=current, diagnostics=[f"HTTP {status}"])
        truncated = len(body) > max_bytes
        out = FetchOutcome(url, FETCHED, body[:max_bytes].decode("utf-8", errors="replace"), current, truncated)
        if truncated:
            out.diagnostics.append(f"body exceeded {max_bytes} bytes and was truncated; not a complete ingestion")
        return out
    return FetchOutcome(url, ERROR, final_url=current, diagnostics=[f"more than {MAX_REDIRECTS} redirects"])
