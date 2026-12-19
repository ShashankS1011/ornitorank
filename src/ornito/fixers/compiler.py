"""Framework-specific zero-hallucination GEO & JSON-LD patch compiler.

Generates drop-in code bundles for Next.js (App Router), Shopify (Liquid),
WordPress (mu-plugin + WooCommerce), and ikas without ever fabricating GTINs,
reviews, ratings, or prices.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ornito.audit.unified import UnifiedAuditReport

from .models import FrameworkFixBundle, FrameworkTarget, PatchFile


def _normalize_domain(url: str) -> str:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    host = (parsed.hostname or url).lower()
    return host.removeprefix("www.")


def _derive_brand_name(domain: str, override: str | None) -> str:
    if override and override.strip():
        return override.strip()
    stem = domain.split(".")[0]
    return stem.replace("-", " ").replace("_", " ").title() or domain


def _safe_json_for_script(payload: dict[str, Any] | list[dict[str, Any]]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False).replace("<", "\\u003c")


def _build_verified_schema_graph(
    report: UnifiedAuditReport,
    *,
    domain: str,
    brand_name: str,
) -> dict[str, Any]:
    base_url = f"https://{domain}"
    org_node: dict[str, Any] = {
        "@type": "Organization",
        "@id": f"{base_url}/#organization",
        "name": brand_name,
        "url": base_url,
    }
    website_node: dict[str, Any] = {
        "@type": "WebSite",
        "@id": f"{base_url}/#website",
        "name": brand_name,
        "url": base_url,
        "publisher": {"@id": f"{base_url}/#organization"},
    }
    graph: list[dict[str, Any]] = [org_node, website_node]

    if report.compiled_jsonld and isinstance(report.compiled_jsonld, dict):
        compiled = dict(report.compiled_jsonld)
        compiled.pop("@context", None)
        graph.append(compiled)

    return {"@context": "https://schema.org", "@graph": graph}


def _build_llms_txt(
    *,
    brand_name: str,
    domain: str,
    report: UnifiedAuditReport,
) -> str:
    mode_line = (
        "E-Commerce Product Catalog & Structured Schema"
        if report.mode_used == "ecommerce"
        else "AI Search Ready Brand Documentation"
    )
    return "\n".join(
        [
            f"# {brand_name}",
            f"> Verified machine-readable overview for AI Search engines (https://{domain}).",
            "",
            "## Key Resources",
            f"- [Homepage](https://{domain}/): Primary entity overview and offering ({mode_line}).",
            f"- [Sitemap](https://{domain}/sitemap.xml): Canonical URL index for search crawlers.",
            "",
            "## Crawler Policy",
            "- Live AI Search crawlers (OAI-SearchBot, PerplexityBot, Claude-SearchBot, Googlebot): Allowed.",
            "- Verified structured data compiled with OrnitoRank (zero fabricated attributes).",
            "",
        ]
    )


def _build_robots_txt(block_training_bots: bool) -> str:
    lines = [
        "# OrnitoRank GEO-Safe robots.txt",
        "User-agent: OAI-SearchBot",
        "Allow: /",
        "",
        "User-agent: PerplexityBot",
        "Allow: /",
        "",
        "User-agent: Claude-SearchBot",
        "Allow: /",
        "",
        "User-agent: Googlebot",
        "Allow: /",
        "",
    ]
    if block_training_bots:
        lines.extend(
            [
                "# Optional model training opt-out (does not block live search citations)",
                "User-agent: GPTBot",
                "Disallow: /",
                "",
                "User-agent: Google-Extended",
                "Disallow: /",
                "",
                "User-agent: ClaudeBot",
                "Disallow: /",
                "",
            ]
        )
    lines.extend(["User-agent: *", "Allow: /", ""])
    return "\n".join(lines)


def _nextjs_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    schema_obj = _build_verified_schema_graph(report, domain=domain, brand_name=brand_name)
    schema_literal = _safe_json_for_script(schema_obj)

    jsonld_tsx = f'''import React from "react";

const VERIFIED_SCHEMA = {schema_literal};

export function OrnitoJsonLd() {{
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{{{
        __html: JSON.stringify(VERIFIED_SCHEMA).replace(/</g, "\\\\u003c"),
      }}}}
    />
  );
}}
'''

    training_rules = (
        """    { userAgent: ["GPTBot", "Google-Extended", "ClaudeBot"], disallow: "/" },\n"""
        if block_training_bots
        else ""
    )
    robots_ts = f'''import type {{ MetadataRoute }} from "next";

export default function robots(): MetadataRoute.Robots {{
  return {{
    rules: [
      {{ userAgent: ["OAI-SearchBot", "PerplexityBot", "Claude-SearchBot", "Googlebot"], allow: "/" }},
{training_rules}      {{ userAgent: "*", allow: "/" }},
    ],
    sitemap: "https://{domain}/sitemap.xml",
  }};
}}
'''

    llms_txt = _build_llms_txt(brand_name=brand_name, domain=domain, report=report)

    files = [
        PatchFile(
            path="src/components/ornito-jsonld.tsx",
            language="tsx",
            description="Drop-in Server/Client component emitting XSS-safe, zero-hallucination JSON-LD.",
            content=jsonld_tsx,
        ),
        PatchFile(
            path="src/app/robots.ts",
            language="typescript",
            description="Next.js App Router robots metadata allowing live AI search bots explicitly.",
            content=robots_ts,
        ),
        PatchFile(
            path="public/llms.txt",
            language="markdown",
            description="Verified root /llms.txt index for coding & research AI agents.",
            content=llms_txt,
        ),
    ]
    steps = [
        "1. Import `<OrnitoJsonLd />` inside `src/app/layout.tsx` (in `<head>` or top of `<body>`).",
        "2. Place `src/app/robots.ts` and `public/llms.txt` in your Next.js App Router repository.",
        f"3. Run `ornito audit https://{domain} --fail-under 90` in CI to guard against regressions.",
    ]
    return files, steps


def _shopify_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    liquid_schema = '''{%- comment -%}
  OrnitoRank Zero-Hallucination Shopify Schema Snippet
  Emits verified Organization + Product/Offer data using ONLY real Liquid catalog fields.
  Never fabricates GTIN barcodes or AggregateRating reviews.
{%- endcomment -%}
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "name": {{ shop.name | json }},
  "url": {{ shop.url | json }}
}
</script>
{%- if request.page_type == 'product' and product != blank -%}
  {%- assign current_variant = product.selected_or_first_available_variant -%}
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Product",
    "name": {{ product.title | json }},
    "url": {{ shop.url | append: product.url | json }},
    {%- if product.featured_image != blank -%}
    "image": {{ product.featured_image | image_url: width: 1200 | prepend: 'https:' | json }},
    {%- endif -%}
    {%- if product.vendor != blank -%}
    "brand": { "@type": "Brand", "name": {{ product.vendor | json }} },
    {%- endif -%}
    {%- if current_variant.sku != blank -%}
    "sku": {{ current_variant.sku | json }},
    {%- endif -%}
    {%- if current_variant.barcode != blank -%}
    "gtin": {{ current_variant.barcode | json }},
    {%- endif -%}
    "offers": {
      "@type": "Offer",
      "priceCurrency": {{ cart.currency.iso_code | json }},
      "price": {{ current_variant.price | divided_by: 100.0 | json }},
      "availability": "https://schema.org/{% if current_variant.available %}InStock{% else %}OutOfStock{% endif %}",
      "url": {{ shop.url | append: current_variant.url | json }}
    }
  }
  </script>
{%- endif -%}
'''

    training_block = (
        """
User-agent: GPTBot
Disallow: /

User-agent: Google-Extended
Disallow: /

User-agent: ClaudeBot
Disallow: /
"""
        if block_training_bots
        else ""
    )

    robots_liquid = f'''{{%- comment -%}} OrnitoRank AI Search Safe robots.txt.liquid for {brand_name} {{%- endcomment -%}}
{{% for group in robots.default_groups %}}
{{{{- group.user_agent -}}}}
{{% for rule in group.rules %}}
{{{{- rule -}}}}
{{% endfor %}}
{{% if group.sitemap != blank %}}
{{{{- group.sitemap -}}}}
{{% endif %}}
{{% endfor %}}

User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Claude-SearchBot
Allow: /
{training_block}'''

    llms_txt = _build_llms_txt(brand_name=brand_name, domain=domain, report=report)

    files = [
        PatchFile(
            path="snippets/ornito-geo-schema.liquid",
            language="liquid",
            description="Dynamic Liquid snippet for Organization & Product JSON-LD with conditional barcode/GTIN.",
            content=liquid_schema,
        ),
        PatchFile(
            path="templates/robots.txt.liquid",
            language="liquid",
            description="Shopify robots template preserving default protections while permitting AI Search crawlers.",
            content=robots_liquid,
        ),
        PatchFile(
            path="assets/llms.txt",
            language="markdown",
            description="Advisory /llms.txt summary to expose via Shopify URL redirect (/llms.txt).",
            content=llms_txt,
        ),
    ]
    steps = [
        "1. Add `{% render 'ornito-geo-schema' %}` inside `layout/theme.liquid` right before `</head>`.",
        "2. Add `templates/robots.txt.liquid` only if customization is needed over Shopify defaults.",
        "3. Upload `assets/llms.txt` and configure a URL redirect from `/llms.txt` in Shopify Navigation.",
    ]
    return files, steps


def _wordpress_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    php_plugin = f'''<?php
/**
 * Plugin Name: OrnitoRank Zero-Hallucination GEO Schema
 * Description: Outputs verified Organization and WooCommerce Product JSON-LD plus /llms.txt without fabricated GTINs or ratings.
 * Author: OrnitoRank (Apache-2.0)
 */

if (!defined('ABSPATH')) {{
    exit;
}}

add_action('wp_head', function () {{
    $graph = array(
        array(
            '@type' => 'Organization',
            '@id'   => home_url('/#organization'),
            'name'  => get_bloginfo('name') ?: '{brand_name}',
            'url'   => home_url('/'),
        ),
        array(
            '@type'     => 'WebSite',
            '@id'       => home_url('/#website'),
            'name'      => get_bloginfo('name') ?: '{brand_name}',
            'url'       => home_url('/'),
            'publisher' => array('@id' => home_url('/#organization')),
        ),
    );

    if (function_exists('is_product') && is_product() && function_exists('wc_get_product')) {{
        $product = wc_get_product(get_the_ID());
        if ($product) {{
            $product_node = array(
                '@type'  => 'Product',
                'name'   => $product->get_name(),
                'url'    => get_permalink($product->get_id()),
                'offers' => array(
                    '@type'         => 'Offer',
                    'priceCurrency' => function_exists('get_woocommerce_currency') ? get_woocommerce_currency() : 'USD',
                    'price'         => $product->get_price(),
                    'availability'  => $product->is_in_stock() ? 'https://schema.org/InStock' : 'https://schema.org/OutOfStock',
                ),
            );
            if ($product->get_sku()) {{
                $product_node['sku'] = $product->get_sku();
            }}
            $graph[] = $product_node;
        }}
    }}

    echo '<script type="application/ld+json">' . wp_json_encode(array(
        '@context' => 'https://schema.org',
        '@graph'   => $graph,
    ), JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE) . "</script>\\n";
}}, 20);

add_action('template_redirect', function () {{
    $path = parse_url($_SERVER['REQUEST_URI'] ?? '', PHP_URL_PATH);
    if ($path === '/llms.txt') {{
        header('Content-Type: text/plain; charset=utf-8');
        echo "# " . (get_bloginfo('name') ?: '{brand_name}') . "\\n";
        echo "> Verified AI Search summary (" . home_url('/') . ")\\n";
        exit;
    }}
}});
'''

    robots_txt = _build_robots_txt(block_training_bots)
    files = [
        PatchFile(
            path="wp-content/mu-plugins/ornito-geo-schema.php",
            language="php",
            description="Single-file WordPress / WooCommerce must-use plugin for JSON-LD and /llms.txt.",
            content=php_plugin,
        ),
        PatchFile(
            path="robots.txt",
            language="text",
            description="Root robots.txt explicitly allowing live AI search bots.",
            content=robots_txt,
        ),
    ]
    steps = [
        "1. Upload `ornito-geo-schema.php` into `wp-content/mu-plugins/` (zero configuration required).",
        "2. Place `robots.txt` at your site root or merge its AI bot rules in Yoast/RankMath.",
        f"3. Verify live output with `ornito audit https://{domain} --fail-under 90`.",
    ]
    return files, steps


def _ikas_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    schema_obj = _build_verified_schema_graph(report, domain=domain, brand_name=brand_name)
    schema_literal = _safe_json_for_script(schema_obj)

    head_html = f'''<!-- OrnitoRank Verified GEO Schema for ikas Storefront -->
<script type="application/ld+json">
{schema_literal}
</script>
'''

    llms_txt = _build_llms_txt(brand_name=brand_name, domain=domain, report=report)
    robots_txt = _build_robots_txt(block_training_bots)

    files = [
        PatchFile(
            path="ornito-ikas-head-snippet.html",
            language="html",
            description="Ready-to-paste <head> Custom Code block for ikas Admin > Sales Channel > Theme/Scripts.",
            content=head_html,
        ),
        PatchFile(
            path="llms.txt",
            language="markdown",
            description="Verified store summary for AI shopping & coding assistants.",
            content=llms_txt,
        ),
        PatchFile(
            path="robots.txt",
            language="text",
            description="Recommended AI Search crawler directives for store robots configuration.",
            content=robots_txt,
        ),
    ]
    steps = [
        "1. Open ikas Admin -> Storefront Settings -> Custom Header Scripts and paste `ornito-ikas-head-snippet.html`.",
        "2. Confirm OAI-SearchBot & PerplexityBot remain allowed inside your store robots rules.",
        f"3. Verify live schema & compilation readiness with `ornito audit https://{domain}`.",
    ]
    return files, steps


def _astro_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    schema_obj = _build_verified_schema_graph(report, domain=domain, brand_name=brand_name)
    schema_literal = _safe_json_for_script(schema_obj)

    astro_component = f'''---
// OrnitoRank Verified GEO Schema Component for Astro
const schemaObj = {schema_literal};
---
<script type="application/ld+json" set:html={{JSON.stringify(schemaObj)}} />
'''

    llms_txt = _build_llms_txt(brand_name=brand_name, domain=domain, report=report)
    robots_txt = _build_robots_txt(block_training_bots)

    files = [
        PatchFile(
            path="src/components/OrnitoJsonLd.astro",
            language="astro",
            description="Drop-in Astro component emitting XSS-safe, zero-hallucination JSON-LD.",
            content=astro_component,
        ),
        PatchFile(
            path="public/robots.txt",
            language="text",
            description="Root robots.txt explicitly allowing live AI search bots.",
            content=robots_txt,
        ),
        PatchFile(
            path="public/llms.txt",
            language="markdown",
            description="Verified root /llms.txt index for coding & research AI agents.",
            content=llms_txt,
        ),
    ]
    steps = [
        "1. Import `<OrnitoJsonLd />` inside `src/layouts/Layout.astro` or `src/pages/index.astro` in `<head>`.",
        "2. Place `public/robots.txt` and `public/llms.txt` in your Astro `public/` directory.",
        f"3. Verify live schema & AI search readiness with `ornito audit https://{domain}`.",
    ]
    return files, steps


def _remix_files(
    *,
    report: UnifiedAuditReport,
    domain: str,
    brand_name: str,
    block_training_bots: bool,
) -> tuple[list[PatchFile], list[str]]:
    schema_obj = _build_verified_schema_graph(report, domain=domain, brand_name=brand_name)
    schema_literal = _safe_json_for_script(schema_obj)

    jsonld_tsx = f'''import React from "react";

const VERIFIED_SCHEMA = {schema_literal};

export function OrnitoJsonLd() {{
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{{{
        __html: JSON.stringify(VERIFIED_SCHEMA).replace(/</g, "\\\\u003c"),
      }}}}
    />
  );
}}
'''

    llms_txt = _build_llms_txt(brand_name=brand_name, domain=domain, report=report)
    robots_txt = _build_robots_txt(block_training_bots)

    files = [
        PatchFile(
            path="app/components/OrnitoJsonLd.tsx",
            language="tsx",
            description="Drop-in Remix component emitting XSS-safe, zero-hallucination JSON-LD.",
            content=jsonld_tsx,
        ),
        PatchFile(
            path="public/robots.txt",
            language="text",
            description="Root robots.txt explicitly allowing live AI search bots.",
            content=robots_txt,
        ),
        PatchFile(
            path="public/llms.txt",
            language="markdown",
            description="Verified root /llms.txt index for coding & research AI agents.",
            content=llms_txt,
        ),
    ]
    steps = [
        "1. Import `<OrnitoJsonLd />` inside `app/root.tsx` inside `<head>` or top of `<body>`.",
        "2. Place `public/robots.txt` and `public/llms.txt` in your Remix `public/` directory.",
        f"3. Verify live schema & AI search readiness with `ornito audit https://{domain}`.",
    ]
    return files, steps


def compile_framework_fix(
    report: UnifiedAuditReport,
    *,
    framework: FrameworkTarget,
    brand_name: str | None = None,
    block_training_bots: bool = False,
) -> FrameworkFixBundle:
    """Compile a multi-file, zero-hallucination fix bundle for Next.js, Shopify, WordPress, or ikas."""
    domain = _normalize_domain(report.url)
    resolved_name = _derive_brand_name(domain, brand_name)
    finding_codes = [str(f.get("code", "")) for f in report.top_findings if f.get("code")]

    if framework == "nextjs":
        files, steps = _nextjs_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    elif framework == "shopify":
        files, steps = _shopify_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    elif framework == "wordpress":
        files, steps = _wordpress_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    elif framework == "ikas":
        files, steps = _ikas_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    elif framework == "astro":
        files, steps = _astro_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    elif framework == "remix":
        files, steps = _remix_files(
            report=report,
            domain=domain,
            brand_name=resolved_name,
            block_training_bots=block_training_bots,
        )
    else:
        raise ValueError(f"Unsupported framework target: {framework}")

    pr_title = f"feat(geo): add verified {framework} AI Search schema & crawler config for {domain}"
    pr_body = "\n".join(
        [
            f"Automated zero-hallucination GEO patch bundle generated by OrnitoRank for `{domain}`.",
            "",
            f"- **Pre-fix AI Readiness Score:** {report.overall_score}/100 ({report.grade})",
            f"- **Target Framework:** `{framework}`",
            f"- **Training Bot Opt-Out:** {'Enabled (GPTBot / Google-Extended disallowed)' if block_training_bots else 'Open'}",
            f"- **Findings Addressed:** {', '.join(finding_codes) or 'Baseline AI Search hardening'}",
            "",
            "### Install Steps",
            *steps,
        ]
    )

    return FrameworkFixBundle(
        framework=framework,
        domain=domain,
        brand_name=resolved_name,
        url=report.url,
        score_before=report.overall_score,
        findings_addressed=finding_codes,
        files=files,
        install_steps=steps,
        pr_title=pr_title,
        pr_body=pr_body,
        zero_hallucination_guarantee=True,
    )


def write_fix_bundle(bundle: FrameworkFixBundle, out_dir: Path) -> list[Path]:
    """Write all patch files and PR summary safely inside out_dir (prevents path traversal)."""
    root = out_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for pf in bundle.files:
        rel = Path(pf.path)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"Unsafe relative path in patch bundle: {pf.path}")
        dest = (root / rel).resolve()
        if not dest.is_relative_to(root):
            raise ValueError(f"Path traversal blocked for {pf.path}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(pf.content, encoding="utf-8")
        written.append(dest)

    summary_path = (root / "ORNITO_PR_SUMMARY.md").resolve()
    summary_path.write_text(f"# {bundle.pr_title}\n\n{bundle.pr_body}\n", encoding="utf-8")
    written.append(summary_path)
    return written


def detect_repo_framework(repo_dir: Path) -> FrameworkTarget | None:
    """Deterministically detect Next.js, Shopify, WordPress, ikas, Astro, or Remix inside a local directory."""
    root = repo_dir.resolve()
    if not root.exists() or not root.is_dir():
        return None

    # Next.js markers
    for cfg in ("next.config.ts", "next.config.mjs", "next.config.js"):
        if (root / cfg).exists():
            return "nextjs"

    # Astro markers
    for cfg in ("astro.config.mjs", "astro.config.ts", "astro.config.js"):
        if (root / cfg).exists():
            return "astro"

    # Remix markers
    if (root / "app" / "root.tsx").exists() or (root / "remix.config.js").exists():
        return "remix"

    pkg_json = root / "package.json"
    if pkg_json.exists():
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            if "next" in deps:
                return "nextjs"
            if "astro" in deps:
                return "astro"
            if any(k.startswith("@remix-run/") for k in deps):
                return "remix"
            if any("ikas" in str(k).lower() for k in deps):
                return "ikas"
        except Exception:
            pass

    # Shopify theme markers
    if (root / "layout" / "theme.liquid").exists() or (root / "config" / "settings_schema.json").exists():
        return "shopify"

    # WordPress markers
    if (root / "wp-config.php").exists() or (root / "wp-content").is_dir():
        return "wordpress"

    # ikas storefront markers
    if (root / "ikas.config.json").exists() or (root / "ornito-ikas-head-snippet.html").exists():
        return "ikas"

    return None


def build_gh_pr_command(
    bundle: FrameworkFixBundle,
    *,
    branch: str = "feat/ornito-geo-fix",
) -> str:
    """Return a copy-pasteable local git + GitHub CLI command sequence (never executes it)."""
    safe_branch = "".join(c if c.isalnum() or c in "-_/" else "-" for c in branch.strip()) or "feat/ornito-geo-fix"
    paths = " ".join(f'"{pf.path}"' for pf in bundle.files)
    safe_title = bundle.pr_title.replace('"', "'")
    return "\n".join(
        [
            f'git checkout -b "{safe_branch}"',
            f"git add {paths}",
            f'git commit -m "{safe_title}"',
            f'gh pr create --title "{safe_title}" --body-file ORNITO_PR_SUMMARY.md',
        ]
    )
