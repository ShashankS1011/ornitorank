"""SSRF protection helpers for public URL fetching and redirect verification."""
from __future__ import annotations

import ipaddress
import socket
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import httpx


class SSRFError(ValueError):
    """Raised when a URL targets a forbidden scheme, internal host, or non-public IP."""


_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost"}
_BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".arpa", ".home")


def is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if an IPv4 or IPv6 address (including IPv4-mapped IPv6 and CGNAT 100.64.0.0/10) is non-global."""
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None and is_forbidden_ip(mapped):
        return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    )


def validate_public_url(
    url: str,
    *,
    allow_private: bool = False,
    resolve_dns: bool = True,
) -> str:
    """Validate and normalize an HTTP(S) URL, blocking private/loopback/metadata IPs unless allow_private=True."""
    raw = (url or "").strip()
    if not raw:
        raise SSRFError("URL cannot be empty.")

    low = raw.lower()
    if low.startswith(("javascript:", "data:", "vbscript:", "file:", "ftp:")):
        raise SSRFError("Forbidden URL scheme.")

    if "://" not in raw:
        head = raw.split("/", 1)[0]
        if ":" in head:
            _, maybe_port = head.rsplit(":", 1)
            if not maybe_port.isdigit():
                raise SSRFError("Unsupported URL scheme.")
        raw = f"https://{raw}"

    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise SSRFError(f"Unsupported URL scheme: '{scheme}'. Only http and https are allowed.")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise SSRFError("Missing hostname in URL.")

    if not allow_private:
        if host in _BLOCKED_HOSTNAMES or any(host.endswith(suf) for suf in _BLOCKED_SUFFIXES):
            raise SSRFError(f"Forbidden internal hostname: '{host}' (pass --allow-private for local dev).")

        try:
            ip_obj = ipaddress.ip_address(host)
        except ValueError:
            ip_obj = None

        if ip_obj is None and "." not in host:
            raise SSRFError(f"Invalid public domain: '{host}' (pass --allow-private for local dev).")

        if ip_obj is not None:
            if is_forbidden_ip(ip_obj):
                raise SSRFError(f"Forbidden non-public IP address: '{host}' (pass --allow-private for local dev).")
        elif resolve_dns:
            port = parsed.port or (443 if scheme == "https" else 80)
            try:
                infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            except socket.gaierror as exc:
                raise SSRFError(f"Could not resolve hostname '{host}': {exc}") from exc
            for info in infos:
                addr_str = info[4][0]
                try:
                    resolved_ip = ipaddress.ip_address(addr_str.split("%")[0])
                except ValueError:
                    continue
                if is_forbidden_ip(resolved_ip):
                    raise SSRFError(
                        f"Hostname '{host}' resolves to forbidden non-public IP '{addr_str}'."
                    )

    path = parsed.path or "/"
    return urlunparse((scheme, parsed.netloc, path, "", parsed.query, ""))


def safe_httpx_get(
    client: httpx.Client,
    url: str,
    *,
    allow_private: bool = False,
    resolve_dns: bool = True,
    max_redirects: int = 5,
    **kwargs: Any,
) -> httpx.Response:
    """Perform an httpx GET that validates the target URL and every redirect hop against SSRF rules."""
    current = validate_public_url(url, allow_private=allow_private, resolve_dns=resolve_dns)
    for _ in range(max_redirects + 1):
        resp = client.get(current, follow_redirects=False, **kwargs)
        if resp.status_code in (301, 302, 303, 307, 308):
            location = resp.headers.get("location")
            if not location:
                return resp
            next_url = urljoin(current, location.strip())
            current = validate_public_url(
                next_url, allow_private=allow_private, resolve_dns=resolve_dns
            )
            continue
        return resp
    raise SSRFError(f"Exceeded maximum redirect limit ({max_redirects}) while fetching '{url}'.")
