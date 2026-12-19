"""Tests for SVG score badge, Markdown PR summary, and self-contained HTML reports."""
from __future__ import annotations

from ornito.audit.unified import audit_bundle
from ornito.reports import render_html_report, render_markdown_report, render_score_badge_svg


def test_render_score_badge_svg_colors_and_escaping():
    svg_high = render_score_badge_svg(92, label="Ornito <AI> & SEO")
    assert "<svg" in svg_high and "</svg>" in svg_high
    assert "#16a34a" in svg_high
    assert "92/100" in svg_high
    assert "Ornito &lt;AI&gt; &amp; SEO" in svg_high

    svg_mid = render_score_badge_svg(68)
    assert "#d97706" in svg_mid

    svg_low = render_score_badge_svg(35)
    assert "#dc2626" in svg_low


def test_render_markdown_and_html_reports_are_safe_and_complete():
    html_input = """<!doctype html>
<html>
<head>
  <title>Widget <script>alert(1)</script></title>
  <link rel="canonical" href="https://shop.example.com/products/widget" />
  <script src="https://cdn.shopify.com/s/files/1/theme.js"></script>
  <script type="application/ld+json">
  {"@context":"https://schema.org","@type":"Product","name":"Widget","offers":{"@type":"Offer","price":"49.00","priceCurrency":"USD"}}
  </script>
</head>
<body><h1>Widget</h1><p>Free shipping over $50. 30-day returns.</p></body>
</html>"""
    report = audit_bundle(
        "https://shop.example.com/products/widget",
        html_input,
        robots_txt="User-agent: *\nAllow: /",
    )

    md = render_markdown_report(report)
    assert "OrnitoRank Audit" in md
    assert "OAI-SearchBot" in md
    assert "```json" in md
    assert "shop.example.com" in md

    html_out = render_html_report(report)
    assert "<!doctype html>" in html_out.lower()
    assert "ornitorank.me" in html_out
    assert "https://cdn." not in html_out
    assert "<script>alert(1)</script>" not in html_out


def test_render_sarif_report_schema_and_cli_flag(tmp_path):
    import json
    from ornito.cli import main
    from ornito.reports.renderer import render_sarif_report

    html_input = """<!doctype html>
<html>
<head>
  <title>Sample Site</title>
</head>
<body><h1>Sample</h1></body>
</html>"""
    report = audit_bundle(
        "https://shop.example.com/sample",
        html_input,
        robots_txt="User-agent: OAI-SearchBot\nDisallow: /",
    )

    sarif_str = render_sarif_report(report)
    doc = json.loads(sarif_str)

    assert doc["version"] == "2.1.0"
    assert doc["$schema"] == "https://json.schemastore.org/sarif-2.1.0.json"
    assert len(doc["runs"]) == 1
    driver = doc["runs"][0]["tool"]["driver"]
    assert driver["name"] == "OrnitoRank"
    assert len(driver["rules"]) > 0

    results = doc["runs"][0]["results"]
    assert len(results) > 0
    first_res = results[0]
    assert "ruleId" in first_res
    assert first_res["level"] in ("error", "warning", "note")
    assert "locations" in first_res

    # Test CLI --sarif flag
    sample_html = tmp_path / "sample.html"
    sample_html.write_text(html_input, encoding="utf-8")
    sarif_out = tmp_path / "report.sarif"

    ret = main(["audit", str(sample_html), "--sarif", str(sarif_out)])
    assert ret == 0
    assert sarif_out.is_file()
    cli_doc = json.loads(sarif_out.read_text(encoding="utf-8"))
    assert cli_doc["version"] == "2.1.0"
