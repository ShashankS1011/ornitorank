"""OrnitoRank Developer CLI (`ornito`)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from ornito import __version__
from ornito.audit.catalog.compiler import render_csv_string
from ornito.audit.catalog.pipeline import analyze_pdp, fetch_and_analyze_url
from ornito.audit.unified import UnifiedAuditReport, audit_bundle, audit_url
from ornito.benchmark import (
    BENCHMARK_TARGETS,
    load_benchmark_targets,
    write_benchmark_artifacts,
)
from ornito.benchmark import runner as benchmark_runner
from ornito.fixers import (
    build_gh_pr_command,
    compile_framework_fix,
    detect_repo_framework,
    write_fix_bundle,
)
from ornito.loop.drafter import approve_draft, build_rolling_draft
from ornito.loop.finder import find_opportunities
from ornito.loop.gsc_client import load_gsc_rows
from ornito.loop.models import Opportunity
from ornito.loop.watcher import evaluate_watch, register_watch
from ornito.mcp_server import main as mcp_main
from ornito.prospect import prospect_targets
from ornito.reports.badge import render_score_badge_svg
from ornito.reports.renderer import (
    render_html_report,
    render_markdown_report,
    render_pr_comment,
    render_sarif_report,
)
from ornito.telemetry import classify_ai_referral, classify_bot, generate_telemetry_snippet
from ornito.visibility.engine import process_and_persist


def _run_audit_target(target: str, mode: str, *, allow_private: bool = False) -> UnifiedAuditReport:
    path = Path(target)
    if path.exists() and path.is_file():
        html = path.read_text(encoding="utf-8", errors="replace")
        return audit_bundle(f"https://example.com/{path.name}", html, mode=mode)
    return audit_url(target, mode=mode, allow_private=allow_private)


def _cmd_audit(args: argparse.Namespace) -> int:
    report = _run_audit_target(
        args.target,
        args.mode,
        allow_private=bool(getattr(args, "allow_private", False)),
    )

    if args.markdown:
        Path(args.markdown).write_text(render_markdown_report(report), encoding="utf-8")
    if getattr(args, "pr_comment", None):
        Path(args.pr_comment).write_text(
            render_pr_comment(report, fail_under=args.fail_under),
            encoding="utf-8",
        )
    if getattr(args, "sarif", None):
        Path(args.sarif).write_text(render_sarif_report(report), encoding="utf-8")
    if args.html:
        Path(args.html).write_text(render_html_report(report), encoding="utf-8")
    if args.badge:
        Path(args.badge).write_text(render_score_badge_svg(report.overall_score), encoding="utf-8")

    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(
            f"OrnitoRank Audit | {report.url} | Score: {report.overall_score}/100 ({report.grade}) "
            f"| Mode: {report.mode_used} | Findings: {len(report.top_findings)}"
        )

    if args.fail_under is not None and report.overall_score < args.fail_under:
        return 2
    return 0


def _cmd_fix(args: argparse.Namespace) -> int:
    framework = getattr(args, "framework", None)
    repo_dir_arg = getattr(args, "repo_dir", None)
    if not framework and repo_dir_arg:
        framework = detect_repo_framework(Path(repo_dir_arg))
        if not framework:
            print(json.dumps({"error": f"Could not auto-detect framework in {repo_dir_arg}. Pass --framework explicitly."}))
            return 2

    if framework:
        report = _run_audit_target(
            args.target,
            mode="auto",
            allow_private=bool(getattr(args, "allow_private", False)),
        )
        bundle = compile_framework_fix(
            report,
            framework=framework,
            block_training_bots=bool(getattr(args, "block_training_bots", False)),
        )
        out_dir_arg = getattr(args, "out_dir", None) or repo_dir_arg
        if out_dir_arg:
            write_fix_bundle(bundle, Path(out_dir_arg))
        pr_cmd = build_gh_pr_command(bundle) if getattr(args, "pr_command", False) else None
        if getattr(args, "json", False):
            data = bundle.model_dump(mode="json")
            if pr_cmd:
                data["pr_command"] = pr_cmd
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(
                f"OrnitoRank Fix ({bundle.framework}) | {bundle.domain} "
                f"| Files: {len(bundle.files)} | Zero-Hallucination: {bundle.zero_hallucination_guarantee}"
            )
            for pf in bundle.files:
                print(f"  - {pf.path}: {pf.description}")
            if pr_cmd:
                print("\nReview & open PR:\n" + pr_cmd)
        return 0

    path = Path(args.target)
    if path.exists() and path.is_file():
        html = path.read_text(encoding="utf-8", errors="replace")
        pdp = analyze_pdp(html, f"https://example.com/{path.name}")
        jsonld_after = pdp.fix.jsonld_after
        csv_text = render_csv_string(pdp.fix)
    else:
        res = fetch_and_analyze_url(
            args.target,
            allow_private=bool(getattr(args, "allow_private", False)),
        )
        if not res.get("ok"):
            print(json.dumps(res, indent=2))
            return 1
        jsonld_after = res["fix"]["jsonld_after"]
        csv_text = ""

    out_text = json.dumps(jsonld_after, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(out_text, encoding="utf-8")
    else:
        print(out_text)

    if args.csv and csv_text:
        Path(args.csv).write_text(csv_text, encoding="utf-8")
    return 0


def _cmd_visibility(args: argparse.Namespace) -> int:
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    if not args.import_file:
        raise ValueError("Provide --import <responses.json> for offline $0 visibility analysis.")
    raw_responses = json.loads(Path(args.import_file).read_text(encoding="utf-8"))
    result = process_and_persist(
        profile,
        raw_responses,
        db_path=Path(args.db),
        source_mode="import",
    )
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        s = result["summary"]
        print(
            f"Visibility: {s['visibility_rate']}% | SOMV: {s['somv_pct']}% | "
            f"Citations: {s['citation_rate']}% | Gaps: {len(s['citation_gaps'])}"
        )
    return 0


def _cmd_loop(args: argparse.Namespace) -> int:
    if args.loop_cmd == "find":
        rows = load_gsc_rows(Path(args.gsc))
        opps = find_opportunities(rows, brand_terms=args.brand)
        payload = [o.model_dump(mode="json") for o in opps]
        out_txt = json.dumps(payload, indent=2, ensure_ascii=False)
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(out_txt, encoding="utf-8")
        else:
            print(out_txt)
        return 0

    if args.loop_cmd == "draft":
        raw_opps = json.loads(Path(args.opportunities).read_text(encoding="utf-8"))
        opps = [Opportunity.model_validate(o) for o in raw_opps]
        draft = build_rolling_draft(opps, draft_id=args.id, out_dir=Path(args.out_dir))
        print(draft.model_dump_json(indent=2))
        return 0

    if args.loop_cmd == "approve":
        draft = approve_draft(Path(args.draft), approver=args.by)
        print(draft.model_dump_json(indent=2))
        return 0

    if args.loop_cmd == "watch":
        db_path = Path(args.db)
        if args.register:
            wid = register_watch(
                db_path,
                draft_id=args.draft_id,
                url=args.url,
                baseline_clicks=args.baseline_clicks,
                baseline_impressions=args.baseline_impressions,
                expected_schema_types=args.schemas,
            )
            print(json.dumps({"watch_id": wid}))
            return 0
        if args.evaluate:
            res = evaluate_watch(
                db_path,
                watch_id=args.watch_id,
                http_status=args.http_status,
                current_schema_types=args.schemas,
                current_clicks=args.clicks,
                current_impressions=args.impressions,
                days_elapsed=args.days,
            )
            print(res.model_dump_json(indent=2))
            return 2 if res.verdict == "ROLLBACK_RECOMMENDED" else 0
    return 1


def _cmd_badge(args: argparse.Namespace) -> int:
    svg = render_score_badge_svg(args.score, label=args.label)
    if args.out:
        Path(args.out).write_text(svg, encoding="utf-8")
    else:
        print(svg)
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    targets = (
        load_benchmark_targets(args.targets_file)
        if args.targets_file
        else list(BENCHMARK_TARGETS)
    )
    if args.cohort != "all":
        targets = [t for t in targets if t["cohort"] == args.cohort]
    if args.limit is not None:
        targets = targets[: args.limit]
    if args.checkpoint:
        records = benchmark_runner.run_benchmark_resumable(
            targets,
            Path(args.checkpoint),
            max_workers=args.workers,
            timeout=args.timeout,
            delay_seconds=args.delay,
        )
    else:
        records = benchmark_runner.run_benchmark(
            targets,
            max_workers=args.workers,
            timeout=args.timeout,
        )
    paths = write_benchmark_artifacts(records, Path(args.out_dir))
    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    s = data["summary"]
    print(
        f"Benchmark OK | Audited:{s['total_targets']} | Reachable:{s['ok_count']} "
        f"| Mean:{s['mean_score']}/100 | SearchBlocked:{s['search_bot_block_pct']}% "
        f"| Out:{paths['markdown']}"
    )
    return 0


def _cmd_prospect(args: argparse.Namespace) -> int:
    targets = load_benchmark_targets(args.targets)
    if args.limit is not None:
        targets = targets[: args.limit]
    reports_dir = Path(args.reports_dir) if args.reports_dir else None
    prospects = prospect_targets(
        targets,
        max_workers=args.workers,
        timeout=args.timeout,
        delay_seconds=args.delay,
        reports_dir=reports_dir,
        locale=args.locale,
    )
    payload = [p.model_dump(mode="json") for p in prospects]
    out_txt = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_txt, encoding="utf-8")
    if args.json:
        print(out_txt)
    else:
        for p in prospects[:10]:
            print(
                f"{p.domain} | Score:{p.overall_score} | Opportunity:{p.opportunity_score} "
                f"| Findings:{', '.join(p.top_findings[:3])}"
            )
    return 0


def _cmd_telemetry(args: argparse.Namespace) -> int:
    if args.telemetry_cmd == "snippet":
        bundle = generate_telemetry_snippet(
            args.domain,
            target=args.target,
            endpoint=args.endpoint,
            include_referrals=not args.no_referrals,
        )
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(bundle.code, encoding="utf-8")
        if args.json:
            print(bundle.model_dump_json(indent=2))
        else:
            print(bundle.code)
        return 0

    if args.telemetry_cmd == "classify":
        res = classify_bot(args.user_agent)
        if args.json:
            print(res.model_dump_json(indent=2))
        else:
            print(f"{res.bot_name} ({res.category}, vendor={res.vendor}, ai={res.is_ai_bot})")
        return 0

    if args.telemetry_cmd == "referral":
        res = classify_ai_referral(args.referer, url=args.url, utm_source=args.utm_source)
        if args.json:
            print(res.model_dump_json(indent=2))
        else:
            print(f"{res.source_name} (vendor={res.vendor}, via={res.matched_via}, ai_ref={res.is_ai_referral})")
        return 0
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ornito",
        description="OrnitoRank — Open-source AI Search (GEO) Lighthouse, Fix Compiler & Self-Driving Growth Agent.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Audit a URL or local HTML file for GEO readiness and Compilation Gaps")
    p_audit.add_argument("target", help="URL (https://...) or local HTML file path")
    p_audit.add_argument("--mode", choices=["auto", "geo", "ecommerce"], default="auto")
    p_audit.add_argument("--json", action="store_true", help="Output full JSON report")
    p_audit.add_argument("--markdown", help="Write Markdown report to path")
    p_audit.add_argument("--pr-comment", help="Write upsert-ready GitHub PR comment Markdown to path")
    p_audit.add_argument("--sarif", help="Write SARIF report (v2.1.0) to path for GitHub Code Scanning")
    p_audit.add_argument("--html", help="Write self-contained HTML report to path")
    p_audit.add_argument("--badge", help="Write SVG score badge to path")
    p_audit.add_argument("--fail-under", type=int, default=None, help="Exit with code 2 if score < N (CI gate)")
    p_audit.add_argument(
        "--allow-private",
        action="store_true",
        help="Allow auditing localhost or private/internal IP targets (disabled by default for SSRF safety)",
    )

    p_fix = sub.add_parser("fix", help="Compile zero-hallucination Product/ProductGroup JSON-LD or framework patch")
    p_fix.add_argument("target", help="URL or local HTML file path")
    p_fix.add_argument(
        "--allow-private",
        action="store_true",
        help="Allow fetching localhost or private/internal IP targets during local development",
    )
    p_fix.add_argument(
        "--framework",
        "--target-framework",
        dest="framework",
        choices=["nextjs", "shopify", "wordpress", "ikas", "astro", "remix"],
        default=None,
        help="Generate framework-specific patch bundle (Next.js, Shopify, WordPress, ikas, Astro, Remix)",
    )
    p_fix.add_argument("--out-dir", default=None, help="Directory to write multi-file framework patch bundle")
    p_fix.add_argument("--repo-dir", default=None, help="Auto-detect framework inside local repo and write patch bundle")
    p_fix.add_argument("--pr-command", action="store_true", help="Print ready-to-review git + gh pr create commands")
    p_fix.add_argument("--block-training-bots", action="store_true", help="Disallow GPTBot/Google-Extended in generated robots config")
    p_fix.add_argument("--json", action="store_true", help="Output JSON bundle")
    p_fix.add_argument("--out", help="Write compiled JSON-LD to file")
    p_fix.add_argument("--csv", help="Write catalog CSV patch to file")

    p_vis = sub.add_parser("visibility", help="Analyze AI Search Visibility, SOMV & Citation Gaps")
    p_vis.add_argument("--profile", required=True, help="Brand profile JSON path")
    p_vis.add_argument("--import", dest="import_file", required=True, help="Offline AI responses JSON path")
    p_vis.add_argument("--db", default=".ornito/visibility.db", help="SQLite drift DB path")
    p_vis.add_argument("--json", action="store_true", help="Output JSON summary")

    p_loop = sub.add_parser("loop", help="Self-Driving SEO + GEO Loop (find -> draft -> approve -> watch)")
    loop_sub = p_loop.add_subparsers(dest="loop_cmd", required=True)

    p_find = loop_sub.add_parser("find", help="Find striking-distance & GEO opportunities")
    p_find.add_argument("--gsc", required=True, help="GSC CSV or JSON file")
    p_find.add_argument("--brand", action="append", required=True, help="Brand term(s) to exclude")
    p_find.add_argument("--out", help="Write opportunities JSON to file")

    p_draft = loop_sub.add_parser("draft", help="Consolidate opportunities into ONE rolling draft")
    p_draft.add_argument("--opportunities", required=True, help="Opportunities JSON path")
    p_draft.add_argument("--id", default="rolling-draft", help="Draft identifier")
    p_draft.add_argument("--out-dir", default=".ornito/drafts", help="Output directory")

    p_app = loop_sub.add_parser("approve", help="Approve a rolling draft")
    p_app.add_argument("--draft", required=True, help="Draft JSON path")
    p_app.add_argument("--by", default="human", help="Approver identifier")

    p_watch = loop_sub.add_parser("watch", help="Register or evaluate 14-day post-publish watch")
    p_watch.add_argument("--db", default=".ornito/loop.db", help="SQLite loop DB path")
    p_watch.add_argument("--register", action="store_true")
    p_watch.add_argument("--evaluate", action="store_true")
    p_watch.add_argument("--draft-id", default="rolling-draft")
    p_watch.add_argument("--url", default="")
    p_watch.add_argument("--baseline-clicks", type=int, default=0)
    p_watch.add_argument("--baseline-impressions", type=int, default=0)
    p_watch.add_argument("--watch-id", type=int, default=1)
    p_watch.add_argument("--http-status", type=int, default=200)
    p_watch.add_argument("--clicks", type=int, default=0)
    p_watch.add_argument("--impressions", type=int, default=0)
    p_watch.add_argument("--days", type=int, default=1)
    p_watch.add_argument("--schemas", nargs="*", default=[])

    p_badge = sub.add_parser("badge", help="Generate SVG score badge")
    p_badge.add_argument("score", type=int, help="Score 0..100")
    p_badge.add_argument("-o", "--out", help="Output SVG path")
    p_badge.add_argument("--label", default="Ornito AI Score")

    p_bench = sub.add_parser("benchmark", help="Run global AI Search Readiness benchmark across SaaS, AI, and E-Commerce brands")
    p_bench.add_argument("--cohort", default="all", help="Filter cohort (or 'all')")
    p_bench.add_argument("--limit", type=int, default=None)
    p_bench.add_argument("--workers", type=int, default=6)
    p_bench.add_argument("--timeout", type=int, default=12)
    p_bench.add_argument("--delay", type=float, default=0.05, help="Polite per-target delay seconds (with --checkpoint)")
    p_bench.add_argument("--targets-file", default=None, help="Optional JSON or CSV file of targets")
    p_bench.add_argument("--checkpoint", default=None, help="Optional JSONL checkpoint file for resumable scans")
    p_bench.add_argument("--out-dir", default="benchmarks/state-of-ai-search-2026")

    p_pros = sub.add_parser("prospect", help="Politely audit target domains and draft local outreach cards (never sends)")
    p_pros.add_argument("--targets", required=True, help="JSON or CSV targets file")
    p_pros.add_argument("--limit", type=int, default=None)
    p_pros.add_argument("--workers", type=int, default=4)
    p_pros.add_argument("--timeout", type=int, default=12)
    p_pros.add_argument("--delay", type=float, default=0.05)
    p_pros.add_argument("--reports-dir", default=None, help="Directory to save standalone HTML audit cards")
    p_pros.add_argument("--locale", choices=["en", "tr"], default="en")
    p_pros.add_argument("--out", default=None, help="Output prospects JSON file")
    p_pros.add_argument("--json", action="store_true")

    p_tel = sub.add_parser("telemetry", help="Generate privacy-safe AI bot telemetry hooks or classify User-Agents")
    tel_sub = p_tel.add_subparsers(dest="telemetry_cmd", required=True)

    p_tel_snip = tel_sub.add_parser("snippet", help="Generate Next.js Middleware or Cloudflare Worker hook")
    p_tel_snip.add_argument("domain", help="Domain to monitor (e.g. linear.app)")
    p_tel_snip.add_argument("--target", choices=["nextjs", "cloudflare"], default="nextjs")
    p_tel_snip.add_argument("--endpoint", default="https://api.ornitorank.me/api/telemetry/ingest")
    p_tel_snip.add_argument("--no-referrals", action="store_true", help="Only emit bot User-Agent tracking")
    p_tel_snip.add_argument("--out", default=None, help="Optional file path to write snippet")
    p_tel_snip.add_argument("--json", action="store_true")

    p_tel_cls = tel_sub.add_parser("classify", help="Classify an HTTP User-Agent string")
    p_tel_cls.add_argument("user_agent", help="HTTP User-Agent string")
    p_tel_cls.add_argument("--json", action="store_true")

    p_tel_ref = tel_sub.add_parser("referral", help="Classify a Referer URL or utm_source as an AI search referral")
    p_tel_ref.add_argument("referer", nargs="?", default="", help="HTTP Referer URL or hostname")
    p_tel_ref.add_argument("--url", default="", help="Optional landing URL containing utm_source")
    p_tel_ref.add_argument("--utm-source", default="", help="Optional utm_source parameter")
    p_tel_ref.add_argument("--json", action="store_true")

    sub.add_parser("mcp", help="Start stdio MCP server")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        return _cmd_audit(args)
    if args.command == "fix":
        return _cmd_fix(args)
    if args.command == "visibility":
        return _cmd_visibility(args)
    if args.command == "loop":
        return _cmd_loop(args)
    if args.command == "badge":
        return _cmd_badge(args)
    if args.command == "benchmark":
        return _cmd_benchmark(args)
    if args.command == "prospect":
        return _cmd_prospect(args)
    if args.command == "telemetry":
        return _cmd_telemetry(args)
    if args.command == "mcp":
        return mcp_main()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
