"""Polite, honest fetcher: robots.txt, rate limits, 429 Retry-After backoff, no evasion."""
from __future__ import annotations
import logging
import random
import re
import time
from dataclasses import dataclass
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import httpx

from ornito.security import SSRFError, safe_httpx_get, validate_public_url

from . import config
from .models import CrawlStatus

BLOCK_MARKERS = re.compile(
    r"(<title>\s*just a moment\.\.\.|cf-chl-bypass|cf-browser-verification|attention required! \| cloudflare|<title>\s*access denied|are you a robot|px-captcha)",
    re.I,
)


@dataclass
class Result:
    url: str
    status: int = 0
    text: str = ""
    final_url: str = ""
    error: str = ""          # '', 'robots', 'blocked', 'timeout', 'tls', 'network', 'cooldown'

    @property
    def ok(self) -> bool:
        return self.status == 200 and not self.error

    @property
    def crawl_status(self) -> CrawlStatus:
        if self.ok:
            return CrawlStatus.OK
        if self.error == "robots":
            return CrawlStatus.BLOCKED_ROBOTS
        if self.status == 429:
            return CrawlStatus.RATE_LIMITED_429
        if self.error in ("blocked", "cooldown"):
            return CrawlStatus.BLOCKED_WAF
        if self.error == "timeout":
            return CrawlStatus.TIMEOUT
        if self.error == "tls":
            return CrawlStatus.TLS_ERROR
        if self.status >= 400:
            return CrawlStatus.HTTP_ERROR
        return CrawlStatus.NETWORK_ERROR


class Fetcher:
    def __init__(self, *, allow_private: bool = False, resolve_dns: bool = True):
        self.allow_private = allow_private
        self.resolve_dns = resolve_dns
        self.client = httpx.Client(
            headers={"User-Agent": config.USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.5",
                     "Accept-Language": "en,tr;q=0.8"},
            follow_redirects=False, timeout=config.REQUEST_TIMEOUT_S,
        )
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self._last_global = 0.0
        self._last_host: dict[str, float] = {}
        self._cooldown_until: dict[str, float] = {}
        self._block_count: dict[str, int] = {}

    def close(self):
        self.client.close()

    # ---- rate limiting -------------------------------------------------
    def _wait(self, host: str):
        now = time.time()
        due = max(self._last_global + config.GLOBAL_MIN_INTERVAL_S,
                  self._last_host.get(host, 0) + config.HOST_MIN_INTERVAL_S + random.uniform(0.2, 1.2))
        if due > now:
            time.sleep(due - now)
        self._last_global = self._last_host[host] = time.time()

    # ---- robots --------------------------------------------------------
    def _allowed(self, url: str) -> bool:
        clean_url = validate_public_url(
            url, allow_private=self.allow_private, resolve_dns=self.resolve_dns
        )
        p = urlparse(clean_url)
        host = p.netloc
        if host not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                self._wait(host)
                r = safe_httpx_get(
                    self.client,
                    f"{p.scheme}://{host}/robots.txt",
                    allow_private=self.allow_private,
                    resolve_dns=self.resolve_dns,
                )
                if r.status_code == 200 and "<html" not in r.text[:200].lower():
                    rp.parse(r.text.splitlines())
                    self._robots[host] = rp
                elif r.status_code in (404, 410):
                    self._robots[host] = None          # no robots.txt -> allowed
                else:
                    self._robots[host] = None          # non-standard status on robots.txt -> allow public pages
            except SSRFError:
                raise
            except Exception:
                self._robots[host] = None
        rp = self._robots[host]
        return True if rp is None else rp.can_fetch(config.ROBOTS_TOKEN, clean_url)

    # ---- main ----------------------------------------------------------
    def get(self, url: str, check_robots: bool = True) -> Result:
        clean_url = validate_public_url(
            url, allow_private=self.allow_private, resolve_dns=self.resolve_dns
        )
        p = urlparse(clean_url)
        host = p.netloc
        if time.time() < self._cooldown_until.get(host, 0):
            return Result(clean_url, error="cooldown")
        if check_robots and not self._allowed(clean_url):
            return Result(clean_url, error="robots")
        self._wait(host)
        try:
            r = safe_httpx_get(
                self.client,
                clean_url,
                allow_private=self.allow_private,
                resolve_dns=self.resolve_dns,
            )
        except SSRFError:
            raise
        except httpx.TimeoutException:
            return Result(clean_url, error="timeout")
        except httpx.ConnectError as e:
            return Result(clean_url, error="tls" if "CERTIFICATE" in str(e).upper() else "network")
        except Exception:
            return Result(clean_url, error="network")

        # Polite Retry-After handling for shared edge rate limits (e.g. Shopify 429)
        if r.status_code == 429:
            ra_raw = r.headers.get("retry-after", "60")
            try:
                wait_s = min(max(int(float(ra_raw)) + 2, 15), 65)
            except Exception:
                wait_s = 62
            logging.info("Received 429 on %s; honouring Retry-After (%ds) and retrying once...", clean_url, wait_s)
            time.sleep(wait_s)
            self._last_global = self._last_host[host] = time.time()
            try:
                r = safe_httpx_get(
                    self.client,
                    clean_url,
                    allow_private=self.allow_private,
                    resolve_dns=self.resolve_dns,
                )
            except SSRFError:
                raise
            except Exception:
                return Result(clean_url, status=429, error="blocked")

        text = r.text[: config.MAX_BYTES] if r.status_code == 200 else r.text[:2000]
        if r.status_code in (401, 403, 429, 503) or (r.status_code == 200 and BLOCK_MARKERS.search(text[:2500])):
            n = self._block_count[host] = self._block_count.get(host, 0) + 1
            self._cooldown_until[host] = time.time() + config.BLOCK_COOLDOWN_H * 3600 * min(2 ** (n - 1), 8)
            return Result(clean_url, status=r.status_code, final_url=str(r.url), error="blocked")
        return Result(clean_url, status=r.status_code, text=text, final_url=str(r.url))

    def render_js(self, url: str, check_robots: bool = True, timeout_ms: int | None = None) -> Result:
        """Selective single-page headless Playwright render fallback for SPA hydration shells.

        Blocks image/media/font requests to minimize bandwidth and latency, honours robots.txt
        and host rate limits, enforces SSRF protections on redirects/subresources, and never attempts CAPTCHA or WAF bypass.
        """
        clean_url = validate_public_url(
            url, allow_private=self.allow_private, resolve_dns=self.resolve_dns
        )
        p = urlparse(clean_url)
        host = p.netloc
        if time.time() < self._cooldown_until.get(host, 0):
            return Result(clean_url, error="cooldown")
        if check_robots and not self._allowed(clean_url):
            return Result(clean_url, error="robots")
        self._wait(host)

        t_ms = timeout_ms or getattr(config, "PLAYWRIGHT_TIMEOUT_MS", 15000)
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return Result(clean_url, error="playwright_unavailable")

        ssrf_error: list[SSRFError | None] = [None]

        def _handle_route(route) -> None:
            if route.request.resource_type in ("image", "media", "font"):
                route.abort()
                return
            try:
                validate_public_url(
                    route.request.url,
                    allow_private=self.allow_private,
                    resolve_dns=self.resolve_dns,
                )
            except SSRFError as exc:
                ssrf_error[0] = exc
                route.abort()
                return
            try:
                resp = route.fetch(max_redirects=0)
            except Exception:
                route.abort()
                return
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if loc:
                    try:
                        validate_public_url(
                            urljoin(route.request.url, loc.strip()),
                            allow_private=self.allow_private,
                            resolve_dns=self.resolve_dns,
                        )
                    except SSRFError as exc:
                        ssrf_error[0] = exc
                        route.abort()
                        return
            route.fulfill(response=resp)

        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                try:
                    context = browser.new_context(user_agent=config.USER_AGENT)
                    page = context.new_page()
                    page.route("**/*", _handle_route)
                    resp = page.goto(clean_url, wait_until="networkidle", timeout=t_ms)
                    if ssrf_error[0] is not None:
                        raise ssrf_error[0]
                    status_code = resp.status if resp else 200
                    final_u = page.url or clean_url
                    validate_public_url(
                        final_u, allow_private=self.allow_private, resolve_dns=self.resolve_dns
                    )
                    content = page.content()[: config.MAX_BYTES]
                finally:
                    browser.close()
        except SSRFError:
            raise
        except Exception as exc:
            if ssrf_error[0] is not None:
                raise ssrf_error[0]
            msg = str(exc).lower()
            if "timeout" in msg:
                return Result(clean_url, error="timeout")
            return Result(clean_url, error="network")

        if status_code in (401, 403, 429, 503) or (status_code == 200 and BLOCK_MARKERS.search(content[:2500])):
            n = self._block_count[host] = self._block_count.get(host, 0) + 1
            self._cooldown_until[host] = time.time() + config.BLOCK_COOLDOWN_H * 3600 * min(2 ** (n - 1), 8)
            return Result(clean_url, status=status_code, final_url=final_u, error="blocked")
        return Result(clean_url, status=status_code, text=content, final_url=final_u)
