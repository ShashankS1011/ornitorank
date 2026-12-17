# Security Policy

## Reporting a Vulnerability

Please report security issues privately to **team@ornitorank.me** rather than opening a public GitHub issue.

## Security Design Principles

- **SSRF Protection by Default:** All live URL fetchers (`Fetcher`, `audit_url`, `fetch_and_analyze_url`, Playwright SPA fallback, and `ornito_audit_url` / `ornito_compile_fix` MCP tools) enforce `validate_public_url()` and `safe_httpx_get()` before connecting and on every HTTP redirect hop (`max_redirects=5`), rejecting non-HTTP(S) schemes (`file://`, `javascript:`, `data:`), private/loopback/link-local/metadata IPs (including IPv4-mapped IPv6 and DNS rebinding), and internal hostnames (`localhost`, `.local`, `.internal`). Local development targets require explicit opt-in via CLI `--allow-private`.
- **MCP Server Scope (`ornito-mcp`):** Exposes 9 deterministic stdio JSON-RPC tools (`audit`, `compile_fix`, `telemetry_snippet`, etc.) with zero arbitrary shell execution, strict path boundaries, and SSRF validation enabled (`allow_private=False`).
- **Zero Telemetry:** The `ornito` CLI and MCP server do not phone home or upload local site HTML/GSC data.
- **Loop Safety Guardrails:** `ornito.loop.drafter` blocks destructive actions (`modify_robots_disallow`, `delete_page`, `edit_tracking_script`, `fabricate_gtin`) from automated patch outputs.
- **No Credential Storage:** BYOK visibility API keys are read from environment variables and never persisted to SQLite.
