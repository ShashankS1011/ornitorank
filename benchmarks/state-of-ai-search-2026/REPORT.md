# State of AI Search Readiness 2026 — 10,344-Brand Empirical Study

*Generated strictly from live ethical `OrnitoBot/1.0` crawls (`robots.txt`-compliant, generated at `2026-12-15T22:45:02Z`, NSFW/adult domains excluded). Zero fabricated scores.*

## Executive Summary

- **Total Public Domains Audited:** **10,344**
- **HTTP 200 Reachable (`n = 4,573`):** **4,573** (`44.2%`)
- **Edge WAF Blocked (`401`/`403`/`406`/`429`):** **1,279** (`12.4%`)
- **Disallowed via `robots.txt` (Respected Without Fetching HTML):** **215**
- **Timeout / Network Errors:** **4,277**
- **Mean AI Readiness Score (HTTP 200 Reachable, `n = 4,573`):** **84.7 / 100** (Median: **82.0 / 100**)
- **Entity JSON-LD Missing Rate (`n = 4,573`):** **53.1%** (`2,429 / 4,573` missing; `46.9%` present)
- **`/llms.txt` Adoption (`n = 4,573` HTTP 200 Reachable):** **24.1%** (`1,103 / 4,573`) — led by E-Commerce (`75.2%`), SaaS (`74.7%`), and Global Web (`18.8%`)
- **`/.well-known/ucp` Agent Commerce Adoption (`n = 4,573` Reachable):** **2.3%** (`105 / 4,573`)
- **Live AI Search Crawler Block Rate (`n = 4,573` Reachable):** **5.8%** (`263 / 4,573` explicitly block `OAI-SearchBot`/`PerplexityBot`/`Claude-SearchBot`)
- **Model Training Opt-Out Rate (`n = 4,573` Reachable):** **12.2%** (`558 / 4,573` opt out of `GPTBot`/`Google-Extended`/`ClaudeBot`)

## Sector & Cohort Breakdown

| Cohort | Total Audited | Reachable (HTTP 200) | Mean Score | Entity JSON-LD % | `/llms.txt` % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `agency` | 55 | 37 | **95.5** | 81.1% | 59.5% |
| `ai` | 93 | 78 | **95.2** | 75.6% | 67.9% |
| `competitors` | 22 | 19 | **93.6** | 73.7% | 68.4% |
| `ecommerce` | 139 | 109 | **92.2** | 69.7% | 75.2% |
| `global_web` | 9,799 | 4,108 | **83.7** | 44.2% | 18.8% |
| `indie_saas` | 78 | 72 | **93.2** | 68.1% | 66.7% |
| `saas` | 158 | 150 | **92.7** | 67.3% | 74.7% |

## Deterministic Scoring Rubric (100 Base Points, 1:1 with `geo_readiness.py`)

| Check / Signal | Deduction When Failing | Verified Reachable Failure Count (`n = 4,573`) | Share |
| :--- | :---: | :---: | :---: |
| `SEARCH_BOTS_BLOCKED` | `-12` per search bot (max `-40`) | 263 | 5.8% |
| `USER_FETCHERS_BLOCKED` | `-5` | 239 | 5.2% |
| `META_NOINDEX` / `META_NOSNIPPET` | `-35` / `-15` | 68 | 1.5% |
| `MISSING_ENTITY_SCHEMA` | `-18` | 2,429 | 53.1% |
| `MISSING_TITLE` | `-8` | 221 | 4.8% |
| `MISSING_META_DESCRIPTION` | `-5` | 812 | 17.8% |
| `MISSING_CANONICAL` | `-4` | 1,193 | 26.1% |
| `MISSING_OPENGRAPH` | `-2` | 1,589 | 34.7% |
| `MISSING_HTML_LANG` | `-2` | 419 | 9.2% |
| `LLMS_TXT_MISSING` | `0` (advisory only) | 3,470 | 75.9% not yet published |

## Methodology & Verification
- Every target was probed politely with `OrnitoBot/1.0 (+https://ornitorank.me/bot)`, checking `/robots.txt` prior to requesting HTML.
- Explicit NSFW/adult domains were excluded from the public dataset prior to aggregation (156 removed from initial 10,500 scrape list, leaving 10,344 clean domains and 4,573 reachable HTTP 200 audits).
- Zero LLM-guessed scores; every metric in [`dataset.json`](dataset.json) and [`dataset.csv`](dataset.csv) reproduces deterministically from crawler allow-lists, Entity JSON-LD, meta directives, `hreflang`, sitemap freshness, and `/llms.txt`.
