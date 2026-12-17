"""End-to-end deterministic intelligence pipeline for a single Product Detail Page (PDP),
plus CLI / JSON bridge for external consumers (`overrank-ai`, CLI tools).
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel

from .compiler import compile_fixes
from .extract import detect_platform, extract_multi_source, page_signals
from .fetcher import Fetcher
from .gap_engine import analyze_compilation_gaps
from .models import (
    FixSuggestion,
    GapFinding,
    MultiSourceExtractionBundle,
    ResolvedProductEntity,
)
from .resolution import resolve_product_entity
from .ucp import check_ucp_opportunity


class PDPAnalysisReport(BaseModel):
    bundle: MultiSourceExtractionBundle
    entity: ResolvedProductEntity
    gaps: dict[str, GapFinding]
    fix: FixSuggestion


def analyze_pdp(
    html: str,
    page_url: str,
    *,
    shopify_product_json: dict[str, Any] | None = None,
    woocommerce_product_json: dict[str, Any] | None = None,
) -> PDPAnalysisReport:
    """Run Phases 1-5 deterministically on a PDP HTML document (plus optional Shopify/WooCommerce backend JSON)."""
    bundle = extract_multi_source(
        html,
        page_url,
        shopify_product_json=shopify_product_json,
        woocommerce_product_json=woocommerce_product_json,
    )
    entity = resolve_product_entity(bundle)
    gaps = analyze_compilation_gaps(entity)
    fix = compile_fixes(bundle, entity, gaps)
    return PDPAnalysisReport(
        bundle=bundle,
        entity=entity,
        gaps=gaps,
        fix=fix,
    )


def fetch_and_analyze_url(
    url: str,
    *,
    fetcher: Fetcher | None = None,
    check_ucp: bool = False,
    allow_private: bool = False,
) -> dict[str, Any]:
    """Fetch a live PDP URL (with Shopify `/products/{handle}.json` probe and Playwright fallback if needed)
    and return a JSON-serializable intelligence dictionary.
    """
    own_fetcher = fetcher is None
    f = fetcher or Fetcher(allow_private=allow_private)
    try:
        res = f.get(url)
        if not res.ok:
            return {
                "ok": False,
                "url": url,
                "crawl_status": res.crawl_status.value,
                "error": res.error or f"http_{res.status}",
            }
        html = res.text
        sig = page_signals(html)
        if sig["js_shell"]:
            rendered = f.render_js(res.final_url or url)
            if rendered.ok and len(rendered.text) > len(html):
                html = rendered.text

        platform = detect_platform(html)
        shopify_prod = None
        parsed = urlparse(res.final_url or url)
        if platform == "Shopify" and "/products/" in parsed.path:
            handle = parsed.path.split("/products/", 1)[1].split("/")[0].split("?")[0]
            if handle:
                base = f"{parsed.scheme}://{parsed.netloc}"
                sp_res = f.get(f"{base}/products/{handle}.json")
                if sp_res.ok and sp_res.text.lstrip().startswith("{"):
                    try:
                        shopify_prod = json.loads(sp_res.text).get("product")
                    except Exception:
                        shopify_prod = None

        report = analyze_pdp(html, res.final_url or url, shopify_product_json=shopify_prod)
        out: dict[str, Any] = {
            "ok": True,
            "url": res.final_url or url,
            "platform": report.entity.platform,
            "crawl_status": report.bundle.crawl_status.value,
            "jsonld_variant_count": report.entity.jsonld_variant_count,
            "total_discovered_variant_count": report.entity.total_discovered_variant_count,
            "gaps": {k: g.model_dump() for k, g in report.gaps.items()},
            "fix": report.fix.model_dump(),
        }
        if check_ucp:
            base = f"{parsed.scheme}://{parsed.netloc}"
            out["ucp"] = check_ucp_opportunity(f, base)
        return out
    finally:
        if own_fetcher:
            f.close()


def _cli() -> None:
    parser = argparse.ArgumentParser(description="Ornito PDP Intelligence Pipeline CLI")
    parser.add_argument("--url", required=True, help="Target PDP canonical URL")
    parser.add_argument("--stdin", action="store_true", help="Read HTML (or JSON {html, shopify_product_json}) from stdin instead of fetching over network")
    parser.add_argument("--ucp", action="store_true", help="Also check /.well-known/ucp when fetching live")
    args = parser.parse_args()

    if args.stdin:
        raw_in = sys.stdin.read()
        html = raw_in
        shopify_json = None
        woocommerce_json = None
        if raw_in.lstrip().startswith("{"):
            try:
                payload = json.loads(raw_in)
                if isinstance(payload, dict) and "html" in payload:
                    html = str(payload.get("html") or "")
                    shopify_json = payload.get("shopify_product_json")
                    woocommerce_json = payload.get("woocommerce_product_json")
            except Exception:
                pass
        report = analyze_pdp(
            html,
            args.url,
            shopify_product_json=shopify_json,
            woocommerce_product_json=woocommerce_json,
        )
        out = {
            "ok": True,
            "url": args.url,
            "platform": report.entity.platform,
            "crawl_status": report.bundle.crawl_status.value,
            "jsonld_variant_count": report.entity.jsonld_variant_count,
            "total_discovered_variant_count": report.entity.total_discovered_variant_count,
            "gaps": {k: g.model_dump() for k, g in report.gaps.items()},
            "fix": report.fix.model_dump(),
        }
        sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
        sys.stdout.buffer.write(b"\n")
        return

    out = fetch_and_analyze_url(args.url, check_ucp=args.ucp)
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False, indent=2).encode("utf-8"))
    sys.stdout.buffer.write(b"\n")


if __name__ == "__main__":
    _cli()
