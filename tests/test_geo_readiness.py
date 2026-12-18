"""Tests for technical AI search & GEO readiness auditor."""
from __future__ import annotations

from ornito.audit.geo_readiness import (
    SEARCH_BOTS,
    TRAINING_BOTS,
    USER_FETCHERS,
    analyze_geo_readiness,
    grade_for_score,
    is_crawler_allowed,
    parse_robots_for_bots,
)


def test_training_bot_block_does_not_penalize_search_score():
    robots = """
User-agent: GPTBot
Disallow: /

User-agent: Google-Extended
Disallow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: Googlebot
Allow: /
"""
    html = """<!doctype html>
<html lang="en">
<head>
  <title>AcmeCloud — AI-Ready Workflow Platform</title>
  <meta name="description" content="Automate product workflows across teams." />
  <link rel="canonical" href="https://acmecloud.example/" />
  <link rel="alternate" hreflang="en" href="https://acmecloud.example/" />
  <link rel="alternate" hreflang="de" href="https://acmecloud.example/de/" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    "name": "AcmeCloud",
    "url": "https://acmecloud.example"
  }
  </script>
</head>
<body>
  <main><h1>AcmeCloud</h1><p>Fast workflow engine.</p></main>
</body>
</html>"""
    sitemap = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://acmecloud.example/</loc><lastmod>2026-12-10</lastmod></url>
</urlset>"""

    report = analyze_geo_readiness(
        "https://acmecloud.example/",
        html,
        robots_txt=robots,
        llms_txt="# AcmeCloud\n> Workflow platform",
        sitemap_xml=sitemap,
        now_iso="2026-12-15T00:00:00Z",
    )

    assert report.training_bots["GPTBot"].allowed is False
    assert report.training_bots["Google-Extended"].allowed is False
    for bot in SEARCH_BOTS:
        assert report.search_bots[bot].allowed is True
    assert report.score >= 85
    assert report.grade in ("A", "B")
    assert not any(f.severity == "ERROR" for f in report.findings)


def test_robots_specific_agent_overrides_wildcard_disallow():
    robots = """
User-agent: *
Disallow: /

User-agent: OAI-SearchBot
Allow: /
"""
    statuses = parse_robots_for_bots(robots)
    assert statuses["OAI-SearchBot"].allowed is True
    assert statuses["PerplexityBot"].allowed is False
    assert statuses["Claude-SearchBot"].allowed is False
    assert statuses["Googlebot"].allowed is False
    for bot in USER_FETCHERS:
        assert statuses[bot].allowed is False


def test_missing_robots_defaults_to_allowed():
    statuses = parse_robots_for_bots(None)
    for bot in SEARCH_BOTS + TRAINING_BOTS + USER_FETCHERS:
        assert statuses[bot].allowed is True
        assert statuses[bot].rule == "default_allow"


def test_noindex_and_missing_entity_schema_reduce_score_with_findings():
    html = """<!doctype html>
<html>
<head>
  <meta name="robots" content="noindex, nosnippet" />
</head>
<body><p>Private draft</p></body>
</html>"""
    report = analyze_geo_readiness(
        "https://acmecloud.example/draft",
        html,
        robots_txt="User-agent: *\nAllow: /",
        now_iso="2026-12-15T00:00:00Z",
    )
    assert report.has_noindex is True
    assert report.has_nosnippet is True
    assert report.has_entity_schema is False
    assert report.score < 65
    assert grade_for_score(report.score) in ("D", "F")
    codes = {f.code for f in report.findings}
    assert "META_NOINDEX" in codes
    assert "META_NOSNIPPET" in codes
    assert "MISSING_ENTITY_SCHEMA" in codes


def test_hreflang_and_sitemap_freshness_and_advisory_llms_txt():
    html = """<!doctype html>
<html lang="en">
<head>
  <title>Global Store</title>
  <link rel="canonical" href="https://shop.example.com/" />
  <link rel="alternate" hreflang="en-US" href="https://shop.example.com/en/" />
  <link rel="alternate" hreflang="tr-TR" href="https://shop.example.com/tr/" />
  <script type="application/ld+json">
  {"@context":"https://schema.org","@type":"Organization","name":"Example"}
  </script>
</head>
<body><h1>Example</h1></body>
</html>"""
    stale_sitemap = """<?xml version="1.0" encoding="UTF-8"?>
<urlset><url><loc>https://shop.example.com/</loc><lastmod>2025-01-01</lastmod></url></urlset>"""

    report = analyze_geo_readiness(
        "https://shop.example.com/",
        html,
        robots_txt="",
        llms_txt=None,
        sitemap_xml=stale_sitemap,
        now_iso="2026-12-15T00:00:00Z",
    )
    assert "en-us" in report.hreflang_locales
    assert "tr-tr" in report.hreflang_locales
    assert report.sitemap_fresh is False
    assert report.has_llms_txt is False
    llms_findings = [f for f in report.findings if f.code == "LLMS_TXT_MISSING"]
    assert len(llms_findings) == 1
    assert llms_findings[0].severity == "INFO"
    stale_findings = [f for f in report.findings if f.code == "SITEMAP_STALE"]
    assert len(stale_findings) == 1
    assert stale_findings[0].severity == "WARNING"


def test_empty_or_malformed_html_does_not_crash():
    report = analyze_geo_readiness("https://broken.example/", "<<<not html>>>")
    assert 0 <= report.score <= 100
    assert report.grade in ("A", "B", "C", "D", "F")


def test_is_crawler_allowed_respects_ornitobot_and_wildcard_disallow():
    assert is_crawler_allowed(None, "OrnitoBot") is True
    assert is_crawler_allowed("User-agent: *\nDisallow: /", "OrnitoBot") is False
    assert is_crawler_allowed("User-agent: OrnitoBot\nDisallow: /", "OrnitoBot") is False
    assert (
        is_crawler_allowed(
            "User-agent: *\nDisallow: /\n\nUser-agent: OrnitoBot\nAllow: /",
            "OrnitoBot",
        )
        is True
    )


def test_opengraph_html_lang_and_empty_llms_txt_checks():
    html = """<!doctype html>
<html>
<head>
  <title>Bare Page</title>
  <meta name="description" content="Desc" />
  <link rel="canonical" href="https://bare.example/" />
  <script type="application/ld+json">
  {"@context":"https://schema.org","@type":"Organization","name":"Bare"}
  </script>
</head>
<body><h1>Bare</h1></body>
</html>"""
    report = analyze_geo_readiness(
        "https://bare.example/",
        html,
        robots_txt="User-agent: *\nDisallow: /",
        llms_txt="hi",
        now_iso="2026-12-15T00:00:00Z",
    )
    assert report.has_html_lang is False
    assert report.has_opengraph is False
    assert report.has_llms_txt is True
    codes = {f.code for f in report.findings}
    assert "MISSING_HTML_LANG" in codes
    assert "MISSING_OPENGRAPH" in codes
    assert "EMPTY_LLMS_TXT" in codes
    assert "ROBOTS_WILDCARD_DISALLOW" in codes


def test_complete_opengraph_and_llms_full_txt_detected():
    html = """<!doctype html>
<html lang="tr">
<head>
  <title>Rich Brand</title>
  <meta name="description" content="Rich desc" />
  <meta property="og:title" content="Rich Brand" />
  <meta property="og:description" content="Rich desc" />
  <link rel="canonical" href="https://rich.example/" />
  <script type="application/ld+json">
  {"@context":"https://schema.org","@type":"Organization","name":"Rich"}
  </script>
</head>
<body><h1>Rich</h1></body>
</html>"""
    report = analyze_geo_readiness(
        "https://rich.example/",
        html,
        llms_txt="# Rich Brand\nA comprehensive directory of products, pricing, and documentation.",
        llms_full_txt="# Full docs",
    )
    assert report.has_html_lang is True
    assert report.has_opengraph is True
    assert report.has_llms_full_txt is True
    codes = {f.code for f in report.findings}
    assert "MISSING_HTML_LANG" not in codes
    assert "MISSING_OPENGRAPH" not in codes
    assert "EMPTY_LLMS_TXT" not in codes


def test_catalog_user_agent_url_not_polluted_by_semicolon():
    from ornito.audit.catalog.config import USER_AGENT

    assert "/bot;" not in USER_AGENT
    assert "+https://ornitorank.me/bot " in USER_AGENT
