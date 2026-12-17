"""Tests for SSRF protection across URL validation, HTTP redirect hops, audit_url, and MCP."""
from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest

from ornito.audit.catalog.fetcher import Fetcher
from ornito.audit.unified import audit_url
from ornito.mcp_server import handle_request
from ornito.security import SSRFError, safe_httpx_get, validate_public_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8765/",
        "http://localhost:3000/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/",
        "http://192.168.1.50/",
        "http://100.64.0.1/",
        "http://100.100.100.200/latest/meta-data/",
        "http://100.127.255.254/",
        "http://[::1]:8000/",
        "http://[::ffff:127.0.0.1]/",
        "http://internal.local/",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ],
)
def test_validate_public_url_blocks_private_loopback_and_bad_schemes(bad_url: str) -> None:
    with pytest.raises(SSRFError):
        validate_public_url(bad_url, allow_private=False, resolve_dns=False)


def test_validate_public_url_blocks_dns_resolving_to_private_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_getaddrinfo(host: str, port: int, type: int = 0):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(SSRFError, match="non-public IP"):
        validate_public_url("https://rebind.example.com/", allow_private=False, resolve_dns=True)


def test_safe_httpx_get_blocks_redirect_to_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_getaddrinfo(host: str, port: int, type: int = 0):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://127.0.0.1:8765/admin"})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        with pytest.raises(SSRFError):
            safe_httpx_get(client, "https://public.example.com/start")
    finally:
        client.close()


def test_audit_url_blocks_loopback_by_default_and_allows_with_flag() -> None:
    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/robots.txt":
                self.send_response(404)
                self.end_headers()
                return
            body = (
                b'<!doctype html><html lang="en"><head>'
                b'<title>Local Test Site</title>'
                b'<meta name="description" content="Local dev check">'
                b'<link rel="canonical" href="http://127.0.0.1/">'
                b'</head><body><h1>Hello Local</h1></body></html>'
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:  # pragma: no cover
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    local_url = f"http://127.0.0.1:{port}/"
    try:
        with pytest.raises(SSRFError):
            audit_url(local_url)

        fetcher = Fetcher(allow_private=False, resolve_dns=False)
        try:
            with pytest.raises(SSRFError):
                fetcher.get(local_url)
        finally:
            fetcher.close()

        report = audit_url(local_url, check_ucp=False, allow_private=True)
        assert report.overall_score > 0
        assert report.grade in ("A", "B", "C", "D", "F")
    finally:
        server.shutdown()
        server.server_close()


def test_mcp_audit_url_blocks_loopback() -> None:
    resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "ornito_audit_url",
                "arguments": {"url": "http://127.0.0.1:8765/"},
            },
        }
    )
    assert resp is not None
    assert resp["result"]["isError"] is True
    assert "non-public ip" in resp["result"]["content"][0]["text"].lower()


def test_render_js_blocks_redirect_to_cgnat_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("playwright.sync_api")

    class _RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(302)
            self.send_header("Location", "http://100.100.100.200/latest/meta-data/")
            self.end_headers()

        def log_message(self, format: str, *args) -> None:  # pragma: no cover
            return

    server = HTTPServer(("127.0.0.1", 0), _RedirectHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    from ornito.audit.catalog import fetcher as fetcher_mod

    real_validate = validate_public_url

    def _allow_initial_only(url: str, *, allow_private: bool = False, resolve_dns: bool = True) -> str:
        # Simulate public initial URL hitting our local mock redirect server, while strictly validating every redirect target!
        if url.startswith(f"http://127.0.0.1:{port}") and "100.100.100.200" not in url:
            return url
        return real_validate(url, allow_private=allow_private, resolve_dns=resolve_dns)

    monkeypatch.setattr(fetcher_mod, "validate_public_url", _allow_initial_only)

    f = Fetcher(allow_private=False, resolve_dns=False)
    try:
        with pytest.raises(SSRFError, match="100.100.100.200"):
            f.render_js(f"http://127.0.0.1:{port}/", check_robots=False, timeout_ms=5000)
    finally:
        f.close()
        server.shutdown()
        server.server_close()
