#!/usr/bin/env python3
"""Independent Data Quality Inspector for Engine 1 v5.4.1 (GitHub Actions).

Runs AFTER Gemini synthesizes the Master Research JSON + draft script and BEFORE
delivering the Amplified A4 Dossier PDF or Telegram preview.

Resilient Live Verification Protocol (v5.4.1):
- Step A — Independent Real-Time Web Re-Verification (NO `response_format`, compact <4,500 tokens):
  1. Groq `openai/gpt-oss-120b` (`tools=[{"type": "browser_search"}]`, `tool_choice="required"`) with 1 retry on 5xx/429.
  2. Groq `openai/gpt-oss-20b` (`tools=[{"type": "browser_search"}]`, `tool_choice="required"`).
  3. Fallback 2 (zero extra keys): Gemini API with Google Search Grounding (`tools=[{"google_search": {}}]`, plain text)
     OR 1 Tier-1 Tavily verification query if `tavily_credits_used < 3`.
- Step B — Structured Modification & Patcher (JSON mode, NO `browser_search`):
  Groq `qwen/qwen3.8-27b` -> fallback `openai/gpt-oss-120b` -> fallback Cloudflare Worker
  signed `/api/research-step/ai-patch` (`@cf/openai/gpt-oss-120b`).
  HARD GROUNDING GUARD: If Step A returned NO live verification results, Step B is barred
  both by prompt AND deterministically from introducing any new numbers/statistics absent
  from verified `sources` / `verified_claims`.

Always enforces:
- Tier-0 protection for matched `target_official_domains` and official regulators/exchanges.
- Weak/social/video domain stripping + sync-pruning of BOTH `sources` AND `verified_excerpts` / `article_cutout`.
- Non-empty amplified Reel dossier fields (`comparison_rows`, `viewer_takeaway_6_12m`,
  `narrative_trap`, `signal`, `untangled_reality`, `execution_move_24h`).
- Explicit spoken 1-word comment CTA in final scene ("Neeche comment mein 1 word likho.")
- Full 1-sentence debate PINNED COMMENT ending with the two 1-word choices.
- GitHub Actions `::group::` logs, `inspection_report.json`, and `$GITHUB_STEP_SUMMARY` Markdown table.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import requests

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_REST_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
STEP_A_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
GEMINI_GROUNDING_MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.6-flash")
STEP_B_MODELS = ("qwen/qwen3.8-27b", "openai/gpt-oss-120b")
MIN_PASS_SCORE = 7.5
MAX_STEP_A_CHARS = 10000  # Strictly <= ~3,000 tokens for Groq 8K TPM free tier (reasoning_effort='low', 1200 completion).
STEP_B_MAX_TOKENS = 3800  # >=3500 so 6-12 scene structured patches NEVER clip mid-word.
TAVILY_MAX_CREDITS_PER_RUN = 3

NON_ARTICLE_OR_SOCIAL_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "dev.to",
    "linkedin.com",
    "reddit.com",
    "quora.com",
    "medium.com",
    "github.io",
    "plainenglish.io",
    "facebook.com",
    "instagram.com",
    "x.com",
    "twitter.com",
    "tiktok.com",
    "threads.net",
    "pinterest.com",
)

WEAK_BLOG_DOMAINS = NON_ARTICLE_OR_SOCIAL_DOMAINS + (
    "businessplusai.com",
    "dailyaiibite.com",
    "substack.com",
    "scribd.com",
    "slideshare.net",
    "blogspot.com",
    "wordpress.com",
    "geeksforgeeks.org",
    "brainly.in",
    "toppr.com",
    "quintedge.com",
    "note.com",
    "ensureias.com",
    "legacyias.com",
    "drishtiias.com",
    "maliktimes.in",
    "heynatively.com",
    "satpudametro.com",
    "murtimall.com",
    "papersadda.com",
    "tech.getinfotoyou.com",
)

TIER0_PROTECTED_DOMAINS = (
    "bseindia.com",
    "nseindia.com",
    "rbi.org.in",
    "sebi.gov.in",
    "pib.gov.in",
    "meity.gov.in",
    "mospi.gov.in",
    "niti.gov.in",
    "sec.gov",
    "imf.org",
    "worldbank.org",
    "weforum.org",
    "bis.org",
    "oecd.org",
    "who.int",
    "federalreserve.gov",
    "ecb.europa.eu",
    "bankofengland.co.uk",
    "cea.nic.in",
    "powermin.gov.in",
    "finmin.nic.in",
)

TIER1_FALLBACK_DOMAINS = (
    "reuters.com",
    "bloomberg.com",
    "ft.com",
    "cnbc.com",
    "economictimes.indiatimes.com",
    "livemint.com",
    "moneycontrol.com",
    "business-standard.com",
    "thehindubusinessline.com",
    "thehindu.com",
    "gartner.com",
    "mckinsey.com",
    "nasscom.in",
    "icrier.org",
    "rbi.org.in",
    "sebi.gov.in",
    "bseindia.com",
    "nseindia.com",
    "sec.gov",
    "pib.gov.in",
    "techcrunch.com",
    "theverge.com",
    "wired.com",
)

_SAFE_SMALL_NUMS = {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "12", "24"}
_SAFE_CONTEXT_YEARS = {"2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027"}


def _normalize_domain(value: str) -> str:
    raw = str(value or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        host = urlparse(raw).hostname or ""
    else:
        host = raw.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
    host = host.strip(".").removeprefix("www.")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,24}", host):
        return ""
    return host


def _host_from_url(url_or_host: str) -> str:
    raw = str(url_or_host or "").strip()
    if not raw:
        return ""
    if "://" in raw:
        try:
            return (urlparse(raw).hostname or "").lower().removeprefix("www.")
        except Exception:
            return ""
    return _normalize_domain(raw)


def _canonical_url(url: str) -> str:
    try:
        parsed = urlparse(str(url or "").strip().lower())
    except Exception:
        return ""
    host = (parsed.hostname or "").removeprefix("www.")
    path = parsed.path.rstrip("/")
    return f"{host}{path}" if host else ""


def _host_matches_any(host: str, domains: tuple[str, ...] | set[str]) -> bool:
    if not host or not domains:
        return False
    return any(host == d or host.endswith("." + d) for d in domains if d)


def _is_non_article_domain(url_or_host: str) -> bool:
    host = _host_from_url(url_or_host)
    return _host_matches_any(host, NON_ARTICLE_OR_SOCIAL_DOMAINS)


def _is_protected_official_domain(url_or_host: str, official_domains: set[str] | None = None) -> bool:
    host = _host_from_url(url_or_host)
    if not host:
        return False
    # Blacklisted social/video/blog platforms can NEVER be protected as official sources.
    if _host_matches_any(host, WEAK_BLOG_DOMAINS):
        return False
    if _host_matches_any(host, TIER0_PROTECTED_DOMAINS):
        return True
    if host.endswith((".gov", ".gov.in", ".nic.in")):
        return True
    norm_official = {_normalize_domain(d) for d in (official_domains or set()) if _normalize_domain(d)}
    return _host_matches_any(host, norm_official)


def _is_weak_domain(
    url: str,
    allowed_user_domains: set[str] | None = None,
    official_domains: set[str] | None = None,
) -> bool:
    host = _host_from_url(url)
    if not host:
        return False
    if _is_protected_official_domain(host, official_domains):
        return False
    if allowed_user_domains and _host_matches_any(host, allowed_user_domains):
        return False
    return _host_matches_any(host, WEAK_BLOG_DOMAINS)


def _sanitize_error_body(text: str, limit: int = 240) -> str:
    clean = str(text or "")
    clean = re.sub(r"gsk_[A-Za-z0-9_-]+", "[REDACTED_GROQ_KEY]", clean)
    clean = re.sub(r"AIza[A-Za-z0-9_-]+", "[REDACTED_GOOGLE_KEY]", clean)
    clean = re.sub(r"tvly-[A-Za-z0-9_-]+", "[REDACTED_TAVILY_KEY]", clean)
    clean = re.sub(r"Bearer\s+\S+", "Bearer [REDACTED]", clean, flags=re.IGNORECASE)
    clean = re.sub(r"(api[_-]?key|token|secret)=([^&\s\"']+)", r"\1=[REDACTED]", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:limit]


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    s = str(raw_text or "").strip()
    if not s:
        return {}
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        m = re.search(r"\{[\s\S]*\}", s)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}


def _compact_draft_summary_for_inspector(draft: dict[str, Any], sources: list[dict[str, Any]]) -> str:
    """Keep Step A payload tightly under ~4,000 tokens (<=12,000 chars)."""
    scenes_compact = [
        {
            "scene": s.get("scene"),
            "spoken_display": str(s.get("spoken_display") or s.get("spoken_text") or "")[:320],
            "on_screen_text": str(s.get("on_screen_text") or "")[:80],
        }
        for s in (draft.get("video_script") or [])[:6]
    ]
    sources_compact = [
        {
            "source_id": s.get("source_id"),
            "publisher": s.get("publisher"),
            "date": s.get("published_date") or s.get("date") or "Date unverified",
            "url": str(s.get("url") or "")[:160],
        }
        for s in (sources or [])[:10]
    ]
    payload = {
        "niche": draft.get("niche") or "",
        "headline": str((draft.get("editorial") or {}).get("headline") or "")[:180],
        "summary": str((draft.get("editorial") or {}).get("summary") or "")[:420],
        "verified_claims": [str(c)[:180] for c in ((draft.get("verification") or {}).get("verified_claims") or [])[:8]],
        "contradictions": [str(c)[:160] for c in ((draft.get("verification") or {}).get("contradictions") or [])[:4]],
        "scenes": scenes_compact,
        "pinned_comment": str((draft.get("social_metadata") or {}).get("pinned_comment") or "")[:200],
        "sources": sources_compact,
    }
    raw = json.dumps(payload, ensure_ascii=False)
    return raw[:MAX_STEP_A_CHARS]


def _clean_word_truncate(text: str, limit: int = 180) -> str:
    """Truncate strictly at a word boundary, adding '...' only when len(text) > limit."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= limit:
        return s
    cut = s[: max(1, limit - 3)].rsplit(" ", 1)[0].rstrip(",;:- ")
    return f"{cut}..." if cut else s[: max(1, limit - 3)] + "..."


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for it in items:
        s = str(it or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _build_step_a_prompt(draft_compact_json: str) -> str:
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    return (
        f"You are an independent fact-checker verifying a documentary draft on {today}.\n"
        "Use live web search to independently verify facts. Do NOT output JSON schema blocks; reply in concise bullet findings.\n"
        "Verify ALL 4 checks:\n"
        "1. Every headline statistic, figure, and publish date (flag outdated or inaccurate numbers + give verified live number & source).\n"
        "2. Identify counter-evidence, caveats, incentives, or opposing primary data strictly relevant to THIS dossier's topic and entities ONLY. Never introduce unrelated industries or events.\n"
        "3. Any weak/unverified/social/video domains that should be stripped (youtube.com, dev.to, linkedin.com, github.io, medium.com, plainenglish.io, substack.com).\n"
        "4. Historical (prior-year) baseline data mislabeled as current-year breaking news.\n\n"
        f"DRAFT:\n{draft_compact_json}"
    )[:MAX_STEP_A_CHARS]


def _call_groq_step_a(
    draft_compact_json: str,
    groq_api_key: str,
    *,
    http_post: Callable[..., Any] | None = None,
    timeout: int = 45,
    retry_delay: float = 0.8,
    diagnostics: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Step A (Groq): gpt-oss-120b (1 retry on 5xx/429) -> gpt-oss-20b, browser_search, reasoning_effort='low', NO response_format."""
    post_fn = http_post or requests.post
    prompt = _build_step_a_prompt(draft_compact_json)
    headers = {"Authorization": f"Bearer {groq_api_key}", "Content-Type": "application/json"}
    errors: list[str] = []

    for model in STEP_A_MODELS:
        max_attempts = 2 if model == "openai/gpt-oss-120b" else 1
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [{"type": "browser_search"}],
            "tool_choice": "required",
            "reasoning_effort": "low",
            "temperature": 0.2,
            "max_completion_tokens": 1200,
        }
        for attempt in range(max_attempts):
            try:
                resp = post_fn(GROQ_CHAT_URL, headers=headers, json=body, timeout=timeout)
                status = int(getattr(resp, "status_code", 0) or 0)
                if getattr(resp, "ok", False):
                    data = resp.json()
                    text = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "").strip()
                    if text:
                        if diagnostics is not None:
                            diagnostics.append({"model": model, "status": status, "attempt": attempt + 1, "reason": "ok"})
                        return text, model
                    err_msg = f"{model}: empty content (HTTP {status})"
                    errors.append(err_msg)
                    if diagnostics is not None:
                        diagnostics.append({"model": model, "status": status, "attempt": attempt + 1, "reason": "empty_content"})
                    print(f"Groq Step A empty response: {err_msg}")
                    break

                safe_body = _sanitize_error_body(getattr(resp, "text", ""), limit=140)
                err_msg = f"{model}: HTTP {status}" + (f" ({safe_body})" if safe_body else "")
                errors.append(err_msg)
                if diagnostics is not None:
                    diagnostics.append({"model": model, "status": status, "attempt": attempt + 1, "reason": safe_body or f"HTTP {status}"})
                print(f"Groq Step A error [attempt {attempt + 1}/{max_attempts}]: {err_msg}")
                if status in (429, 500, 502, 503, 504) and attempt + 1 < max_attempts:
                    if retry_delay > 0:
                        time.sleep(retry_delay)
                    continue
                break
            except Exception as exc:
                err_msg = f"{model}: {exc.__class__.__name__}"
                errors.append(err_msg)
                if diagnostics is not None:
                    diagnostics.append({"model": model, "status": "EXC", "attempt": attempt + 1, "reason": exc.__class__.__name__})
                print(f"Groq Step A exception [attempt {attempt + 1}/{max_attempts}]: {err_msg}")
                if attempt + 1 < max_attempts:
                    if retry_delay > 0:
                        time.sleep(retry_delay)
                    continue
                break
    raise RuntimeError(f"Groq Step A live search unavailable ({' | '.join(errors[-3:]) or 'no response'})")


def _sign_worker_body(token: str, raw_body: str) -> str:
    """Match worker.js `deriveSecret` & deep_research.py `sign_payload` (base64url HMAC-SHA256 without padding)."""
    digest = hmac.new(
        token.strip().encode("utf-8"),
        f"video-engine:research-step:{raw_body}".encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _call_gemini_grounding_step_a(
    draft_compact_json: str,
    *,
    gemini_api_key: str = "",
    worker_origin: str = "",
    worker_token: str = "",
    http_post: Callable[..., Any] | None = None,
    timeout: int = 45,
) -> tuple[str, str]:
    """Fallback 2A: Gemini Google Search Grounding (`tools=[{"google_search": {}}]`, plain text, zero extra keys)."""
    post_fn = http_post or requests.post
    prompt = _build_step_a_prompt(draft_compact_json)
    gkey = (gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    errors: list[str] = []

    if gkey:
        for model in GEMINI_GROUNDING_MODELS:
            endpoint = f"{GEMINI_REST_BASE}/{model}:generateContent"
            body = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "tools": [{"google_search": {}}],
                "generationConfig": {
                    "temperature": 0.2,
                    "maxOutputTokens": 1200,
                },
            }
            try:
                resp = post_fn(
                    endpoint,
                    headers={"Content-Type": "application/json", "x-goog-api-key": gkey},
                    json=body,
                    timeout=timeout,
                )
                if not getattr(resp, "ok", False):
                    safe_body = _sanitize_error_body(getattr(resp, "text", ""))
                    errors.append(f"{model}: HTTP {getattr(resp, 'status_code', 0)} ({safe_body})")
                    continue
                data = resp.json()
                parts = ((((data.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or [])
                text = "\n".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
                if text:
                    return text, f"{model}+google_search"
            except Exception as exc:
                errors.append(f"{model}: {exc.__class__.__name__}")

    if worker_origin and worker_token:
        raw_body = json.dumps(
            {
                "prompt": prompt,
                "mode": "fast",
                "response_json": False,
                "google_search_grounding": True,
                "max_output_tokens": 1200,
            },
            ensure_ascii=False,
        )
        sig = _sign_worker_body(worker_token, raw_body)
        resp = post_fn(
            f"{worker_origin.rstrip('/')}/api/research-step/gemini",
            data=raw_body.encode("utf-8"),
            headers={"Content-Type": "application/json", "x-engine-signature": sig},
            timeout=timeout,
        )
        if not getattr(resp, "ok", False):
            safe_body = _sanitize_error_body(getattr(resp, "text", ""))
            errors.append(f"worker_gemini_grounding: HTTP {getattr(resp, 'status_code', 0)} ({safe_body})")
        else:
            data = resp.json()
            text = str(data.get("text") or "").strip()
            if text:
                return text, f"{data.get('model') or 'gemini'}+google_search"
            errors.append("worker_gemini_grounding: empty text")

    raise RuntimeError(f"Gemini grounding unavailable ({' | '.join(errors[-2:]) or 'unconfigured'})")


def _call_tavily_verify_step_a(
    draft: dict[str, Any],
    *,
    official_domains: set[str] | None = None,
    worker_origin: str = "",
    worker_token: str = "",
    http_post: Callable[..., Any] | None = None,
    timeout: int = 40,
) -> tuple[str, str, int]:
    """Fallback 2B: 1 Tier-1 Tavily verification query ONLY when `tavily_credits_used < 3`."""
    if not (worker_origin and worker_token):
        raise RuntimeError("Tavily fallback unconfigured (missing worker credentials)")
    post_fn = http_post or requests.post
    headline = str((draft.get("editorial") or {}).get("headline") or "").strip()
    entities = " ".join(str(e) for e in ((draft.get("event") or {}).get("entities") or [])[:4])
    yr = dt.datetime.now(dt.timezone.utc).year
    query = re.sub(r"\s+", " ", f"{headline} {entities} {yr} official data report").strip()[:220]
    if not query:
        raise RuntimeError("Tavily fallback skipped (empty query)")

    include_domains: list[str] = []
    seen: set[str] = set()
    for d in list(official_domains or ()) + list(TIER1_FALLBACK_DOMAINS):
        nd = _normalize_domain(d)
        if nd and nd not in seen and not _host_matches_any(nd, WEAK_BLOG_DOMAINS):
            seen.add(nd)
            include_domains.append(nd)
        if len(include_domains) >= 100:
            break

    raw_body = json.dumps(
        {
            "query": query,
            "max_results": 5,
            "search_depth": "basic",
            "topic": "general",
            "include_domains": include_domains,
            "exclude_domains": list(WEAK_BLOG_DOMAINS),
            "include_published_date": True,
            "include_usage": True,
        },
        ensure_ascii=False,
    )
    sig = _sign_worker_body(worker_token, raw_body)
    resp = post_fn(
        f"{worker_origin.rstrip('/')}/api/research-step/tavily-search",
        data=raw_body.encode("utf-8"),
        headers={"Content-Type": "application/json", "x-engine-signature": sig},
        timeout=timeout,
    )
    if not getattr(resp, "ok", False):
        safe_body = _sanitize_error_body(getattr(resp, "text", ""))
        raise RuntimeError(f"Tavily verify HTTP {getattr(resp, 'status_code', 0)} ({safe_body})")
    data = resp.json()
    credits_delta = int(data.get("usage_credits") or 1)
    results = [r for r in (data.get("results") or []) if isinstance(r, dict) and r.get("url")]
    if not results:
        raise RuntimeError("Tavily verify returned 0 Tier-1 results")
    lines = ["LIVE TIER-1 TAVILY VERIFICATION RESULTS:"]
    for r in results[:5]:
        lines.append(
            f"- [{r.get('publisher') or _host_from_url(str(r.get('url')))}] "
            f"({r.get('published_date') or 'Date unverified'}): "
            f"{str(r.get('title') or '')[:120]} — {str(r.get('excerpt') or '')[:260]} ({str(r.get('url'))[:140]})"
        )
    return "\n".join(lines), "tavily_tier1_verify", credits_delta


def _run_step_a_live_verification(
    draft: dict[str, Any],
    compact: str,
    *,
    groq_api_key: str,
    gemini_api_key: str = "",
    worker_origin: str = "",
    worker_token: str = "",
    official_domains: set[str] | None = None,
    tavily_credits_used: int = 0,
    http_post: Callable[..., Any] | None = None,
    retry_delay: float = 0.8,
    diagnostics: list[dict[str, Any]] | None = None,
) -> tuple[str, str, bool, int]:
    """Run resilient Step A chain: Groq 120b (retry) -> Groq 20b -> Gemini Grounding -> Tavily (<3 cr)."""
    errors: list[str] = []
    diag = diagnostics if diagnostics is not None else []
    if groq_api_key:
        try:
            text, model = _call_groq_step_a(
                compact, groq_api_key, http_post=http_post, retry_delay=retry_delay, diagnostics=diag,
            )
            return text, model, True, tavily_credits_used
        except Exception as exc:
            errors.append(str(exc))
            print(f"Step A Groq chain exhausted: {exc}")
    else:
        errors.append("GROQ_API_KEY unset")
        diag.append({"model": "groq", "status": "SKIP", "attempt": 0, "reason": "GROQ_API_KEY unset"})

    # Fallback 2A: Gemini Google Search Grounding (0 extra keys)
    if gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip() or (worker_origin and worker_token):
        try:
            text, model = _call_gemini_grounding_step_a(
                compact,
                gemini_api_key=gemini_api_key,
                worker_origin=worker_origin,
                worker_token=worker_token,
                http_post=http_post,
            )
            diag.append({"model": model, "status": 200, "attempt": 1, "reason": "ok"})
            return text, model, True, tavily_credits_used
        except Exception as exc:
            err_s = _clean_word_truncate(str(exc), 160)
            errors.append(err_s)
            diag.append({"model": "gemini_google_search", "status": "FAIL", "attempt": 1, "reason": _sanitize_error_body(err_s, 120)})
            print(f"Step A Gemini grounding fallback skipped: {exc}")

    # Fallback 2B: 1 Tier-1 Tavily verification query ONLY if tavily_credits_used < 3
    if tavily_credits_used < TAVILY_MAX_CREDITS_PER_RUN and worker_origin and worker_token:
        try:
            text, model, credits_delta = _call_tavily_verify_step_a(
                draft,
                official_domains=official_domains,
                worker_origin=worker_origin,
                worker_token=worker_token,
                http_post=http_post,
            )
            new_credits = min(TAVILY_MAX_CREDITS_PER_RUN, tavily_credits_used + credits_delta)
            diag.append({"model": model, "status": 200, "attempt": 1, "reason": "ok"})
            return text, model, True, new_credits
        except Exception as exc:
            err_s = _clean_word_truncate(str(exc), 160)
            errors.append(err_s)
            diag.append({"model": "tavily_tier1_verify", "status": "FAIL", "attempt": 1, "reason": _sanitize_error_body(err_s, 120)})
            print(f"Step A Tavily Tier-1 fallback skipped: {exc}")

    no_live_note = (
        "NO_LIVE_VERIFICATION_AVAILABLE: All live web verification attempts failed "
        f"({'; '.join(errors[-2:])}). Do NOT introduce any new statistics, figures, or claims "
        "absent from the provided DRAFT verified_claims and sources."
    )
    return no_live_note, f"unavailable ({_clean_word_truncate(errors[0] if errors else 'none', 60)})", False, tavily_credits_used


def _call_worker_cf_ai_fallback(
    prompt: str,
    worker_origin: str,
    worker_token: str,
    *,
    http_post: Callable[..., Any] | None = None,
    timeout: int = 60,
) -> tuple[dict[str, Any], str]:
    """Step B Fallback: Cloudflare Worker signed `/api/research-step/ai-patch` (`@cf/openai/gpt-oss-120b`)."""
    post_fn = http_post or requests.post
    raw_body = json.dumps({"prompt": prompt[:14000], "response_json": True}, ensure_ascii=False)
    sig = _sign_worker_body(worker_token, raw_body)
    resp = post_fn(
        f"{worker_origin.rstrip('/')}/api/research-step/ai-patch",
        data=raw_body.encode("utf-8"),
        headers={"Content-Type": "application/json", "x-engine-signature": sig},
        timeout=timeout,
    )
    if not getattr(resp, "ok", False):
        raise RuntimeError(f"Worker env.AI fallback HTTP {resp.status_code}")
    data = resp.json()
    parsed = data.get("parsed")
    if isinstance(parsed, dict) and parsed:
        return parsed, str(data.get("model") or "@cf/openai/gpt-oss-120b")
    return _extract_json_object(str(data.get("text") or "")), str(data.get("model") or "@cf/openai/gpt-oss-120b")


DEADLY_BLACK_BANNED_PLATITUDES = (
    "upskill in ai",
    "stay informed",
    "avoid debt",
    "diversify your portfolio",
    "diversify",
    "focus on value",
    "be proactive",
    "work harder",
    "embrace change",
    "believe in yourself",
    "stay positive",
)

HARD_JARGON_TERMS = (
    "oltp",
    "deterministic",
    "empirical",
    "concurrency",
    "commit-time",
    "multi-writer",
    "race conditions",
    "race condition",
    "topological",
    "invariants",
    "invariant",
    "orchestrators",
    "orchestrator",
    "transactional isolation",
    "subvention",
    "amortization",
)

UNSUPPORTED_CLAIM_MODIFIERS = (
    "without safety locks",
    "without safety",
    "no safety locks",
    "unprotected",
    "without protection",
    "zero security",
    "without security",
    "illegally",
    "secretly stole",
    "guaranteed crash",
    "zero safeguards",
)

MIN_FACTUAL_GATE_SCORE = 8.5
MIN_INSIGHT_DEPTH_SCORE = 8.0
MIN_READABILITY_GATE_SCORE = 8.5

MISMATCHED_STOCK_TERMS = (
    "dinosaur",
    "mannequin",
    "vintage boat",
    "sailboat",
    "cruise ship",
    "random statue",
    "jurassic",
)

BARE_SCENE_INDEX_RE = re.compile(r"^\s*0?\d{1,2}\s+(?:SYS|ARCH|LEVER|DOSSIER|BEAT|SCENE)\s*(?://|/|:)", re.IGNORECASE)
INTERNAL_PDF_LEAK_TERMS = (
    "human approval",
    "tavily",
    "step a:",
    "step b:",
    "gpt-oss",
    "auto-patches",
    "weak blogs",
    "notebooklm",
    "inspector score",
    "insight depth",
)


def evaluate_plain_hinglish_readability(draft: dict[str, Any]) -> dict[str, Any]:
    """Gate 3: 8th-grade Plain-Human Hinglish, jargon firewall & topic-specific debate CTA."""
    scenes = [s for s in (draft.get("video_script") or []) if isinstance(s, dict)]
    script_text = " ".join(str(s.get("spoken_display") or s.get("spoken_text") or "") for s in scenes)
    low_script = script_text.lower()
    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    issues: list[str] = []
    score = 9.5

    jargon_found = [
        j for j in HARD_JARGON_TERMS
        if re.search(rf"\b{re.escape(j)}\b", low_script)
    ]
    if jargon_found:
        score -= min(4.0, 1.2 * len(jargon_found))
        issues.append(f"Unexplained jargon in narration: {', '.join(jargon_found[:6])}.")

    # Flag generic 'OBEY or BUILD' CTA when topic isn't about obedience
    cta_generic = False
    if (not is_book) and script_text and re.search(r"['\"]?OBEY['\"]?\s*(?:ya|or)\s*['\"]?BUILD['\"]?", script_text, re.IGNORECASE):
        ctx_blob = f"{(draft.get('editorial') or {}).get('headline', '')} {(draft.get('editorial') or {}).get('summary', '')}"
        if not re.search(r"\b(obey|obedien|boss|authority|compliance|script)\b", ctx_blob, re.IGNORECASE):
            cta_generic = True
            score -= 1.2
            issues.append("Generic 'OBEY or BUILD' CTA detected; replace with topic-specific 1-word choices.")

    # Check sentence burstiness / overlong clauses
    long_clauses = 0
    for s in scenes:
        for sent in re.split(r"(?<=[.!?])\s+", str(s.get("spoken_display") or "")):
            if len(sent.split()) > 24:
                long_clauses += 1
    if long_clauses:
        score -= min(1.5, 0.5 * long_clauses)
        issues.append(f"{long_clauses} overly dense sentence(s) (>24 words) — tighten for spoken Reels readability.")

    score = round(max(1.0, min(10.0, score)), 1)
    return {
        "readability_score": score,
        "ok": score >= MIN_READABILITY_GATE_SCORE and not jargon_found and not cta_generic,
        "jargon_found": jargon_found,
        "cta_generic_obey_build": cta_generic,
        "long_clauses": long_clauses,
        "issues": issues,
    }


def evaluate_visual_and_leak_hygiene(draft: dict[str, Any]) -> dict[str, Any]:
    """Gate 4: Faceless visual relevance, bare scene-number ban, cover_spec completeness & PDF leak guard."""
    issues: list[str] = []
    niche = str(draft.get("niche") or "").lower()
    is_modern_topic = niche in ("automation_edge", "capital_code")
    for idx, sc in enumerate(draft.get("video_script") or [], start=1):
        if not isinstance(sc, dict):
            continue
        vq = str(sc.get("visual_query") or "").lower()
        if is_modern_topic:
            bad_stock = [t for t in MISMATCHED_STOCK_TERMS if t in vq]
            if bad_stock:
                issues.append(f"Scene {idx}: mismatched stock visual term(s) {bad_stock} for modern {niche} topic.")
        for field in ("metric_badge", "on_screen_text"):
            val = str(sc.get(field) or "")
            if val and BARE_SCENE_INDEX_RE.search(val):
                issues.append(f"Scene {idx}: bare scene-index hero '{val[:32]}' banned in {field}.")

    cs = draft.get("cover_spec") or {}
    if isinstance(cs, dict) and cs:
        req_keys = ("focal_subject", "hook_headline", "layout_archetype", "camera_angle", "lighting_mood", "flux_prompt")
        missing = [k for k in req_keys if not str(cs.get(k) or "").strip()]
        if missing:
            issues.append(f"cover_spec missing required field(s): {', '.join(missing)}.")
        if cs.get("hook_headline") and BARE_SCENE_INDEX_RE.search(str(cs["hook_headline"])):
            issues.append(f"cover_spec.hook_headline contains banned scene index: '{cs['hook_headline']}'.")

    # Scan public brief metadata fields for accidental internal/AI pipeline telemetry leaks
    pub_fields = " ".join([
        str((draft.get("editorial") or {}).get("summary") or ""),
        str(draft.get("hidden_plumbing") or ""),
        str(draft.get("cold_asymmetric_lever") or ""),
        str((draft.get("tactical_teaching") or {}).get("rule") or ""),
    ]).lower()
    leaks = [t for t in INTERNAL_PDF_LEAK_TERMS if t in pub_fields]
    if leaks:
        issues.append(f"Internal pipeline metadata term(s) leaked into public dossier field(s): {', '.join(leaks)}.")

    return {
        "visual_hygiene_pass": len(issues) == 0,
        "ok": len(issues) == 0,
        "issues": issues,
    }


HOOK_OVERSTATEMENT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("deleted", ("delete", "deleted", "deletion", "removed", "purged")),
    ("delete kiya", ("delete", "deleted", "deletion", "removed", "purged")),
    ("quietly removed", ("removed", "quietly removed", "pulled", "withdrew", "dropped", "discontinued")),
    ("banned", ("ban", "banned", "prohibited", "barred", "restricted")),
    ("band kar diya", ("ban", "banned", "prohibited", "shut down", "discontinued", "halted")),
    ("changed forever", ("changed forever", "permanent", "irreversible", "structural shift")),
    ("sab badal gaya", ("changed forever", "permanent", "irreversible", "overhaul")),
    ("usi din se sab badal gaya", ("changed forever", "permanent", "irreversible")),
    ("crashed", ("crash", "crashed", "plunge", "plunged", "collapsed", "slumped", "dropped")),
    ("secretly wiped", ("wiped", "erased", "deleted", "purged")),
)


def validate_hook_receipt_grounding(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Gate 1 'No Receipt, No Hook' validator: reject dramatic hook assertions absent from primary excerpts."""
    scenes = [s for s in (draft.get("video_script") or []) if isinstance(s, dict)]
    hook_text = str((scenes[0] if scenes else {}).get("spoken_display") or (scenes[0] if scenes else {}).get("spoken_text") or "").strip()
    if not hook_text:
        return {"ok": True, "hook_text": "", "ungrounded_claims": [], "tightened_hook": ""}
    source_blob = " ".join(
        f"{s.get('title', '')} {s.get('excerpt', '')} {s.get('deep_excerpt', '')}"
        for s in (sources or [])
        if isinstance(s, dict)
    ).lower()
    low_hook = hook_text.lower()
    ungrounded: list[str] = []
    for phrase, evidence_terms in HOOK_OVERSTATEMENT_RULES:
        if phrase in low_hook:
            if not any(term in source_blob for term in evidence_terms):
                ungrounded.append(
                    f"Hook asserts '{phrase}' without matching receipt token ({'/'.join(evidence_terms[:3])}) in primary excerpts."
                )
    tightened = hook_text
    if ungrounded:
        for phrase, _ in HOOK_OVERSTATEMENT_RULES:
            if phrase in tightened.lower():
                tightened = re.sub(re.escape(phrase), "altered", tightened, flags=re.IGNORECASE)
        tightened = tightened.strip()
    return {
        "ok": len(ungrounded) == 0,
        "hook_text": hook_text,
        "ungrounded_claims": ungrounded,
        "tightened_hook": tightened if ungrounded else "",
    }


def evaluate_claim_source_binding(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
) -> list[str]:
    """Gate 1 helper: verify mapped quantitative claims bind to real URLs inside sources (never silent sources[0])."""
    src_urls = {str(s.get("url") or "").strip().rstrip("/") for s in (sources or []) if str(s.get("url") or "").strip()}
    mappings = (draft.get("verification") or {}).get("verified_claim_sources") or []
    flags: list[str] = []
    for m in mappings:
        if not isinstance(m, dict):
            continue
        u = str(m.get("url") or m.get("source_url") or "").strip().rstrip("/")
        if not u:
            flags.append(f"Claim missing bound URL: '{str(m.get('claim') or '')[:60]}'")
        elif src_urls and u not in src_urls:
            flags.append(f"Claim URL not in verified sources: {u[:80]}")
    return flags


def evaluate_insight_depth(draft: dict[str, Any]) -> dict[str, Any]:
    """Score 3rd-order 'Deadly Black' insight depth (1-10) and flag surface cliches/platitudes/jargon."""
    script_text = " ".join(
        str(s.get("spoken_display") or s.get("spoken_text") or "")
        for s in (draft.get("video_script") or [])
        if isinstance(s, dict)
    )
    lever_text = " ".join([
        str(draft.get("cold_asymmetric_lever") or ""),
        str(draft.get("execution_move_24h") or ""),
        str((draft.get("tactical_teaching") or {}).get("rule") or ""),
    ])
    combined_low = f"{script_text} {lever_text}".lower()
    issues: list[str] = []
    score = 8.8

    has_surface = bool(str(draft.get("surface_cliche") or "").strip())
    has_plumbing = bool(str(draft.get("hidden_plumbing") or "").strip())
    has_payer = bool(str(draft.get("silent_beneficiary_and_payer") or "").strip())
    has_lever = bool(str(draft.get("cold_asymmetric_lever") or "").strip())

    if not has_surface:
        score -= 0.7
        issues.append("Missing surface_cliche ban anchor (1st-order headline not separated).")
    if not has_plumbing:
        score -= 1.4
        issues.append("Missing hidden_plumbing (2nd/3rd-order mechanism under the surface).")
    elif len(str(draft.get("hidden_plumbing")).split()) < 6:
        score -= 0.7
        issues.append("hidden_plumbing is too thin; specify exact institutional/contractual mechanism.")
    if not has_payer:
        score -= 1.0
        issues.append("Missing silent_beneficiary_and_payer contrast.")
    if not has_lever:
        score -= 1.0
        issues.append("Missing cold_asymmetric_lever (concrete non-obvious move).")

    platitudes_found = [
        p for p in DEADLY_BLACK_BANNED_PLATITUDES
        if re.search(rf"\b{re.escape(p)}\b", combined_low)
    ]
    if platitudes_found:
        score -= min(2.5, 1.0 + 0.5 * (len(platitudes_found) - 1))
        issues.append(f"Generic platitude(s) detected: {', '.join(platitudes_found[:4])}.")

    jargon_found = [
        j for j in HARD_JARGON_TERMS
        if re.search(rf"\b{re.escape(j)}\b", script_text.lower())
    ]
    if jargon_found:
        score -= min(1.8, 0.5 * len(jargon_found))
        issues.append(f"Unexplained technical jargon in narration: {', '.join(jargon_found[:5])}.")

    # Flag lazy reused CTA phrasing when topic isn't about obedience
    if script_text and re.search(r"['\"]?OBEY['\"]?\s*(?:ya|or)\s*['\"]?BUILD['\"]?", script_text, re.IGNORECASE):
        if not re.search(r"\b(obey|obedien|boss|authority|compliance|script)\b", f"{draft.get('editorial', {}).get('headline', '')} {draft.get('editorial', {}).get('summary', '')}", re.IGNORECASE):
            score -= 0.5
            issues.append("Generic 'OBEY or BUILD' CTA detected; replace with topic-specific 1-word choices.")

    score = round(max(1.0, min(10.0, score)), 1)
    return {
        "insight_depth_score": score,
        "ok": score >= MIN_INSIGHT_DEPTH_SCORE,
        "has_surface_cliche_ban": has_surface,
        "has_hidden_plumbing": has_plumbing,
        "has_beneficiary_payer": has_payer,
        "has_cold_lever": has_lever,
        "platitudes_found": platitudes_found,
        "jargon_found": jargon_found,
        "issues": issues,
    }


def check_quote_claim_faithfulness(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
) -> list[str]:
    """Flag spoken lines that attach unsupported negative accusations onto verified source numbers/quotes."""
    source_blob = " ".join(
        f"{s.get('title', '')} {s.get('excerpt', '')} {s.get('deep_excerpt', '')}"
        for s in (sources or [])
        if isinstance(s, dict)
    ).lower()
    if not source_blob.strip():
        return []
    flags: list[str] = []
    for sc in (draft.get("video_script") or []):
        if not isinstance(sc, dict):
            continue
        spoken = str(sc.get("spoken_display") or sc.get("spoken_text") or "")
        low_s = spoken.lower()
        has_num = bool(re.search(r"\d", spoken))
        if not has_num:
            continue
        for mod in UNSUPPORTED_CLAIM_MODIFIERS:
            if mod in low_s and mod not in source_blob:
                flags.append(
                    f"Scene {sc.get('scene', '?')}: unsupported claim modifier '{mod}' attached near a cited figure (absent from source excerpts)."
                )
    return flags


def _call_step_b_patcher(
    draft_compact_json: str,
    live_findings: str,
    groq_api_key: str,
    *,
    live_verified: bool = True,
    worker_origin: str = "",
    worker_token: str = "",
    http_post: Callable[..., Any] | None = None,
    timeout: int = 45,
) -> tuple[dict[str, Any], str]:
    """Step B: JSON mode, NO browser_search. Groq qwen/qwen3.8-27b -> openai/gpt-oss-120b -> CF env.AI."""
    post_fn = http_post or requests.post
    grounding_lock = ""
    if not live_verified:
        grounding_lock = (
            "\nCRITICAL ZERO-HALLUCINATION HARD LOCK (MANDATORY):\n"
            "- Live web verification returned NO results.\n"
            "- You MUST NOT invent, estimate, or introduce ANY new statistic, number, percentage, currency amount, or headline figure absent from DRAFT verified_claims and sources.\n"
            "- You may ONLY tighten wording, list weak/social/video domains in `weak_domains_to_strip`, flag unverified claims in `flagged_issues`, and leave `headline_patch` EMPTY unless tightening wording with zero new numbers.\n"
            "- Score MUST be <= 6.9 and verdict MUST be 'NEEDS_REVIEW' because live verification did not succeed.\n"
        )
    prompt = (
        "You are a senior fact-check patcher. Convert the LIVE VERIFICATION FINDINGS below into STRICT JSON ONLY.\n"
        "Strictly evaluate ONLY THIS dossier's topic and entities — NEVER introduce unrelated industries or events.\n"
        "Return exact keys:\n"
        "{\n"
        '  "score": 8.8,\n'
        '  "insight_depth_score": 8.6,\n'
        '  "verdict": "PASS|VERIFIED|PATCHED|NEEDS_REVIEW",\n'
        '  "verified_claims_count": 3,\n'
        '  "flagged_issues": ["short topic-specific issue"],\n'
        '  "weak_domains_to_strip": ["domain.com"],\n'
        '  "counter_evidence_note": "1-2 crisp sentences strictly about this topic",\n'
        '  "hidden_plumbing_patch": "",\n'
        '  "silent_beneficiary_and_payer_patch": "",\n'
        '  "cold_asymmetric_lever_patch": "",\n'
        '  "headline_patch": "",\n'
        '  "scene_patches": [{"scene": 1, "spoken_display": "plain Hinglish replacement (<=14 words/clause, zero jargon)", "reason": ""}],\n'
        '  "pinned_comment_patch": "Full 1-sentence debate question ending with two topic-specific 1-word choices?",\n'
        '  "summary_verdict": "1 crisp complete sentence"\n'
        "}\n"
        "RULES:\n"
        "- Evaluate against POST-CLEAN sources (weak blogs already stripped pre-Pass-1 must NOT be double-penalized).\n"
        "- Keep spoken_display patches in cold, sharp plain Hinglish (6-14 words/clause, zero unexplained jargon).\n"
        "- Never include banned phrases like 'Follow me', 'Like and subscribe', or 'Share karo'.\n"
        "- `pinned_comment_patch` must be a FULL 1-sentence question ending with the two 1-word options (never 1 word!).\n"
        f"{grounding_lock}\n"
        f"LIVE FINDINGS:\n{live_findings[:5500]}\n\n"
        f"DRAFT:\n{draft_compact_json[:7000]}"
    )

    if groq_api_key:
        headers = {"Authorization": f"Bearer {groq_api_key}", "Content-Type": "application/json"}
        for model in STEP_B_MODELS:
            body = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
                "max_completion_tokens": STEP_B_MAX_TOKENS,
            }
            try:
                resp = post_fn(GROQ_CHAT_URL, headers=headers, json=body, timeout=timeout)
                status = int(getattr(resp, "status_code", 0) or 0)
                if status == 429 or not getattr(resp, "ok", False):
                    safe_body = _sanitize_error_body(getattr(resp, "text", ""))
                    print(f"Groq Step B error [{model}]: HTTP {status} ({safe_body})")
                    continue
                data = resp.json()
                content = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
                parsed = _extract_json_object(content)
                if parsed:
                    return parsed, model
            except Exception as exc:
                print(f"Groq Step B exception [{model}]: {exc.__class__.__name__}")
                continue

    if worker_origin and worker_token:
        return _call_worker_cf_ai_fallback(prompt, worker_origin, worker_token, http_post=post_fn, timeout=timeout)
    return {}, "deterministic_only"


_NUM_TOKEN_RE = re.compile(
    r"(?:₹|rs\.?|inr|\$|usd|€|eur|£)?\s*(\d+(?:,\d{2,3})*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lks?|lk|bn|billion|mn|million|m|k|%|x|gw|mw|bps)?\b",
    flags=re.IGNORECASE,
)


def _extract_stat_tokens(text: str) -> set[tuple[str, str]]:
    """Return canonical (numeric_value_str, unit_class) tokens for hallucination checks."""
    out: set[tuple[str, str]] = set()
    for m in _NUM_TOKEN_RE.finditer(str(text or "")):
        raw_full = m.group(0).strip().lower()
        num_s = m.group(1).replace(",", "")
        suf = (m.group(2) or "").lower()
        try:
            val = float(num_s)
        except ValueError:
            continue
        has_currency = any(sym in raw_full for sym in ("₹", "rs", "inr", "$", "usd", "€", "eur", "£"))
        if not suf and not has_currency:
            if num_s in _SAFE_SMALL_NUMS or num_s in _SAFE_CONTEXT_YEARS:
                continue
        if suf == "k":
            out.add((str(int(round(val * 1000))) if (val * 1000).is_integer() else f"{val * 1000:.2f}", "count"))
            continue
        if suf in ("mn", "million", "m"):
            out.add((str(int(round(val * 1_000_000))) if (val * 1_000_000).is_integer() else f"{val * 1_000_000:.2f}", "count"))
            continue
        if suf in ("bn", "billion"):
            out.add((str(int(round(val * 1_000_000_000))) if (val * 1_000_000_000).is_integer() else f"{val * 1_000_000_000:.2f}", "count"))
            continue
        if suf in ("crore", "crores", "cr"):
            out.add((f"{val:g}", "crore"))
            continue
        if suf in ("lakh", "lakhs", "lk", "lks"):
            out.add((f"{val:g}", "lakh"))
            continue
        unit = suf if suf in ("%", "x", "gw", "mw", "bps") else ("currency" if has_currency else "count")
        norm_val = str(int(val)) if val.is_integer() else f"{val:g}"
        out.add((norm_val, unit))
    return out


def _find_ungrounded_numbers(candidate: str, allowed_corpus: str) -> list[str]:
    cand_tokens = _extract_stat_tokens(candidate)
    if not cand_tokens:
        return []
    allowed_tokens = _extract_stat_tokens(allowed_corpus)
    allowed_raw_vals = {v for v, _ in allowed_tokens}
    bad: list[str] = []
    for val, unit in sorted(cand_tokens):
        if (val, unit) in allowed_tokens:
            continue
        if unit == "count" and val in allowed_raw_vals:
            continue
        suffix = {"%": "%", "x": "x", "crore": " cr", "lakh": " lakh", "gw": " GW", "mw": " MW", "bps": " bps"}.get(unit, "")
        bad.append(f"{val}{suffix}")
    return bad


def _build_verified_corpus_text(draft: dict[str, Any], sources: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for c in ((draft.get("verification") or {}).get("verified_claims") or []):
        parts.append(str(c))
    for s in (sources or []):
        parts.append(str(s.get("title") or ""))
        parts.append(str(s.get("excerpt") or ""))
        parts.append(str(s.get("deep_excerpt") or ""))
        parts.append(str(s.get("published_date") or ""))
    return "\n".join(parts)


def sync_prune_excerpts_and_cutouts(
    draft: dict[str, Any],
    orig_sources: list[dict[str, Any]],
    clean_sources: list[dict[str, Any]],
    *,
    stripped_hosts: set[str] | None = None,
    stripped_urls: set[str] | None = None,
    official_domains: set[str] | None = None,
) -> list[str]:
    """Ensure NO stripped, weak, video, or social URL survives in `verified_excerpts` or `article_cutout`."""
    notes: list[str] = []
    bad_hosts = set(stripped_hosts or ())
    bad_urls = set(stripped_urls or ())
    orig_urls = {_canonical_url(str(s.get("url") or "")) for s in (orig_sources or []) if _canonical_url(str(s.get("url") or ""))}
    clean_url_to_id: dict[str, str] = {}
    for s in clean_sources:
        cu = _canonical_url(str(s.get("url") or ""))
        if cu and not _is_non_article_domain(cu) and not _is_weak_domain(str(s.get("url") or ""), official_domains=official_domains):
            clean_url_to_id[cu] = str(s.get("source_id") or "")

    def _is_disallowed(url: str, publisher: str = "") -> tuple[bool, str]:
        host = _host_from_url(url) or _host_from_url(publisher)
        canon = _canonical_url(url)
        if not host:
            return False, ""
        if _is_non_article_domain(host):
            return True, host
        if _is_weak_domain(f"https://{host}", official_domains=official_domains):
            return True, host
        if _is_protected_official_domain(host, official_domains):
            return False, ""
        if canon and canon in bad_urls:
            return True, host
        if host in bad_hosts:
            return True, host
        if canon and canon in orig_urls and canon not in clean_url_to_id:
            return True, host
        return False, ""

    # 1. Sync-prune `draft["verified_excerpts"]` if present
    if isinstance(draft.get("verified_excerpts"), list):
        kept_excerpts: list[dict[str, Any]] = []
        for ex in draft["verified_excerpts"]:
            if not isinstance(ex, dict):
                continue
            eu = str(ex.get("url") or "")
            ep = str(ex.get("publisher") or "")
            drop, why_host = _is_disallowed(eu, ep)
            if drop:
                notes.append(f"Pruned non-article/weak excerpt: {why_host}")
                continue
            kept_excerpts.append(ex)
        draft["verified_excerpts"] = kept_excerpts

    # 2. Sync-prune `video_script[*].article_cutout` and remap surviving `source_id`
    for sc in (draft.get("video_script") or []):
        cut = sc.get("article_cutout")
        if not isinstance(cut, dict) or not cut.get("show"):
            continue
        cu_raw = str(cut.get("url") or "")
        cp_raw = str(cut.get("publisher") or "")
        drop, why_host = _is_disallowed(cu_raw, cp_raw)
        if drop:
            sc["article_cutout"] = {"show": False}
            notes.append(f"Pruned Scene {sc.get('scene', '?')} cutout ({why_host})")
            continue
        cu_canon = _canonical_url(cu_raw)
        if cu_canon and cu_canon in clean_url_to_id:
            cut["source_id"] = clean_url_to_id[cu_canon]
        elif not cu_raw and str(cut.get("source_id") or "") not in set(clean_url_to_id.values()):
            sc["article_cutout"] = {"show": False}
            notes.append(f"Pruned Scene {sc.get('scene', '?')} orphaned cutout")

    return notes


def ensure_amplified_dossier_fields(
    draft: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    *,
    audit: dict[str, Any] | None = None,
    flow: dict[str, Any] | None = None,
) -> list[str]:
    """Guarantee Reel dossiers NEVER ship empty amplified fields (zero fabricated stats)."""
    if str(draft.get("content_kind") or "").lower() == "book_chapter":
        return []
    filled: list[str] = []
    audit = audit if isinstance(audit, dict) else {}
    flow = flow if isinstance(flow, dict) else {}
    ed = draft.setdefault("editorial", {})
    ver = draft.setdefault("verification", {})
    srcs = list(sources or [])

    headline = str(ed.get("headline") or "").strip()
    summary = str(ed.get("summary") or "").strip()
    why_it_matters = str(ed.get("why_it_matters") or "").strip()
    future_outlook = str(ed.get("future_outlook") or "").strip()
    claims = [str(c).strip() for c in (ver.get("verified_claims") or []) if str(c).strip()]
    contras = [str(c).strip() for c in (ver.get("contradictions") or []) if str(c).strip()]
    chain = [str(c).strip() for c in (draft.get("cross_domain_chain") or audit.get("chain_of_consequence") or flow.get("cross_domain_chain") or []) if str(c).strip()]
    if chain and not draft.get("cross_domain_chain"):
        draft["cross_domain_chain"] = chain

    # Carry forward Pass 2 / Pass 1 fields if omitted by Pass 3
    for key in ("narrative_trap", "signal", "untangled_reality", "execution_move_24h", "viewer_takeaway_6_12m"):
        if not str(draft.get(key) or "").strip() and str(flow.get(key) or "").strip():
            draft[key] = str(flow[key]).strip()
            filled.append(f"Carried {key} from Pass 2")
    if (not isinstance(draft.get("tactical_teaching"), dict) or not draft["tactical_teaching"].get("name")) and isinstance(flow.get("tactical_teaching"), dict) and flow["tactical_teaching"].get("name"):
        draft["tactical_teaching"] = flow["tactical_teaching"]
        filled.append("Carried tactical_teaching from Pass 2")
    if not (draft.get("comparison_rows") or []) and isinstance(flow.get("comparison_rows"), list) and flow["comparison_rows"]:
        draft["comparison_rows"] = flow["comparison_rows"]
        filled.append("Carried comparison_rows from Pass 2")

    # Backfill narrative_trap
    if not str(draft.get("narrative_trap") or "").strip():
        if contras:
            draft["narrative_trap"] = f"Surface headline assumes a one-sided story, ignoring: {contras[0][:200]}"
        elif headline:
            draft["narrative_trap"] = f"Reading '{headline[:90]}' as a simple boom-or-bust headline instead of checking underlying constraints."
        else:
            draft["narrative_trap"] = "Treating surface commentary as structural change without checking primary source data."
        filled.append("Backfilled narrative_trap")

    # Backfill signal
    if not str(draft.get("signal") or "").strip():
        draft["signal"] = (claims[0][:260] if claims else (summary[:260] or headline[:180] or "Monitor verified primary filings for structural shifts."))
        filled.append("Backfilled signal")

    # Backfill untangled_reality
    if not str(draft.get("untangled_reality") or "").strip():
        if why_it_matters:
            draft["untangled_reality"] = why_it_matters[:380]
        elif len(chain) >= 2:
            draft["untangled_reality"] = " -> ".join(c[:95] for c in chain[:4])[:380]
        elif claims:
            draft["untangled_reality"] = " ".join(claims[:2])[:380]
        else:
            draft["untangled_reality"] = summary[:380] or "Reconcile primary data against real-world execution constraints."
        filled.append("Backfilled untangled_reality")

    # Backfill execution_move_24h
    if not str(draft.get("execution_move_24h") or "").strip():
        tact = draft.get("tactical_teaching")
        if isinstance(tact, dict) and str(tact.get("rule") or "").strip():
            draft["execution_move_24h"] = f"Apply today: {str(tact['rule']).strip()[:220]}"
        elif draft.get("viewer_takeaway_6_12m"):
            draft["execution_move_24h"] = f"Audit your exposure against this shift: {str(draft['viewer_takeaway_6_12m'])[:200]}"
        else:
            src_hint = f" ({srcs[0].get('publisher')})" if srcs and srcs[0].get("publisher") else ""
            draft["execution_move_24h"] = f"Review one primary source{src_hint} and write a 1-line check on how this shift affects your next 90-day decision."
        filled.append("Backfilled execution_move_24h")

    # Backfill viewer_takeaway_6_12m
    if not str(draft.get("viewer_takeaway_6_12m") or "").strip():
        if why_it_matters and future_outlook:
            draft["viewer_takeaway_6_12m"] = f"{why_it_matters[:200].rstrip('.')}. Next 6-12m: {future_outlook[:180]}"
        elif why_it_matters:
            draft["viewer_takeaway_6_12m"] = why_it_matters[:360]
        elif future_outlook:
            draft["viewer_takeaway_6_12m"] = future_outlook[:360]
        else:
            draft["viewer_takeaway_6_12m"] = (
                f"Over the next 6-12 months, track verified updates around '{headline[:70] or 'this shift'}' "
                "and prioritize skills or allocations resilient to the constraints noted above."
            )
        filled.append("Backfilled viewer_takeaway_6_12m")

    # Normalize & backfill comparison_rows (minimum 2 structured rows, target 2-3)
    norm_rows: list[dict[str, str]] = []
    for row in (draft.get("comparison_rows") or [])[:6]:
        if not isinstance(row, dict):
            continue
        metric = str(row.get("metric") or row.get("dimension") or "").strip()
        base = str(row.get("baseline_or_old") or row.get("baseline_2023_2025") or row.get("baseline") or "").strip()
        curr = str(row.get("current_2026") or row.get("current") or "").strip()
        delta = str(row.get("delta_or_takeaway") or row.get("india_angle") or row.get("india") or "").strip()
        glob = str(row.get("global_angle") or row.get("global") or "Global benchmark").strip()
        if not (metric or base or curr):
            continue
        norm_rows.append({
            "metric": metric or "Key Indicator",
            "baseline_or_old": base or "Prior baseline (see verified ledger)",
            "current_2026": curr or "Latest verified reading",
            "delta_or_takeaway": delta or "See reconciled reality",
            "dimension": metric or "Key Indicator",
            "baseline_2023_2025": base or "Prior baseline (see verified ledger)",
            "india_angle": delta or "India lens",
            "global_angle": glob,
        })

    def _add_row(metric: str, base: str, curr: str, delta: str, glob: str = "Global benchmark") -> None:
        if any(r["metric"].lower() == metric.lower() for r in norm_rows):
            return
        norm_rows.append({
            "metric": metric[:80],
            "baseline_or_old": base[:140],
            "current_2026": curr[:140],
            "delta_or_takeaway": delta[:160],
            "dimension": metric[:80],
            "baseline_2023_2025": base[:140],
            "india_angle": delta[:160],
            "global_angle": glob[:120],
        })

    if len(norm_rows) < 2:
        for i, claim in enumerate(claims[:3], start=1):
            label = f"Verified Signal {i}"
            base = "2023-2025 baseline / pre-shift norm"
            takeaway = (contras[0][:140] if (i == 1 and contras) else str(draft["viewer_takeaway_6_12m"])[:140])
            _add_row(label, base, claim[:140], takeaway)
            if len(norm_rows) >= 3:
                break

    if len(norm_rows) < 2 and srcs:
        top_src = srcs[0]
        src_date = str(top_src.get("published_date") or "Date unverified")
        _add_row(
            "Primary Source Check",
            "Pre-announcement baseline",
            f"{top_src.get('publisher') or 'Source'} ({src_date}): {str(top_src.get('title') or '')[:90]}",
            "Verify against independent counter-evidence",
        )

    if len(norm_rows) < 2:
        _add_row(
            "Core Mechanism Shift",
            chain[0][:120] if chain else "Conventional prior baseline",
            chain[-1][:120] if len(chain) >= 2 else (str(draft["signal"])[:120] or "Current structural shift"),
            str(draft["untangled_reality"])[:140],
        )

    if len(norm_rows) < 2:
        _add_row(
            "Risk & Counter-Evidence",
            "Consensus narrative",
            contras[0][:120] if contras else "Caveats noted in verification ledger",
            str(draft["execution_move_24h"])[:140],
        )

    if norm_rows != (draft.get("comparison_rows") or []):
        filled.append(f"Normalized/backfilled {len(norm_rows)} comparison_rows")
    draft["comparison_rows"] = norm_rows[:6]
    return filled


def ensure_cta_and_pinned_comment(draft: dict[str, Any]) -> list[str]:
    """Deterministic v5.4 check: final spoken line says comment 1 word; PINNED COMMENT is a full 1-sentence question."""
    patches: list[str] = []
    scenes = draft.get("video_script") or []
    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    if not scenes:
        return patches

    last_scene = scenes[-1]
    last_spoken = str(last_scene.get("spoken_display") or last_scene.get("spoken_text") or "").strip()
    cta_pair = re.findall(r"['\"]([A-Z]{2,12})['\"]", last_spoken)
    has_comment_instr = bool(
        re.search(
            r"\bcomment\b.*\b(1|ek|one)\s*word\b|\b(1|ek|one)\s*word\b.*\bcomment\b|\bcomment\s+mein\b|\bneeche\s+(?:comment|1\s+word|ek\s+word)",
            last_spoken,
            flags=re.IGNORECASE,
        )
    )
    if not has_comment_instr:
        if len(cta_pair) >= 2:
            addon = f" Neeche comment mein 1 word likho — '{cta_pair[0]}' ya '{cta_pair[1]}'."
        else:
            addon = " Neeche comment mein 1 word likho."
        updated = (last_spoken.rstrip() + addon).strip()
        last_scene["spoken_display"] = updated
        last_scene["spoken_text"] = updated
        patches.append("Appended explicit spoken 'Neeche comment mein 1 word likho.' CTA to final scene.")

    # Full-sentence PINNED COMMENT guard (kills single-word truncation like 'HYGIENE'!)
    meta = draft.setdefault("social_metadata", {})
    raw_pinned = str(meta.get("pinned_comment") or "").strip().strip("\"'")
    p_words = re.findall(r"[A-Za-z0-9']+", raw_pinned)
    if len(p_words) < 6 or "?" not in raw_pinned:
        if len(cta_pair) >= 2:
            a, b = cta_pair[0].upper(), cta_pair[1].upper()
            subj = "this chapter" if is_book else "this shift"
            meta["pinned_comment"] = f"Honest call on {subj}: are you picking '{a}' or '{b}' — and why in 1 line?"
        else:
            hl = str((draft.get("editorial") or {}).get("headline") or "this shift").strip()[:48].rstrip(".,:;!?")
            meta["pinned_comment"] = f"Where do you stand on '{hl}' — drop 1 word and your biggest reason below?"
        patches.append("Rebuilt truncated/single-word PINNED COMMENT into full 1-sentence debate question.")
    return patches


def _apply_inspector_patches(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    patch_obj: dict[str, Any],
    *,
    allowed_user_domains: set[str] | None = None,
    official_domains: set[str] | None = None,
    live_verified: bool = True,
    allowed_fields: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str], int]:
    """Apply grounded patches. When `allowed_fields` is set (Pass 2), ONLY touch fields that failed Pass 1."""
    patches_applied: list[str] = []
    verified_corpus = _build_verified_corpus_text(draft, sources)
    allow_all = allowed_fields is None

    # 1. Strip weak/video/social domains deterministically + anything inspector flagged (EXCEPT Tier-0 official domains)
    extra_weak = {_normalize_domain(str(d)) for d in (patch_obj.get("weak_domains_to_strip") or []) if _normalize_domain(str(d))}
    clean_sources: list[dict[str, Any]] = []
    stripped_count = 0
    stripped_hosts: set[str] = set()
    stripped_urls: set[str] = set()

    for s in sources:
        url = str(s.get("url") or "")
        host = _host_from_url(url)
        canon = _canonical_url(url)
        protected = _is_protected_official_domain(url, official_domains)
        user_ok = bool(allowed_user_domains and _host_matches_any(host, allowed_user_domains))
        try:
            auth_score = int(s.get("authority_score")) if s.get("authority_score") is not None else 0
        except Exception:
            auth_score = 0

        is_flagged_weak = bool(host and _host_matches_any(host, extra_weak) and not protected and not user_ok)
        is_neg_auth = (auth_score < 0 and not protected and not user_ok)
        if _is_weak_domain(url, allowed_user_domains, official_domains) or is_flagged_weak or is_neg_auth:
            stripped_count += 1
            if host:
                stripped_hosts.add(host)
            if canon:
                stripped_urls.add(canon)
            patches_applied.append(f"Stripped weak/non-article citation: {host or url[:40]}")
            continue
        clean_sources.append(s)

    if not clean_sources and sources:
        # Keep sole source row only with warning so PDF shows audit trail,
        # while STILL sync-pruning weak/video/social URLs from verified_excerpts & cutouts below!
        clean_sources = list(sources)
        patches_applied.append("Retained sole source with low-authority warning (no replacement URL).")
    elif stripped_count:
        for i, s in enumerate(clean_sources, start=1):
            s["source_id"] = str(i)

    # 1b. Sync-prune BOTH `verified_excerpts` AND `video_script[*].article_cutout`
    patches_applied.extend(
        sync_prune_excerpts_and_cutouts(
            draft,
            sources,
            clean_sources,
            stripped_hosts=stripped_hosts,
            stripped_urls=stripped_urls,
            official_domains=official_domains,
        )
    )

    # 2. Apply headline patch (Pass 2 only if 'headline' explicitly failed Pass 1)
    hl_patch = str(patch_obj.get("headline_patch") or "").strip() if (allow_all or "headline" in allowed_fields) else ""
    if hl_patch and len(hl_patch) >= 12:
        if not live_verified:
            bad_nums = _find_ungrounded_numbers(hl_patch, verified_corpus)
            if bad_nums:
                patches_applied.append(f"Blocked ungrounded headline patch (no live verification; unverified figure(s): {', '.join(bad_nums[:4])})")
                hl_patch = ""
        if hl_patch and hl_patch[:160] != str((draft.get("editorial") or {}).get("headline") or "").strip():
            draft.setdefault("editorial", {})["headline"] = hl_patch[:160]
            patches_applied.append("Updated headline per live verification." if live_verified else "Tightened headline wording (zero new figures).")

    # 3. Apply counter-evidence note (Pass 2 only if 'counter_evidence' failed Pass 1)
    counter_note = str(patch_obj.get("counter_evidence_note") or "").strip() if (allow_all or "counter_evidence" in allowed_fields) else ""
    if counter_note:
        if not live_verified:
            bad_nums = _find_ungrounded_numbers(counter_note, verified_corpus)
            if bad_nums:
                patches_applied.append(f"Blocked ungrounded counter-evidence note (unverified figure(s): {', '.join(bad_nums[:4])})")
                counter_note = ""
        if counter_note:
            ver = draft.setdefault("verification", {})
            contras = list(ver.get("contradictions") or [])
            if counter_note[:280] not in contras:
                contras.insert(0, counter_note[:280])
                ver["contradictions"] = contras[:8]
                patches_applied.append("Added live-verified counter-evidence note." if live_verified else "Added grounded caution note (zero new figures).")

    # 4. Apply scene rewrites (Pass 2 only for scenes explicitly failing Pass 1)
    scenes = draft.get("video_script") or []
    for sp in (patch_obj.get("scene_patches") or [])[:12]:
        if not isinstance(sp, dict):
            continue
        sc_no = int(sp.get("scene") or 0)
        if not (allow_all or f"scene:{sc_no}" in allowed_fields):
            continue
        new_disp = str(sp.get("spoken_display") or "").strip()
        if 1 <= sc_no <= len(scenes) and len(new_disp.split()) >= 5:
            if not live_verified:
                scene_allowed = verified_corpus + "\n" + str(scenes[sc_no - 1].get("spoken_display") or scenes[sc_no - 1].get("spoken_text") or "")
                bad_nums = _find_ungrounded_numbers(new_disp, scene_allowed)
                if bad_nums:
                    patches_applied.append(f"Blocked ungrounded Scene {sc_no} patch (unverified figure(s): {', '.join(bad_nums[:4])})")
                    continue
            if new_disp[:420] != str(scenes[sc_no - 1].get("spoken_display") or "").strip():
                scenes[sc_no - 1]["spoken_display"] = new_disp[:420]
                scenes[sc_no - 1]["spoken_text"] = new_disp[:420]
                patches_applied.append(f"Patched Scene {sc_no}: {_clean_word_truncate(str(sp.get('reason') or 'fact/balance update'), 80)}")

    # 5. Apply pinned comment patch if valid full question (and grounded when Step A failed!)
    pc_patch = str(patch_obj.get("pinned_comment_patch") or "").strip() if (allow_all or "pinned_comment" in allowed_fields) else ""
    if pc_patch and len(re.findall(r"[A-Za-z0-9']+", pc_patch)) >= 6 and "?" in pc_patch:
        if not live_verified:
            draft_nums_corpus = verified_corpus + "\n" + str((draft.get("editorial") or {}).get("headline") or "")
            bad_nums = _find_ungrounded_numbers(pc_patch, draft_nums_corpus)
            if bad_nums:
                patches_applied.append(f"Blocked ungrounded pinned comment patch (unverified figure(s): {', '.join(bad_nums[:4])})")
                pc_patch = ""
        if pc_patch and pc_patch[:280] != str((draft.get("social_metadata") or {}).get("pinned_comment") or "").strip():
            draft.setdefault("social_metadata", {})["pinned_comment"] = pc_patch[:280]
            patches_applied.append("Updated PINNED COMMENT with full 1-sentence debate question.")

    # 5b. Apply 3rd-order 'Deadly Black' sharpening patches when insight_depth fails or on initial pass
    for patch_key, target_key in (
        ("hidden_plumbing_patch", "hidden_plumbing"),
        ("silent_beneficiary_and_payer_patch", "silent_beneficiary_and_payer"),
        ("cold_asymmetric_lever_patch", "cold_asymmetric_lever"),
    ):
        val = str(patch_obj.get(patch_key) or "").strip() if (allow_all or "insight_depth" in allowed_fields) else ""
        if not val:
            continue
        if not live_verified:
            bad_nums = _find_ungrounded_numbers(val, verified_corpus)
            if bad_nums:
                patches_applied.append(f"Blocked ungrounded {target_key} patch (unverified figure(s): {', '.join(bad_nums[:4])})")
                continue
        if val[:360] != str(draft.get(target_key) or "").strip():
            draft[target_key] = val[:360]
            patches_applied.append(f"Sharpened {target_key} (3rd-order depth pass).")

    # 6. Always enforce final spoken CTA + full-sentence PINNED COMMENT deterministically
    patches_applied.extend(ensure_cta_and_pinned_comment(draft))
    return clean_sources, _dedupe_preserve_order(patches_applied), stripped_count


def _compute_post_patch_score(
    draft: dict[str, Any],
    clean_sources: list[dict[str, Any]],
    *,
    allowed_user_domains: set[str] | None = None,
    official_domains: set[str] | None = None,
    live_verified: bool,
    flagged_issues: list[str] | None = None,
) -> tuple[float, str]:
    """Score strictly from POST-PATCH dossier state (clears penalties for already-stripped blogs!)."""
    if not live_verified:
        return 6.5, "NEEDS_REVIEW"
    score = 9.4
    weak_left = sum(1 for s in clean_sources if _is_weak_domain(str(s.get("url") or ""), allowed_user_domains, official_domains))
    if weak_left:
        score -= min(3.0, weak_left * 1.5)
    strong_count = sum(
        1 for s in clean_sources
        if (not _is_weak_domain(str(s.get("url") or ""), allowed_user_domains, official_domains))
        and (int(s.get("authority_score") or 0) >= 4 or _is_protected_official_domain(str(s.get("url") or ""), official_domains))
    )
    if strong_count == 0:
        score -= 2.0
    elif strong_count == 1:
        score -= 0.4
    if not ((draft.get("verification") or {}).get("contradictions") or []):
        score -= 0.4
    if not ((draft.get("video_script") or []) and re.search(r"\bcomment\b", str(draft["video_script"][-1].get("spoken_display") or ""), re.IGNORECASE)):
        score -= 0.4
    if len(re.findall(r"[A-Za-z0-9']+", str((draft.get("social_metadata") or {}).get("pinned_comment") or ""))) < 6:
        score -= 0.4
    # Only count remaining unresolved critical issues (skip already-resolved weak-blog notices!)
    unresolved = [
        x for x in (flagged_issues or [])
        if not re.search(r"\b(weak blog|low-authority|youtube\.com|dev\.to|medium\.com|stripped|truncated|pinned comment|missing cta)\b", str(x), re.IGNORECASE)
    ]
    if unresolved:
        score -= min(1.5, len(unresolved) * 0.25)
    score = round(max(0.0, min(9.8, score)), 1)
    verdict = "VERIFIED" if score >= 8.5 else ("PASS" if score >= MIN_PASS_SCORE else "NEEDS_REVIEW")
    return score, verdict


def _write_github_step_summary(report: dict[str, Any]) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        rows = [
            "### Data Quality Inspector Audit (Engine 1 v7.0 / 4-Gate Adversarial Inspector)",
            "",
            "| Check | Value |",
            "| --- | --- |",
            f"| **Verdict** | `{report.get('verdict', 'UNKNOWN')}` |",
            f"| **Confidence Score (Gate 1)** | `{report.get('score', 0):.1f} / 10` |",
            f"| **Insight Depth (Gate 2)** | `{report.get('insight_depth_score', 0):.1f} / 10` |",
            f"| **Readability (Gate 3)** | `{report.get('readability_score', 0):.1f} / 10` |",
            f"| **Visual & Leak Hygiene (Gate 4)** | `{report.get('visual_hygiene_pass', False)}` |",
            f"| **All 4 Gates Passed** | `{report.get('all_gates_passed', False)}` |",
            f"| **Depth Critic** | `{report.get('depth_critic_model', 'none')}` |",
            f"| **Live Search Verifier (Step A)** | `{report.get('step_a_model', 'none')}` |",
            f"| **Live Verified** | `{report.get('step_a_live_verified', False)}` |",
        ]
        fb_reason = str(report.get("step_a_fallback_reason") or "").strip()
        if fb_reason:
            rows.append(f"| **Step A Fallback Reason** | `{_clean_word_truncate(fb_reason, 180)}` |")
        rows += [
            f"| **Structured Patcher (Step B)** | `{report.get('step_b_model', 'none')}` |",
            f"| **Live-Checked Claims** | `{report.get('verified_claims_count', 0)}` |",
            f"| **Auto-Patches Applied** | `{report.get('patches_count', 0)}` |",
            f"| **Weak Blogs Stripped** | `{report.get('weak_blogs_stripped', 0)}` |",
            f"| **Tavily Credits Used** | `{report.get('tavily_credits_used', 0)} / 3` |",
            "",
        ]
        if report.get("patches_applied"):
            rows.append("**Applied Patches:**")
            for p in report["patches_applied"][:12]:
                rows.append(f"- {_clean_word_truncate(str(p), 180)}")
            rows.append("")
        Path(summary_path).parent.mkdir(parents=True, exist_ok=True)
        with Path(summary_path).open("a", encoding="utf-8") as fh:
            fh.write("\n".join(rows) + "\n")
    except Exception:
        pass


def _load_niche_persona(niche_id: str) -> dict[str, Any]:
    """Load single-source-of-truth niche persona from config/niche_personas.json (zero cross-bleed)."""
    cfg_path = Path(__file__).resolve().parent / "config" / "niche_personas.json"
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        niches = data.get("niches") or {}
        key = str(niche_id or "").strip().lower()
        return dict(niches.get(key) or niches.get("automation_edge") or {})
    except Exception:
        return {}


def run_inspection(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    *,
    tavily_credits_used: int = 0,
    groq_api_key: str | None = None,
    gemini_api_key: str | None = None,
    worker_origin: str = "",
    worker_token: str = "",
    user_urls: list[str] | None = None,
    official_domains: list[str] | set[str] | None = None,
    report_path: Path | None = Path("inspection_report.json"),
    http_post: Callable[..., Any] | None = None,
    retry_delay: float = 0.8,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """Run independent 2-step live verification, auto-patch if score < 7.5/10, and re-validate once."""
    api_key = (groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
    g_key = (gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
    allowed_user_domains = {_host_from_url(u) for u in (user_urls or []) if str(u).startswith("http")}
    allowed_user_domains.discard("")
    raw_official = list(official_domains or ()) + list(draft.get("target_official_domains") or [])
    protected_official = {_normalize_domain(d) for d in raw_official if _normalize_domain(d)}

    print("::group::Data Quality Inspector (Independent Live Verification v5.4.2)")
    all_patches: list[str] = []
    total_stripped = 0
    step_a_model = "skipped"
    step_a_live_verified = False
    step_a_diagnostics: list[dict[str, Any]] = []
    step_b_model = "deterministic_only"
    live_findings = ""
    score = 7.5
    insight_depth_score = 0.0
    insight_depth_issues: list[str] = []
    quote_faithfulness_flags: list[str] = []
    verdict = "PASS_DETERMINISTIC"
    verified_claims_count = len((draft.get("verification") or {}).get("verified_claims") or [])
    flagged_issues: list[str] = []
    summary_verdict = ""
    passes_run = 0
    cur_sources = list(sources or [])
    cur_tavily_credits = int(tavily_credits_used)
    pass1_failed_fields: set[str] | None = None

    # v5.4.2: Pre-Pass-1 deterministic pruning so Step B never penalizes already-stripped weak/video/social domains!
    cur_sources, pre_patches, pre_stripped = _apply_inspector_patches(
        draft,
        cur_sources,
        {},
        allowed_user_domains=allowed_user_domains,
        official_domains=protected_official,
        live_verified=True,
    )
    all_patches.extend(pre_patches)
    total_stripped += pre_stripped

    for attempt in range(2):
        passes_run += 1
        compact = _compact_draft_summary_for_inspector(draft, cur_sources)
        patch_obj: dict[str, Any] = {}

        if api_key or g_key or (worker_origin and worker_token):
            live_findings, step_a_model, step_a_live_verified, cur_tavily_credits = _run_step_a_live_verification(
                draft,
                compact,
                groq_api_key=api_key,
                gemini_api_key=g_key,
                worker_origin=worker_origin,
                worker_token=worker_token,
                official_domains=protected_official,
                tavily_credits_used=cur_tavily_credits,
                http_post=http_post,
                retry_delay=retry_delay,
                diagnostics=step_a_diagnostics,
            )
            print(
                f"Pass {passes_run} Step A [{step_a_model}] live_verified={step_a_live_verified} "
                f"chars={len(live_findings)} tavily={cur_tavily_credits}/3"
            )
        else:
            step_a_model = "skipped (no API keys configured)"
            step_a_live_verified = False
            live_findings = (
                "NO_LIVE_VERIFICATION_AVAILABLE: GROQ_API_KEY and Worker grounding unconfigured. "
                "Do NOT invent any new statistics; audit deterministically."
            )
            print("Step A skipped: no live verification keys configured.")

        if api_key or (worker_origin and worker_token):
            try:
                patch_obj, step_b_model = _call_step_b_patcher(
                    compact,
                    live_findings,
                    api_key,
                    live_verified=step_a_live_verified,
                    worker_origin=worker_origin,
                    worker_token=worker_token,
                    http_post=http_post,
                )
                print(f"Pass {passes_run} Step B OK [{step_b_model}]: raw_score={patch_obj.get('score')}")
            except Exception as exc:
                step_b_model = f"fallback_deterministic ({exc.__class__.__name__})"
                print(f"Pass {passes_run} Step B skipped: {exc}")

        if patch_obj:
            verified_claims_count = int(patch_obj.get("verified_claims_count") or verified_claims_count)
            flagged_issues = [_clean_word_truncate(str(x), 180) for x in (patch_obj.get("flagged_issues") or [])[:8]]
            summary_verdict = _clean_word_truncate(str(patch_obj.get("summary_verdict") or ""), 240)
            if patch_obj.get("insight_depth_score") is not None:
                try:
                    insight_depth_score = float(patch_obj["insight_depth_score"])
                except (TypeError, ValueError):
                    pass

        # On Pass 2, restrict edits ONLY to fields that explicitly failed a concrete check in Pass 1!
        cur_sources, pass_patches, stripped = _apply_inspector_patches(
            draft,
            cur_sources,
            patch_obj if attempt == 0 else (patch_obj if pass1_failed_fields else {}),
            allowed_user_domains=allowed_user_domains,
            official_domains=protected_official,
            live_verified=step_a_live_verified,
            allowed_fields=None if attempt == 0 else pass1_failed_fields,
        )
        all_patches.extend(pass_patches)
        total_stripped += stripped

        # Identify any concrete fields that failed in Pass 1 before deciding whether Pass 2 is warranted
        if attempt == 0:
            failed_set: set[str] = set()
            if any("Blocked ungrounded headline" in p for p in pass_patches):
                failed_set.add("headline")
            if any("counter-evidence" in str(x).lower() for x in flagged_issues) and not ((draft.get("verification") or {}).get("contradictions")):
                failed_set.add("counter_evidence")
            for sp in (patch_obj.get("scene_patches") or []):
                if isinstance(sp, dict) and sp.get("scene"):
                    failed_set.add(f"scene:{int(sp['scene'])}")
            if len(re.findall(r"[A-Za-z0-9']+", str((draft.get("social_metadata") or {}).get("pinned_comment") or ""))) < 6:
                failed_set.add("pinned_comment")
            depth_eval = evaluate_insight_depth(draft)
            det_depth = depth_eval["insight_depth_score"]
            insight_depth_score = round(min(insight_depth_score, det_depth), 1) if insight_depth_score > 0 else det_depth
            insight_depth_issues = depth_eval["issues"]
            if insight_depth_score < MIN_INSIGHT_DEPTH_SCORE:
                failed_set.add("insight_depth")
            quote_faithfulness_flags = check_quote_claim_faithfulness(draft, cur_sources)
            if quote_faithfulness_flags:
                flagged_issues = _dedupe_preserve_order(flagged_issues + quote_faithfulness_flags)[:10]
            pass1_failed_fields = failed_set

        # v5.4.2 Post-patch deterministic re-scoring (clears pre-patch penalties for already-stripped blogs!)
        if patch_obj_present(step_b_model):
            score, verdict = _compute_post_patch_score(
                draft,
                cur_sources,
                allowed_user_domains=allowed_user_domains,
                official_domains=protected_official,
                live_verified=step_a_live_verified,
                flagged_issues=flagged_issues,
            )
            if not step_a_live_verified:
                summary_verdict = _clean_word_truncate(
                    (summary_verdict or "Live verification unavailable.") + " (Capped pending live check.)", 240,
                )

        if score >= MIN_PASS_SCORE and insight_depth_score >= MIN_INSIGHT_DEPTH_SCORE:
            break
        if not api_key or not pass1_failed_fields:
            break
        if not step_a_live_verified and "insight_depth" not in pass1_failed_fields:
            break
        print(f"Post-patch score={score:.1f} depth={insight_depth_score:.1f} < {MIN_PASS_SCORE} — re-validating only failed field(s): {sorted(pass1_failed_fields)}")

    # Guarantee non-empty amplified Reel dossier fields before PDF delivery
    all_patches.extend(ensure_amplified_dossier_fields(draft, cur_sources))
    all_patches = _dedupe_preserve_order(all_patches)

    if not patch_obj_present(step_b_model):
        weak_left = sum(1 for s in cur_sources if _is_weak_domain(str(s.get("url") or ""), allowed_user_domains, protected_official))
        has_contra = bool((draft.get("verification") or {}).get("contradictions"))
        score = round(max(5.5, 8.2 - (1.2 if weak_left else 0.0) - (0.6 if not has_contra else 0.0)), 1)
        verdict = "PASS_DETERMINISTIC" if score >= MIN_PASS_SCORE else "NEEDS_REVIEW"
        summary_verdict = "Deterministic source-tier, counter-evidence, and CTA verification completed."

    fallback_failures = [
        f"{d.get('model')}: HTTP {d.get('status')} ({d.get('reason')})"
        for d in step_a_diagnostics
        if d.get("reason") not in ("ok", "")
    ]
    step_a_fallback_reason = _clean_word_truncate(" | ".join(fallback_failures[:3]), 180) if (fallback_failures and (not step_a_model.startswith("openai/gpt-oss-120b") or len(fallback_failures) > 0)) else ""

    depth_critic_model = "none"
    # v7.0 Gate 2: Route 3rd-order depth sharpening to SambaNova free tier (fallback Gemini) when depth < 8.0
    pre_depth_eval = evaluate_insight_depth(draft)
    if (not pre_depth_eval["ok"]) and (os.getenv("SAMBANOVA_API_KEY", "").strip() or g_key):
        try:
            from deep_research import call_sambanova_depth_critic
            critic_prompt = (
                "Sharpen this draft from 1st-order summary to ruthless 3rd-order 'Deadly Black' depth using ONLY facts already present below. "
                "Do NOT invent any new number, date, or statistic. Return strict JSON: "
                '{"surface_cliche":"","hidden_plumbing":"","silent_beneficiary_and_payer":"","cold_asymmetric_lever":""}.\n'
                f"CURRENT ISSUES: {pre_depth_eval['issues']}\n"
                f"DRAFT SUMMARY: {json.dumps(_compact_draft_summary_for_inspector(draft, cur_sources), ensure_ascii=False)[:4800]}"
            )
            critic_obj, depth_critic_model = call_sambanova_depth_critic(
                critic_prompt,
                gemini_api_key=g_key,
                http_post=http_post,
            )
            verified_corpus = "\n".join(
                str(s.get("title") or "") + " " + str(s.get("excerpt") or "") + " " + str(s.get("deep_excerpt") or "")
                for s in cur_sources
            ) + "\n" + " ".join(str(c) for c in ((draft.get("verification") or {}).get("verified_claims") or []))
            for k in ("surface_cliche", "hidden_plumbing", "silent_beneficiary_and_payer", "cold_asymmetric_lever"):
                cand = str(critic_obj.get(k) or "").strip()
                if cand and not _find_ungrounded_numbers(cand, verified_corpus):
                    draft[k] = cand[:360]
                    all_patches.append(f"Gate 2 depth critic sharpened {k} via {depth_critic_model}.")
        except Exception:
            depth_critic_model = "fallback_skipped"

    # Recompute final 4-Gate evaluations post-patch
    final_depth_eval = evaluate_insight_depth(draft)
    if insight_depth_score <= 0:
        insight_depth_score = final_depth_eval["insight_depth_score"]
    else:
        insight_depth_score = round(min(10.0, max(1.0, (insight_depth_score + final_depth_eval["insight_depth_score"]) / 2.0)), 1)
    insight_depth_issues = final_depth_eval["issues"]
    quote_faithfulness_flags = check_quote_claim_faithfulness(draft, cur_sources)
    hook_grounding = validate_hook_receipt_grounding(draft, cur_sources)
    claim_binding_flags = evaluate_claim_source_binding(draft, cur_sources)
    readability_eval = evaluate_plain_hinglish_readability(draft)
    hygiene_eval = evaluate_visual_and_leak_hygiene(draft)

    gate1_ok = (score >= MIN_FACTUAL_GATE_SCORE) and not quote_faithfulness_flags and not claim_binding_flags and bool(hook_grounding["ok"])
    gate2_ok = insight_depth_score >= MIN_INSIGHT_DEPTH_SCORE
    gate3_ok = bool(readability_eval["ok"])
    gate4_ok = bool(hygiene_eval["ok"])
    all_gates_passed = gate1_ok and gate2_ok and gate3_ok and gate4_ok

    gates = {
        "gate1_factual": {
            "score": round(score, 1),
            "threshold": MIN_FACTUAL_GATE_SCORE,
            "ok": gate1_ok,
            "quote_faithfulness_flags": quote_faithfulness_flags[:6],
            "claim_binding_flags": claim_binding_flags[:6],
            "hook_receipt_grounding": hook_grounding,
        },
        "gate2_depth": {
            "score": round(insight_depth_score, 1),
            "threshold": MIN_INSIGHT_DEPTH_SCORE,
            "ok": gate2_ok,
            "critic_model": depth_critic_model,
            "issues": insight_depth_issues[:8],
        },
        "gate3_readability": {
            "score": readability_eval["readability_score"],
            "threshold": MIN_READABILITY_GATE_SCORE,
            "ok": gate3_ok,
            "jargon_found": readability_eval["jargon_found"][:8],
            "cta_generic_obey_build": readability_eval["cta_generic_obey_build"],
            "issues": readability_eval["issues"][:8],
        },
        "gate4_visual_hygiene": {
            "visual_hygiene_pass": gate4_ok,
            "ok": gate4_ok,
            "issues": hygiene_eval["issues"][:8],
        },
    }

    report = {
        "score": round(score, 1),
        "factual_score": round(score, 1),
        "insight_depth_score": round(insight_depth_score, 1),
        "readability_score": readability_eval["readability_score"],
        "visual_hygiene_pass": gate4_ok,
        "all_gates_passed": all_gates_passed,
        "gates": gates,
        "depth_critic_model": depth_critic_model,
        "insight_depth_issues": insight_depth_issues[:8],
        "quote_faithfulness_flags": quote_faithfulness_flags[:6],
        "claim_binding_flags": claim_binding_flags[:6],
        "verdict": verdict,
        "passes_run": passes_run,
        "step_a_model": step_a_model,
        "step_a_live_verified": step_a_live_verified,
        "step_a_diagnostics": step_a_diagnostics[:8],
        "step_a_fallback_reason": step_a_fallback_reason,
        "step_b_model": step_b_model,
        "verified_claims_count": verified_claims_count,
        "patches_count": len(all_patches),
        "patches_applied": [_clean_word_truncate(p, 180) for p in all_patches[:20]],
        "weak_blogs_stripped": total_stripped,
        "flagged_issues": flagged_issues,
        "tavily_credits_used": int(cur_tavily_credits),
        "summary_verdict": _clean_word_truncate(summary_verdict, 220),
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    draft["inspector_audit"] = report
    draft["tavily_credits_used"] = int(cur_tavily_credits)

    if report_path:
        try:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    _write_github_step_summary(report)
    print(
        f"Inspector Final: score={report['score']}/10 | verdict={verdict} | "
        f"live={step_a_live_verified} | patches={len(all_patches)} | stripped={total_stripped} | tavily={cur_tavily_credits}/3"
    )
    print("::endgroup::")
    return draft, cur_sources, report


def patch_obj_present(step_b_model: str) -> bool:
    return bool(step_b_model and not step_b_model.startswith("deterministic") and not step_b_model.startswith("fallback_deterministic"))
