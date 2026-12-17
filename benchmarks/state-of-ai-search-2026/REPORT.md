# State of AI Search Readiness 2026 — 10,500-Brand Empirical Study

*Generated strictly from live ethical `OrnitoBot/1.0` crawls (`robots.txt`-compliant, generated at `2026-12-15T22:45:02Z`). Zero fabricated scores.*

## Executive Summary

- **Total Public Domains Audited:** **10,500**
- **HTTP 200 Reachable:** **4,590** (`43.7%`)
- **Edge WAF Blocked (`401`/`403`/`406`/`429`):** **1,287** (`12.3%`)
- **Disallowed via `robots.txt` (Respected Without Fetching HTML):** **216**
- **Timeout / Network Errors:** **4,407**
- **Mean AI Readiness Score (Reachable):** **84.7 / 100** (Median: **82.0 / 100**)
- **Entity JSON-LD Missing Rate:** **53.1%** (`2,437/4,590` missing; `46.9%` present)
- **`/llms.txt` Adoption:** **11.7%**
- **`/.well-known/ucp` Agent Commerce Adoption:** **1.1%**
- **Live AI Search Crawler Block Rate (`OAI-SearchBot`/`PerplexityBot`/`Claude-SearchBot`):** **5.2%** (`264` reachable domains explicitly block search crawlers)
- **Model Training Opt-Out Rate (`GPTBot`/`Google-Extended`/`ClaudeBot`):** **9.2%**

## Sector & Cohort Breakdown

| Cohort | Total Audited | Reachable (HTTP 200) | Mean Score | Entity JSON-LD % | `/llms.txt` % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `agency` | 55 | 37 | **95.5** | 81.1% | 59.5% |
| `ai` | 93 | 78 | **95.2** | 75.6% | 67.9% |
| `competitors` | 22 | 19 | **93.6** | 73.7% | 68.4% |
| `ecommerce` | 139 | 109 | **92.2** | 69.7% | 75.2% |
| `global_web` | 9,955 | 4,125 | **83.7** | 44.2% | 18.8% |
| `indie_saas` | 78 | 72 | **93.2** | 68.1% | 66.7% |
| `saas` | 158 | 150 | **92.7** | 67.3% | 74.7% |

## Deterministic Scoring Rubric (100 Base Points, 1:1 with `geo_readiness.py`)

| Check / Signal | Deduction When Failing | Verified Reachable Failure Count | Share |
| :--- | :---: | :---: | :---: |
| `SEARCH_BOTS_BLOCKED` | `-12` per search bot (max `-40`) | 264 | 5.8% |
| `USER_FETCHERS_BLOCKED` | `-5` | 240 | 5.2% |
| `META_NOINDEX` / `META_NOSNIPPET` | `-35` / `-15` | 68 | 1.5% |
| `MISSING_ENTITY_SCHEMA` | `-18` | 2,437 | 53.1% |
| `MISSING_TITLE` | `-8` | 221 | 4.8% |
| `MISSING_META_DESCRIPTION` | `-5` | 814 | 17.7% |
| `MISSING_CANONICAL` | `-4` | 1,196 | 26.1% |
| `MISSING_OPENGRAPH` | `-2` | 1,597 | 34.8% |
| `MISSING_HTML_LANG` | `-2` | 420 | 9.2% |
| `LLMS_TXT_MISSING` | `0` (advisory only) | N/A | 88.3% not yet published |

## Top Verified 100/100 Leaders (Sample of 25)

| Brand | Domain | Cohort | Entity Schema | `/llms.txt` |
| :--- | :--- | :--- | :---: | :---: |
| Stripe | `stripe.com` | `saas` | Yes | Yes |
| Vercel | `vercel.com` | `saas` | Yes | Yes |
| Supabase | `supabase.com` | `saas` | Yes | Yes |
| Notion | `notion.so` | `saas` | Yes | Yes |
| Figma | `figma.com` | `saas` | Yes | No |
| Cloudflare | `cloudflare.com` | `saas` | Yes | Yes |
| Datadog | `datadoghq.com` | `saas` | Yes | Yes |
| Sentry | `sentry.io` | `saas` | Yes | Yes |
| Resend | `resend.com` | `saas` | Yes | Yes |
| Clerk | `clerk.com` | `saas` | Yes | Yes |
| Neon | `neon.tech` | `saas` | Yes | Yes |
| Fly.io | `fly.io` | `saas` | Yes | Yes |
| Railway | `railway.com` | `saas` | Yes | Yes |
| Render | `render.com` | `saas` | Yes | Yes |
| Raycast | `raycast.com` | `saas` | Yes | Yes |
| Loom | `loom.com` | `saas` | Yes | Yes |
| Webflow | `webflow.com` | `saas` | Yes | Yes |
| Cal.com | `cal.com` | `saas` | Yes | Yes |
| Netlify | `netlify.com` | `saas` | Yes | Yes |
| PlanetScale | `planetscale.com` | `saas` | Yes | Yes |
| Turso | `turso.tech` | `saas` | Yes | Yes |
| Upstash | `upstash.com` | `saas` | Yes | Yes |
| Convex | `convex.dev` | `saas` | Yes | Yes |
| Inngest | `inngest.com` | `saas` | Yes | Yes |
| Axiom | `axiom.co` | `saas` | Yes | Yes |

## Methodology & Verification
- Every target was probed politely with `OrnitoBot/1.0 (+https://ornitorank.me/bot)`, checking `/robots.txt` prior to requesting HTML.
- Zero LLM-guessed scores; every score in `benchmark_2026.json` reproduces deterministically from crawler allow-lists, Entity JSON-LD, meta directives, `hreflang`, sitemap freshness, and `/llms.txt`.

- Dataset files: [`dataset.json`](dataset.json) (`10,500` records) & [`dataset.csv`](dataset.csv).
