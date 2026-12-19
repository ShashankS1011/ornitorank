"""TDD tests for framework-specific zero-hallucination fixers, CLI --framework, and MCP tool."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ornito.audit.unified import audit_bundle
from ornito.cli import main as cli_main
from ornito.fixers import (
    FrameworkFixBundle,
    PatchFile,
    build_gh_pr_command,
    compile_framework_fix,
    detect_repo_framework,
    write_fix_bundle,
)
from ornito.mcp_server import handle_request

SAMPLE_STORE_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>Nordic Bottle Store</title>
  <meta name="description" content="Insulated titanium bottles for everyday use." />
</head>
<body>
  <h1>Alpine 1L Bottle</h1>
  <p>Price: $49.00</p>
</body>
</html>
"""


@pytest.mark.parametrize("framework", ["nextjs", "shopify", "wordpress", "ikas", "astro", "remix"])
def test_compile_framework_fix_all_targets_zero_hallucination(framework: str):
    report = audit_bundle("https://nordicbottle.example/", SAMPLE_STORE_HTML, mode="auto")
    bundle = compile_framework_fix(
        report,
        framework=framework,  # type: ignore[arg-type]
        brand_name="Nordic Bottle",
        block_training_bots=True,
    )

    assert bundle.framework == framework
    assert bundle.domain == "nordicbottle.example"
    assert bundle.zero_hallucination_guarantee is True
    assert len(bundle.files) >= 2
    assert len(bundle.install_steps) >= 2

    joined = "\n".join(f.content for f in bundle.files)
    # Must never fabricate reviews or fake 13-digit GTIN barcodes
    assert "aggregateRating" not in joined
    assert "gtin13" not in joined
    assert "OAI-SearchBot" in joined
    assert "GPTBot" in joined

    if framework == "shopify":
        schema_file = next(f for f in bundle.files if f.path.endswith("ornito-geo-schema.liquid"))
        assert "variant.barcode != blank" in schema_file.content
        assert "shop.name | json" in schema_file.content


def test_nextjs_robots_respects_training_bot_toggle():
    report = audit_bundle("https://acmecloud.example/", "<html><head><title>Acme</title></head></html>")
    open_bundle = compile_framework_fix(report, framework="nextjs", block_training_bots=False)
    robots_open = next(f.content for f in open_bundle.files if f.path == "src/app/robots.ts")
    assert "OAI-SearchBot" in robots_open
    assert "GPTBot" not in robots_open

    optout_bundle = compile_framework_fix(report, framework="nextjs", block_training_bots=True)
    robots_optout = next(f.content for f in optout_bundle.files if f.path == "src/app/robots.ts")
    assert "GPTBot" in robots_optout
    assert "Google-Extended" in robots_optout


def test_write_fix_bundle_writes_safely_and_blocks_traversal(tmp_path: Path):
    report = audit_bundle("https://acmecloud.example/", "<html><head><title>Acme</title></head></html>")
    bundle = compile_framework_fix(report, framework="nextjs")
    written = write_fix_bundle(bundle, tmp_path)
    assert any(p.name == "ORNITO_PR_SUMMARY.md" for p in written)
    assert (tmp_path / "src/components/ornito-jsonld.tsx").exists()

    bad_bundle = FrameworkFixBundle(
        framework="nextjs",
        domain="acmecloud.example",
        brand_name="Acme",
        url="https://acmecloud.example/",
        score_before=50,
        files=[PatchFile(path="../../escape.txt", language="text", description="bad", content="x")],
        pr_title="bad",
        pr_body="bad",
    )
    with pytest.raises(ValueError):
        write_fix_bundle(bad_bundle, tmp_path)


def test_cli_fix_framework_and_mcp_compile_framework_fix(tmp_path: Path, capsys):
    html_file = tmp_path / "page.html"
    html_file.write_text(SAMPLE_STORE_HTML, encoding="utf-8")
    out_dir = tmp_path / "patch-out"

    rc = cli_main(
        [
            "fix",
            str(html_file),
            "--framework",
            "ikas",
            "--out-dir",
            str(out_dir),
            "--block-training-bots",
            "--json",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["framework"] == "ikas"
    assert (out_dir / "ornito-ikas-head-snippet.html").exists()
    assert (out_dir / "ORNITO_PR_SUMMARY.md").exists()

    mcp_resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "ornito_compile_framework_fix",
                "arguments": {
                    "url": "https://nordicbottle.example/",
                    "html": SAMPLE_STORE_HTML,
                    "framework": "wordpress",
                    "block_training_bots": True,
                },
            },
        }
    )
    assert mcp_resp is not None
    mcp_bundle = json.loads(mcp_resp["result"]["content"][0]["text"])
    assert mcp_bundle["framework"] == "wordpress"
    assert any(f["path"] == "wp-content/mu-plugins/ornito-geo-schema.php" for f in mcp_bundle["files"])


def test_detect_repo_framework_and_pr_command(tmp_path: Path, capsys):
    nx_dir = tmp_path / "next_app"
    nx_dir.mkdir()
    (nx_dir / "next.config.ts").write_text("export default {};", encoding="utf-8")
    assert detect_repo_framework(nx_dir) == "nextjs"

    sh_dir = tmp_path / "shopify_theme"
    (sh_dir / "layout").mkdir(parents=True)
    (sh_dir / "layout" / "theme.liquid").write_text("<html></html>", encoding="utf-8")
    assert detect_repo_framework(sh_dir) == "shopify"

    wp_dir = tmp_path / "wp_site"
    (wp_dir / "wp-content").mkdir(parents=True)
    assert detect_repo_framework(wp_dir) == "wordpress"

    astro_dir = tmp_path / "astro_site"
    astro_dir.mkdir()
    (astro_dir / "astro.config.mjs").write_text("export default {};", encoding="utf-8")
    assert detect_repo_framework(astro_dir) == "astro"

    remix_dir = tmp_path / "remix_site"
    (remix_dir / "app").mkdir(parents=True)
    (remix_dir / "app" / "root.tsx").write_text("export default function App() {}", encoding="utf-8")
    assert detect_repo_framework(remix_dir) == "remix"

    empty_dir = tmp_path / "unknown"
    empty_dir.mkdir()
    assert detect_repo_framework(empty_dir) is None

    html_file = tmp_path / "sample.html"
    html_file.write_text(SAMPLE_STORE_HTML, encoding="utf-8")
    rc = cli_main(
        [
            "fix",
            str(html_file),
            "--repo-dir",
            str(nx_dir),
            "--pr-command",
            "--json",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["framework"] == "nextjs"
    assert "gh pr create" in out["pr_command"]
    assert (nx_dir / "src" / "components" / "ornito-jsonld.tsx").exists()

    report = audit_bundle("https://acme.example/", SAMPLE_STORE_HTML)
    pr_str = build_gh_pr_command(compile_framework_fix(report, framework="nextjs"))
    assert "git checkout -b" in pr_str
