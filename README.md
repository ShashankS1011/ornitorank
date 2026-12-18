<div align="center">

<a href="https://ornitorank.me">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/emirflux/ornitorank/main/assets/ornitorank-logo-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/emirflux/ornitorank/main/assets/ornitorank-logo-light.png" />
    <img alt="OrnitoRank — AI Search Intelligence" src="https://raw.githubusercontent.com/emirflux/ornitorank/main/assets/ornitorank-logo-light.png" width="260" />
  </picture>
</a>

### Make ChatGPT, Perplexity, Claude & Google AI Actually Find, Read, and Cite Your Site

**One command audits live AI search bots (`OAI-SearchBot` ≠ `GPTBot`), generates drop-in Next.js / Shopify / WordPress / ikas fix files, and tracks real `chatgpt.com` traffic — MIT open-source CLI, GitHub Action & 9-tool MCP server.**

Reproducible benchmark of **10,344 domains** (**4,573** reachable): **53.1%** lack core Entity JSON-LD and only **24.1%** publish `/llms.txt`.

[![CI](https://github.com/emirflux/ornitorank/actions/workflows/ci.yml/badge.svg)](https://github.com/emirflux/ornitorank/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/ornitorank?color=6d38f5)](https://pypi.org/project/ornitorank/)
[![License: MIT](https://img.shields.io/badge/License-MIT-6d38f5.svg)](LICENSE)
[![MCP 9 Tools](https://img.shields.io/badge/MCP-9%20Tools%20(stdio)-10B981.svg)](server.json)
[![Glama MCP](https://glama.ai/mcp/servers/emirflux/ornitorank/badge)](https://glama.ai/mcp/servers/emirflux/ornitorank)
[![10.3K Benchmark](https://img.shields.io/badge/Audited-10%2C344%20Domains-0284c7.svg)](benchmarks/state-of-ai-search-2026/REPORT.md)
[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-AI%20Search%20CI%20Gate-6d38f5?logo=githubactions&logoColor=white)](https://github.com/marketplace/actions/ornitorank-ai-search-ci-gate)

[Try in 10s](#-try-it-in-10-seconds-zero-setup) · [Demo](#-product-demo) · [Who Is It For](#-who-is-ornitorank-for) · [10.3K Benchmark](#-state-of-ai-search-readiness-2026-10344-brand-benchmark) · [Quick Start](#-quick-start) · [Proof & Security](#-verifiable-proof-test-suite--mcp-security)

</div>

---

## Try It in 10 Seconds (Zero Setup)

```bash
# 1. Audit any live URL (no install required via uvx, or: pip install ornitorank)
$ uvx --from ornitorank ornito audit https://ornitorank.me
OrnitoRank Audit | https://ornitorank.me/ | Score: 100/100 (A) | Mode: geo | Findings: 0

# 2. Generate ready-to-commit Next.js / Shopify / WordPress / ikas fix files (zero hallucination)
$ uvx --from ornitorank ornito fix examples/sample_product.html --framework nextjs
OrnitoRank Fix (nextjs) | example.com | Files: 3 | Zero-Hallucination: True
  - src/components/ornito-jsonld.tsx: Drop-in Server/Client component emitting XSS-safe, zero-hallucination JSON-LD.
  - src/app/robots.ts: Next.js App Router robots metadata allowing live AI search bots explicitly.
  - public/llms.txt: Verified root /llms.txt index for coding & research AI agents.

# 3. Detect real human traffic arriving from ChatGPT, Perplexity & Claude
$ uvx --from ornitorank ornito telemetry referral "https://chatgpt.com/?q=best+geo+tool"
ChatGPT (vendor=OpenAI, via=referer, ai_ref=True)
```

Using **Cursor** or **Claude Code**? Connect the **9-tool MCP server** with `uvx --from ornitorank ornito-mcp` or try live in your browser at **[ornitorank.me](https://ornitorank.me)**.

<div align="center" id="product-demo">

<a href="https://ornitorank.me">
  <img src="assets/ornitorank-demo.webp" alt="OrnitoRank AI Search Intelligence Demo" width="860" />
</a>

<p>
  <sub>
    Live 60-second domain diagnostics &amp; 10,344-brand AI readiness index at
    <a href="https://ornitorank.me"><strong>ornitorank.me</strong></a>
    · <a href="https://ornitorank.me/ornitorank-hero.mp4">Open full 1080p MP4</a>
  </sub>
</p>

</div>

---

## Who Is OrnitoRank For?

| Audience | What You Get in Under 60 Seconds |
| :--- | :--- |
| **Vibe-Coders & Indie Devs** | Connect the 9-tool MCP (`uvx --from ornitorank ornito-mcp`) in Cursor or Claude Code, compile `Next.js` / `Shopify` / `WordPress` / `ikas` JSON-LD patches without hallucinating missing data, and track real `chatgpt.com` referrals. |
| **DevOps & Platform Teams** | Enforce deterministic `--fail-under` GEO/crawler CI gates in GitHub Actions with automatic PR scorecards so deploys never ship `noindex` or blocked `OAI-SearchBot` rules. |
| **SEO / GEO Agencies** | Audit prospects ethically with `ornito prospect`, isolate `OAI-SearchBot` vs. `GPTBot` policies, and export reproducible evidence reports. |

---

## Why OrnitoRank?

Traditional SEO suites stop at blue-link backlinks, while passive AI visibility trackers charge **$300+/month** just to show a percentage chart (*"your brand appeared in 14% of prompts"*) without shipping a single fix.

**OrnitoRank closes the entire AI Search Intelligence engineering loop:** diagnose crawler & schema gaps deterministically, compile zero-hallucination fixes straight from your live DOM/API state, prove AI traffic with zero-cookie Edge telemetry, and monitor every deploy for 14 days.

| Capability | Legacy SEO Suites | Passive GEO Dashboards ($300+/mo) | **OrnitoRank (`ornito` · MIT)** |
| :--- | :---: | :---: | :---: |
| **Search Bot vs. Training Bot Matrix** (`OAI-SearchBot` ≠ `GPTBot`) | Partial | Partial | **Yes (100-pt Deterministic Rubric)** |
| **6-Layer Schema Compilation Gap & Zero-Hallucination JSON-LD** | No | No | **Yes (`Organization`, `Software`, `Product`, `UCP`)** |
| **Framework-Native Patches** (Next.js, Shopify, WordPress, ikas) | No | No | **Yes (Multi-File Bundle Ready for PR)** |
| **Dual Edge Telemetry** (AI Bot Hits + Human Referrals from ChatGPT/Perplexity) | No | Rare / Paid | **Yes (0-Cookie Edge Middleware & CF Worker)** |
| **Cross-Border AI Visibility, SOMV & Citation Gap Map** | No | SaaS Only | **Yes (Multi-Country `EN`/`DE`/`RU`/`TR` + $0 BYOK)** |
| **Self-Driving SEO + GEO Loop** (`Find → 1 Rolling Draft → 14-Day Watch`) | No | No | **Yes (With Automated Rollback Alerts)** |
| **CLI + GitHub Action CI Gate (`--fail-under`) + 9-Tool MCP + 5 Skills** | No | No | **Yes (MIT Open-Source Core)** |

---

## Architecture

OrnitoRank separates deterministic technical extraction from probabilistic LLM visibility evaluation so broken metadata, blocked search crawlers, or stripped JSON-LD never reach production.

<p align="center">
  <img alt="OrnitoRank AI Search Intelligence Architecture" src="https://raw.githubusercontent.com/emirflux/ornitorank/main/assets/architecture.png" width="100%" />
</p>

---

## Core Capabilities

| Module | Command / Tool | What It Delivers |
| :--- | :--- | :--- |
| **AI Search Readiness Auditor** | `ornito audit` | Scores live crawler access (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`, `Googlebot`) independently from training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`), plus `noindex`/`nosnippet`, canonical, entity JSON-LD, `hreflang`, sitemap freshness, and advisory `/llms.txt`. |
| **6-Layer Compilation Gap Compiler** | `ornito fix` | Extracts data already visible on your site (HTML DOM, JSON-LD, Microdata, OpenGraph, `__NEXT_DATA__`, `productDetailModel`, `ShopifyAnalytics`, Shopify/WooCommerce Store APIs, `/.well-known/ucp`) and compiles clean JSON-LD + CSV patches with GTIN check-digit validation. Never fabricates missing barcodes, prices, or reviews (`TRULY_MISSING`). |
| **Framework-Native Patch Generator** | `ornito fix --framework` | Outputs drop-in multi-file bundles for **Next.js** (App Router TSX, `robots.ts`, `public/llms.txt`), **Shopify** (conditional Liquid snippets), **WordPress** (`mu-plugins` PHP + WooCommerce support), and **ikas**, plus repo auto-detection (`detect_repo_framework`). |
| **Dual AI Bot & Referral Edge Telemetry** | `ornito telemetry` | Generates zero-cookie, zero-IP Next.js Edge Middleware and Cloudflare Worker snippets using `waitUntil` (0ms latency impact) that log both AI crawler visits and real human clicks arriving from `chatgpt.com`, `perplexity.ai`, `claude.ai`, `gemini.google.com`, `grok.com`, and `copilot.microsoft.com`. |
| **Cross-Border AI Visibility & SOMV** | `ornito visibility` | Tracks Share of Model Voice (SOMV), rank, sentiment, and third-party citation sources across buyer/supplier country corridors (`EN`, `DE`, `RU`, `TR`) with SQLite historical drift and automatic multi-provider free LLM failover (`Groq → Cerebras → SambaNova → OpenRouter`) or Docker SearXNG grounding. |
| **Self-Driving SEO + GEO Loop** | `ornito loop` | Combines Google Search Console striking-distance pages (positions 4–15) with technical/citation gaps into **one human-approved rolling draft**, enforces safety guardrails, and tracks 14-day post-publish metrics for `ROLLBACK_RECOMMENDED` alerts. |
| **MCP Server & Agent Skills** | `ornito-mcp` / `skills/` | Exposes **9 stdio MCP tools** for Claude Code, Cursor, Antigravity, and Codex alongside **5 modular Agent Skills**. Includes `server.json` for the Official MCP Registry. |
| **Ethical Benchmark & Prospector** | `ornito benchmark` / `ornito prospect` | Resumable JSONL-checkpointed crawling that strictly honors `robots.txt` (`OrnitoBot`), scores fixable opportunities, and generates visual HTML audit cards. |

---

## State of AI Search Readiness 2026 (10,344-Brand Benchmark)

Using `ornito benchmark`, we audited **10,344 public domains** across 7 cohorts (`4,573` HTTP 200 reachable, `1,279` WAF-blocked, `215` disallowed by `robots.txt`, `4,277` timeouts/network errors; explicit NSFW/adult domains excluded). Every dataset record in `benchmarks/` is reproducible and excludes WAF blocks from mean readiness scores.

### Key Empirical Findings (`4,573` Reachable Domains)

- **Overall Readiness:** Mean reachable score is **84.7 / 100** (median **82.0 / 100**).
- **The Entity JSON-LD Gap:** **53.1% (`2,429 / 4,573`)** of reachable domains still lack core **Entity JSON-LD** (`Organization`, `SoftwareApplication`, or `Product`).
- **`/llms.txt` Adoption (Reachable Denominator `n = 4,573`):** **24.1% (`1,103 / 4,573`)** across HTTP 200 reachable domains — led sharply by **E-Commerce (`75.2%`, `82 / 109`)** and **SaaS (`74.7%`, `112 / 150`)** compared to mainstream Global Web (**`18.8%`**, `773 / 4,108`).
- **Agentic Commerce (`/.well-known/ucp`):** **2.3% (`105 / 4,573`)** across HTTP 200 reachable domains — a massive greenfield before AI shopping agents standardize catalog discovery.
- **Accidental AI Search Blocking (`n = 4,573`):** **5.8% (`263 / 4,573`)** of reachable domains actively block live AI search bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`), while **12.2% (`558 / 4,573`)** opt out of model training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`).

<details>
<summary><strong>View Cohort Breakdown Across All 10,344 Audited Domains</strong></summary>

| Cohort | Audited Domains | HTTP 200 Reachable | Mean Score |
| :--- | :---: | :---: | :---: |
| **Agencies (`agency`)** | 55 | 37 | **95.5 / 100** |
| **AI Platforms (`ai`)** | 93 | 78 | **95.2 / 100** |
| **Competitors (`competitors`)** | 22 | 19 | **93.6 / 100** |
| **Indie SaaS (`indie_saas`)** | 78 | 72 | **93.2 / 100** |
| **B2B SaaS (`saas`)** | 158 | 150 | **92.7 / 100** |
| **E-Commerce (`ecommerce`)** | 139 | 109 | **92.2 / 100** |
| **Global Web (`global_web`)** | 9,799 | 4,108 | **83.7 / 100** |
| **Total Benchmark** | **10,344** | **4,573** | **84.7 / 100** |

Reproduce the ethical benchmark on your own target list:

```bash
ornito benchmark --workers 10 --checkpoint .ornito/checkpoint.jsonl --out-dir benchmarks/state-of-ai-search-2026
```

</details>

---

## Quick Start

### Install

```bash
pip install ornitorank
# or install from source with dev tools:
git clone https://github.com/emirflux/ornitorank.git
cd ornitorank
pip install -e ".[dev]"
```

### Run Your First Audit & CI Gate

```bash
# Audit an e-commerce product page and export Markdown, HTML report, and SVG badge
ornito audit examples/sample_product.html --markdown report.md --html report.html --badge badge.svg

# Enforce a minimum score gate in pull requests or deploys (exits with code 2 if < 80)
ornito audit https://ornitorank.me --fail-under 80
```

### Add the GitHub Action CI Gate (With Auto PR Scorecard)

Prevent accidental `robots.txt` disallow regressions or stripped schema before merging to `main`, and automatically post/update an AI Search Scorecard on every Pull Request:

```yaml
permissions:
  contents: read
  pull-requests: write

steps:
  - name: OrnitoRank AI Search CI Gate
    uses: emirflux/ornitorank@v0.2.1
    with:
      url: https://your-staging-site.example
      fail-under: 80
      comment-on-pr: true
```

<details>
<summary><strong>Preview: Automatic GitHub PR Scorecard Comment</strong></summary>

> ### ✅ OrnitoRank AI Search CI Gate — PASS (`100/100` · Grade `A`)
>
> | Signal | Status |
> | :--- | :--- |
> | **AI Search Bots Allowed** (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`, `Googlebot`) | `4/4` open |
> | **Entity JSON-LD** | Verified (`Organization`, `SoftwareApplication`) |
> | **`/llms.txt` Guide** | Published |
> | **CI Gate** | Passed (`--fail-under 80`) |

</details>

### Built an App with Cursor / Claude Code? Fix AI Search in 1 Prompt

If you vibe-coded your app and want ChatGPT, Perplexity, and Claude to recommend it cleanly, connect the **zero-install `uvx` MCP server** and drop this 1 prompt into Cursor, Claude Code, or Antigravity:

```json
{
  "mcpServers": {
    "ornitorank": {
      "command": "uvx",
      "args": ["--from", "ornitorank", "ornito-mcp"]
    }
  }
}
```

> **Copy-paste prompt:**  
> `Use ornito-mcp to audit https://my-app.com, explain every point deduction, compile zero-hallucination JSON-LD and robots.txt fixes for my framework, and add an OrnitoRank --fail-under 80 GitHub Action.`

#### Install All 5 Agent Skills (1 Command)

Compatible with **Claude Code, Cursor, Codex, Windsurf, and Antigravity**:

```bash
npx skills add emirflux/ornitorank
```

Included skills under `skills/`:
- `ornito-audit` — 100-pt deterministic AI Search & Catalog audit (`OAI-SearchBot` ≠ `GPTBot`)
- `ornito-fixers` — Auto-detect Next.js, Shopify, WordPress, or ikas and compile zero-hallucination patches
- `ornito-telemetry` — Zero-cookie Next.js Edge Middleware & Cloudflare Worker bot/referral tracking
- `ornito-visibility` — Share of Model Voice (SOMV) & Citation Gap tracking across AI engines
- `ornito-self-driving` — 4-step GSC + GEO rolling draft loop with 14-day rollback watch

### Add Your Verified AI Search Badge to Your README

Once your site reaches **90–100/100**, embed your live verifiable scorecard badge in your `README.md`:

```markdown
[![AI Search Readiness](https://ornitorank.me/api/badge/yourdomain.com)](https://ornitorank.me/brand/yourdomain.com)
```

<details>
<summary><strong>1. Compile Zero-Hallucination Catalog & Framework Fixes (Next.js, Shopify, WordPress, ikas)</strong></summary>

```bash
# Extract visible & embedded product truth into validated JSON-LD + merchant CSV
ornito fix examples/sample_product.html --out fix.jsonld --csv fix.csv

# Generate a drop-in multi-file bundle for your stack
ornito fix https://your-site.com --framework nextjs --block-training-bots --out-dir ./ornito-patch
```

Supported `--framework` targets: `nextjs`, `shopify`, `wordpress`, `ikas`.

</details>

<details>
<summary><strong>2. Deploy Zero-Cookie Edge Telemetry (AI Bot Hits + Human AI Referrals)</strong></summary>

```bash
# Generate Next.js Edge Middleware or Cloudflare Worker snippet
ornito telemetry snippet your-site.com --target nextjs --out src/middleware.ts
ornito telemetry snippet your-site.com --target cloudflare --out ornito-ai-bot-worker.ts

# Test bot & AI search referral classification locally
ornito telemetry classify "Mozilla/5.0; compatible; OAI-SearchBot/1.0"
ornito telemetry referral "https://chatgpt.com/?q=best+geo+tool"
```

</details>

<details>
<summary><strong>3. Run the 14-Day Self-Driving SEO + GEO Loop</strong></summary>

```bash
# 1. Merge GSC striking-distance queries (pos 4-15) with technical & citation gaps
ornito loop find --gsc examples/example_gsc.csv --brand AcmeCloud --out .ornito/opps.json

# 2. Consolidate safe updates into ONE human-reviewable rolling draft
ornito loop draft --opportunities .ornito/opps.json --id weekly-001 --out-dir .ornito/drafts

# 3. Approve explicitly after reviewing .ornito/drafts/weekly-001.md
ornito loop approve --draft .ornito/drafts/weekly-001.json --by founder

# 4. Register & evaluate 14-day regression watch
ornito loop watch --db .ornito/loop.db --register --draft-id weekly-001 --url https://acmecloud.example/features --baseline-clicks 120 --baseline-impressions 1500 --schemas softwareapplication
```

</details>

<details>
<summary><strong>4. Connect the 9-Tool MCP Server & Agent Skills (Claude Code, Cursor, Antigravity, Codex)</strong></summary>

Add OrnitoRank to your MCP client configuration (or run `uvx --from ornitorank ornito-mcp` via `server.json`):

```json
{
  "mcpServers": {
    "ornitorank": {
      "command": "ornito-mcp"
    }
  }
}
```

**Exposed MCP Tools (9):**
- `ornito_audit_url` · `ornito_audit_html`
- `ornito_compile_fix` · `ornito_compile_framework_fix`
- `ornito_telemetry_snippet`
- `ornito_analyze_visibility`
- `ornito_loop_find_and_draft`
- `ornito_generate_badge`
- `ornito_prospect_domain`

**Agent Skills (`skills/`):** Copy any directory under `skills/` (`ornito-audit`, `ornito-fixers`, `ornito-telemetry`, `ornito-visibility`, `ornito-self-driving`) into `~/.claude/skills/` or `.agents/skills/`.

</details>

### Try Online on Glama (MCP Inspector)

[![OrnitoRank MCP server](https://glama.ai/mcp/servers/emirflux/ornitorank/badge)](https://glama.ai/mcp/servers/emirflux/ornitorank)

- Browse all **9 verified MCP tools** and inspect the live server quality score on [Glama.ai](https://glama.ai/mcp/servers/emirflux/ornitorank).
- Test prompts and tool calls directly in your browser using [Glama MCP Inspector](https://glama.ai/mcp/inspector) before installing locally.

<details>
<summary><strong>5. Track Multi-Engine Visibility & Cross-Border Citation Corridors</strong></summary>

```bash
ornito visibility \
  --profile examples/example_brand_profile.json \
  --import examples/example_visibility_responses.json \
  --db .ornito/visibility.db \
  --json
```

Generates `corridor_source_map` across buyer/supplier language corridors (`EN`, `DE`, `RU`, `TR`) showing cited vs. absent third-party sources.

</details>

---

## Repository & Package Structure

```text
ornitorank/
├── .github/
│   ├── ISSUE_TEMPLATE/         # Bug & feature request templates
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # Automated pytest matrix (Python 3.11 & 3.12)
├── assets/                     # Dual-theme logos, vector architecture, autoplaying HD demo & social card
├── benchmarks/
│   └── state-of-ai-search-2026/
│       ├── REPORT.md           # Full benchmark methodology & empirical breakdown
│       ├── dataset.csv         # Reproducible CSV results
│       └── dataset.json        # Structured JSON audit records
├── examples/                   # Sample product HTML, GSC CSV, brand profile, AI responses
├── skills/                     # 5 standalone Agent Skills (SKILL.md)
│   ├── ornito-audit/
│   ├── ornito-fixers/
│   ├── ornito-self-driving/
│   ├── ornito-telemetry/
│   └── ornito-visibility/
├── src/ornito/
│   ├── audit/
│   │   ├── geo_readiness.py    # 100-pt deterministic GEO/SEO rubric & bot matrix
│   │   ├── unified.py          # Auto mode router (GEO-only vs E-Commerce Catalog)
│   │   └── catalog/            # 6-layer extraction, GTIN validator, drift, UCP checker
│   ├── benchmark/              # Resumable ethical crawler & cohort report generator
│   ├── fixers/                 # Next.js, Shopify, WordPress, ikas patch compiler
│   ├── loop/                   # GSC loader, opportunity finder, guardrail drafter, 14-day watcher
│   ├── prospect/               # Opportunity scorer & outreach card renderer
│   ├── reports/                # Markdown/HTML audit reports & SVG badge generator
│   ├── telemetry/              # AI bot & human referral classifiers + Edge Middleware generators
│   ├── visibility/             # SOMV, cross-border corridor map & free multi-LLM failover
│   ├── cli.py                  # Unified `ornito` CLI entrypoint
│   ├── security.py             # URL/DNS/redirect SSRF guardrails
│   └── mcp_server.py           # 9-tool stdio MCP server (`ornito-mcp`)
├── tests/                      # Automated unit, SSRF & integration tests (pytest)
├── action.yml                  # Reusable GitHub Action CI gate
├── server.json                 # Official MCP Registry manifest
├── pyproject.toml              # Package metadata & entrypoints
├── CHANGELOG.md
├── CITATION.cff                # Academic / AI research citation metadata
├── CODE_OF_CONDUCT.md          # Contributor Covenant v2.1
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE                     # MIT License
```

---

## Safety Guardrails & Honest Metrics

- **No fake ranking guarantees:** AI answers are stochastic; OrnitoRank guarantees deterministic crawler readiness, verified schema compilation, and repeatable citation-gap measurement.
- **Strict zero-hallucination boundary:** Missing identifiers (`GTIN`, `SKU`, `price`, `reviews`) are flagged as `TRULY_MISSING`—never guessed or synthesized into JSON-LD.
- **Hard Self-Driving Loop guardrails:** The automated drafter refuses to overwrite `robots.txt` disallow policies, delete live pages, alter analytics tags, or rewrite brand claims without human review.
- **Polite crawling & SSRF protection:** `ornito benchmark` and `ornito audit` identify clearly as `OrnitoBot`, strictly respect `robots.txt`, and block private/loopback/link-local IPs across DNS resolution, redirect hops, and Playwright subresources unless `--allow-private` is explicitly passed for local testing. See [SECURITY.md](SECURITY.md) for MCP tool boundaries.

---

## Verifiable Proof, Test Suite & MCP Security

Every engineering claim in this repository is backed by reproducible files in [`tests/`](tests) and CI workflows ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

| Claim | How It Is Verified | Test / Code Reference |
| :--- | :--- | :--- |
| **Deterministic 100-pt GEO Rubric** | Zero LLM calls or network heuristics in scoring; identical HTML + `robots.txt` inputs always yield byte-identical scores and findings across Python 3.11 / 3.12 CI matrices. | [`tests/test_geo_readiness.py`](tests/test_geo_readiness.py), [`tests/test_unified_audit.py`](tests/test_unified_audit.py) |
| **Zero-Hallucination JSON-LD Compiler** | Missing product barcodes, SKUs, prices, or reviews are emitted explicitly as `TRULY_MISSING`; GTINs are validated mathematically with check digits via `python-stdnum`. | [`tests/test_catalog_compiler.py`](tests/test_catalog_compiler.py), [`src/ornito/audit/catalog/compiler.py`](src/ornito/audit/catalog/compiler.py) |
| **SSRF-Safe Fetching & Playwright Fallback** | Blocks non-HTTP(S) schemes, private/loopback/metadata IPs (`127.0.0.1`, `169.254.169.254`, `::ffff:127.0.0.1`), DNS rebinding, HTTP redirect hops, and Playwright subresources unless `--allow-private` is passed explicitly. | [`tests/test_security_ssrf.py`](tests/test_security_ssrf.py), [`src/ornito/security.py`](src/ornito/security.py) |
| **MCP Server Boundaries (`ornito-mcp`)** | 9 stdio JSON-RPC tools run with SSRF guardrails enabled (`allow_private=False`), zero arbitrary shell execution, and zero phone-home telemetry. | [`tests/test_cli_and_mcp.py`](tests/test_cli_and_mcp.py), [`SECURITY.md`](SECURITY.md) |
| **Framework Patches & Loop Guardrails** | Verifies multi-file Next.js/Shopify/WP/ikas outputs, cookie-free Edge telemetry classification, `pip check` + `pip-audit` dependency hygiene, and quarantine of destructive loop drafts. | [`tests/test_framework_fixers.py`](tests/test_framework_fixers.py), [`tests/test_telemetry.py`](tests/test_telemetry.py), [`tests/test_loop.py`](tests/test_loop.py) |

Run the full verification suite locally:

```bash
pytest -v
```

---

## Roadmap

- [x] Deterministic 100-pt GEO auditor (`OAI-SearchBot` vs. `GPTBot` separation)
- [x] 6-layer Schema Compilation Gap compiler + framework fixers (`Next.js`, `Shopify`, `WordPress`, `ikas`)
- [x] Dual Edge telemetry (AI crawler hits + cookie-free human referrals from AI search)
- [x] 9-tool stdio MCP server + 5 Agent Skills + GitHub Action CI gate (`--fail-under`)
- [x] 10,344-domain empirical benchmark & public searchable index at [ornitorank.me](https://ornitorank.me)
- [x] Automated GitHub Pull Request regression comment tables (`v0.2.1`)
- [x] Full benchmark dataset repo parity (NSFW-filtered, reachable denominators), SSRF protection (`--allow-private`), MCP security boundary docs & CI `pip-audit` (`v0.2.2`)
- [ ] Competitor page-type gap diagnostics (`/vs/`, `/integrations/`, case-study coverage)
- [x] Official MCP Registry (`io.github.emirflux/ornitorank`) + PyPI + Glama.ai ecosystem publishing (`v0.2.2`)

---

## Hosted Cloud & Live Platform

Need zero-setup 24/7 Google Search Console monitoring, scheduled multi-engine visibility runs, automated framework PRs, white-label client audits (`audit.youragency.com`), and hosted Edge telemetry?

Visit **[ornitorank.me](https://ornitorank.me)** (`$0` MIT Open-Source · `$29/mo` Pro Deploy Insurance · `$99/mo` White-Label Agency).

---

## Contributing, Citation & License

Contributions, bug reports, and new framework extractors are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md).

If you reference OrnitoRank or the **State of AI Search Readiness 2026 (10,344-Domain Benchmark)** dataset in research, articles, or benchmarks, please cite [CITATION.cff](CITATION.cff).

Released under the **[MIT License](LICENSE)** · Copyright © 2026 OrnitoRank.

<!-- mcp-name: io.github.emirflux/ornitorank -->
