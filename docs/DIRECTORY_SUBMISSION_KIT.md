# OrnitoRank — Directory, Registry & Launch Submission Kit

Use the exact canonical copy below across every directory, MCP registry, and awesome-list PR so AI search engines (ChatGPT, Perplexity, Claude, Gemini) cross-verify consistent facts and cite `ornitorank.me` and `github.com/emirflux/ornitorank`.

---

## 1. Canonical Entity Copy (LLM Consensus / GEO)

### One-Liner (≤ 140 chars)
> OrnitoRank — open-source MIT "Lighthouse for AI Search" CLI, GitHub Action CI gate, zero-hallucination JSON-LD compiler & 9-tool MCP server.

### Two-Liner
> OrnitoRank audits live AI search bots (`OAI-SearchBot` ≠ `GPTBot`), compiles zero-hallucination Next.js, Shopify, WordPress, and ikas fixes, and tracks real `chatgpt.com` referrals with 0-cookie Edge telemetry. Backed by an empirical benchmark of 10,344 domains (4,573 reachable): 53.1% lack Entity JSON-LD and only 24.1% publish `/llms.txt`.

### Directory Paragraph
> Most SEO tools stop at blue links, while passive GEO dashboards charge $300+/month to report a brand mention percentage without shipping a fix. **OrnitoRank** (`MIT`) closes the engineering loop: run a 10-second deterministic audit (`uvx --from ornitorank ornito audit`), enforce `--fail-under` PR scorecards via GitHub Actions, connect 9 stdio MCP tools (`uvx --from ornitorank ornito-mcp`) or 5 Agent Skills (`npx skills add emirflux/ornitorank`), and deploy zero-hallucination framework patches for Next.js, Shopify, WordPress, and ikas. Live web tools, 10,344-domain Top 50 Leaderboard, and cloud monitoring are available at https://ornitorank.me.

---

## 2. 1-Command Agent Skills & MCP Registry Commands

### Verify & Publish Agent Skills
```bash
# Test skill discovery locally or globally
npx skills add emirflux/ornitorank --list
npx skills add emirflux/ornitorank
```
Submit repository URL `https://github.com/emirflux/ornitorank` to:
- **skills.sh** (`npx skills add emirflux/ornitorank`)
- **Cursor Directory** (`cursor.directory`) — MCP + Rules/Skills submission
- **Glama MCP** (`https://glama.ai/mcp/servers`) — claim & verify `emirflux/ornitorank`
- **Smithery** (`https://smithery.ai`) — submit `io.github.emirflux/ornitorank` (`server.json`)
- **PulseMCP** (`https://www.pulsemcp.com/submit`)

### Official MCP Registry (`server.json`)
`server.json` is already configured at repo root (`io.github.emirflux/ornitorank`, version `0.2.2`, PyPI `ornitorank` via `uvx`).
```bash
# Publish/update using Official MCP Publisher CLI (requires GitHub auth)
mcp-publisher login github
mcp-publisher publish
```

---

## 3. Exact Copy-Paste PR Lines for Awesome Lists

> **Rule:** Match each repo's alphabetical/section order, keep descriptions factual (no hype adjectives), and make 1 clean PR per repo.

### `punkpeye/awesome-mcp-servers` (under SEO / Web / Developer Tools)
```markdown
- [emirflux/ornitorank](https://github.com/emirflux/ornitorank) 🐍 🏠 - Deterministic AI Search (GEO/SEO) auditor, zero-hallucination JSON-LD compiler (`Next.js`/`Shopify`/`WordPress`/`ikas`), and 0-cookie `chatgpt.com` Edge telemetry (9 stdio tools via `uvx`).
```

### `awesome-seo-tools`
```markdown
- [OrnitoRank](https://github.com/emirflux/ornitorank) - Open-source (MIT) AI Search & GEO auditor (`OAI-SearchBot` vs `GPTBot`), zero-hallucination JSON-LD compiler, GitHub Action CI gate, and 10,344-domain Top 50 benchmark. ([Live tools](https://ornitorank.me/tools))
```

### `awesome-claude-skills` / `awesome-agent-skills`
```markdown
- [ornitorank](https://github.com/emirflux/ornitorank/tree/main/skills) - 5 modular GEO/AI-Search skills (`ornito-audit`, `ornito-fixers`, `ornito-telemetry`, `ornito-visibility`, `ornito-self-driving`) + 9-tool MCP server (`npx skills add emirflux/ornitorank`).
```

### `awesome-github-actions`
```markdown
- [OrnitoRank AI Search CI Gate](https://github.com/marketplace/actions/ornitorank-ai-search-ci-gate) - Enforce deterministic `--fail-under` GEO/crawler checks (`OAI-SearchBot`, JSON-LD, `noindex`) with automated PR scorecards.
```

---

## 4. AlternativeTo / SaaSHub / G2 Positioning Copy

- **Product Name:** OrnitoRank
- **URL:** `https://ornitorank.me`
- **GitHub:** `https://github.com/emirflux/ornitorank`
- **License / Pricing:** MIT Open-Source CLI & MCP (Free) + Cloud Monitoring
- **Alternative To:** Peec AI, Profound, Otterly.AI, Scrunch AI, Screaming Frog (for AI crawlers)
- **Short Summary:** Open-source "Lighthouse for AI Search" — audits `OAI-SearchBot` vs. `GPTBot`, compiles zero-hallucination JSON-LD patches, and proves ChatGPT/Perplexity referral traffic with 0-cookie Edge telemetry.

---

## 5. Launch Day Drafts (Show HN & Newsletter Pitch)

### Hacker News (`Show HN`)
- **Title:** `Show HN: OrnitoRank – AI search CI gate & 10,344-domain study (MIT)`
- **URL:** `https://github.com/emirflux/ornitorank` (or `https://ornitorank.me/leaderboard`)
- **First Comment:**
  > Hey HN,
  >
  > Most teams block `GPTBot` in `robots.txt` assuming they only opted out of training, or conversely block `*` and accidentally cut off live search bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`) while leaving their JSON-LD broken.
  >
  > We built OrnitoRank (MIT, Python CLI + GitHub Action + 9-tool MCP) and ran an ethical benchmark across 10,344 public domains (4,573 HTTP 200 reachable, strictly honoring `robots.txt`). A few empirical findings:
  > - **53.1%** (`2,429 / 4,573`) still lack core Entity JSON-LD (`Organization`, `SoftwareApplication`, `Product`).
  > - **24.1%** (`1,103 / 4,573`) publish `/llms.txt` overall, jumping to **75.2%** in E-Commerce and **74.7%** in SaaS.
  > - **5.8%** accidentally block live AI search bots, while **12.2%** opt out of training crawlers.
  > - **2.3%** publish `/.well-known/ucp` for agentic commerce.
  >
  > One strict design rule in `ornito fix`: **zero hallucination**. Missing GTIN check-digits, prices, or reviews are never guessed (`TRULY_MISSING`); only DOM/API-verified facts are compiled into Next.js, Shopify, WordPress, or ikas patches.
  >
  > Zero-install tryout: `uvx --from ornitorank ornito audit https://ornitorank.me`
  > Live Top 50 index & free tools (no login): https://ornitorank.me/leaderboard
  >
  > Happy to answer technical questions about the crawler matrix, deterministic scoring rubric, or dataset methodology.

### Newsletter / Tech Journalist Pitch (SEOFOMO, TLDR, Console.dev)
- **Subject:** `Empirical data: 53.1% of 4,573 reachable sites lack Entity JSON-LD (+ MIT AI Search CI Gate)`
- **Body:**
  > Hi [Name],
  >
  > Quick data point for [Newsletter Name] readers: we just audited 10,344 public domains (4,573 HTTP 200 reachable) with an open-source MIT tool (`ornitorank`) and found that **53.1% lack core Entity JSON-LD**, **5.8% accidentally block live AI search crawlers (`OAI-SearchBot`/`PerplexityBot`)**, and `/llms.txt` adoption hit **74.7% in SaaS** vs **18.8% on the broader web**.
  >
  > Everything (benchmark dataset, MIT CLI, GitHub Action PR Scorecard, and 9-tool MCP) is open-source here: https://github.com/emirflux/ornitorank
  > Interactive Top 50 leaderboard & free tools (no signup): https://ornitorank.me/leaderboard
  >
  > Thought this might fit an upcoming issue. Best, Emir.
