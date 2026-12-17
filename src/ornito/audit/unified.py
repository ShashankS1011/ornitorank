"""Unified Technical AI Search (GEO) & E-Commerce Catalog Compilation Auditor."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field

from ornito.security import SSRFError, safe_httpx_get, validate_public_url

from .catalog.extract import detect_platform, page_signals
from .catalog.fetcher import Fetcher
from .catalog.models import GapState
from .catalog.pipeline import analyze_pdp
from .catalog.ucp import check_ucp_opportunity
from .geo_readiness import GeoReadinessReport, analyze_geo_readiness, grade_for_score


class UnifiedAuditReport(BaseModel):
    url: str
    mode_used: Literal["geo", "ecommerce"]
    overall_score: int
    grade: str
    geo: GeoReadinessReport
    catalog: dict[str, Any] | None = None
    ucp: dict[str, Any] | None = None
    top_findings: list[dict[str, Any]] = Field(default_factory=list)
    compiled_jsonld: dict[str, Any] | None = None
    audited_at: str


def _should_run_catalog(
    url: str,
    html: str,
    geo: GeoReadinessReport,
    shopify_product_json: dict[str, Any] | None,
    woocommerce_product_json: dict[str, Any] | None,
    mode: str,
) -> bool:
    if mode == "ecommerce":
        return True
    if mode == "geo":
        return False
    if shopify_product_json is not None or woocommerce_product_json is not None:
        return True
    if any(t in ("product", "productgroup") for t in geo.schema_types):
        return True
    path = urlparse(url).path.lower()
    if "/products/" in path or "/product/" in path:
        return True
    platform = detect_platform(html)
    if platform in ("Shopify", "ikas", "Ticimax", "IdeaSoft", "WooCommerce"):
        return True
    return False


def _score_catalog(gaps: dict[str, Any]) -> int:
    score = 100
    for finding in gaps.values():
        state = finding.state.value if hasattr(finding.state, "value") else str(finding.state)
        if state == GapState.CONFLICTING_DATA.value:
            score -= 12
        elif state == GapState.COMPILATION_GAP.value:
            score -= 10
        elif state == GapState.TRULY_MISSING.value:
            score -= 5
        elif state == GapState.LOW_CONFIDENCE.value:
            score -= 4
    return max(0, min(100, score))


def audit_bundle(
    url: str,
    html: str,
    *,
    robots_txt: str | None = None,
    llms_txt: str | None = None,
    sitemap_xml: str | None = None,
    shopify_product_json: dict[str, Any] | None = None,
    woocommerce_product_json: dict[str, Any] | None = None,
    ucp: dict[str, Any] | None = None,
    mode: str = "auto",
) -> UnifiedAuditReport:
    """Run unified GEO Readiness and (when applicable) E-Commerce Catalog Compilation Gap audit."""
    geo = analyze_geo_readiness(
        url,
        html,
        robots_txt=robots_txt,
        llms_txt=llms_txt,
        sitemap_xml=sitemap_xml,
    )

    run_catalog = _should_run_catalog(
        url,
        html,
        geo,
        shopify_product_json,
        woocommerce_product_json,
        mode,
    )

    top_findings: list[dict[str, Any]] = [
        {
            "source": "geo",
            "code": f.code,
            "severity": f.severity,
            "message": f.message,
            "recommendation": f.recommendation,
        }
        for f in geo.findings
    ]

    catalog_dict: dict[str, Any] | None = None
    compiled_jsonld: dict[str, Any] | None = None
    mode_used: Literal["geo", "ecommerce"] = "geo"
    overall_score = geo.score

    if run_catalog:
        mode_used = "ecommerce"
        pdp = analyze_pdp(
            html,
            url,
            shopify_product_json=shopify_product_json,
            woocommerce_product_json=woocommerce_product_json,
        )
        catalog_score = _score_catalog(pdp.gaps)
        overall_score = max(0, min(100, round(0.55 * geo.score + 0.45 * catalog_score)))
        compiled_jsonld = pdp.fix.jsonld_after
        catalog_dict = {
            "platform": pdp.entity.platform,
            "catalog_score": catalog_score,
            "crawl_status": pdp.bundle.crawl_status.value,
            "jsonld_variant_count": pdp.entity.jsonld_variant_count,
            "total_discovered_variant_count": pdp.entity.total_discovered_variant_count,
            "gaps": {k: g.model_dump(mode="json") for k, g in pdp.gaps.items()},
            "fix": pdp.fix.model_dump(mode="json"),
        }
        for field_name, gap in pdp.gaps.items():
            state = gap.state.value
            if state in (GapState.COMPILATION_GAP.value, GapState.CONFLICTING_DATA.value, GapState.TRULY_MISSING.value):
                sev = "ERROR" if state == GapState.CONFLICTING_DATA.value else "WARNING"
                top_findings.append(
                    {
                        "source": "catalog",
                        "code": f"{state}:{field_name}",
                        "severity": sev,
                        "message": gap.summary,
                        "recommendation": f"Compile or verify '{field_name}' from canonical product source.",
                    }
                )

    severity_rank = {"ERROR": 0, "WARNING": 1, "INFO": 2}
    top_findings.sort(key=lambda item: severity_rank.get(str(item.get("severity", "INFO")), 3))

    return UnifiedAuditReport(
        url=url,
        mode_used=mode_used,
        overall_score=overall_score,
        grade=grade_for_score(overall_score),
        geo=geo,
        catalog=catalog_dict,
        ucp=ucp,
        top_findings=top_findings,
        compiled_jsonld=compiled_jsonld,
        audited_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def _fetch_optional_text(
    client: httpx.Client,
    url: str,
    *,
    allow_private: bool = False,
) -> str | None:
    try:
        resp = safe_httpx_get(client, url, allow_private=allow_private)
        if resp.status_code == 200 and "<html" not in resp.text[:200].lower():
            return resp.text
    except SSRFError:
        raise
    except Exception:
        return None
    return None


def audit_url(
    url: str,
    *,
    mode: str = "auto",
    check_ucp: bool = True,
    timeout: int = 15,
    allow_private: bool = False,
) -> UnifiedAuditReport:
    """Fetch a live URL politely and run unified GEO + Catalog audit."""
    clean_url = validate_public_url(url, allow_private=allow_private)
    parsed = urlparse(clean_url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    fetcher = Fetcher(allow_private=allow_private)
    try:
        fetcher.client.timeout = httpx.Timeout(timeout)
        res = fetcher.get(clean_url)
        if not res.ok:
            raise RuntimeError(f"Failed to fetch {clean_url}: {res.crawl_status.value} ({res.error or res.status})")
        html = res.text
        final_url = res.final_url or clean_url
        validate_public_url(final_url, allow_private=allow_private)
        sig = page_signals(html)
        if sig["js_shell"]:
            rendered = fetcher.render_js(final_url)
            if rendered.ok and len(rendered.text) > len(html):
                html = rendered.text

        final_parsed = urlparse(final_url)
        final_base = f"{final_parsed.scheme}://{final_parsed.netloc}"
        robots_txt = _fetch_optional_text(fetcher.client, f"{final_base}/robots.txt", allow_private=allow_private)
        llms_txt = _fetch_optional_text(fetcher.client, f"{final_base}/llms.txt", allow_private=allow_private)
        sitemap_xml = _fetch_optional_text(fetcher.client, f"{final_base}/sitemap.xml", allow_private=allow_private)

        shopify_prod = None
        if detect_platform(html) == "Shopify" and "/products/" in final_parsed.path:
            handle = final_parsed.path.split("/products/", 1)[1].split("/")[0].split("?")[0]
            if handle:
                sp_res = fetcher.get(f"{final_base}/products/{handle}.json")
                if sp_res.ok and sp_res.text.lstrip().startswith("{"):
                    try:
                        shopify_prod = json.loads(sp_res.text).get("product")
                    except Exception:
                        shopify_prod = None

        ucp_data = check_ucp_opportunity(fetcher, final_base) if check_ucp else None
        return audit_bundle(
            final_url,
            html,
            robots_txt=robots_txt,
            llms_txt=llms_txt,
            sitemap_xml=sitemap_xml,
            shopify_product_json=shopify_prod,
            ucp=ucp_data,
            mode=mode,
        )
    finally:
        fetcher.close()
