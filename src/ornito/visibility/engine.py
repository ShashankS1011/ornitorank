"""Multi-Engine AI Visibility, Share of Model Voice (SOMV) & Citation Gap Engine.

Supports BYOK live search engines (Gemini Search grounding, Perplexity Sonar,
OpenAI web search, OpenRouter, Tavily/Serper/SearXNG + Groq) and $0 offline
JSON imports for deterministic benchmarking and drift tracking.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .store import (
    get_brand_drift,
    save_visibility_run,
)

POSITIVE_WORDS = (
    "best", "top", "trusted", "recommended", "leading", "popular", "reliable", "strong", "excellent",
    "en iyi", "önerilir", "öneriliyor", "önerilen", "öneririm", "güvenilir", "başarılı", "lider",
    "beste", "empfohlen", "zuverlässig", "führend", "beliebt", "stark",
    "лучш", "рекоменд", "надежн", "надёжн", "популярн", "лидер", "доверен",
)
NEGATIVE_WORDS = (
    "expensive", "slow", "limited", "lacks", "complaint", "issue", "weak", "drawback", "concern",
    "şikayet", "yavaş", "pahalı", "eksik", "karmaşık", "sınırlı", "risk", "olumsuz", "zayıf", "sorun",
    "teuer", "langsam", "schwach", "problem", "kritik",
    "дорог", "медлен", "жалоб", "слаб", "проблем", "риск",
)
NEGATED_POSITIVE_PATTERNS = (
    r"\bnot\s+recommended\b",
    r"\bdon'?t\s+recommend\b",
    r"\bdo\s+not\s+recommend\b",
    r"\bcannot\s+recommend\b",
    r"\bnot\s+reliable\b",
    r"\bavoid\b",
    r"\bönerilme\w*",
    r"\bönermi\w*",
    r"\bönerme\w*",
    r"\btavsiye\s+edilme\w*",
    r"\btavsiye\s+etmi\w*",
    r"\bgüvenilir\s+değil\b",
    r"\bnicht\s+empfohlen\b",
    r"\bnicht\s+zuverlässig\b",
    r"\bне\s+рекоменд\w*",
    r"\bне\s+совету\w*",
    r"\bизбегат\w*",
)


def _fold_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def load_api_keys(env_dir: Path | None = None) -> dict[str, str]:
    keys: dict[str, str] = {}
    env_names = (
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "CEREBRAS_API_KEY",
        "SAMBANOVA_API_KEY",
        "SEARXNG_URL",
        "TAVILY_API_KEY",
        "SERPER_API_KEY",
        "PERPLEXITY_API_KEY",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
    )
    for k in env_names:
        v = os.environ.get(k, "").strip()
        if v:
            keys[k] = v

    if env_dir is not None:
        env_file = env_dir / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.+?)\s*$", line)
                if not m:
                    continue
                k, v = m.group(1), m.group(2).strip().strip('"').strip("'")
                if k in env_names and v and k not in keys:
                    keys[k] = v
    return keys


def normalize_url(url: str) -> tuple[str, str]:
    """Strip tracking parameters and fragment; return (clean_url, bare_host)."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
        if not parsed.scheme or not parsed.netloc:
            return "", ""
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
        clean_qs = {
            k: v
            for k, v in qs.items()
            if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")
        }
        new_query = urllib.parse.urlencode(clean_qs, doseq=True)
        clean_url = urllib.parse.urlunparse(
            (parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, parsed.params, new_query, "")
        )
        host = parsed.netloc.lower().split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        return clean_url, host
    except Exception:
        return "", ""


def _extract_domain_from_title(title: str) -> str:
    cleaned = (title or "").strip().lower()
    if not cleaned:
        return ""
    for m in re.finditer(
        r"\b(?:www\.)?([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9-]{1,63})+)\b",
        cleaned,
    ):
        host = m.group(1)
        if host.startswith("www."):
            host = host[4:]
        if host and host != "vertexaisearch.cloud.google.com":
            return host
    return ""


def resolve_citation_entry(entry: str | dict[str, Any]) -> tuple[str, str]:
    if isinstance(entry, dict):
        uri = str(entry.get("uri") or entry.get("url") or "").strip()
        title = str(entry.get("title") or "").strip()
    else:
        uri = str(entry or "").strip()
        title = ""

    clean_u, host = normalize_url(uri) if uri else ("", "")
    if host == "vertexaisearch.cloud.google.com" or "grounding-api-redirect" in uri.lower():
        real_host = _extract_domain_from_title(title)
        if real_host:
            return f"https://{real_host}/", real_host
        return "", ""
    if not clean_u and title:
        real_host = _extract_domain_from_title(title)
        if real_host:
            return f"https://{real_host}/", real_host
    return clean_u, host


def extract_citations(answer_text: str, raw_citations: list[Any] | None = None) -> tuple[list[str], list[str]]:
    urls_seen: list[str] = []
    seen_set: set[str] = set()

    def add_resolved(clean_u: str, host: str) -> None:
        if clean_u and host and host != "vertexaisearch.cloud.google.com" and clean_u not in seen_set:
            seen_set.add(clean_u)
            urls_seen.append(clean_u)

    def add_url(u: str) -> None:
        clean_u, host = normalize_url(u)
        add_resolved(clean_u, host)

    for entry in raw_citations or []:
        if isinstance(entry, (str, dict)):
            clean_u, host = resolve_citation_entry(entry)
            add_resolved(clean_u, host)

    for m in re.finditer(r"\[[^\]]*\]\((https?://[^\s)]+)\)", answer_text):
        add_url(m.group(1))
    for m in re.finditer(r'(?<!\()https?://[^\s<>"\'\)]+', answer_text):
        add_url(m.group(0).rstrip(".,;:!?"))

    domains: list[str] = []
    dom_set: set[str] = set()
    for u in urls_seen:
        _, host = normalize_url(u)
        if host and host not in dom_set:
            dom_set.add(host)
            domains.append(host)
    return urls_seen, domains


def find_first_alias_index(text_low: str, aliases: list[str]) -> int | None:
    best_idx: int | None = None
    for alias in aliases:
        a = _fold_lower(alias.strip())
        if not a:
            continue
        pattern = r"(?<!\w)" + re.escape(a) + r"(?!\w)"
        m = re.search(pattern, text_low)
        if m and (best_idx is None or m.start() < best_idx):
            best_idx = m.start()
    return best_idx


def score_contextual_sentiment(text_low: str, pos: int | None) -> tuple[float | None, str | None]:
    if pos is None:
        return None, None
    start = max(0, pos - 220)
    end = min(len(text_low), pos + 260)
    window = text_low[start:end]

    negation_hits = 0
    masked_window = window
    for pat in NEGATED_POSITIVE_PATTERNS:
        if re.search(pat, masked_window):
            negation_hits += 1
            masked_window = re.sub(pat, " ", masked_window)

    pos_hits = sum(1 for w in POSITIVE_WORDS if re.search(r"(?<!\w)" + re.escape(w), masked_window))
    neg_hits = negation_hits + sum(1 for w in NEGATIVE_WORDS if re.search(r"(?<!\w)" + re.escape(w), window))
    raw = 50.0 + (pos_hits * 12.0) - (neg_hits * 15.0)
    clamped = max(5.0, min(98.0, raw))
    if clamped >= 62.0:
        label = "positive"
    elif clamped <= 38.0:
        label = "negative"
    else:
        label = "neutral"
    return round(clamped, 1), label


def analyze_response(
    brand_profile: dict[str, Any],
    response_item: dict[str, Any],
) -> dict[str, Any]:
    answer_text = response_item.get("answer_text") or ""
    text_low = _fold_lower(answer_text)
    brand_domain = brand_profile["domain"].lower().replace("www.", "")
    brand_aliases = brand_profile.get("brand_aliases") or [brand_profile["name"], brand_domain]

    citation_urls, citation_domains = extract_citations(answer_text, response_item.get("citations"))
    brand_pos = find_first_alias_index(text_low, brand_aliases)
    brand_cited = any(d == brand_domain or d.endswith("." + brand_domain) for d in citation_domains)
    brand_mentioned = (brand_pos is not None) or brand_cited

    if brand_cited:
        presence_level = "cited"
    elif brand_mentioned:
        presence_level = "mentioned"
    else:
        presence_level = "absent"

    competitors_found: list[dict[str, Any]] = []
    positions: list[tuple[int, str]] = []
    if brand_pos is not None:
        positions.append((brand_pos, "__target__"))

    for comp in brand_profile.get("competitors", []):
        c_pos = find_first_alias_index(text_low, comp.get("aliases") or [comp["name"]])
        if c_pos is not None:
            competitors_found.append({"name": comp["name"], "first_index": c_pos})
            positions.append((c_pos, comp["name"]))

    positions.sort(key=lambda x: x[0])
    mention_rank: int | None = None
    if brand_pos is not None:
        for idx, (_, label) in enumerate(positions, start=1):
            if label == "__target__":
                mention_rank = idx
                break
    elif brand_cited:
        mention_rank = len(positions) + 1

    sentiment_score, sentiment_label = score_contextual_sentiment(text_low, brand_pos)

    return {
        "engine": response_item.get("engine", "unknown"),
        "model": response_item.get("model", ""),
        "repeat_index": int(response_item.get("repeat_index", 1)),
        "market": response_item.get("market", "GLOBAL"),
        "lang": response_item.get("lang", "en"),
        "intent_stage": response_item.get("intent_stage", "discovery"),
        "prompt": response_item.get("prompt", ""),
        "answer_text": answer_text,
        "fanout_queries": response_item.get("fanout_queries") or [],
        "brand_mentioned": brand_mentioned,
        "brand_cited": brand_cited,
        "presence_level": presence_level,
        "mention_rank": mention_rank,
        "sentiment_score": sentiment_score,
        "sentiment_label": sentiment_label,
        "competitors_found": [c["name"] for c in competitors_found],
        "citation_urls": citation_urls,
        "citation_domains": citation_domains,
        "created_at": response_item.get("created_at") or datetime.now(timezone.utc).isoformat(),
    }


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "brand"


def summarize_visibility_run(
    brand_profile: dict[str, Any],
    analyzed_rows: list[dict[str, Any]],
    *,
    run_id: str | None = None,
    engines: list[str] | None = None,
    source_mode: str = "import",
    started_at: str | None = None,
) -> dict[str, Any]:
    total = len(analyzed_rows)
    if total == 0:
        raise ValueError("No analyzed responses to summarize.")

    brand_slug = brand_profile.get("slug") or _slugify(brand_profile["name"])
    mentioned_cnt = sum(1 for r in analyzed_rows if r["brand_mentioned"])
    cited_cnt = sum(1 for r in analyzed_rows if r["brand_cited"])
    top3_cnt = sum(1 for r in analyzed_rows if r["mention_rank"] is not None and r["mention_rank"] <= 3)

    sentiments = [r["sentiment_score"] for r in analyzed_rows if r["sentiment_score"] is not None]
    sentiment_avg = round(sum(sentiments) / len(sentiments), 1) if sentiments else None

    comp_counter: Counter[str] = Counter()
    domain_counter: Counter[str] = Counter()
    fanout_counter: Counter[str] = Counter()
    citation_gaps: list[dict[str, Any]] = []

    brand_domain = brand_profile["domain"].lower().replace("www.", "")
    for r in analyzed_rows:
        for c in r["competitors_found"]:
            comp_counter[c] += 1
        for d in r["citation_domains"]:
            domain_counter[d] += 1
        for fq in r["fanout_queries"]:
            fanout_counter[fq] += 1
        if r["presence_level"] == "absent" and (r["competitors_found"] or r["citation_domains"]):
            third_party = [d for d in r["citation_domains"] if brand_domain not in d]
            citation_gaps.append(
                {
                    "market": r["market"],
                    "engine": r["engine"],
                    "prompt": r["prompt"],
                    "competitors_shown": r["competitors_found"][:4],
                    "cited_domains": third_party[:5],
                }
            )

    total_comp_mentions = sum(comp_counter.values())
    denom = mentioned_cnt + total_comp_mentions
    somv_pct = round((mentioned_cnt / denom) * 100.0, 1) if denom > 0 else 0.0

    battlecard = [
        {
            "name": comp_name,
            "mentions": count,
            "mention_rate_pct": round((count / total) * 100.0, 1),
            "somv_pct": round((count / denom) * 100.0, 1) if denom > 0 else 0.0,
        }
        for comp_name, count in comp_counter.most_common()
    ]

    corridor_rows: dict[str, list[dict[str, Any]]] = {}
    for r in analyzed_rows:
        mkt = str(r.get("market") or "GLOBAL").upper()
        corridor_rows.setdefault(mkt, []).append(r)

    preferred_order = ["EN", "US", "UK", "DE", "RU", "TR", "GLOBAL"]
    ordered_markets = [m for m in preferred_order if m in corridor_rows] + sorted(
        m for m in corridor_rows if m not in preferred_order
    )
    target_country = str(brand_profile.get("country") or "").upper().strip()

    corridor_source_map: list[dict[str, Any]] = []
    for mkt in ordered_markets:
        m_rows = corridor_rows[mkt]
        m_total = len(m_rows)
        m_ment = sum(1 for r in m_rows if r["brand_mentioned"])
        m_cited = sum(1 for r in m_rows if r["brand_cited"])
        m_vis_pct = round((m_ment / m_total) * 100.0, 1) if m_total else 0.0
        if m_cited > 0:
            b_status = "cited"
        elif m_ment > 0:
            b_status = "mentioned"
        else:
            b_status = "absent"

        if (not target_country and mkt == "GLOBAL") or (target_country and mkt == target_country):
            corridor_label = f"{mkt} (Local)"
        elif target_country:
            corridor_label = f"{mkt} → {target_country}"
        else:
            corridor_label = mkt

        m_dom_counter: Counter[str] = Counter()
        m_comp_counter: Counter[str] = Counter()
        for r in m_rows:
            for d in r.get("citation_domains", []):
                if d != brand_domain and not d.endswith("." + brand_domain):
                    m_dom_counter[d] += 1
            for c in r.get("competitors_found", []):
                m_comp_counter[c] += 1

        top_3p = [{"domain": d, "count": c} for d, c in m_dom_counter.most_common(4)]
        top_comps = [c for c, _ in m_comp_counter.most_common(3)]
        if b_status == "absent" and top_3p:
            action_gap = (
                f"Invisible in {corridor_label}; LLM cites: "
                + ", ".join(x["domain"] for x in top_3p[:3])
            )
        elif b_status == "absent":
            action_gap = f"Invisible in {corridor_label}; strengthen localized hreflang and authority citations"
        elif b_status == "mentioned":
            sources_txt = ", ".join(x["domain"] for x in top_3p[:2]) or "third-party directories"
            action_gap = f"Mentioned in {corridor_label} without own-domain citation; top sources: {sources_txt}"
        else:
            extra_txt = ", ".join(x["domain"] for x in top_3p[:2]) or "maintain current citations"
            action_gap = f"Cited in {corridor_label}; additional 3rd-party sources: {extra_txt}"

        corridor_source_map.append(
            {
                "market": mkt,
                "corridor": corridor_label,
                "prompt_count": m_total,
                "mentioned_count": m_ment,
                "cited_count": m_cited,
                "visibility_rate_pct": m_vis_pct,
                "brand_status": b_status,
                "own_domain_cited": m_cited > 0,
                "top_third_party_domains": top_3p,
                "top_competitors": top_comps,
                "action_gap": action_gap,
            }
        )

    detected_engines = engines or sorted({r["engine"] for r in analyzed_rows})
    now_dt = datetime.now(timezone.utc)
    now_iso = started_at or now_dt.isoformat()
    rid = run_id or f"{brand_slug}_{now_dt.strftime('%Y%m%dT%H%M%S%fZ')}"

    return {
        "run_id": rid,
        "started_at": now_iso,
        "brand_slug": brand_slug,
        "name": brand_profile["name"],
        "domain": brand_profile["domain"],
        "source_mode": source_mode,
        "engines": detected_engines,
        "prompt_count": total,
        "unique_prompt_count": len({r["prompt"] for r in analyzed_rows}),
        "repeat_count": max((int(r.get("repeat_index", 1)) for r in analyzed_rows), default=1),
        "visibility_rate": round((mentioned_cnt / total) * 100.0, 1),
        "citation_rate": round((cited_cnt / total) * 100.0, 1),
        "somv_pct": somv_pct,
        "win_rate_top3": round((top3_cnt / total) * 100.0, 1),
        "sentiment_avg": sentiment_avg,
        "brand_mentions": mentioned_cnt,
        "brand_citations": cited_cnt,
        "competitor_battlecard": battlecard,
        "top_citation_domains": [{"domain": d, "count": c} for d, c in domain_counter.most_common(10)],
        "citation_gaps": citation_gaps[:12],
        "corridor_source_map": corridor_source_map,
        "fanout_queries": [q for q, _ in fanout_counter.most_common(12)],
        "prompt_results": analyzed_rows,
    }


def _http_post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 45) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    ctx = ssl.create_default_context()
    last_err = ""
    for attempt in range(3):
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "OrnitoRank/0.1", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:350]
            last_err = f"HTTP {exc.code}: {err_body}"
            if exc.code == 429 and attempt < 2:
                m = re.search(r"try again in\s+(\d+(?:\.\d+)?)s", err_body, re.IGNORECASE)
                wait_s = min(25.0, (float(m.group(1)) + 1.5) if m else 12.0 * (attempt + 1))
                time.sleep(wait_s)
                continue
            raise RuntimeError(last_err) from exc
    raise RuntimeError(last_err)


def call_gemini_search(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(api_key)}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
    }
    resp = _http_post_json(url, {}, payload)
    cand = (resp.get("candidates") or [{}])[0]
    parts = ((cand.get("content") or {}).get("parts")) or []
    answer_text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    gm = cand.get("groundingMetadata") or {}
    chunks = gm.get("groundingChunks") or []
    citations = [
        {
            "uri": str((c.get("web") or {}).get("uri") or ""),
            "title": str((c.get("web") or {}).get("title") or ""),
        }
        for c in chunks
        if isinstance(c, dict) and ((c.get("web") or {}).get("uri") or (c.get("web") or {}).get("title"))
    ]
    fanout_queries = gm.get("webSearchQueries") or []
    return {
        "engine": "gemini_search",
        "model": model,
        "answer_text": answer_text,
        "citations": citations,
        "fanout_queries": fanout_queries,
    }


def call_perplexity_sonar(prompt: str, api_key: str, model: str = "sonar") -> dict[str, Any]:
    url = "https://api.perplexity.ai/chat/completions"
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    resp = _http_post_json(url, {"Authorization": f"Bearer {api_key}"}, payload)
    choice = (resp.get("choices") or [{}])[0]
    answer_text = ((choice.get("message") or {}).get("content") or "").strip()
    return {
        "engine": "perplexity_sonar",
        "model": model,
        "answer_text": answer_text,
        "citations": resp.get("citations") or [],
        "fanout_queries": [],
    }


def call_openai_search(prompt: str, api_key: str, model: str = "gpt-4o-mini") -> dict[str, Any]:
    url = "https://api.openai.com/v1/responses"
    payload = {"model": model, "tools": [{"type": "web_search_preview"}], "input": prompt}
    resp = _http_post_json(url, {"Authorization": f"Bearer {api_key}"}, payload)
    answer_parts: list[str] = []
    citations: list[str] = []
    if resp.get("output_text"):
        answer_parts.append(str(resp["output_text"]))
    for out_item in resp.get("output") or []:
        if not isinstance(out_item, dict):
            continue
        for c in out_item.get("content") or []:
            if not isinstance(c, dict):
                continue
            if c.get("text") and not resp.get("output_text"):
                answer_parts.append(str(c["text"]))
            for ann in c.get("annotations") or []:
                if isinstance(ann, dict) and ann.get("url"):
                    citations.append(ann["url"])
    return {
        "engine": "openai_search",
        "model": model,
        "answer_text": "\n".join(answer_parts).strip(),
        "citations": citations,
        "fanout_queries": [],
    }


def call_openrouter(prompt: str, api_key: str, model: str = "perplexity/sonar") -> dict[str, Any]:
    url = "https://openrouter.ai/api/v1/chat/completions"
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    resp = _http_post_json(url, {"Authorization": f"Bearer {api_key}"}, payload)
    choice = (resp.get("choices") or [{}])[0]
    answer_text = ((choice.get("message") or {}).get("content") or "").strip()
    return {
        "engine": "openrouter",
        "model": model,
        "answer_text": answer_text,
        "citations": resp.get("citations") or [],
        "fanout_queries": [],
    }


FREE_LLM_FAILOVER_PROVIDERS: tuple[tuple[str, str, str, str], ...] = (
    ("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b"),
    ("cerebras", "CEREBRAS_API_KEY", "https://api.cerebras.ai/v1/chat/completions", "llama-3.3-70b"),
    ("sambanova", "SAMBANOVA_API_KEY", "https://api.sambanova.ai/v1/chat/completions", "Meta-Llama-3.3-70B-Instruct"),
    (
        "openrouter_free",
        "OPENROUTER_API_KEY",
        "https://openrouter.ai/api/v1/chat/completions",
        "meta-llama/llama-3.3-70b-instruct:free",
    ),
)


def call_openai_compat_with_failover(
    messages: list[dict[str, str]],
    keys: dict[str, str],
    *,
    preferred_order: list[str] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 600,
    timeout: int = 30,
) -> tuple[str, str, str]:
    """Call OpenAI-compatible free-tier providers with automatic failover on 429/5xx/network errors."""
    by_name = {p[0]: p for p in FREE_LLM_FAILOVER_PROVIDERS}
    if preferred_order:
        ordered = [by_name[n] for n in preferred_order if n in by_name] + [
            p for p in FREE_LLM_FAILOVER_PROVIDERS if p[0] not in preferred_order
        ]
    else:
        ordered = list(FREE_LLM_FAILOVER_PROVIDERS)

    configured = [p for p in ordered if str(keys.get(p[1]) or "").strip()]
    if not configured:
        raise RuntimeError(
            "No free OpenAI-compatible provider key configured "
            "(set GROQ_API_KEY, CEREBRAS_API_KEY, SAMBANOVA_API_KEY, or OPENROUTER_API_KEY)."
        )

    errors: list[str] = []
    for provider_name, key_env, endpoint_url, default_model in configured:
        api_key = str(keys[key_env]).strip()
        payload = {
            "model": default_model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        try:
            resp = _http_post_json(endpoint_url, {"Authorization": f"Bearer {api_key}"}, payload, timeout=timeout)
            choice = (resp.get("choices") or [{}])[0]
            text = ((choice.get("message") or {}).get("content") or "").strip()
            if text:
                return text, provider_name, default_model
            errors.append(f"{provider_name}: empty response")
        except (RuntimeError, OSError, TimeoutError, ValueError) as exc:
            errors.append(f"{provider_name}: {exc}")

    raise RuntimeError(f"All free LLM failover providers failed: {'; '.join(errors)}")


def _http_get_json(url: str, timeout: int = 20) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "OrnitoRank/0.1", "Accept": "application/json"},
        method="GET",
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def call_searxng_grounded(
    prompt: str,
    searxng_url: str,
    keys: dict[str, str],
    *,
    lang: str = "en",
) -> dict[str, Any]:
    """Query self-hosted SearXNG (Startpage + clean fallbacks) and synthesize via free LLM failover."""
    lang_map = {
        "tr": "tr-TR",
        "en": "en-US",
        "de": "de-DE",
        "ru": "ru-RU",
        "fr": "fr-FR",
        "es": "es-ES",
    }
    sx_lang = lang_map.get((lang or "en").lower(), "en-US")
    base = (searxng_url or "http://127.0.0.1:8888").rstrip("/")
    candidate_urls = [
        f"{base}/search?q={urllib.parse.quote(prompt)}&format=json&engines=startpage&language={urllib.parse.quote(sx_lang)}",
        f"{base}/search?q={urllib.parse.quote(prompt)}&format=json&engines=startpage",
        f"{base}/search?q={urllib.parse.quote(prompt)}&format=json",
    ]
    data: dict[str, Any] = {}
    try:
        for u in candidate_urls:
            data = _http_get_json(u, timeout=20)
            if data.get("results"):
                break
    except Exception as exc:
        raise RuntimeError(f"SearXNG request failed ({base}): {exc}") from exc

    snippets: list[str] = []
    citations: list[str] = []
    for idx, item in enumerate((data.get("results") or [])[:8], start=1):
        if not isinstance(item, dict):
            continue
        u = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()
        content = str(item.get("content") or "")[:350].replace("\n", " ")
        if u:
            citations.append(u)
        snippets.append(f"[{idx}] {title} ({u}): {content}")

    context = "\n".join(snippets)[:6000]
    messages = [
        {
            "role": "system",
            "content": (
                "Answer the user query in the same language as the query using ONLY the provided web search snippets. "
                "Name specific providers, clinics, or brands found in the snippets clearly."
            ),
        },
        {"role": "user", "content": f"Query: {prompt}\n\nSearch snippets:\n{context}"},
    ]
    answer_text, provider_used, model_used = call_openai_compat_with_failover(messages, keys)
    return {
        "engine": "searxng_grounded",
        "model": f"searxng+{provider_used}:{model_used}",
        "answer_text": answer_text,
        "citations": citations,
        "fanout_queries": [prompt],
    }


def process_and_persist(
    brand_profile: dict[str, Any],
    raw_responses: list[dict[str, Any]],
    *,
    db_path: Path,
    engines: list[str] | None = None,
    source_mode: str = "import",
) -> dict[str, Any]:
    analyzed = [analyze_response(brand_profile, rec) for rec in raw_responses]
    summary = summarize_visibility_run(
        brand_profile,
        analyzed,
        engines=engines,
        source_mode=source_mode,
    )
    save_visibility_run(db_path, summary, analyzed)
    brand_slug = summary["brand_slug"]
    drift = get_brand_drift(db_path, brand_slug)
    return {"summary": summary, "drift": drift}
