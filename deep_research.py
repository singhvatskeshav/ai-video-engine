#!/usr/bin/env python3
"""Engine 1 Deep Multi-Platform Research Runner v4 (GitHub Actions).

Upgrades over v3 (all v3 guarantees preserved):
- Shared CREATOR_PERSONA_PROMPT + editable `voice_style_card.json` (few-shot Hinglish cadence)
- Post-draft lightweight editorial audit pass (strictly bypasses `verbatim` scripts!)
- Dual-script Hinglish output (`spoken_display` Roman Hinglish + `tts_script` Devanagari+English)
- Theme-adaptive `visual_theme` selection (5 rich editorial themes)
- Psychology-driven `explainer` blocks (`flowchart`, `comparison_bars`, `analogy_card`,
  `stakeholder_map`, `case_timeline`)
- Tavily credit-budget mode (`TAVILY_SEARCH_DEPTH=smart|basic|advanced`) + credit estimate log
- Fixed Pass 3 counter-evidence quota reservation (never truncated away by [:12])
- Optional zero-credit official RSS topic radar (`topic_radar.py`) pre-search on scheduled runs
- Optional env-gated Supadata YouTube transcript fallback (hard-capped at <=1 lookup per Reel)
- Text-only Engine 1 -> Engine 2 dossier archive saved to `research_archive/`
- Dynamic current month/year + max valid pub year (current_year + 1)
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

FORMAT_ARCHETYPES: dict[str, dict[str, Any]] = {
    "villains_playbook": {
        "id": "villains_playbook",
        "card_type": "playbook_steps",
        "label": "The Villain's Playbook",
        "pillars": [1, 2, 3],
        "prompt_rule": "Briefly speak from the system/manipulator's cold POV ('Agar mujhe aapka time/paisa lock karna hota, toh mera 3-step blueprint yeh hota...'), then expose how it runs in verified real life and how to break it.",
    },
    "who_paid_for_this": {
        "id": "who_paid_for_this",
        "card_type": "money_trail",
        "label": "Who Paid For This?",
        "pillars": [2, 3, 1],
        "prompt_rule": "Trace a seemingly 'normal' habit, product, or narrative directly back to the balance sheet, incentive, or funding campaign paying for it. Include a `money_trail` card.",
    },
    "then_vs_now": {
        "id": "then_vs_now",
        "card_type": "then_vs_now",
        "label": "Then vs. Now",
        "pillars": [1, 2, 3],
        "prompt_rule": "Place a documented historical baseline or manipulation directly beside its 2026 equivalent. Include a `then_vs_now` split comparison card.",
    },
    "what_they_say_vs_mean": {
        "id": "what_they_say_vs_mean",
        "card_type": "what_they_say_vs_mean",
        "label": "What They Say vs. Mean",
        "pillars": [1, 2, 3],
        "prompt_rule": "Put PR/marketing rhetoric side-by-side against verified primary filing numbers. Include a `what_they_say_vs_mean` 50/50 translation card.",
    },
    "myth_flip": {
        "id": "myth_flip",
        "card_type": "myth_flip",
        "label": "Myth Flip",
        "pillars": [3, 2, 1],
        "prompt_rule": "Open with the comfortable popular belief, then shatter it with primary historical/filing evidence. Include a `myth_flip` card.",
    },
}

NICHE_FORMAT_ROTATION: dict[str, list[str]] = {
    "automation_edge": ["what_they_say_vs_mean", "villains_playbook", "then_vs_now", "who_paid_for_this", "myth_flip"],
    "capital_code": ["who_paid_for_this", "what_they_say_vs_mean", "then_vs_now", "myth_flip", "villains_playbook"],
    "hidden_library": ["myth_flip", "then_vs_now", "villains_playbook", "who_paid_for_this", "what_they_say_vs_mean"],
}


NICHE_PERSONAS_PATH = Path(__file__).resolve().parent / "config" / "niche_personas.json"


def load_niche_personas() -> dict[str, Any]:
    try:
        return json.loads(NICHE_PERSONAS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"niches": {}, "voice_cues": {}, "voice_clamp": {}}


def get_niche_persona(niche: str) -> dict[str, Any]:
    data = load_niche_personas()
    niches = data.get("niches") or {}
    key = str(niche or "").strip().lower()
    return dict(niches.get(key) or niches.get("automation_edge") or {})


def format_isolated_persona_prompt(niche: str) -> str:
    p = get_niche_persona(niche)
    if not p:
        return ""
    rules = "\n- ".join(p.get("tone_rules") or [])
    cliches = " | ".join(p.get("forbidden_cliches") or [])
    hook_ex = " | ".join(p.get("hook_style_examples") or [])
    ending = p.get("ending_protocol")
    ending_str = json.dumps(ending) if isinstance(ending, dict) else str(ending or "")
    return (
        f"ACTIVE ISOLATED PERSONA: {p.get('persona_name')} ({p.get('name')}) — ZERO CROSS-BLEED.\n"
        f"NARRATIVE MODE: {p.get('narrative_mode')} | SIGNATURE MOVE: {p.get('signature_move')}\n"
        f"NO RECEIPT, NO HOOK: Never assert 'deleted', 'banned', 'crashed', 'changed forever', or 'sab badal gaya' without explicit primary-source proof.\n"
        f"HOOK STYLE EXAMPLE: {hook_ex}\n"
        f"ENDING PROTOCOL: {ending_str}\n"
        f"WORLDVIEW: {p.get('worldview')}\n"
        f"TONE RULES:\n- {rules}\n"
        f"HINGLISH CADENCE: {p.get('hinglish_cadence')}\n"
        f"FORBIDDEN CLICHES: {cliches}\n"
        f"ALLOWED FORMATS: {', '.join(p.get('allowed_formats') or [])}\n"
        f"ALLOWED MUSIC POOL: {', '.join(p.get('allowed_music_tracks') or [])}"
    )


def select_format_archetype(
    niche: str,
    history: list[dict[str, Any]] | dict[str, Any] | None = None,
    explicit: str = "",
) -> str:
    """Auto-rotate 5 dark-psychology formats per niche using persona_memory or history without repeating back-to-back."""
    n_key = str(niche or "automation_edge").strip().lower()
    persona = get_niche_persona(n_key)
    order = list(persona.get("allowed_formats") or NICHE_FORMAT_ROTATION.get(n_key, NICHE_FORMAT_ROTATION["automation_edge"]))
    exp = str(explicit or "").strip().lower()
    if exp in order:
        return exp
    if isinstance(history, dict):
        rec = list(history.get("recent_formats") or [])
        hist_list = [{"niche": n_key, "format_archetype": f} for f in rec]
    else:
        hist_list = list(history or [])
    last_fmt = ""
    for h in reversed(hist_list):
        if isinstance(h, str):
            h_niche, h_fmt = n_key, h.strip().lower()
        else:
            h_niche = str(h.get("niche") or "").strip().lower()
            h_fmt = str(h.get("format_archetype") or "").strip().lower()
        if h_fmt in order and (not h_niche or h_niche == n_key):
            last_fmt = h_fmt
            break
    if last_fmt in order:
        idx = order.index(last_fmt)
        return order[(idx + 1) % len(order)]
    return order[0]


# ---------------------------------------------------------------------------
# Engine 1 v7.0 Free-Tier Research Stack (Exa -> Tavily, Jina, SambaNova)
# ---------------------------------------------------------------------------

EXA_SEARCH_URL = "https://api.exa.ai/search"
JINA_READER_BASE = "https://r.jina.ai/"
SAMBANOVA_CHAT_URL = "https://api.sambanova.ai/v1/chat/completions"
SAMBANOVA_CRITIC_MODELS = ("gpt-oss-120b", "gemma-4-31B-it")


def fetch_exa_search(
    query: str,
    *,
    num_results: int = 8,
    search_type: str = "auto",
    api_key: str | None = None,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    timeout: int = 20,
    http_post: Any = None,
) -> tuple[list[dict[str, Any]], bool]:
    """Primary zero/free-tier discovery via Exa /search with highlights/text in one call.
    Returns (normalized_results, used_exa_bool). Gracefully returns ([], False) if unset/failing.
    """
    key = (api_key if api_key is not None else os.getenv("EXA_API_KEY", "")).strip()
    if not key or not str(query or "").strip():
        return [], False
    post_fn = http_post or requests.post
    payload: dict[str, Any] = {
        "query": str(query).strip()[:300],
        "type": search_type if search_type in ("lite", "auto", "neural", "keyword") else "auto",
        "numResults": max(1, min(12, int(num_results))),
        "contents": {
            "text": {"maxCharacters": 1800},
            "highlights": {"numSentences": 3},
        },
    }
    if include_domains:
        payload["includeDomains"] = [d for d in include_domains[:40] if d]
    if exclude_domains:
        payload["excludeDomains"] = [d for d in exclude_domains[:40] if d]
    try:
        resp = post_fn(
            EXA_SEARCH_URL,
            json=payload,
            headers={"x-api-key": key, "content-type": "application/json", "user-agent": USER_AGENT},
            timeout=timeout,
        )
        if getattr(resp, "status_code", 0) != 200:
            return [], False
        data = resp.json() if hasattr(resp, "json") else {}
        out: list[dict[str, Any]] = []
        for r in (data.get("results") or []):
            url = str(r.get("url") or "").strip()
            if not url.startswith("http"):
                continue
            host = urlparse(url).netloc.lower().replace("www.", "")
            highlights = r.get("highlights") or []
            excerpt_raw = " ".join(str(h).strip() for h in highlights if h) or str(r.get("text") or "")[:900]
            out.append({
                "source_type": "article",
                "pass_origin": "primary",
                "discovery_engine": "exa",
                "title": str(r.get("title") or host).strip()[:180],
                "url": url,
                "publisher": host,
                "published_date": str(r.get("publishedDate") or "").strip()[:32],
                "excerpt": normalize_excerpt_text(excerpt_raw[:900]) if "normalize_excerpt_text" in globals() else excerpt_raw[:900].strip(),
                "deep_excerpt": normalize_excerpt_text(str(r.get("text") or "")[:2200]) if "normalize_excerpt_text" in globals() else str(r.get("text") or "")[:2200].strip(),
            })
        return out, bool(out)
    except Exception:
        return [], False


def fetch_jina_reader_markdown(
    url: str,
    *,
    api_key: str | None = None,
    max_chars: int = 2400,
    timeout: int = 18,
    http_get: Any = None,
) -> str:
    """Full-page readable markdown extraction via Jina Reader (optional key; keyless 20 RPM)."""
    clean_url = str(url or "").strip()
    if not clean_url.startswith(("http://", "https://")):
        return ""
    key = (api_key if api_key is not None else os.getenv("JINA_API_KEY", "")).strip()
    get_fn = http_get or requests.get
    headers = {"Accept": "text/plain", "user-agent": USER_AGENT}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        resp = get_fn(f"{JINA_READER_BASE}{clean_url}", headers=headers, timeout=timeout)
        if getattr(resp, "status_code", 0) != 200:
            return ""
        text = str(getattr(resp, "text", "") or "").strip()
        if len(text) < 120:
            return ""
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text[:max_chars]
    except Exception:
        return ""


def call_sambanova_depth_critic(
    prompt: str,
    *,
    api_key: str | None = None,
    gemini_api_key: str | None = None,
    max_tokens: int = 1600,
    timeout: int = 35,
    http_post: Any = None,
) -> tuple[dict[str, Any], str]:
    """3rd-order 'Deadly Black' depth critic routed to SambaNova free tier (gpt-oss-120b / gemma-4-31B-it).
    Gracefully falls back to Gemini API if SAMBANOVA_API_KEY is unset or returns HTTP 429/5xx.
    """
    sn_key = (api_key if api_key is not None else os.getenv("SAMBANOVA_API_KEY", "")).strip()
    g_key = (gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
    post_fn = http_post or requests.post

    def _parse_json_blob(txt: str) -> dict[str, Any]:
        raw = str(txt or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    if sn_key:
        headers = {"Authorization": f"Bearer {sn_key}", "Content-Type": "application/json"}
        for model in SAMBANOVA_CRITIC_MODELS:
            try:
                resp = post_fn(
                    SAMBANOVA_CHAT_URL,
                    headers=headers,
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": "You are a ruthless 3rd-order institutional analyst. Return strict JSON only. Zero invented numbers."},
                            {"role": "user", "content": str(prompt or "")[:9000]},
                        ],
                        "temperature": 0.35,
                        "max_tokens": max_tokens,
                    },
                    timeout=timeout,
                )
                status = getattr(resp, "status_code", 0)
                if status == 429 or status >= 500:
                    continue
                if status == 200:
                    data = resp.json() if hasattr(resp, "json") else {}
                    content = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
                    parsed = _parse_json_blob(content)
                    if parsed:
                        return parsed, f"sambanova:{model}"
            except Exception:
                continue

    if g_key:
        for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
                resp = post_fn(
                    url,
                    json={
                        "contents": [{"parts": [{"text": str(prompt or "")[:9000]}]}],
                        "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json", "maxOutputTokens": max_tokens},
                    },
                    timeout=timeout,
                )
                if getattr(resp, "status_code", 0) == 200:
                    data = resp.json() if hasattr(resp, "json") else {}
                    parts = ((((data.get("candidates") or [{}])[0]).get("content") or {}).get("parts") or [])
                    txt = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                    parsed = _parse_json_blob(txt)
                    if parsed:
                        return parsed, f"gemini_fallback:{model}"
            except Exception:
                continue

    return {}, "unavailable"


def build_storm_brief(
    topic: str,
    niche_id: str,
    audit_or_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """3-Perspective STORM Pre-Writing Protocol before scripting Reels or Book Chapters."""
    ctx = audit_or_context or {}
    persona = get_niche_persona(niche_id)
    lens = str(persona.get("black_box_lens") or "Expose the 2nd/3rd-order institutional mechanism.").strip()
    counter = str(ctx.get("strongest_counterpoint") or "").strip()
    chain = [str(x).strip() for x in (ctx.get("chain_of_consequence") or []) if str(x).strip()]
    return {
        "schema": "storm_brief_v1",
        "topic": str(topic or "").strip()[:180],
        "niche": str(niche_id or "automation_edge").strip().lower(),
        "perspectives": [
            {"role": "skeptical_auditor", "question": "What incentive, contract, or fee flow is hidden under the headline?", "focus": counter or "Check denominators and counter-evidence."},
            {"role": "structural_engineer", "question": "Which exact mechanism creates lock-in, compression, or asymmetric upside?", "focus": " -> ".join(chain[:4]) or lens[:180]},
            {"role": "ordinary_viewer", "question": "How do I feel this in plain everyday Hinglish without academic jargon?", "focus": "Translate technical terms into concrete daily-life analogies."},
        ],
        "surface_cliche": str(ctx.get("surface_cliche") or f"Mainstream headline take on {str(topic or 'this shift')[:80]} (BANNED as hook/thesis)").strip(),
        "hidden_plumbing": str(ctx.get("hidden_plumbing") or (" -> ".join(chain[1:3]) if len(chain) >= 3 else lens[:200])).strip(),
        "silent_beneficiary_and_payer": str(ctx.get("silent_beneficiary_and_payer") or "Specify exact institution capturing upside vs crowd absorbing hidden cost.").strip(),
        "cold_asymmetric_lever": str(ctx.get("cold_asymmetric_lever") or "Give 1 concrete non-obvious counter-protocol (zero generic platitudes).").strip(),
    }


ARCHIVE_PRIMARY_DOMAINS = (
    "loc.gov",
    "chroniclingamerica.loc.gov",
    "api.worldbank.org",
    "data.worldbank.org",
    "commons.wikimedia.org",
)


def fetch_loc_historical_archives(
    query: str,
    *,
    max_results: int = 3,
    timeout: int = 10,
    http_get: Any = None,
) -> list[dict[str, Any]]:
    """Zero-Tavily-credit Library of Congress JSON & Chronicling America archival adapter (authority_score=11)."""
    q = re.sub(r"\s+", " ", str(query or "").strip())
    if not q:
        return []
    getter = http_get or requests.get
    out: list[dict[str, Any]] = []
    try:
        resp = getter(
            "https://www.loc.gov/search/",
            params={"q": q, "fo": "json", "c": str(max(1, min(6, max_results)))},
            headers={"User-Agent": "AIVideoEngine1/6.0 (historical research)"},
            timeout=timeout,
        )
        if not getattr(resp, "ok", False):
            return []
        results = (resp.json() or {}).get("results") or []
        for item in results[:max_results]:
            title = str(item.get("title") or "").strip()
            url = str(item.get("id") or item.get("url") or "").strip()
            if not title or not url.startswith("http"):
                continue
            desc = item.get("description") or []
            excerpt = " ".join(str(x) for x in desc) if isinstance(desc, list) else str(desc)
            img_urls = item.get("image_url") or []
            archival_img = ""
            if isinstance(img_urls, list):
                archival_img = next((str(u) for u in img_urls if str(u).startswith("http")), "")
            elif isinstance(img_urls, str) and img_urls.startswith("http"):
                archival_img = img_urls
            pub_date = str(item.get("date") or "").strip() or "Historical"
            out.append({
                "title": title[:180],
                "url": url,
                "publisher": "Library of Congress",
                "published_date": pub_date[:24],
                "date_status": "verified" if pub_date and pub_date != "Historical" else "historical",
                "date_layer": "loc_gov_json",
                "source_kind": "ARCHIVAL_SCAN",
                "authority_score": 11,
                "excerpt": re.sub(r"\s+", " ", excerpt).strip()[:400],
                "archival_image_url": archival_img,
                "pass_origin": "loc_gov_archive",
            })
    except Exception:
        return []
    return out


def fetch_world_bank_indicator(
    indicator: str = "NY.GDP.MKTP.KD.ZG",
    *,
    countries: str = "IND;WLD",
    date_range: str = "1960:2025",
    timeout: int = 10,
    http_get: Any = None,
) -> dict[str, Any] | None:
    """Zero-Tavily-credit World Bank Open Data API adapter (multi-decade 1960-2025 series, authority_score=12)."""
    ind = re.sub(r"[^A-Za-z0-9._-]", "", str(indicator or "").strip())
    if not ind:
        return None
    getter = http_get or requests.get
    api_url = f"https://api.worldbank.org/v2/country/{countries}/indicator/{ind}"
    try:
        resp = getter(
            api_url,
            params={"format": "json", "date": date_range, "per_page": "160"},
            headers={"User-Agent": "AIVideoEngine1/6.0 (macro open data)"},
            timeout=timeout,
        )
        if not getattr(resp, "ok", False):
            return None
        payload = resp.json()
        if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
            return None
        series: list[dict[str, Any]] = []
        ind_name = ind
        for row in payload[1]:
            if not isinstance(row, dict):
                continue
            val = row.get("value")
            yr = str(row.get("date") or "").strip()
            if val is None or not yr.isdigit():
                continue
            ind_obj = row.get("indicator") or {}
            if ind_obj.get("value"):
                ind_name = str(ind_obj["value"])
            ctry = (row.get("country") or {}).get("id") or (row.get("country") or {}).get("value") or ""
            series.append({"year": yr, "value": round(float(val), 2), "country": str(ctry)})
        series.sort(key=lambda r: (r["country"], int(r["year"])))
        if not series:
            return None
        latest = series[-1]
        return {
            "title": f"World Bank Open Data — {ind_name} ({date_range})",
            "url": f"https://data.worldbank.org/indicator/{ind}",
            "api_url": f"{api_url}?format=json&date={date_range}",
            "publisher": "World Bank Open Data",
            "published_date": f"{latest['year']}-12-31",
            "date_status": "verified",
            "date_layer": "world_bank_api",
            "source_kind": "OPEN_DATA",
            "authority_score": 12,
            "indicator": ind,
            "indicator_name": ind_name,
            "series": series,
            "excerpt": f"Verified World Bank series {ind_name} ({series[0]['year']}-{latest['year']}); latest {latest['country']} value: {latest['value']}.",
            "pass_origin": "world_bank_open_data",
        }
    except Exception:
        return None


NICHES = {
    "automation_edge": {
        "id": "automation_edge",
        "pillar_id": 1,
        "name": "THE AUTOMATION EDGE",
        "short_name": "Niche 1 · Automation Edge",
        "persona_name": "The System Architect",
        "header_tag": "SYS // CASE FILE",
        "default_theme": "infra_tech",
        "default_voice_rate": "+7%",
        "structure_hint": (
            "Beat 1 The Illusion (0-5s) -> Beat 2 Origin & Hidden Architecture (verified numbers + cutouts + format card) -> "
            "Beat 3 Unseen Cost & Verified Counter-Reality -> Beat 4 System-Cracking Operator Blueprint + blunt 1-word debate."
        ),
        "broll_cue": "dark server room, obsidian terminal code screen, robotics lab, cold architectural blueprint",
    },
    "capital_code": {
        "id": "capital_code",
        "pillar_id": 2,
        "name": "THE CAPITAL CODE",
        "short_name": "Niche 2 · Capital Code",
        "persona_name": "The Forensic Auditor",
        "header_tag": "DOSSIER // FOLLOW THE CAPITAL",
        "default_theme": "markets_capital",
        "default_voice_rate": "+7%",
        "structure_hint": (
            "Beat 1 The Illusion (0-5s) -> Beat 2 Follow The Money & Balance-Sheet Mechanism (cutouts + format card) -> "
            "Beat 3 Who Pays the Bill & Verified Counter-Reality -> Beat 4 Asymmetric Capital Lever + blunt 1-word debate."
        ),
        "broll_cue": "charcoal financial district skyline, dark trading glass, vaults, corporate boardroom night",
    },
    "hidden_library": {
        "id": "hidden_library",
        "pillar_id": 3,
        "name": "THE HIDDEN LIBRARY",
        "short_name": "Niche 3 · Hidden Library",
        "persona_name": "The Midnight Archivist",
        "header_tag": "ARCHIVE // CHAPTER & LAW",
        "default_theme": "mindset_agency",
        "default_voice_rate": "+2%",
        "structure_hint": (
            "5-Beat Masterclass (180-270s, hard cap <=285s, 420-650 Hinglish words, 8-12 scenes): "
            "Beat 1 Chapter Title Plate (0-6s) -> Beat 2 Core Problem / Illusion -> "
            "Beat 3 Deep Mechanism & Historical Origin -> Beat 4 Modern System Application -> "
            "Beat 5 Chapter Lock-In Law (ZERO comment/like/share CTAs, ZERO hashtags)."
        ),
        "broll_cue": "noir ink archival engraving, moody candlelit library, chessboard shadows, vintage printing press, dark parchment",
    },
}

PILLARS = {
    1: {
        "id": 1,
        "niche": "automation_edge",
        "name": "THE AUTOMATION EDGE",
        "short_name": "Niche 1 · Automation Edge",
        "persona_name": "The System Architect",
        "focus": (
            "AI systems & agent architectures, automation replacing obedient repetitive roles, "
            "hidden vendor lock-in vs open-source leverage, robotics & operational blueprints."
        ),
        "search_seed": "AI agents workflow automation architecture benchmark lock-in open source primary report",
        "tone_hint": "The System Architect — cold systems engineer dissecting how institutions automate obedient roles and handing over the concrete operator blueprint.",
    },
    2: {
        "id": 2,
        "niche": "capital_code",
        "name": "THE CAPITAL CODE",
        "short_name": "Niche 2 · Capital Code",
        "persona_name": "The Forensic Auditor",
        "focus": (
            "Indian & global capital flows, RBI/SEBI/central-bank rules, balance sheets, debt loops, "
            "corporate architecture, incentive trails, margins, M&A, and asymmetric insider rules."
        ),
        "search_seed": "RBI SEBI policy balance sheet corporate filings margins capital allocation primary report",
        "tone_hint": "The Forensic Auditor — calm financial investigator tracing the money trail, balance sheets, debt loops, and asymmetric rules behind primary filings.",
    },
    3: {
        "id": 3,
        "niche": "hidden_library",
        "name": "THE HIDDEN LIBRARY",
        "short_name": "Niche 3 · Hidden Library",
        "persona_name": "The Midnight Archivist",
        "focus": (
            "50-Book Candidate Syllabus, documented manuals of mind, crowd psychology, propaganda, "
            "power, strategy, philosophy & modern system-cracking formulas."
        ),
        "search_seed": "classic psychology propaganda strategy power book thesis primary historical analysis",
        "tone_hint": "The Midnight Archivist — calm, slightly ominous midnight storyteller opening documented manuals of mind and power and turning them into modern leverage.",
    },
}

PLAIN_HINGLISH_BANNED_JARGON = [
    "corpus",
    "sovereign allocation",
    "asymmetric leverage",
    "cognitive friction",
    "regulatory arbitrage",
    "arbitrage",
    "complexity aversion",
    "liquidity fencing",
    "macro tailwind",
    "unit economics",
    "paradigm shift",
    "task homogenization",
    "structural bifurcation",
    "wage premium command",
    "significant wage premium",
    "fiduciary accountability",
    "exogenous shock",
    "leverage paradigm",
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
]

JARGON_SIMPLIFICATION_MAP: list[tuple[str, str]] = [
    (r"\bsovereign allocation\b", "sarkari paisa lagana"),
    (r"\basymmetric leverage\b", "chhota risk, bada fayda"),
    (r"\bcognitive friction\b", "dimag ka bojh"),
    (r"\bcomplexity aversion\b", "dimag ka aalas"),
    (r"\bliquidity fencing\b", "market ka safety locker"),
    (r"\bregulatory arbitrage\b", "rules ka loophole"),
    (r"\bmacro tailwind\b", "bade market ka support"),
    (r"\bunit economics\b", "har ek order pe bachat"),
    (r"\bparadigm shift\b", "bada badlav"),
    (r"\btask homogenization\b", "sabka routine kaam ek jaisa hona"),
    (r"\bstructural bifurcation\b", "kaam do hisson mein batna"),
    (r"\bwage premium command\b", "zyada salary lena"),
    (r"\bsignificant wage premium\b", "kaafi zyada salary"),
    (r"\bfiduciary accountability\b", "kagaz pe zimmedari"),
    (r"\bexogenous shock\b", "bahari jhatka"),
    (r"\bleverage paradigm\b", "fayda uthane ka tareeka"),
    (r"\barbitrage\b", "price gap se pakka fayda"),
    (r"\bcorpus\b", "jama paisa"),
    (r"\bmulti-writer\s+race\s+conditions?\b", "do log ek hi bank register mein ek second mein entry karein"),
    (r"\brace\s+conditions?\b", "ek saath entry takraane ki galti"),
    (r"\btransactional\s+isolation\b", "har entry ka alag safe locker"),
    (r"\bcommit-time\b", "save hone ke aakhiri second pe"),
    (r"\bmulti-writer\b", "ek saath kai log likhne waale"),
    (r"\bconcurrency\b", "ek hi waqt pe kai kaam"),
    (r"\bdeterministic\b", "har baar exact wahi result"),
    (r"\boltp\b", "live transaction system"),
    (r"\bempirical\b", "asli record pe aadharit"),
    (r"\btopological\b", "naksha aur judav"),
    (r"\binvariants?\b", "kabhi na tootne wale rules"),
    (r"\borchestrators?\b", "poore kaam ka control system"),
    (r"\bsubvention\b", "sarkari chhoot ya subsidy"),
    (r"\bamortization\b", "kharch ko kishton mein baantna"),
]

DEADLY_BLACK_BANNED_PLATITUDES = (
    "upskill in AI",
    "stay informed",
    "avoid debt",
    "diversify",
    "focus on value",
    "work harder",
    "embrace change",
    "be proactive",
    "learn to code",
)

COVER_LAYOUT_ARCHETYPES = (
    "macro_focal_object",
    "split_tension_diptych",
    "archival_cutout_collage",
    "asymmetric_editorial_offset",
    "data_shock_poster",
    "dramatic_silhouette_spotlight",
)
COVER_CAMERA_ANGLES = (
    "macro_closeup",
    "low_angle_monument",
    "overhead_flatlay",
    "dramatic_side_profile",
    "split_perspective",
    "shallow_dof_corridor",
)
COVER_LIGHTING_MOODS = (
    "rim_lit_noir",
    "high_contrast_chiaroscuro",
    "backlit_silhouette",
    "harsh_editorial_flash",
    "warm_single_lamp",
)


def is_explicitly_historical_topic(text: str, niche_id: str = "") -> bool:
    """Only allow LOC/Wikimedia archival fetch for explicitly historical beats (year <= 1995 or historical book)."""
    low = str(text or "").lower()
    if str(niche_id or "").lower() == "hidden_library":
        return True
    years = [int(y) for y in re.findall(r"\b(1[5-9]\d{2})\b", low)]
    if any(y <= 1995 for y in years):
        return True
    if re.search(r"\b(?:19th\s+century|18th\s+century|20th\s+century|world\s+war|great\s+depression|cold\s+war|colonial|archival|historical\s+origin|1920s|1930s|1940s|1950s|1960s|1970s|1980s|1990s|bernays|bretton\s+woods)\b", low):
        return True
    return False


def format_black_box_lens_prompt(niche_id: str) -> str:
    p = get_niche_persona(niche_id)
    lens = str(p.get("black_box_lens") or "").strip()
    plat = ", ".join(p.get("banned_platitudes") or DEADLY_BLACK_BANNED_PLATITUDES)
    return (
        f"DEADLY BLACK 3RD-ORDER LENS ({p.get('name', niche_id)}): {lens}\n"
        f"MANDATORY FIELDS: `surface_cliche` (1st-order obvious headline — BANNED from hook/thesis/takeaway), "
        f"`hidden_plumbing` (exact 2nd/3rd-order institutional/financial/contractual/psychological mechanism), "
        f"`silent_beneficiary_and_payer` (who captures upside vs who silently absorbs cost), "
        f"`cold_asymmetric_lever` (one concrete non-obvious counter-protocol).\n"
        f"BANNED PLATITUDES (ZERO tolerance): {plat}.\n"
        f"PLAIN-HUMAN 8TH-GRADE HINGLISH: Translate every technical/financial term into an everyday visual analogy immediately (e.g. 'do cashiers ek hi bank register mein ek second mein entry karein', NEVER unexplained OLTP/deterministic/concurrency/race conditions/empirical/subvention/amortization)."
    )


def build_dynamic_cover_spec(
    draft: dict[str, Any],
    *,
    visual_history: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a rotating, niche-isolated, story-specific cover_spec with anti-repeat memory."""
    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    niche_id = "hidden_library" if is_book else str(draft.get("niche") or "automation_edge").strip().lower()
    if niche_id not in ("automation_edge", "capital_code", "hidden_library"):
        niche_id = "automation_edge"
    persona = get_niche_persona(niche_id)
    pal = ((persona.get("visual_world") or {}).get("palette")) or {"bg": "#070B10", "accent": "#38BDF8", "accent_secondary": "#00E5FF"}
    hist = visual_history if isinstance(visual_history, dict) else {}
    rec_arch = [str(x) for x in (hist.get("recent_cover_archetypes") or [])[-2:]]
    rec_angles = [str(x) for x in (hist.get("recent_camera_angles") or [])[-1:]]
    rec_motifs = {str(x).lower() for x in (hist.get("recent_focal_motifs") or [])[-5:]}

    existing = draft.get("cover_spec") if isinstance(draft.get("cover_spec"), dict) else {}
    cover_cfg = draft.get("cover_config") if isinstance(draft.get("cover_config"), dict) else {}

    seed_txt = f"{draft.get('editorial', {}).get('headline', '')} {draft.get('book_title', '')} {draft.get('chapter_title', '')} {draft.get('signal', '')}".strip()
    h = sum(ord(c) * (i + 1) for i, c in enumerate(seed_txt or niche_id))

    cand_arch = [a for a in COVER_LAYOUT_ARCHETYPES if a not in rec_arch] or list(COVER_LAYOUT_ARCHETYPES)
    layout = str(existing.get("layout_archetype") or "").strip().lower()
    if layout not in COVER_LAYOUT_ARCHETYPES or layout in rec_arch:
        layout = cand_arch[h % len(cand_arch)]

    cand_angles = [a for a in COVER_CAMERA_ANGLES if a not in rec_angles] or list(COVER_CAMERA_ANGLES)
    angle = str(existing.get("camera_angle") or "").strip().lower()
    if angle not in COVER_CAMERA_ANGLES or angle in rec_angles:
        angle = cand_angles[h % len(cand_angles)]

    lighting = str(existing.get("lighting_mood") or "").strip().lower()
    if lighting not in COVER_LIGHTING_MOODS:
        lighting = COVER_LIGHTING_MOODS[h % len(COVER_LIGHTING_MOODS)]

    raw_hook = str(existing.get("hook_headline") or cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or "THE HIDDEN LEVER")
    raw_hook = re.sub(r"^\s*0?\d{1,2}\s+(?:SYS|ARCH|LEVER|DOSSIER|BEAT|SCENE)\s*(?://|/|:)?\s*", "", raw_hook, flags=re.IGNORECASE).strip()
    hook_words = re.sub(r"[^\w₹$%→\-\s]", "", raw_hook).split()[:4]
    hook_headline = " ".join(hook_words).rstrip(".,:;!?—–-").upper() or "THE HIDDEN LEVER"

    if is_book:
        author = str(draft.get("book_author") or "ARCHIVE").strip().upper()
        ch_num = int(draft.get("chapter_number") or 1)
        kicker_label = f"{author[:28]} · CH. {ch_num:02d}"
    else:
        kicker_label = str(existing.get("kicker_label") or draft.get("signal") or persona.get("name") or niche_id).strip().upper()[:32]

    raw_focal = str(existing.get("focal_subject") or "").strip()
    motif_pool = {
        "automation_edge": [
            "glowing server rack warning lights beside tangled fiber patch cords",
            "empty office desks lined with stacked paper resumes under cold overhead lamp",
            "colliding database ledger rows etched on dark anodized glass",
            "industrial mechanical switch lever catching cyan edge highlight",
        ],
        "capital_code": [
            "Indian smartphone checkout terminal displaying frozen transaction screen beside rupee notes",
            "brushed-brass balance scale tipping under dark slate counterweight blocks",
            "cracked marble bank counter reflecting embossed credit contract sheets",
            "heavy steel vault locking wheel angled inside deep shadow",
        ],
        "hidden_library": [
            "candlelit mahogany treaty desk with folded archival newspaper broadsheet",
            "weighted bronze chess king casting a long shadow across parchment manuscript",
            "wax-sealed antique dossier folder beside tarnished brass compass",
            "open clothbound vintage ledger with brass bookmark under single warm lamp",
        ],
    }[niche_id]
    if not raw_focal or any(m in raw_focal.lower() for m in ("robot face", "glowing brain", "generic template")) or raw_focal.lower() in rec_motifs:
        fresh_pool = [m for m in motif_pool if m.lower() not in rec_motifs] or motif_pool
        raw_focal = fresh_pool[h % len(fresh_pool)]

    aspect_clause = "16:9 widescreen composition, bottom-right corner clear of clutter" if is_book else "9:16 vertical composition, focal subject framed inside centered 3:4 safe box"
    flux_prompt = (
        f"Editorial studio photograph of {raw_focal}, camera angle: {angle.replace('_', ' ')}, "
        f"lighting: {lighting.replace('_', ' ')}, palette strictly dark {pal['bg']} background with "
        f"{pal['accent']} and {pal['accent_secondary']} accents only, {aspect_clause}, "
        f"zero text, zero letters, zero numbers, zero logos, zero watermarks, zero robot faces"
    )
    return {
        "focal_subject": raw_focal,
        "hook_headline": hook_headline,
        "kicker_label": kicker_label,
        "layout_archetype": layout,
        "camera_angle": angle,
        "lighting_mood": lighting,
        "flux_prompt": flux_prompt[:950],
    }

WEAK_OPENER_PATTERNS = [
    r"^\s*sebi\s+ne\s+circular",
    r"^\s*rbi\s+ne\b",
    r"^\s*aaj\s+hum\s+baat\s+karenge",
    r"^\s*globalization\s+aur\s+technology",
    r"^\s*is\s+chapter\s+mein",
    r"^\s*in\s+this\s+video",
    r"^\s*today\s+we\s+will\s+discuss",
    r"^\s*welcome\s+back",
    r"^\s*hello\s+guys",
]

BANNED_CTA_PATTERNS = [
    r"\bfollow\s+me\b",
    r"\bfollow\s+for\s+more\b",
    r"\blike\s+and\s+subscribe\b",
    r"\bsubscribe\s+karo\b",
    r"\blike\s+karo\b",
    r"\bshare\s+karo\b",
    r"\bhit\s+the\s+bell\b",
    r"\bbell\s+icon\b",
]


def _split_long_spoken_sentence(sentence: str, max_words: int = 14) -> str:
    words = sentence.split()
    if len(words) <= max_words:
        return sentence
    parts = re.split(r"(?:,\s+|\s+(?:aur|lekin|par|magar|kyunki|isliye|but|and|because)\s+|—\s*)", sentence, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2 and len(parts[0].split()) >= 4 and len(parts[1].split()) >= 4:
        return f"{parts[0].rstrip('.,;:')}. {parts[1].lstrip('.,;:').capitalize()}"
    mid = min(max_words, max(6, len(words) // 2))
    return " ".join(words[:mid]).rstrip(",;:") + ". " + " ".join(words[mid:])


def simplify_plain_hinglish_text(text: str, *, split_long: bool = True) -> tuple[str, list[str], bool]:
    out = str(text or "")
    replaced: list[str] = []
    for pat, repl in JARGON_SIMPLIFICATION_MAP:
        if re.search(pat, out, flags=re.IGNORECASE):
            replaced.append(repl)
            out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    cta_removed = False
    for pat in BANNED_CTA_PATTERNS:
        if re.search(pat, out, flags=re.IGNORECASE):
            cta_removed = True
            out = re.sub(pat, "", out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out)
    out = re.sub(r"\s+([,.;?!])", r"\1", out).strip()
    if split_long and out:
        sents = re.split(r"(?<=[.!?])\s+", out)
        fixed = [_split_long_spoken_sentence(s.strip()) for s in sents if s.strip()]
        out = " ".join(fixed)
    return out, replaced, cta_removed


def audit_and_simplify_plain_hinglish(draft: dict[str, Any], *, script_mode: str = "") -> dict[str, Any]:
    """Deterministic Chai-Tapri Plain Hinglish jargon + sentence-length + opener + CTA audit."""
    scenes = draft.get("video_script") or []
    is_verbatim = str(script_mode or "").lower() in ("verbatim", "script_verbatim")
    jargon_found_before: list[str] = []
    jargon_replaced: list[str] = []
    cta_removed = False
    max_sent_words = 0

    for sc in scenes:
        disp = str(sc.get("spoken_display") or sc.get("spoken_text") or "")
        low = disp.lower()
        for term in PLAIN_HINGLISH_BANNED_JARGON:
            if re.search(rf"\b{re.escape(term)}\b", low):
                jargon_found_before.append(term)
        if not is_verbatim:
            simp_disp, rep, cta_hit = simplify_plain_hinglish_text(disp, split_long=True)
            jargon_replaced.extend(rep)
            cta_removed = cta_removed or cta_hit
            sc["spoken_display"] = simp_disp
            sc["spoken_text"] = simp_disp
            if sc.get("tts_script"):
                simp_tts, _, _ = simplify_plain_hinglish_text(str(sc["tts_script"]), split_long=False)
                sc["tts_script"] = simp_tts
        for sent in re.split(r"[.!?]+", str(sc.get("spoken_display") or sc.get("spoken_text") or "")):
            wc = len(sent.split())
            if wc > max_sent_words:
                max_sent_words = wc

    hook = str((scenes[0].get("spoken_display") or scenes[0].get("spoken_text") or "") if scenes else "")
    weak_opener = any(re.search(p, hook, flags=re.IGNORECASE) for p in WEAK_OPENER_PATTERNS)
    remaining_jargon = [
        term for term in PLAIN_HINGLISH_BANNED_JARGON
        if any(re.search(rf"\b{re.escape(term)}\b", str(sc.get("spoken_display") or "").lower()) for sc in scenes)
    ]
    report = {
        "jargon_detected_before": sorted(set(jargon_found_before)),
        "jargon_replaced": sorted(set(jargon_replaced)),
        "remaining_jargon": sorted(set(remaining_jargon)),
        "max_sentence_words": max_sent_words,
        "weak_opener": weak_opener,
        "banned_cta_removed": cta_removed,
        "ok": (len(remaining_jargon) == 0 and not weak_opener and not cta_removed),
    }
    draft["plain_hinglish_audit"] = report
    return report

CREATOR_PERSONA_PROMPT = """
CREATOR PERSONA — "VERIFIED DARK SYSTEMS" (@integrate.ais):
- Tagline: "Systems over effort. Leverage over noise. Think sharper or get replaced."
- Personality: Cold, surgical, unsentimental systems investigator — NEVER a polite business news anchor. Expose hidden incentives, documented historical propaganda/psychological engineering, corporate architecture, and systemic shifts.
- Proof Discipline (ZERO Fake Conspiracies): Every systemic claim MUST be anchored to Tier-0/1 primary filings, official reports, or documented historical manuals — never invented statistics or unverified speculation. State clearly whether a figure is an actual, a forecast, or a single company disclosure.
- Thinking pattern: Second-order systems thinking — Illusion -> Origin & Hidden Mechanism -> Unseen Cost & Verified Counter-Reality -> System-Cracking Lever.
- Voice & cadence: Calm, sharp, controlled, plain 8th-grade Hinglish clauses (6-14 words/clause), piercing micro-beats, varied sentence lengths, zero filler, zero robotic cadence.
- Anti-cliché enforcement: ZERO generic AI/finance tropes — never use clickbait exaggeration, fake urgency, or canned hooks like "Here is what most investors miss", "In gold rushes", "What nobody talks about", "In today's fast-paced world", "game-changer", or "let's dive in".
- Pronunciation care: Write Indian financial/unit terms clearly for natural voiceover (e.g., "33,000 crore rupees" alongside compact visual labels like "₹33,000 cr").
""".strip()

HARD_EXCLUSIONS = (
    "Sports scores, celebrity/entertainment gossip, shallow breaking news with no structural lesson, "
    "generic motivational fluff ('wake up at 5 AM'), or unverified conspiracy theories lacking primary evidence."
)

BANNED_CLICHES = [
    "in today's fast-paced world",
    "in the ever-evolving",
    "delve",
    "game-changer",
    "game changer",
    "unlock",
    "tapestry",
    "revolutionize",
    "let's dive in",
    "buckle up",
    "ever wondered",
    "here is what most investors miss",
    "what most investors miss",
    "here's what most people miss",
    "in gold rushes",
    "in a gold rush",
    "what nobody talks about",
    "nobody talks about",
    "the secret nobody",
    "plot twist",
    "spoiler alert",
    "the real question is",
    "at the end of the day",
    "needless to say",
    "it's important to note",
    "task homogenization",
    "structural bifurcation",
    "wage premium command",
    "exogenous shock",
    "paradigm shift",
]

DOMAIN_TIER0_REGULATORY_EXCHANGE = {
    "bseindia.com", "nseindia.com", "rbi.org.in", "sebi.gov.in", "pib.gov.in",
    "meity.gov.in", "mospi.gov.in", "niti.gov.in", "sec.gov", "imf.org",
    "worldbank.org", "weforum.org", "bis.org", "oecd.org", "who.int",
    "federalreserve.gov", "ecb.europa.eu", "bankofengland.co.uk", "cea.nic.in",
    "powermin.gov.in", "finmin.nic.in",
}
DOMAIN_TIER1_PRIMARY = DOMAIN_TIER0_REGULATORY_EXCHANGE | {
    "citigroup.com", "citi.com", "jpmorgan.com", "jpmorganchase.com",
    "nber.org", "nature.com", "science.org", "arxiv.org", "iea.org", "ssrn.com",
    "stanford.edu", "hai.stanford.edu", "mit.edu", "nasscom.in", "icrier.org",
}
DOMAIN_TIER2_INSTITUTIONAL = {
    "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "economist.com",
    "cnbc.com", "apnews.com", "bbc.com", "theguardian.com", "techcrunch.com",
    "theverge.com", "wired.com", "arstechnica.com", "technologyreview.com",
    "economictimes.indiatimes.com", "livemint.com", "moneycontrol.com",
    "business-standard.com", "thehindubusinessline.com", "thehindu.com",
    "indianexpress.com", "financialexpress.com", "the-ken.com", "inc42.com",
    "entrackr.com", "gartner.com", "mckinsey.com", "bcg.com", "bain.com",
    "deloitte.com", "pwc.com", "ey.com", "kpmg.com", "goldmansachs.com",
    "morganstanley.com", "brookings.edu", "carnegieendowment.org", "hbr.org",
}
DOMAIN_TIER3_DEMOTED = {
    "youtube.com", "youtu.be", "dev.to", "linkedin.com", "reddit.com",
    "quora.com", "medium.com", "github.io", "plainenglish.io", "facebook.com",
    "instagram.com", "x.com", "twitter.com", "tiktok.com", "threads.net",
    "pinterest.com", "businessplusai.com", "dailyaiibite.com", "substack.com",
    "quintedge.com", "note.com", "ensureias.com", "legacyias.com",
    "drishtiias.com", "scribd.com", "slideshare.net", "blogspot.com",
    "wordpress.com", "geeksforgeeks.org", "brainly.in", "toppr.com",
    "maliktimes.in", "heynatively.com", "satpudametro.com", "murtimall.com",
    "papersadda.com", "tech.getinfotoyou.com",
}

OFFICIAL_TECH_AI_DOMAINS = (
    "openai.com", "anthropic.com", "blog.google", "deepmind.google", "ai.google",
    "abc.xyz", "microsoft.com", "blogs.microsoft.com", "about.fb.com", "ai.meta.com",
    "apple.com", "aboutamazon.com", "nvidia.com", "nvidianews.nvidia.com",
    "tesla.com", "x.ai", "mistral.ai", "huggingface.co", "cloudflare.com",
    "github.blog", "stripe.com", "ibm.com", "oracle.com", "salesforce.com",
    "amd.com", "intel.com", "qualcomm.com", "aws.amazon.com", "perplexity.ai",
)
OFFICIAL_INDIAN_ENTERPRISE_DOMAINS = (
    "tcs.com", "infosys.com", "wipro.com", "hcltech.com", "techmahindra.com",
    "mahindra.com", "tatamotors.com", "tata.com", "ril.com", "jio.com",
    "adani.com", "bajajfinserv.in", "hdfcbank.com", "icicibank.com", "sbi.co.in",
    "larsentoubro.com", "marutisuzuki.com", "zomato.com", "swiggy.com",
    "zerodha.com", "razorpay.com", "olaelectric.com", "bharti.in", "airtel.in",
)
OFFICIAL_ENTITY_DOMAIN_MAP: list[tuple[str, tuple[str, ...]]] = [
    (r"\b(?:tech\s+mahindra|techmahindra)\b", ("techmahindra.com", "mahindra.com")),
    (r"\bmahindra\b", ("mahindra.com",)),
    (r"\b(?:google|gemini|alphabet|deepmind)\b", ("blog.google", "deepmind.google", "abc.xyz", "ai.google")),
    (r"\b(?:chatgpt|openai|gpt-?\d)\b", ("openai.com",)),
    (r"\b(?:claude|anthropic)\b", ("anthropic.com",)),
    (r"\b(?:microsoft|azure|copilot)\b", ("microsoft.com", "blogs.microsoft.com")),
    (r"\b(?:meta|llama|zuckerberg)\b", ("about.fb.com", "ai.meta.com")),
    (r"\bapple\b", ("apple.com",)),
    (r"\b(?:aws|amazon\s+web\s+services)\b", ("aws.amazon.com", "aboutamazon.com")),
    (r"\bamazon\b", ("aboutamazon.com", "aws.amazon.com")),
    (r"\bnvidia\b", ("nvidia.com", "nvidianews.nvidia.com")),
    (r"\btesla\b", ("tesla.com",)),
    (r"\b(?:x\.ai|xai|grok)\b", ("x.ai",)),
    (r"\bmistral\b", ("mistral.ai",)),
    (r"\bhugging\s*face\b", ("huggingface.co",)),
    (r"\bcloudflare\b", ("cloudflare.com",)),
    (r"\bgithub\b", ("github.blog",)),
    (r"\bstripe\b", ("stripe.com",)),
    (r"\bibm\b", ("ibm.com",)),
    (r"\boracle\b", ("oracle.com",)),
    (r"\bsalesforce\b", ("salesforce.com",)),
    (r"\bamd\b", ("amd.com",)),
    (r"\bintel\b", ("intel.com",)),
    (r"\bqualcomm\b", ("qualcomm.com",)),
    (r"\bperplexity\b", ("perplexity.ai",)),
    (r"\b(?:tcs|tata\s+consultancy)\b", ("tcs.com",)),
    (r"\binfosys\b", ("infosys.com",)),
    (r"\bwipro\b", ("wipro.com",)),
    (r"\bhcl(?:\s*tech)?\b", ("hcltech.com",)),
    (r"\btata\s+motors\b", ("tatamotors.com", "tata.com")),
    (r"\btata\b", ("tata.com",)),
    (r"\b(?:reliance|ril)\b", ("ril.com", "jio.com")),
    (r"\bjio\b", ("jio.com", "ril.com")),
    (r"\badani\b", ("adani.com",)),
    (r"\bbajaj(?:\s+finserv)?\b", ("bajajfinserv.in",)),
    (r"\bhdfc(?:\s+bank)?\b", ("hdfcbank.com",)),
    (r"\bicici(?:\s+bank)?\b", ("icicibank.com",)),
    (r"\b(?:sbi|state\s+bank)\b", ("sbi.co.in",)),
    (r"\b(?:l&t|larsen)\b", ("larsentoubro.com",)),
    (r"\bmaruti(?:\s+suzuki)?\b", ("marutisuzuki.com",)),
    (r"\bzomato\b", ("zomato.com",)),
    (r"\bswiggy\b", ("swiggy.com",)),
    (r"\bzerodha\b", ("zerodha.com",)),
    (r"\brazorpay\b", ("razorpay.com",)),
    (r"\bola\s*electric\b", ("olaelectric.com",)),
    (r"\b(?:airtel|bharti)\b", ("airtel.in", "bharti.in")),
    (r"\brbi\b", ("rbi.org.in",)),
    (r"\bsebi\b", ("sebi.gov.in",)),
    (r"\bbse\b", ("bseindia.com",)),
    (r"\bnse\b", ("nseindia.com",)),
    (r"\bsec\b", ("sec.gov",)),
    (r"\bpib\b", ("pib.gov.in",)),
    (r"\bmeity\b", ("meity.gov.in",)),
    (r"\bmospi\b", ("mospi.gov.in",)),
    (r"\bniti\s*aayog\b", ("niti.gov.in",)),
    (r"\bimf\b", ("imf.org",)),
    (r"\bworld\s+bank\b", ("worldbank.org",)),
    (r"\b(?:wef|world\s+economic\s+forum)\b", ("weforum.org",)),
    (r"\bbis\b", ("bis.org",)),
    (r"\boecd\b", ("oecd.org",)),
    (r"\bwho\b", ("who.int",)),
    (r"\bnasscom\b", ("nasscom.in",)),
    (r"\bicrier\b", ("icrier.org",)),
]

DEFAULT_WORKER_ORIGIN_ALLOWLIST = ("video.peacefulife0.workers.dev",)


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


def _is_blacklisted_domain(url_or_host: str) -> bool:
    host = _normalize_domain(url_or_host)
    if not host:
        return False
    return any(host == d or host.endswith("." + d) for d in DOMAIN_TIER3_DEMOTED)


def resolve_official_domains(text: str, extra_domains: list[str] | None = None, *, limit: int = 24) -> list[str]:
    """Deterministically resolve official company/AI-lab/regulator domains + sanitize LLM-proposed domains."""
    resolved: list[str] = []
    seen: set[str] = set()

    def _add(dom: str) -> None:
        nd = _normalize_domain(dom)
        if not nd or nd in seen or _is_blacklisted_domain(nd):
            return
        seen.add(nd)
        resolved.append(nd)

    low = str(text or "").lower()
    for pat, domains in OFFICIAL_ENTITY_DOMAIN_MAP:
        if re.search(pat, low):
            for d in domains:
                _add(d)

    for d in (extra_domains or []):
        _add(str(d))

    return resolved[:limit]


def validate_worker_origin(origin: str) -> str:
    """P1-03: Enforce https:// + host allowlist before sending HMAC-signed traffic."""
    raw = str(origin or "").strip().rstrip("/")
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        raise ValueError(f"Rejected insecure or invalid worker_origin: {raw[:80]}")
    extra = [h.strip().lower() for h in os.getenv("WORKER_ORIGIN_ALLOWLIST", "").split(",") if h.strip()]
    allowed_exact = set(DEFAULT_WORKER_ORIGIN_ALLOWLIST) | set(extra)
    if host in allowed_exact or host.endswith(".workers.dev"):
        return raw
    raise ValueError(f"worker_origin host '{host}' not in allowlist")


def score_domain_authority(url: str, official_domains: list[str] | set[str] | None = None) -> int:
    """v5.4.1: Tier-0 Primary (>=10) for matched official company/regulator domains, -8 for blacklisted/weak blogs."""
    host = (urlparse(str(url or "")).hostname or "").lower().removeprefix("www.")
    if not host:
        return 0
    if any(host == d or host.endswith("." + d) for d in DOMAIN_TIER3_DEMOTED):
        return -8
    norm_official = {_normalize_domain(d) for d in (official_domains or ()) if _normalize_domain(d)}
    if norm_official and any(host == d or host.endswith("." + d) for d in norm_official):
        return 12
    if any(host == d or host.endswith("." + d) for d in ARCHIVE_PRIMARY_DOMAINS):
        return 12 if "worldbank.org" in host else 11
    if any(host == d or host.endswith("." + d) for d in DOMAIN_TIER0_REGULATORY_EXCHANGE):
        return 11
    if any(host == d or host.endswith("." + d) for d in DOMAIN_TIER1_PRIMARY):
        return 10
    if host.endswith((".gov", ".gov.in", ".nic.in", ".edu", ".ac.in", ".int")):
        return 9
    if any(host == d or host.endswith("." + d) for d in DOMAIN_TIER2_INSTITUTIONAL):
        return 5
    if host.endswith(".org"):
        return 4
    if "investopedia.com" in host:
        return -2
    return 0


def _canonical_url(url: str) -> str:
    parsed = urlparse(str(url or "").strip().lower())
    host = (parsed.hostname or "").removeprefix("www.")
    path = parsed.path.rstrip("/")
    return f"{host}{path}" if host else ""


def _headline_tokens(text: str) -> set[str]:
    stop = {"the", "and", "for", "with", "that", "from", "this", "into", "over", "how", "why", "what", "are", "was", "has", "have", "its", "their"}
    return {t for t in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if t not in stop}


def compute_duplicate_overlap(
    headline: str,
    entities: list[str],
    source_urls: list[str],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """P1-13: Deterministic headline/entity Jaccard + canonical URL duplicate detector (>0.55)."""
    cur_toks = _headline_tokens(headline)
    cur_ents = {str(e).strip().lower() for e in (entities or []) if str(e).strip()}
    cur_urls = {_canonical_url(u) for u in (source_urls or []) if _canonical_url(u)}
    best_score = 0.0
    best_match = ""
    url_dup = False
    for h in history or []:
        h_head = str(h.get("headline") or "")
        h_toks = _headline_tokens(h_head)
        j_head = (len(cur_toks & h_toks) / max(1, len(cur_toks | h_toks))) if (cur_toks and h_toks) else 0.0
        h_ents = {str(e).strip().lower() for e in (h.get("entities") or []) if str(e).strip()}
        j_ent = (len(cur_ents & h_ents) / max(1, len(cur_ents | h_ents))) if (cur_ents and h_ents) else 0.0
        score = max(j_head, 0.65 * j_head + 0.35 * j_ent)
        h_urls = {_canonical_url(u) for u in (h.get("source_urls") or []) if _canonical_url(u)}
        if cur_urls and h_urls and (cur_urls & h_urls):
            url_dup = True
            score = max(score, 0.85)
        if score > best_score:
            best_score = score
            best_match = h_head[:90]
    return {
        "is_duplicate_risk": best_score > 0.55 or url_dup,
        "max_similarity": round(best_score, 3),
        "url_overlap": url_dup,
        "matched_headline": best_match,
    }

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
MONTH_SHORT = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NOW_UTC = dt.datetime.now(dt.timezone.utc)
CURRENT_MONTH_YEAR = NOW_UTC.strftime("%B %Y")
MAX_PUB_YEAR = NOW_UTC.year + 1

VALID_THEMES = ["editorial_news", "infra_tech", "markets_capital", "policy_power", "mindset_agency"]
VOICE_CARD_PATH = Path(__file__).resolve().parent / "voice_style_card.json"
ARCHIVE_DIR = Path(__file__).resolve().parent / "research_archive"
SUPADATA_CALLS_CAP = 1
_SUPADATA_STATE = {"used": 0}


def load_voice_style_card() -> dict[str, Any]:
    """Load editable voice_style_card.json right beside CREATOR_PERSONA_PROMPT."""
    if VOICE_CARD_PATH.exists():
        try:
            return json.loads(VOICE_CARD_PATH.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"voice_style_card.json load skipped ({exc.__class__.__name__})")
    return {}


def format_voice_card_prompt(card: dict[str, Any], language: str = "hinglish") -> str:
    if not card:
        return ""
    rules = "\n".join(f"- {r}" for r in (card.get("cadence_rules") or [])[:6])
    examples = []
    for ex in (card.get("few_shot_examples") or [])[:5]:
        sample = ex.get("spoken_display") or ""
        tts = ex.get("tts_script") or ""
        if language == "hinglish":
            examples.append(
                f"  Example ({ex.get('id', 'ex')}):\n"
                f"    spoken_display: \"{sample}\"\n"
                f"    tts_script: \"{tts}\""
            )
        else:
            examples.append(f"  Example ({ex.get('id', 'ex')}): \"{ex.get('why_it_works', '')}\"")
    return (
        "VOICE_STYLE_CARD CALIBRATION (follow cadence, zero hype, zero cliché):\n"
        f"{rules}\n"
        + ("FEW-SHOT CADENCE EXAMPLES:\n" + "\n".join(examples) if examples else "")
    ).strip()


def run_editorial_audit_pass(
    origin: str,
    token: str,
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    script_mode: str,
    language: str,
) -> dict[str, Any]:
    """Lightweight post-draft editorial audit (preserves verbatim scripts untouched!)."""
    if script_mode == "verbatim":
        print("Editorial audit pass: VERBATIM mode active — preserving user spoken text untouched.")
        return draft
    card = load_voice_style_card()
    checklist = "\n".join(f"- {c}" for c in (card.get("editorial_audit_checklist") or []))
    src_brief = [
        {"id": s.get("source_id"), "publisher": s.get("publisher"), "date": s.get("published_date"), "title": s.get("title")}
        for s in sources[:12]
    ]
    audit_prompt = f"""{CREATOR_PERSONA_PROMPT}
{format_voice_card_prompt(card, language)}

TASK: Run a tight post-draft editorial audit on this Engine 1 v4 draft JSON.
CHECKLIST:
{checklist}

STRICT RULES:
- Verify every number matches an audited source and notes actual vs forecast vs single-company disclosure.
- Ensure dates match VERIFIED SOURCES below (never invent a date; keep 'Date unverified' if unknown).
- Ensure language='{language}':
  * If hinglish: keep `spoken_display` / captions in natural Roman Hinglish (technical terms, brand names, acronyms & numbers in crisp English), and `tts_script` in Devanagari for Hindi words + English for tech terms/numbers.
  * If english: both `spoken_display` and `tts_script` are crisp analytical English.
- Preserve `visual_theme`, `format_archetype`, `explainer`, `article_cutout`, `cover_config`, and exact scene count (6-12 scenes for Reels, 6 for Books).
- Return STRICT JSON matching the exact input draft schema.

VERIFIED SOURCES: {json.dumps(src_brief, ensure_ascii=False)}
DRAFT JSON: {json.dumps(draft, ensure_ascii=False)}"""
    expected_n = len(draft.get("video_script") or [])
    try:
        res = call_worker(origin, token, "gemini", {
            "prompt": audit_prompt,
            "mode": "fast",
            "response_json": True,
            "max_output_tokens": 12000,
        }, timeout=120).get("parsed")
        res_n = len((res or {}).get("video_script") or []) if isinstance(res, dict) else 0
        if isinstance(res, dict) and (res_n == expected_n or 6 <= res_n <= 12):
            print(f"Editorial audit pass: completed cleanly ({res_n} scenes).")
            return res
    except Exception as exc:
        print(f"Editorial audit pass skipped ({exc.__class__.__name__})")
    return draft


def save_research_dossier(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    *,
    archive_dir: Path = ARCHIVE_DIR,
    tavily_credits_est: int = 0,
) -> Path:
    """Save compact text-only JSON dossier for Engine 1 -> Engine 2 reuse (NO binaries)."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    nid = str(draft.get("news_id") or f"run_{NOW_UTC.strftime('%H%M%S')}")
    safe_nid = re.sub(r"[^A-Za-z0-9_-]", "_", nid)
    date_prefix = NOW_UTC.strftime("%Y-%m-%d")
    out_path = archive_dir / f"{date_prefix}_{safe_nid}.json"

    official_domains = list(draft.get("target_official_domains") or [])
    surviving_urls = {_canonical_url(str(s.get("url") or "")) for s in sources if _canonical_url(str(s.get("url") or ""))}
    cutout_quotes = []
    for s in draft.get("video_script") or []:
        cut = s.get("article_cutout") or {}
        if cut.get("show") and cut.get("highlight_quote"):
            cut_url = str(cut.get("url") or "")
            cut_pub = str(cut.get("publisher") or "")
            cut_canon = _canonical_url(cut_url)
            if _is_blacklisted_domain(cut_url) or _is_blacklisted_domain(cut_pub):
                continue
            if surviving_urls and cut_canon and cut_canon not in surviving_urls:
                continue
            cutout_quotes.append({
                "publisher": cut_pub,
                "published_date": cut.get("published_date") or cut.get("date") or "Date unverified",
                "url": cut_url,
                "highlight_quote": cut.get("highlight_quote", ""),
                "highlight_phrase": cut.get("highlight_phrase", ""),
            })

    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    dossier = {
        "schema": "engine1_dossier_v2",
        "content_kind": "book_chapter" if is_book else "research_dossier",
        "brand": {"name": "INTEGRATED", "handle": "@integrate.ais"},
        "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "news_id": nid,
        "pillar_id": draft.get("pillar_id"),
        "domain": draft.get("domain", ""),
        "visual_theme": draft.get("visual_theme", "infra_tech"),
        "format_archetype": draft.get("format_archetype", ""),
        "persona_name": draft.get("persona_name", ""),
        "language": (draft.get("metadata") or {}).get("language", "hinglish"),
        "recency_mode": draft.get("recency_mode", ""),
        "recency_label": draft.get("recency_label", ""),
        "target_official_domains": official_domains,
        "headline": (draft.get("editorial") or {}).get("headline", ""),
        "summary": (draft.get("editorial") or {}).get("summary", ""),
        "why_it_matters": (draft.get("editorial") or {}).get("why_it_matters", ""),
        "narrative_trap": draft.get("narrative_trap", ""),
        "signal": draft.get("signal", ""),
        "untangled_reality": draft.get("untangled_reality", ""),
        "tactical_teaching": draft.get("tactical_teaching"),
        "execution_move_24h": draft.get("execution_move_24h", ""),
        "entities": (draft.get("event") or {}).get("entities") or [],
        "cross_domain_chain": draft.get("cross_domain_chain") or [],
        "verified_claims": (draft.get("verification") or {}).get("verified_claims") or [],
        "contradictions": (draft.get("verification") or {}).get("contradictions") or [],
        "limitations": (draft.get("verification") or {}).get("limitations_and_uncertainty") or [],
        "confidence": (draft.get("verification") or {}).get("confidence", ""),
        "book_id": draft.get("book_id", "") if is_book else "",
        "chapter_number": draft.get("chapter_number") if is_book else None,
        "verified_excerpts": cutout_quotes,
        "tags": (draft.get("social_metadata") or {}).get("tags") or [],
        "tavily_credits_est": tavily_credits_est,
        "tavily_credits_used": int(draft.get("tavily_credits_used", tavily_credits_est) or 0),
        "inspector_audit": draft.get("inspector_audit"),
        "comparison_rows": draft.get("comparison_rows") or [],
        "viewer_takeaway_6_12m": draft.get("viewer_takeaway_6_12m", ""),
        "sources": [
            {
                "source_id": s.get("source_id", ""),
                "source_kind": s.get("source_kind", "WEB"),
                "authority_score": s.get("authority_score", score_domain_authority(str(s.get("url") or ""), official_domains=official_domains)),
                "publisher": s.get("publisher", ""),
                "title": s.get("title", ""),
                "url": s.get("url", ""),
                "published_date": s.get("published_date", "Date unverified"),
                "published_date_iso": s.get("published_date_iso", ""),
                "date_updated": s.get("date_updated", ""),
                "date_layer": s.get("date_layer", "none"),
                "pass_origin": s.get("pass_origin", ""),
            }
            for s in sources
        ],
    }
    out_path.write_text(json.dumps(dossier, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved text-only research dossier: {out_path} ({out_path.stat().st_size:,} bytes)")
    return out_path

EDITORIAL_50_RULES = """
PART A — 30 Fundamental Universal Rules:
A1. Source verification  A2. Multi-source validation  A3. Fact-opinion separation
A4. Originality (never rewrite)  A5. Timestamp accuracy (event vs publication)
A6. Context preservation  A7. Attribution  A8. Evidence hierarchy (primary > commentary)
A9. Uncertainty disclosure  A10. No fabrication (zero invented stats/quotes/URLs)
A11. Headline accuracy  A12. Geographic accuracy  A13. Numerical accuracy
A14. Conflict identification  A15. Balanced representation  A16. Privacy protection
A17. Defamation prevention  A18. Cultural sensitivity  A19. Correction tracking
A20. Duplicate detection  A21. Event differentiation  A22. Manipulation detection
A23. Media verification  A24. Statistical context (denominators & periods)
A25. Causal discipline  A26. Legal compliance  A27. Source transparency
A28. AI transparency  A29. Editorial review  A30. Update management

PART B — 20 Rare & Advanced Rules:
B1. Negative evidence rule  B2. Source independence (5 outlets quoting 1 source != 5 confirmations)
B3. Embargo integrity  B4. Premature certainty prohibition  B5. Survivorship bias detection
B6. Base-rate rule  B7. Denominator rule  B8. Selection-bias detection
B9. Quote-context preservation  B10. Temporal decay  B11. Source laundering prevention
B12. Correction propagation  B13. Synthetic media detection  B14. Conflict-of-interest disclosure
B15. False-equivalence prevention  B16. Forecast accountability  B17. Counterfactual discipline
B18. Uncertainty calibration  B19. Vulnerable-person protection  B20. Public-interest exception
""".strip()


# ---------------------------------------------------------------------------
# Text normalization & anti-cliché lint
# ---------------------------------------------------------------------------

def normalize_excerpt_text(text: str) -> str:
    """Fix merged PDF/HTML scraping whitespace like '26.3 GWUp from' -> '26.3 GW Up from'."""
    s = str(text or "")
    s = re.sub(r"\u00a0", " ", s)
    # Split unit/acronym stuck to CamelCase word: "26.3 GWUp" -> "26.3 GW Up"
    s = re.sub(r"(\d\s?(?:GW|MW|TW|TWh|GWh|MWh|kW|cr|bn|tn|%|Rs))([A-Z][a-z])", r"\1 \2", s)
    # Split lowercase/digit directly followed by Capital+lowercase word inside scraped blocks
    s = re.sub(r"([a-z])([A-Z][a-z]{2,})", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Z][a-z]{2,})", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def find_cliche_hits(draft: dict[str, Any]) -> list[str]:
    texts = [
        str((draft.get("editorial") or {}).get("headline") or ""),
        str((draft.get("editorial") or {}).get("summary") or ""),
        str((draft.get("social_metadata") or {}).get("youtube_title") or ""),
        str((draft.get("social_metadata") or {}).get("caption") or ""),
    ]
    for s in draft.get("video_script") or []:
        texts.append(str(s.get("spoken_text") or ""))
        texts.append(str(s.get("on_screen_text") or ""))
    blob = " \n ".join(texts).lower()
    return [c for c in BANNED_CLICHES if c in blob]


def detect_pronunciation_notes(draft: dict[str, Any]) -> list[str]:
    blob = " ".join(str(s.get("spoken_text") or "") for s in (draft.get("video_script") or []))
    notes: list[str] = []
    if re.search(r"\b\d[\d,]*\s*cr\b", blob, flags=re.IGNORECASE):
        notes.append("Pronunciation note: Expand 'cr' to 'crore' in spoken narration.")
    if re.search(r"\b\d[\d,]*\s*lk\b", blob, flags=re.IGNORECASE):
        notes.append("Pronunciation note: Expand 'lk' to 'lakh' in spoken narration.")
    if re.search(r"\b₹\s*\d", blob):
        notes.append("Pronunciation note: Read ₹ values naturally as '<amount> crore/lakh rupees'.")
    return notes


def rewrite_cliches_if_needed(origin: str, token: str, draft: dict[str, Any], script_mode: str) -> dict[str, Any]:
    """Run 1 fast rewrite pass when banned clichés slip into non-verbatim scripts."""
    hits = find_cliche_hits(draft)
    if not hits:
        return draft
    if script_mode == "verbatim":
        print(f"Cliché lint flagged {hits} inside VERBATIM script — preserving user text untouched.")
        return draft

    print(f"Cliché lint detected {hits} — running 1-shot persona rewrite pass...")
    rewrite_prompt = f"""{CREATOR_PERSONA_PROMPT}

TASK: Rewrite ONLY the lines containing clichés or clickbait tropes in this JSON draft so they sound calm, sharp, analytical, and human.
DETECTED BANNED PHRASES TO ELIMINATE: {", ".join(hits)}
FULL BANNED LIST: {", ".join(BANNED_CLICHES)}

STRICT RULES:
- Preserve ALL verified facts, numbers, dates, source_id values, article_cutout blocks, visual_query, cover_config, `format_archetype`, and exact scene count.
- Replace tropes like "Here is what most investors miss" or "In gold rushes..." or "Nobody talks about" with direct, concrete observational phrasing grounded in the facts.
- Return STRICT JSON matching the exact input schema.

DRAFT JSON:
{json.dumps(draft, ensure_ascii=False)}"""
    expected_n = len(draft.get("video_script") or [])
    try:
        rewritten = call_worker(origin, token, "gemini", {
            "prompt": rewrite_prompt,
            "mode": "fast",
            "response_json": True,
            "max_output_tokens": 12000,
        }, timeout=120).get("parsed")
        rw_n = len((rewritten or {}).get("video_script") or []) if isinstance(rewritten, dict) else 0
        if isinstance(rewritten, dict) and (rw_n == expected_n or 6 <= rw_n <= 12):
            remaining = find_cliche_hits(rewritten)
            print(f"Cliché rewrite complete (remaining hits: {remaining})")
            return rewritten
    except Exception as exc:
        print(f"Cliché rewrite skipped ({exc.__class__.__name__})")
    return draft


# ---------------------------------------------------------------------------
# HMAC worker proxy
# ---------------------------------------------------------------------------

def sign_payload(secret_token: str, raw_body: str) -> str:
    digest = hmac.new(
        secret_token.strip().encode("utf-8"),
        f"video-engine:research-step:{raw_body}".encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def call_worker(origin: str, token: str, step: str, payload: dict[str, Any], timeout: int = 120) -> dict[str, Any]:
    raw_body = json.dumps(payload, ensure_ascii=False)
    sig = sign_payload(token, raw_body)
    url = f"{origin.rstrip('/')}/api/research-step/{step}"
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            resp = requests.post(
                url,
                data=raw_body.encode("utf-8"),
                headers={
                    "content-type": "application/json",
                    "x-engine-signature": sig,
                    "user-agent": "ai-video-engine1-researcher",
                },
                timeout=timeout,
            )
            if resp.status_code in (502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            data = resp.json() if resp.content else {}
            if not resp.ok or not data.get("ok"):
                raise RuntimeError(f"Worker step '{step}' failed ({resp.status_code}): {data.get('error', 'unknown')}")
            return data
        except requests.RequestException as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
    raise RuntimeError(f"Worker step '{step}' unreachable after retries: {last_err}")


# ---------------------------------------------------------------------------
# Mode-aware recency classification
# ---------------------------------------------------------------------------

def classify_recency_mode(job: dict[str, Any], pillar: dict[str, Any]) -> dict[str, Any]:
    """Choose News vs Deep Research recency policy based on prompt & pillar (Dec 2026 context)."""
    creation_mode = str(job.get("creation_mode") or "topic").lower()
    text = f"{job.get('topic') or ''} {job.get('user_instructions') or ''}".lower()

    deep_signals = re.search(
        r"\b(deep\s+research|foundational|seminal|study|studies|white\s*paper|paper|report|history|historical|"
        r"essay|mental\s+model|cognitive\s+bias|psychology|framework|long[- ]?term|first\s+principles|book|classic)\b",
        text,
    )
    news_signals = re.search(
        rf"\b(today|yesterday|this\s+week|breaking|latest|just\s+announced|current\s+event|news|update|this\s+month|"
        rf"recent|{NOW_UTC.year}|now|announcement|earnings|budget|policy\s+just|surge|crisis)\b",
        text,
    )
    week_signal = re.search(r"\b(today|yesterday|this\s+week|past\s+week|last\s+7\s+days|breaking)\b", text)

    if creation_mode == "pillar" and int(pillar.get("id") or 1) == 3 and not news_signals:
        return {
            "mode": "deep_research",
            "tavily_topic": "general",
            "time_range": None,
            "filter_by_published_date": False,
            "label": "Recency mode: Deep Research — foundational dates allowed",
        }
    if deep_signals and not week_signal:
        return {
            "mode": "deep_research",
            "tavily_topic": "general",
            "time_range": None,
            "filter_by_published_date": False,
            "label": "Recency mode: Deep Research — foundational dates allowed",
        }
    if news_signals or (creation_mode in ("pillar", "niche") and int(pillar.get("id") or 1) in (1, 2)):
        tr = "week" if week_signal else "month"
        return {
            "mode": "news",
            "tavily_topic": "news",
            "time_range": tr,
            "filter_by_published_date": True,
            "label": f"Recency mode: News (fresh dated reporting · {tr})",
        }
    return {
        "mode": "deep_research",
        "tavily_topic": "general",
        "time_range": None,
        "filter_by_published_date": False,
        "label": "Recency mode: Deep Research — foundational dates allowed",
    }


# ---------------------------------------------------------------------------
# 5-Layer Real Publication Date Extraction Chain (zero invented dates)
# ---------------------------------------------------------------------------

def is_valid_pub_year(year: int) -> bool:
    return 1990 <= year <= MAX_PUB_YEAR


def normalize_date_str(raw: str) -> tuple[str | None, str]:
    """Return (normalized_iso_or_partial, precision: 'day'|'month'|'year'|'none')."""
    s = str(raw or "").strip()
    if not s or s.lower() in {"date not provided", "date unverified", "user provided", "video transcript", "recent", "none", "null", "na", "n/a"}:
        return None, "none"

    # Full YYYY-MM-DD (or YYYY/MM/DD or YYYYMMDD)
    m = re.search(r"\b(19\d{2}|20\d{2})[-/_.](\d{1,2})[-/_.](\d{1,2})\b", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if is_valid_pub_year(y) and 1 <= mo <= 12 and 1 <= d <= 31:
            try:
                dt.date(y, mo, d)
                return f"{y:04d}-{mo:02d}-{d:02d}", "day"
            except ValueError:
                pass

    m = re.search(r"\b(19\d{2}|20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\b", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if is_valid_pub_year(y):
            try:
                dt.date(y, mo, d)
                return f"{y:04d}-{mo:02d}-{d:02d}", "day"
            except ValueError:
                pass

    # "11 October 2026" / "28 Jul 2026"
    m = re.search(r"\b(\d{1,2})[- /\s]+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b", s, re.IGNORECASE)
    if m:
        d, mo, y = int(m.group(1)), MONTH_MAP[m.group(2).lower()], int(m.group(3))
        if is_valid_pub_year(y):
            try:
                dt.date(y, mo, d)
                return f"{y:04d}-{mo:02d}-{d:02d}", "day"
            except ValueError:
                pass

    # "July 28, 2026" / "Apr 14 2026"
    m = re.search(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s]+(\d{1,2})(?:st|nd|rd|th)?[- /\s,]+(19\d{2}|20\d{2})\b", s, re.IGNORECASE)
    if m:
        mo, d, y = MONTH_MAP[m.group(1).lower()], int(m.group(2)), int(m.group(3))
        if is_valid_pub_year(y):
            try:
                dt.date(y, mo, d)
                return f"{y:04d}-{mo:02d}-{d:02d}", "day"
            except ValueError:
                pass

    # "April 2026" / "Apr 2026" / "2026-04" / "2026/04"
    m = re.search(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b", s, re.IGNORECASE)
    if m:
        mo, y = MONTH_MAP[m.group(1).lower()], int(m.group(2))
        if is_valid_pub_year(y):
            return f"{y:04d}-{mo:02d}", "month"

    m = re.search(r"(?:^|[^\d])(19\d{2}|20\d{2})[-/](0[1-9]|1[0-2])(?:[^\d]|$)", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if is_valid_pub_year(y):
            return f"{y:04d}-{mo:02d}", "month"

    # Compact YYYYMM (e.g., 202611 in PDF filenames)
    m = re.search(r"(?:^|[^0-9])(20[0-2]\d)(0[1-9]|1[0-2])(?:[^0-9]|$)", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if is_valid_pub_year(y):
            return f"{y:04d}-{mo:02d}", "month"

    # RFC 2822 / HTTP / email date via stdlib fallback
    try:
        from email.utils import parsedate_to_datetime
        parsed_dt = parsedate_to_datetime(s)
        if parsed_dt and is_valid_pub_year(parsed_dt.year):
            return parsed_dt.strftime("%Y-%m-%d"), "day"
    except Exception:
        pass

    return None, "none"


def parse_pdf_date(raw: str) -> tuple[str | None, str]:
    """Parse PDF metadata date like 'D:20260418120500+05'30''."""
    if not raw:
        return None, "none"
    m = re.search(r"D:(\d{4})(\d{2})(\d{2})?", str(raw))
    if m:
        y = int(m.group(1))
        mo = int(m.group(2))
        d = int(m.group(3)) if m.group(3) else 0
        if is_valid_pub_year(y) and 1 <= mo <= 12:
            if 1 <= d <= 31:
                try:
                    dt.date(y, mo, d)
                    return f"{y:04d}-{mo:02d}-{d:02d}", "day"
                except ValueError:
                    pass
            return f"{y:04d}-{mo:02d}", "month"
    return normalize_date_str(raw)


def format_display_date(iso: str | None, precision: str = "day", *, pill: bool = False, source_kind: str = "WEB") -> str:
    if not iso or precision == "none":
        return "Date unverified"
    if precision == "day":
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso)
        if m:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if pill:
                return f"{MONTH_SHORT[mo]} {y}"
            return f"{d} {MONTH_SHORT[mo]} {y}"
    if precision == "month":
        m = re.fullmatch(r"(\d{4})-(\d{2})", iso)
        if m:
            y, mo = int(m.group(1)), int(m.group(2))
            return f"{MONTH_SHORT[mo]} {y}"
    if precision == "year":
        m = re.fullmatch(r"(\d{4})", iso)
        if m:
            return f"{m.group(1)} Study" if source_kind == "REPORT/PDF" and pill else m.group(1)
    return iso


def extract_date_from_url(url: str) -> tuple[str | None, str]:
    """Layer 4: Recover real dates embedded in URL paths/slugs."""
    path = urlparse(str(url or "")).path
    # /2026-07-28/ or 2026-07-28-slug
    iso, prec = normalize_date_str(path)
    if iso:
        return iso, prec
    return None, "none"


def is_pdf_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    return parsed.path.lower().endswith(".pdf") or "_pdf" in parsed.path.lower()


def classify_source_kind(item: dict[str, Any], recency_mode: str = "deep_research") -> str:
    url = str(item.get("url") or "")
    if extract_youtube_video_id(url) or str(item.get("source_type") or "").lower() == "video":
        return "VIDEO"
    if is_pdf_url(url):
        return "REPORT/PDF"
    lower_url = url.lower()
    if (
        recency_mode == "news"
        or any(tok in lower_url for tok in ("/news/", "/daily-news/", "reuters.com", "bloomberg.com", "thehindu.com", "livemint.com", "economictimes", "business-standard", "ft.com", "cnbc.com"))
    ):
        return "NEWS"
    return "WEB"


def extract_date_via_html(url: str, timeout: int = 12) -> tuple[str | None, str, str | None]:
    """Layer 2: htmldate (original_date=True/False) + trafilatura metadata."""
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}, timeout=timeout)
        if not resp.ok or len(resp.content) < 300:
            return None, "none", None
        ctype = resp.headers.get("content-type", "").lower()
        if "pdf" in ctype:
            return None, "none", None
        html = resp.text
        if re.search(r"(cf-browser-verification|just a moment\.\.\.|attention required! \| cloudflare)", html[:4000], re.IGNORECASE):
            return None, "none", None

        orig_iso: str | None = None
        orig_prec = "none"
        upd_iso: str | None = None

        try:
            from htmldate import find_date  # type: ignore

            raw_orig = find_date(html, url=url, original_date=True, extensive_search=True, outputformat="%Y-%m-%d")
            orig_iso, orig_prec = normalize_date_str(raw_orig or "")
            raw_upd = find_date(html, url=url, original_date=False, extensive_search=False, outputformat="%Y-%m-%d")
            upd_cand, upd_prec = normalize_date_str(raw_upd or "")
            if upd_cand and upd_prec == "day" and orig_iso and upd_cand != orig_iso:
                upd_iso = upd_cand
        except Exception:
            pass

        if not orig_iso:
            try:
                import trafilatura  # type: ignore

                meta = trafilatura.extract_metadata(html, default_url=url)
                if meta and getattr(meta, "date", None):
                    orig_iso, orig_prec = normalize_date_str(str(meta.date))
            except Exception:
                pass

        return orig_iso, orig_prec, upd_iso
    except Exception:
        return None, "none", None


def extract_date_via_pdf(url: str, timeout: int = 14) -> tuple[str | None, str, str | None]:
    """Layer 3: PyMuPDF PDF metadata (creationDate / modDate) + page 1 cover/header date parsing."""
    try:
        t0 = time.monotonic()
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=(8, 10), stream=True)
        if not resp.ok:
            return None, "none", None
        chunks = []
        size = 0
        for chunk in resp.iter_content(chunk_size=128 * 1024):
            chunks.append(chunk)
            size += len(chunk)
            if size > 15 * 1024 * 1024 or (time.monotonic() - t0) > timeout:
                break
        data = b"".join(chunks)
        if not data.startswith(b"%PDF"):
            return None, "none", None

        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore

        doc = fitz.open(stream=data, filetype="pdf")
        meta = doc.metadata or {}
        c_iso, c_prec = parse_pdf_date(meta.get("creationDate") or "")
        m_iso, m_prec = parse_pdf_date(meta.get("modDate") or "")

        # Prefer URL-consistent or non-crawl-date PDF header text if metadata looks missing
        p1_text = doc[0].get_text("text")[:2000] if len(doc) > 0 else ""
        doc.close()

        h_iso, h_prec = normalize_date_str(p1_text)
        # Choose best primary date (prefer header day/month > creationDate > year-only)
        pub_iso, pub_prec = None, "none"
        if h_iso and h_prec in ("day", "month"):
            pub_iso, pub_prec = h_iso, h_prec
        elif c_iso:
            pub_iso, pub_prec = c_iso, c_prec
        elif m_iso:
            pub_iso, pub_prec = m_iso, m_prec
        else:
            yr = re.search(r"\b(20[0-2]\d)\b", p1_text)
            if yr and is_valid_pub_year(int(yr.group(1))):
                pub_iso, pub_prec = yr.group(1), "year"

        upd_iso = m_iso if (m_iso and pub_iso and m_iso != pub_iso and m_prec in ("day", "month")) else None
        return pub_iso, pub_prec, upd_iso
    except Exception:
        return None, "none", None


def fetch_youtube_metadata_api(video_url: str, timeout: int = 8) -> tuple[str | None, str]:
    """Optional YouTube Data API v3 videos.list fallback (YOUTUBE_API_KEY env var)."""
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    vid = extract_youtube_video_id(video_url)
    if not api_key or not vid:
        return None, "none"
    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "snippet", "id": vid, "key": api_key},
            timeout=timeout,
        )
        if not resp.ok:
            print(f"YouTube Data API skipped ({vid}): HTTP {resp.status_code}")
            return None, "none"
        items = resp.json().get("items") or []
        if items:
            pub = str((items[0].get("snippet") or {}).get("publishedAt") or "")
            return normalize_date_str(pub)
    except Exception as exc:
        print(f"YouTube Data API skipped ({vid}): {exc.__class__.__name__}")
    return None, "none"


def extract_date_via_ytdlp(video_url: str, timeout: int = 12) -> tuple[str | None, str]:
    """Layer 5: YouTube upload_date via yt-dlp CLI with stderr logging + API fallback."""
    try:
        proc = subprocess.run(
            ["yt-dlp", "--no-playlist", "--skip-download", "--print", "%(upload_date>%Y-%m-%d)s", video_url],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            line = proc.stdout.strip().splitlines()[0].strip()
            return normalize_date_str(line)
        clean_err = re.sub(r"\s+", " ", proc.stderr or "")[:160]
        print(f"yt-dlp date check rc={proc.returncode} stderr={clean_err}")
    except Exception as exc:
        print(f"yt-dlp date check failed ({exc.__class__.__name__})")
    return fetch_youtube_metadata_api(video_url)


def extract_verified_source_date(item: dict[str, Any], recency_mode: str = "deep_research", *, allow_network: bool = True) -> dict[str, Any]:
    """Run the 5-layer publication date extraction chain without ever inventing a date."""
    url = str(item.get("url") or "").strip()
    source_kind = classify_source_kind(item, recency_mode)
    excerpt_blob = f"{item.get('title') or ''} {item.get('excerpt') or ''} {item.get('deep_excerpt') or ''}"

    pub_iso: str | None = None
    pub_prec = "none"
    upd_iso: str | None = None
    layer = "none"

    # Layer 1: Tavily published_date metadata
    l1_iso, l1_prec = normalize_date_str(str(item.get("published_date") or ""))
    if l1_iso:
        pub_iso, pub_prec, layer = l1_iso, l1_prec, "tavily_metadata"

    # Layer 5b (fast zero-network YouTube excerpt check like "Published: 2026-01-14")
    if not pub_iso and source_kind == "VIDEO":
        m = re.search(r"Published:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", excerpt_blob, re.IGNORECASE)
        if m:
            y_iso, y_prec = normalize_date_str(m.group(1))
            if y_iso:
                pub_iso, pub_prec, layer = y_iso, y_prec, "youtube_metadata_excerpt"

    # Layer 2 / 3 / 5 (network extraction when missing or to capture Updated date)
    if allow_network and url.startswith("http"):
        if source_kind == "VIDEO" and not pub_iso:
            yt_iso, yt_prec = extract_date_via_ytdlp(url)
            if yt_iso:
                pub_iso, pub_prec, layer = yt_iso, yt_prec, "yt_dlp"
        elif source_kind == "REPORT/PDF":
            pdf_iso, pdf_prec, pdf_upd = extract_date_via_pdf(url)
            if pdf_iso and (not pub_iso or (pdf_prec == "day" and pub_prec != "day")):
                pub_iso, pub_prec, layer = pdf_iso, pdf_prec, "pymupdf"
            if pdf_upd:
                upd_iso = pdf_upd
        elif not pub_iso:
            html_iso, html_prec, html_upd = extract_date_via_html(url)
            if html_iso:
                pub_iso, pub_prec, layer = html_iso, html_prec, "htmldate_trafilatura"
            if html_upd:
                upd_iso = html_upd

    # Layer 4: URL path date patterns (e.g., /2026-07-28/, /2026/04/, 202611, 11-october-2026)
    if not pub_iso and url:
        u_iso, u_prec = extract_date_from_url(url)
        if u_iso:
            pub_iso, pub_prec, layer = u_iso, u_prec, "url_path"

    display = format_display_date(pub_iso, pub_prec, source_kind=source_kind)
    pill = format_display_date(pub_iso, pub_prec, pill=True, source_kind=source_kind)
    upd_display = format_display_date(upd_iso, "day", source_kind=source_kind) if upd_iso else ""

    result = dict(item)
    result["source_kind"] = source_kind
    result["source_type"] = "video" if source_kind == "VIDEO" else "article"
    result["published_date"] = display
    result["published_date_iso"] = pub_iso or ""
    result["date_precision"] = pub_prec
    result["date_status"] = "verified" if pub_iso else "unverified"
    result["date_layer"] = layer
    result["date_updated"] = upd_display if (upd_iso and upd_display != display) else ""
    result["date_pill"] = pill
    if result.get("excerpt"):
        result["excerpt"] = normalize_excerpt_text(str(result["excerpt"]))
    if result.get("deep_excerpt"):
        result["deep_excerpt"] = normalize_excerpt_text(str(result["deep_excerpt"]))
    return result


# ---------------------------------------------------------------------------
# YouTube captions
# ---------------------------------------------------------------------------

def extract_youtube_video_id(url: str) -> str | None:
    try:
        parsed = urlparse(url)
        host = parsed.netloc.lower().replace("www.", "")
        if host == "youtu.be":
            vid = parsed.path.strip("/").split("/")[0]
            return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
        if host.endswith("youtube.com"):
            if parsed.path.startswith("/watch"):
                vid = parse_qs(parsed.query).get("v", [""])[0]
                return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
            for prefix in ("/shorts/", "/embed/", "/live/"):
                if parsed.path.startswith(prefix):
                    vid = parsed.path[len(prefix):].split("/")[0]
                    return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
    except Exception:
        return None
    return None


def fetch_supadata_transcript(video_url: str, max_chars: int = 1500) -> str | None:
    """Optional Supadata YouTube transcript fallback (STRICT cap: <=1 lookup per Reel)."""
    api_key = os.getenv("SUPADATA_API_KEY", "").strip()
    if not api_key:
        return None
    if _SUPADATA_STATE["used"] >= SUPADATA_CALLS_CAP:
        print("Supadata fallback skipped: per-Reel cap (1 lookup) already reached.")
        return None
    _SUPADATA_STATE["used"] += 1
    try:
        resp = requests.get(
            "https://api.supadata.ai/v1/youtube/transcript",
            params={"url": video_url, "text": "true"},
            headers={"x-api-key": api_key},
            timeout=15,
        )
        if not resp.ok:
            print(f"Supadata transcript skipped (HTTP {resp.status_code})")
            return None
        data = resp.json()
        raw_txt = str(data.get("content") or "")
        if isinstance(data.get("content"), list):
            raw_txt = " ".join(str(x.get("text") or "") for x in data["content"])
        clean = normalize_excerpt_text(raw_txt[:max_chars])
        return clean if len(clean) >= 80 else None
    except Exception as exc:
        print(f"Supadata transcript skipped ({exc.__class__.__name__})")
        return None


def fetch_youtube_captions(video_url: str, max_chars: int = 1500) -> str | None:
    vid = extract_youtube_video_id(video_url)
    if not vid:
        return None
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore

        entries = None
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            entries = YouTubeTranscriptApi.get_transcript(vid, languages=["en", "en-IN", "en-US", "hi"])
        else:
            api = YouTubeTranscriptApi()
            fetched = api.fetch(vid, languages=["en", "en-IN", "en-US", "hi"])
            entries = [
                {"text": getattr(item, "text", ""), "start": getattr(item, "start", 0)}
                for item in fetched
            ]
        if not entries:
            return fetch_supadata_transcript(video_url, max_chars=max_chars)

        parts: list[str] = []
        total_len = 0
        for item in entries:
            txt = re.sub(r"\s+", " ", str(item.get("text", "") if isinstance(item, dict) else "")).strip()
            if not txt or (txt.startswith("[") and txt.endswith("]")):
                continue
            start_s = int(float(item.get("start", 0) if isinstance(item, dict) else 0))
            if not parts or start_s % 30 < 6:
                mm, ss = divmod(start_s, 60)
                chunk = f"[{mm:02d}:{ss:02d}] {txt}"
            else:
                chunk = txt
            parts.append(chunk)
            total_len += len(chunk) + 1
            if total_len >= max_chars:
                break
        transcript = " ".join(parts).strip()
        return normalize_excerpt_text(transcript[:max_chars]) if len(transcript) >= 80 else fetch_supadata_transcript(video_url, max_chars=max_chars)
    except Exception as exc:
        print(f"Caption fetch skipped for {vid} ({exc.__class__.__name__})")
        return fetch_supadata_transcript(video_url, max_chars=max_chars)


def dedupe_sources(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        url = str(item.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        cleaned = dict(item)
        cleaned["source_id"] = str(len(out) + 1)
        out.append(cleaned)
    return out


# ---------------------------------------------------------------------------
# Multi-platform gathering + 5-layer date verification
# ---------------------------------------------------------------------------

TAVILY_MAX_CREDITS_PER_RUN = 3
TAVILY_MAX_INCLUDE_DOMAINS = 100
TAVILY_EXCLUDE_DOMAINS = [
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
    "businessplusai.com",
    "dailyaiibite.com",
    "substack.com",
    "scribd.com",
    "slideshare.net",
    "blogspot.com",
    "wordpress.com",
    "maliktimes.in",
    "heynatively.com",
    "satpudametro.com",
    "murtimall.com",
    "papersadda.com",
    "tech.getinfotoyou.com",
]
TAVILY_TIER1_PRIORITY_DOMAINS = [
    # Tier-1 Global & Indian Business, Tech & Policy Press
    "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "economist.com", "cnbc.com",
    "apnews.com", "bbc.com", "theguardian.com",
    "economictimes.indiatimes.com", "livemint.com", "moneycontrol.com",
    "business-standard.com", "thehindubusinessline.com", "thehindu.com",
    "indianexpress.com", "financialexpress.com", "the-ken.com", "inc42.com", "entrackr.com",
    "techcrunch.com", "theverge.com", "wired.com", "arstechnica.com", "technologyreview.com",
    # Tier-1 Research, Consulting & Academic
    "gartner.com", "mckinsey.com", "bcg.com", "bain.com", "deloitte.com",
    "pwc.com", "ey.com", "kpmg.com", "nasscom.in", "icrier.org",
    "arxiv.org", "nature.com", "science.org", "stanford.edu", "hai.stanford.edu", "mit.edu",
    # Exchanges, Regulators & Official Filings
    "bseindia.com", "nseindia.com", "rbi.org.in", "sebi.gov.in", "pib.gov.in",
    "meity.gov.in", "mospi.gov.in", "niti.gov.in", "sec.gov",
    "imf.org", "worldbank.org", "weforum.org", "bis.org", "oecd.org", "who.int",
]


def _build_exclude_domains(user_urls: list[str]) -> list[str]:
    user_hosts = {_normalize_domain(u) for u in (user_urls or []) if str(u).startswith("http")}
    user_hosts.discard("")
    return [d for d in TAVILY_EXCLUDE_DOMAINS if not any(h == d or h.endswith("." + d) for h in user_hosts)]


def _build_query1_include_domains(official_domains: list[str] | None = None, *, limit: int = TAVILY_MAX_INCLUDE_DOMAINS) -> list[str]:
    """Prepend resolved Tier-0 official domains ahead of Tier-1 whitelist, strictly <= 100 domains."""
    out: list[str] = []
    seen: set[str] = set()
    for d in list(official_domains or ()) + TAVILY_TIER1_PRIORITY_DOMAINS:
        nd = _normalize_domain(d)
        if not nd or nd in seen or _is_blacklisted_domain(nd):
            continue
        seen.add(nd)
        out.append(nd)
        if len(out) >= min(limit, TAVILY_MAX_INCLUDE_DOMAINS):
            break
    return out


def plan_tavily_research(
    origin: str,
    token: str,
    topic: str,
    pillar: dict[str, Any],
    recency: dict[str, Any],
) -> tuple[str, str, list[str]]:
    """Stage 1 Research Director: plan 2 surgical basic Tavily queries + target_official_domains (zero topic bleed)."""
    yr = NOW_UTC.year
    fallback_q1 = f"{topic} {yr} primary mechanism official filing statistics origin"
    fallback_q2 = f"{topic} historical baseline counter evidence criticism opposing data scrutiny"
    llm_domains: list[str] = []
    q1, q2 = fallback_q1, fallback_q2
    try:
        prompt = (
            f"Plan EXACTLY 2 surgical web-search queries for Tavily basic search (current year: {yr}).\n"
            f"TOPIC: {topic}\n"
            f"NICHE: {pillar['name']} — {pillar['focus']}\n"
            f"RECENCY: {recency['label']}\n\n"
            "If the topic mentions any specific company, AI lab, product, or institution "
            "(e.g., Google/Gemini, OpenAI/ChatGPT, Anthropic/Claude, Mahindra, TCS, Infosys, Zoho, SpaceX), "
            "output its exact official corporate/newsroom/blog/docs/investor-relations domains in `target_official_domains`.\n"
            "NEVER include social/video/blog sites (youtube.com, dev.to, linkedin.com, medium.com, reddit.com, substack.com).\n"
            "STRICTLY stay on THIS topic and its named entities — NEVER inject unrelated industries or events.\n"
            "Return STRICT JSON ONLY:\n"
            '{"query_1_current": "<=16 words: primary mechanisms, official filings, concrete numbers, and documented origins",'
            ' "query_2_counter": "<=16 words: historical parallels/baselines + real-world counter-evidence & scrutiny strictly about THIS topic",'
            ' "target_official_domains": ["example.com"]}'
        )
        res = call_worker(origin, token, "gemini", {"prompt": prompt, "mode": "fast", "response_json": True, "max_output_tokens": 512}, timeout=40)
        parsed = res.get("parsed") or {}
        cand_q1 = str(parsed.get("query_1_current") or "").strip()[:220]
        cand_q2 = str(parsed.get("query_2_counter") or "").strip()[:220]
        if cand_q1 and cand_q2:
            q1, q2 = cand_q1, cand_q2
        raw_doms = parsed.get("target_official_domains")
        if isinstance(raw_doms, list):
            llm_domains = [str(d) for d in raw_doms if d]
    except Exception as exc:
        print(f"Research Director fallback ({exc.__class__.__name__}) — using deterministic 2-query plan.")

    official_domains = resolve_official_domains(topic, extra_domains=llm_domains)
    if official_domains and not re.search(r"\b(official|announcement|filing|earnings|press\s+release|report)\b", q1, flags=re.IGNORECASE):
        q1 = f"{q1} official announcement earnings filing press release"[:240]
    return q1[:240], q2[:220], official_domains


def gather_multiplatform_sources(
    origin: str,
    token: str,
    job: dict[str, Any],
    pillar: dict[str, Any],
    recency: dict[str, Any],
) -> tuple[list[dict[str, Any]], int, list[str]]:
    _SUPADATA_STATE["used"] = 0
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip()
    custom_script = str(job.get("custom_script") or "").strip()
    user_urls = [str(u) for u in (job.get("source_urls") or []) if str(u).startswith("http")]
    user_hosts = {_normalize_domain(u) for u in user_urls}
    user_hosts.discard("")

    # Optional zero-credit official RSS topic radar on scheduled auto runs
    if not topic and job.get("is_scheduled"):
        try:
            from topic_radar import fetch_official_radar
            radar = fetch_official_radar(pillar_id=int(pillar["id"]), timeout=7, max_results=3)
            if radar.get("items"):
                top_item = radar["items"][0]
                print(f"RSS topic_radar surfaced ({top_item['source']}): {top_item['title'][:80]} (0 Tavily credits)")
                topic = top_item["title"][:140]
                if top_item.get("url") and top_item["url"] not in user_urls:
                    user_urls.append(top_item["url"])
        except Exception as exc:
            print(f"RSS topic_radar skipped ({exc.__class__.__name__})")
    if not topic:
        topic = pillar["search_seed"]

    # v5.4.1 Zero-Waste Tavily Hard Cap: MAX 3 credits per run
    tavily_credits = 0
    exclude_domains = _build_exclude_domains(user_urls)
    search_topic = custom_script[:180] if creation_mode == "script_verbatim" and custom_script else topic
    primary_list: list[dict[str, Any]] = []
    counter_list: list[dict[str, Any]] = []
    user_list: list[dict[str, Any]] = []

    q1, q2, official_domains = plan_tavily_research(origin, token, search_topic, pillar, recency)
    q1_include_domains = _build_query1_include_domains(official_domains, limit=TAVILY_MAX_INCLUDE_DOMAINS)
    q1_time_range = "month" if recency.get("mode") == "news" else "year"

    def _is_acceptable(item: dict[str, Any]) -> bool:
        u = str(item.get("url") or "")
        host = _normalize_domain(u)
        if not u:
            return False
        if host and any(host == uh or host.endswith("." + uh) for uh in user_hosts):
            return True
        if _is_blacklisted_domain(u):
            return False
        return score_domain_authority(u, official_domains=official_domains) >= 0

    # v7.0 Primary Discovery: Exa /search (EXA_API_KEY optional free tier) -> graceful fallback to Tavily (<=3 credits/run)
    exa_used = False
    exa_hits, used_exa_q1 = fetch_exa_search(
        q1,
        num_results=8,
        search_type=os.getenv("EXA_SEARCH_TYPE", "auto"),
        include_domains=q1_include_domains[:40],
        exclude_domains=exclude_domains[:40],
    )
    if used_exa_q1:
        exa_used = True
        print(f"Exa /search returned {len(exa_hits)} primary result(s) (0 Tavily credits used).")
        for r in exa_hits:
            if _is_acceptable(r):
                primary_list.append(r)

    if not exa_used:
        # Query 1 (1 credit — basic, forced Tier-0 official + Tier-1 press/regulator include_domains <= 100)
        print(
            f"Tavily Query 1/2 (basic, include_domains={len(q1_include_domains)}, "
            f"official={official_domains[:6]}, cap {tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN}): '{q1[:78]}'"
        )
        p1 = call_worker(origin, token, "tavily-search", {
            "query": q1,
            "max_results": 8,
            "search_depth": "basic",
            "topic": recency["tavily_topic"],
            "time_range": q1_time_range,
            "include_raw_content": "markdown",
            "include_published_date": True,
            "include_usage": True,
            "include_domains": q1_include_domains,
            "exclude_domains": exclude_domains,
            "filter_by_published_date": recency["filter_by_published_date"],
        })
        tavily_credits += int(p1.get("usage_credits") or 1)
        for r in (p1.get("results") or []):
            r["pass_origin"] = "primary"
            if _is_acceptable(r):
                primary_list.append(r)

    # Query 2 (Exa first if active, else Tavily 1 credit — counter-evidence + baseline)
    if creation_mode != "script_verbatim":
        exa_q2_used = False
        if exa_used:
            exa_q2, exa_q2_used = fetch_exa_search(
                q2,
                num_results=6,
                search_type=os.getenv("EXA_SEARCH_TYPE", "auto"),
                exclude_domains=exclude_domains[:40],
            )
            if exa_q2_used:
                print(f"Exa /search counter-evidence returned {len(exa_q2)} result(s) (0 Tavily credits).")
                for r in exa_q2:
                    r["pass_origin"] = "counter_evidence"
                    if _is_acceptable(r):
                        counter_list.append(r)
        if not exa_q2_used and tavily_credits < TAVILY_MAX_CREDITS_PER_RUN:
            print(f"Tavily Query 2/2 (basic, baseline+counter, exclude_only={len(exclude_domains)}, {tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN}): '{q2[:78]}'")
            p2 = call_worker(origin, token, "tavily-search", {
                "query": q2,
                "max_results": 6,
                "search_depth": "basic",
                "topic": "general",
                "include_raw_content": "markdown",
                "include_published_date": True,
                "include_usage": True,
                "exclude_domains": exclude_domains,
            })
            tavily_credits += int(p2.get("usage_credits") or 1)
            for r in (p2.get("results") or []):
                r["pass_origin"] = "counter_evidence"
                if _is_acceptable(r):
                    counter_list.append(r)

    def _is_tier0_to_2(item: dict[str, Any]) -> bool:
        u = str(item.get("url") or "")
        return (not _is_blacklisted_domain(u)) and score_domain_authority(u, official_domains=official_domains) >= 4

    # v5.4.2 Tightened Query 2 Authority Filter: if >=2 Tier-0/1/2 sources already exist,
    # drop unknown/low-authority domains (authority_score <= 0) from Query 2 while protecting Tier-0 official domains!
    combined_tier_hits = sum(1 for it in (primary_list + counter_list) if _is_tier0_to_2(it))
    if combined_tier_hits >= 2 and counter_list:
        before_q2 = len(counter_list)
        counter_list = [
            it for it in counter_list
            if score_domain_authority(str(it.get("url") or ""), official_domains=official_domains) > 0
            or any(_normalize_domain(str(it.get("url") or "")) == uh or _normalize_domain(str(it.get("url") or "")).endswith("." + uh) for uh in user_hosts)
        ]
        if len(counter_list) < before_q2:
            print(f"Query 2 authority filter dropped {before_q2 - len(counter_list)} low-authority/unknown domain(s) (score <= 0).")

    # Conditional Credit 3A: If Q1+Q2 yielded < 2 non-blacklisted Tier-0/1/2 sources, use Credit 3 as a Tier-1 fallback search!
    tier_hits = sum(1 for it in (primary_list + counter_list) if _is_tier0_to_2(it))
    used_fallback_search = False
    if tier_hits < 2 and tavily_credits < TAVILY_MAX_CREDITS_PER_RUN:
        used_fallback_search = True
        yr_cur = str(NOW_UTC.year)
        yr_prev = str(NOW_UTC.year - 1)
        yr_tokens = " ".join(y for y in (yr_cur, yr_prev) if y not in search_topic)
        fb_query = re.sub(r"\s+", " ", f"{search_topic} {yr_tokens} data report analysis").strip()[:220]
        print(f"Tavily Credit 3/3 (Tier-1 fallback search — only {tier_hits} Tier-1/2 hits from Q1+Q2): '{fb_query[:78]}'")
        try:
            p3 = call_worker(origin, token, "tavily-search", {
                "query": fb_query,
                "max_results": 8,
                "search_depth": "basic",
                "topic": "general",
                "include_raw_content": "markdown",
                "include_published_date": True,
                "include_usage": True,
                "include_domains": q1_include_domains,
                "exclude_domains": exclude_domains,
            })
            tavily_credits += int(p3.get("usage_credits") or 1)
            for r in (p3.get("results") or []):
                r["pass_origin"] = "tier1_fallback"
                if _is_acceptable(r):
                    primary_list.append(r)
        except Exception as exc:
            print(f"Tavily Tier-1 fallback search skipped ({exc.__class__.__name__})")

    def _rank_key(item: dict[str, Any]) -> tuple[int, int, int]:
        url_str = str(item.get("url") or "").lower()
        auth = score_domain_authority(url_str, official_domains=official_domains)
        tier1_bonus = 1 if auth >= 5 else 0
        has_date = 1 if normalize_date_str(str(item.get("published_date") or ""))[0] else 0
        return (tier1_bonus, auth, has_date)

    primary_list.sort(key=_rank_key, reverse=True)
    counter_list.sort(key=_rank_key, reverse=True)

    collected: list[dict[str, Any]] = []
    collected.extend(user_list)
    collected.extend(primary_list[:6])
    collected.extend(counter_list[:4])
    for extra in (primary_list[6:] + counter_list[4:]):
        if len(collected) >= 12:
            break
        collected.append(extra)

    # v6.0.1 Historical Gate: only fetch LOC/Wikimedia public-domain archives for EXPLICITLY historical beats (year <= 1995 or hidden_library)!
    niche_key_cur = str(job.get("niche") or pillar.get("niche") or "").strip().lower()
    if is_explicitly_historical_topic(search_topic, niche_key_cur):
        loc_hits = fetch_loc_historical_archives(search_topic[:100], max_results=2, timeout=8)
        if loc_hits:
            print(f"LOC archive attached {len(loc_hits)} public-domain record(s) (0 Tavily credits).")
            collected.extend(loc_hits)
    if niche_key_cur in ("hidden_library", "capital_code") or any(k in search_topic.lower() for k in ("gdp", "inflation", "macro", "debt", "economy")):
        if any(k in search_topic.lower() for k in ("gdp", "inflation", "macro", "growth", "economy", "debt", "rate", "capital")):
            ind_code = "FP.CPI.TOTL.ZG" if "inflation" in search_topic.lower() else "NY.GDP.MKTP.KD.ZG"
            wb = fetch_world_bank_indicator(ind_code, countries="IND;WLD", date_range="1960:2025", timeout=8)
            if wb:
                print(f"World Bank Open Data attached {ind_code} ({len(wb['series'])} pts, 0 Tavily credits).")
                collected.append(wb)

    # v7.0 Jina Reader full-page markdown extraction for thin Tier-0/1 snippets (keyless 20 RPM or JINA_API_KEY; <=3 URLs)
    jina_enriched = 0
    for it in collected[:6]:
        if jina_enriched >= 3:
            break
        u = str(it.get("url") or "")
        body_len = len(str(it.get("deep_excerpt") or it.get("raw_content") or it.get("excerpt") or ""))
        if body_len < 600 and u and not extract_youtube_video_id(u) and not _is_blacklisted_domain(u):
            md_text = fetch_jina_reader_markdown(u, max_chars=2200)
            if md_text:
                it["deep_excerpt"] = normalize_excerpt_text(md_text)
                it["extraction_engine"] = "jina_reader"
                jina_enriched += 1
    if jina_enriched:
        print(f"Jina Reader extracted full markdown for {jina_enriched} thin Tier-0/1 filing(s) (0 Tavily credits).")

    # Conditional Credit 3B (ONLY if fallback search wasn't needed!): Tavily /extract basic (<=5 curated Tier-1 URLs)
    rich_body_hits = sum(
        1 for it in collected[:5]
        if len(str(it.get("deep_excerpt") or it.get("raw_content") or it.get("excerpt") or "")) >= 600
    )
    need_extract = (rich_body_hits < 2) or bool(user_urls)
    if (not used_fallback_search) and need_extract and tavily_credits < TAVILY_MAX_CREDITS_PER_RUN:
        extract_candidates: list[str] = []
        for u in user_urls:
            if not extract_youtube_video_id(u) and not _is_blacklisted_domain(u) and u not in extract_candidates:
                extract_candidates.append(u)
        for item in collected:
            u = str(item.get("url") or "")
            if u and not extract_youtube_video_id(u) and not _is_blacklisted_domain(u) and u not in extract_candidates:
                extract_candidates.append(u)
            if len(extract_candidates) >= 5:
                break
        if extract_candidates:
            print(f"Tavily Conditional Credit 3/3: /extract basic on {len(extract_candidates)} curated URL(s)")
            try:
                ext = call_worker(origin, token, "tavily-extract", {
                    "urls": extract_candidates[:5],
                    "extract_depth": "basic",
                    "include_usage": True,
                })
                tavily_credits += int(ext.get("usage_credits") or 1)
                ext_map = {str(r.get("url")): str(r.get("raw_content") or "") for r in (ext.get("results") or [])}
                existing_urls = {str(i.get("url")) for i in collected}
                for item in collected:
                    raw = ext_map.get(str(item.get("url")), "")
                    if raw:
                        item["deep_excerpt"] = normalize_excerpt_text(raw[:2200])
                for u in user_urls:
                    if u in ext_map and u not in existing_urls:
                        host = urlparse(u).netloc.replace("www.", "") or "User Source"
                        collected.insert(0, {
                            "source_type": "article",
                            "pass_origin": "user",
                            "title": f"User-supplied source ({host})",
                            "url": u,
                            "publisher": host,
                            "published_date": "",
                            "excerpt": normalize_excerpt_text(ext_map[u][:1400]),
                            "deep_excerpt": normalize_excerpt_text(ext_map[u][:2200]),
                        })
            except Exception as exc:
                print(f"Tavily extract skipped ({exc.__class__.__name__})")
    elif not used_fallback_search:
        print(f"Tavily Credit 3 saved! ({rich_body_hits} hits already have rich markdown body; credits={tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN})")

    # Carry any inline markdown raw_content returned by basic search into deep_excerpt
    for item in collected:
        if not item.get("deep_excerpt") and item.get("raw_content"):
            item["deep_excerpt"] = normalize_excerpt_text(str(item["raw_content"])[:2200])
        item.pop("raw_content", None)

    tavily_credits = min(TAVILY_MAX_CREDITS_PER_RUN, tavily_credits)
    # Retrieve YouTube captions ONLY for user-supplied YT URLs (0 extra Tavily credits!)
    yt_urls: list[str] = [u for u in user_urls if extract_youtube_video_id(u)][:2]
    for yt_url in yt_urls:
        transcript = fetch_youtube_captions(yt_url, max_chars=1500)
        if not transcript:
            continue
        collected.insert(0, {
            "source_type": "video",
            "pass_origin": "user",
            "title": f"User-supplied YouTube video ({extract_youtube_video_id(yt_url)})",
            "url": yt_url,
            "publisher": "youtube.com",
            "published_date": "",
            "excerpt": transcript[:900],
            "transcript_excerpt": transcript,
        })

    deduped = dedupe_sources(collected)[:12]
    print(
        f"Tavily credits used: {tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN} | "
        f"include_domains={len(q1_include_domains)} | official={official_domains} | "
        f"excluded={len(exclude_domains)} weak domains | supadata={_SUPADATA_STATE['used']}/{SUPADATA_CALLS_CAP}"
    )
    print("Pass 5: Running 5-layer real publication date extraction chain...")
    verified: list[dict[str, Any]] = []
    for item in deduped:
        enriched = extract_verified_source_date(item, recency_mode=recency["mode"], allow_network=True)
        enriched["authority_score"] = score_domain_authority(str(enriched.get("url") or ""), official_domains=official_domains)
        print(
            f"  [{enriched['source_id']}] ({enriched.get('pass_origin', 'primary')}, auth={enriched['authority_score']}) {enriched['source_kind']} | {enriched['published_date']} "
            f"(layer={enriched['date_layer']}{', updated=' + enriched['date_updated'] if enriched['date_updated'] else ''}) | {enriched['publisher']}"
        )
        verified.append(enriched)
    return verified, tavily_credits, official_domains


# ---------------------------------------------------------------------------
# 3-Pass Gemini Synthesis (Shared Persona + Active Cutout Cue Metadata)
# ---------------------------------------------------------------------------

def run_three_pass_gemini(
    origin: str,
    token: str,
    job: dict[str, Any],
    pillar: dict[str, Any],
    recency: dict[str, Any],
    sources: list[dict[str, Any]],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip()
    instructions = str(job.get("user_instructions") or "").strip()
    custom_script = str(job.get("custom_script") or "").strip()
    script_mode = str(job.get("script_mode") or "").strip()
    language = str(job.get("language") or "hinglish").strip().lower()
    if language not in ("hinglish", "english"):
        language = "hinglish"
    voice_card = load_voice_style_card()
    voice_card_block = format_voice_card_prompt(voice_card, language)
    perf_hint = str(job.get("perf_hint") or "").strip()
    recent_titles = [str(h.get("headline") or "") for h in history[-12:]]

    # Gemini Pass 1: Evidence & Fact Auditor
    print("Gemini Pass 1/3: Evidence & 50-rule fact audit")
    audit_prompt = f"""{CREATOR_PERSONA_PROMPT}

You are the senior investigative Evidence & Fact Auditor for Engine 1 v4 (Daily 60-Second 9:16 Reels).
Audit every web report, PDF study excerpt, counter-evidence source, and YouTube caption/transcript snippet below.

RECENCY CONTEXT: {recency['label']} (current date: {CURRENT_MONTH_YEAR}). Always preserve each source's true publication date — never present an old study as breaking news.
HARD EXCLUSIONS (reject/avoid): {HARD_EXCLUSIONS}
50 EDITORIAL RULES:
{EDITORIAL_50_RULES}

PILLAR: {pillar['short_name']} — {pillar['focus']}
CREATION MODE: {creation_mode}
TOPIC: {topic or "Choose the sharpest structural insight backed by the strongest primary evidence."}
USER GUIDANCE: {instructions or "None"}
{f"PERFORMANCE HINT: {perf_hint}" if perf_hint else ""}
CUSTOM SCRIPT (if provided): {custom_script[:2000] if custom_script else "None"}
RECENT EPISODES (do not repeat): {json.dumps(recent_titles, ensure_ascii=False)}
GATHERED SOURCES (with verified dates): {json.dumps(sources, ensure_ascii=False)}

Return STRICT JSON only:
{{
  "chosen_angle": "",
  "core_thesis": "",
  "recommended_theme": "editorial_news|infra_tech|markets_capital|policy_power|mindset_agency",
  "chain_of_consequence": ["Trigger", "Physical/Structural Constraint", "Hidden Power or Margin Shift", "Consequence / Leverage"],
  "verified_facts": [
    {{
      "fact": "",
      "source_id": "1",
      "source_kind": "NEWS|REPORT/PDF|WEB|VIDEO",
      "published_date": "copied strictly from source",
      "verbatim_excerpt": "exact quote/snippet copied strictly from that source with clean spaces",
      "highlight_phrase": "short 4-9 word phrase inside verbatim_excerpt to sweep",
      "callout_value": "single crisp stat like '26.3 GW' or '₹33,000 cr' or ''",
      "callout_label": "2-3 word label like '2031-32 forecast' or ''",
      "is_risk_or_danger": false
    }}
  ],
  "strongest_counterpoint": "",
  "limitations_and_uncertainty": [""],
  "contradictions": [],
  "confidence": "High|Medium|Low — 1 crisp rationale"
}}"""
    audit = call_worker(origin, token, "gemini", {
        "prompt": audit_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 8192,
    }, timeout=180).get("parsed") or {}

    # Gemini Pass 2: Documentary Flow Restructurer (Dual-Script Hinglish)
    print(f"Gemini Pass 2/3: Observatory flow restructuring (language={language})")
    lang_directive = (
        "LANGUAGE = HINGLISH (DUAL-SCRIPT):\n"
        "- `spoken_display` / `spoken_text` / captions / `on_screen_text`: Natural sharp Roman Hinglish keeping technical terms, acronyms, brand names & numbers in crisp English (e.g., \"26.3 GW\", \"transformers\", \"pricing power\", \"₹33,000 crore\").\n"
        "- `tts_script`: Devanagari for Hindi words + English for technical terms/numbers so Indian neural voices pronounce naturally without garbling Roman spellings."
        if language == "hinglish"
        else "LANGUAGE = ENGLISH: Write crisp, sharp, analytical English for `spoken_display`, `spoken_text`, and `tts_script`."
    )
    niche_id = str(job.get("niche") or pillar.get("niche") or "automation_edge").strip().lower()
    niche_cfg = NICHES.get(niche_id, NICHES["automation_edge"])
    format_archetype = select_format_archetype(niche_id, job.get("persona_memory") or history, explicit=str(job.get("format_archetype") or ""))
    fmt_cfg = FORMAT_ARCHETYPES[format_archetype]
    persona_name = str(niche_cfg.get("persona_name") or pillar.get("persona_name") or "Verified Dark Systems")
    storm_brief = build_storm_brief(topic or pillar["search_seed"], niche_id, audit)

    if script_mode == "verbatim" and custom_script:
        script_directive = f"""CRITICAL VERBATIM LOCK: Keep the user's EXACT spoken words untouched — split cleanly into 6-12 timed scenes covering <=142 seconds (hard ceiling <=148.0s). DO NOT rewrite, paraphrase, or add spoken words!
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    elif script_mode == "polish" and custom_script:
        script_directive = f"""LIGHT POLISH MODE: Preserve the user's exact ideas, voice, and narrative sequence while structuring cleanly into **6-12 scenes** (`50-142s`, hard ceiling `<=148.0s`, no artificial 100-120 word cap) and verifying every claim.
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    else:
        dtier = job.get("duration_tier") or select_duration_tier(topic, instructions, len(sources))
        script_directive = (
            f"DYNAMIC DEEP-DIVE LENGTH (NO 1-MINUTE / 100-120 WORD CAP): "
            f"Target tier=`{dtier['tier']}` (**{dtier['min_s']}-{dtier['max_s']}s**, **{dtier['min_scenes']}-{dtier['max_scenes']} scenes**, "
            f"**{dtier['min_words']}-{dtier['max_words']} spoken words**, hard ceiling strictly **<=148.0s**). "
            "Take the full space the verified proof genuinely earns — zero rushing, zero filler."
        )

    flow_prompt = f"""{CREATOR_PERSONA_PROMPT}
{voice_card_block}

ACTIVE IDENTITY: **{persona_name}** ({niche_cfg['name']} / {niche_id})
{format_black_box_lens_prompt(niche_id)}
VOICE DIRECTIVE: {pillar['tone_hint']}
ROTATED FORMAT ARCHETYPE: **`{format_archetype}`** — {fmt_cfg['label']}
FORMAT RULE: {fmt_cfg['prompt_rule']}
PRIMARY FORMAT CARD TYPE: `{fmt_cfg['card_type']}`
RECENCY CONTEXT: {recency['label']} (current date: {CURRENT_MONTH_YEAR}). Label prior-year baselines explicitly.
BANNED AI CLICHES & JARGON (ZERO tolerance): {", ".join(BANNED_CLICHES + PLAIN_HINGLISH_BANNED_JARGON)}.

{lang_directive}

v6.0 "VERIFIED DARK SYSTEMS" & 4-BEAT SHADOW-TO-LEVERAGE ARC (NON-NEGOTIABLE):
- Include Matrix fields in JSON: `format_archetype`: "{format_archetype}", `persona_name`: "{persona_name}", `narrative_trap`, `signal`, `untangled_reality`, `tactical_teaching`: {{"name": "...", "rule": "..."}}, `execution_move_24h`, `self_assessment_cta`.
- 8th-grade Chai-Tapri Plain Hinglish for cold dark-system storytelling: short 6-14 word clauses, natural pauses (`—`, `,`, `?`), zero unexplained jargon.
- BAN weak bulletin/textbook openers ('SEBI ne circular nikala...', 'RBI ne...', 'Aaj hum baat karenge...', 'Globalization aur technology...', 'Is chapter mein...').
- **Beat 1 — The Illusion (Scene 1, 0-5s):** Attack the comfortable norm or surface narrative immediately.
- **Beat 2 — The Origin & Hidden Mechanism (Deep Core, middle scenes):** Trace documented origin/incentive + step-by-step machine mechanics with verified numbers, named entities, and primary proof.
- **Beat 3 — The Unseen Cost & Verified Counter-Reality:** Show how the crowd pays (salary, autonomy, purchasing power), while honestly reconciling verified counter-evidence strictly relevant to THIS topic ONLY (zero unrelated industry bleed!).
- **Beat 4 — The System-Cracking Lever & Blunt Debate (final 2 scenes):** Deliver 1 concrete non-obvious move (`cold_asymmetric_lever`) + Law Card + `execution_move_24h`, ending with a **topic-specific** 1-word debate choice matching this story's real dilemma (e.g., `TRUST or LOCK`, `EMI or CASH`, `AI or HUMAN` — NEVER reuse generic `OBEY or BUILD` unless the topic is literally obedience!) AND explicitly speaking `"Neeche comment mein 1 word likho."`.
- Strictly BAN "Follow me", "Follow for more", "Like and subscribe", "Share karo".
- `social_metadata.pinned_comment`: FULL 1-sentence provocative debate question ending with the two 1-word choices (NEVER just 1 word!).
- Also populate structured Amplified Dossier fields: `comparison_rows` (2-4 rows with `metric`, `baseline_or_old`, `current_2026`, `delta_or_takeaway`, `dimension`, `baseline_2023_2025`, `india_angle`, `global_angle`) and `viewer_takeaway_6_12m`.

{script_directive}
STORM 3-PERSPECTIVE PRE-WRITING BRIEF (MANDATORY):
{json.dumps(storm_brief, ensure_ascii=False)}
USER GUIDANCE: {instructions or "None"}
AUDITED EVIDENCE: {json.dumps(audit, ensure_ascii=False)}

Return STRICT JSON only:
{{
  "format_archetype": "{format_archetype}",
  "persona_name": "{persona_name}",
  "editorial": {{
    "headline": "",
    "summary": "",
    "why_it_matters": "",
    "implications": [],
    "limitations": [],
    "future_outlook": ""
  }},
  "event": {{
    "title": "", "description": "", "event_date": "",
    "event_location": "Global / India", "entities": [], "geographic_scope": "global"
  }},
  "cross_domain_chain": ["Illusion", "Origin / Mechanism", "Unseen Cost", "System-Cracking Lever"],
  "narrative_trap": "",
  "surface_cliche": "Obvious 1st-order headline everyone already repeats (BANNED from hook/thesis/takeaway)",
  "hidden_plumbing": "Exact 2nd/3rd-order institutional, financial, contractual, or psychological mechanism underneath",
  "silent_beneficiary_and_payer": "Who captures the asymmetric upside vs who silently absorbs the hidden cost",
  "cold_asymmetric_lever": "One concrete non-obvious positioning move or counter-protocol (zero platitudes)",
  "signal": "",
  "untangled_reality": "",
  "tactical_teaching": {{"name": "", "rule": ""}},
  "execution_move_24h": "",
  "self_assessment_cta": "",
  "comparison_rows": [
    {{"metric": "Metric / Aspect", "baseline_or_old": "Historical baseline", "current_2026": "2026 live figure", "delta_or_takeaway": "Key delta / takeaway", "dimension": "Metric / Aspect", "baseline_2023_2025": "Historical baseline", "india_angle": "India parallel", "global_angle": "Global benchmark"}}
  ],
  "viewer_takeaway_6_12m": "Concrete 6-12 month practical move for Indian professionals/builders/investors",
  "scenes": [
    {{
      "scene": 1, "time_range": "0:00-0:08",
      "spoken_text": "Roman Hinglish (or English)",
      "spoken_display": "Roman Hinglish (or English)",
      "tts_script": "Devanagari Hindi + English tech/numbers (or English)",
      "on_screen_text": "2-5 word kinetic beat",
      "accent_word": "1 exact word inside on_screen_text"
    }}
  ],
  "social_metadata": {{
    "youtube_title": "Shorts title <= 68 chars (zero banned clichés!)",
    "caption": "High-signal Reels caption + source credit",
    "pinned_comment": "Sharp debate question",
    "tags": ["5 to 7 niche hashtags without #"]
  }}
}}"""
    flow = call_worker(origin, token, "gemini", {
        "prompt": flow_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 12000,
    }, timeout=180).get("parsed") or {}

    # Gemini Pass 3: Art Director (3 Niche Visual Worlds + 5 Format Cards + 2-4 Cutouts + FLUX Cover)
    print(f"Gemini Pass 3/3: {persona_name} visual world, {format_archetype} layout card, 2-4 cutouts & FLUX cover")
    valid_sources_brief = [
        {
            "source_id": s["source_id"],
            "source_kind": s.get("source_kind", "WEB"),
            "publisher": s.get("publisher"),
            "published_date": s.get("published_date"),
            "date_updated": s.get("date_updated", ""),
            "title": s.get("title"),
        }
        for s in sources
    ]
    director_prompt = f"""{CREATOR_PERSONA_PROMPT}

You are the Art Director for Engine 1 v6.0 ("Verified Dark Systems").
{format_isolated_persona_prompt(niche_id)}
ACTIVE IDENTITY: **{persona_name}** ({niche_cfg['name']} — default theme `{niche_cfg['default_theme']}`)
VISUAL THEME DEFAULT: `{job.get('visual_theme') or niche_cfg['default_theme']}` (keep niche identity locked unless user overrode:
- `infra_tech`: Cyber-Noir Terminal — obsidian `#070B10` + electric cyan `#38BDF8`/`#00E5FF`, `SYS // CASE FILE`
- `markets_capital`: Classified Financial Dossier — charcoal slate `#0D0F12` + brushed gold `#EAB308`/`#D4AF37` + alert crimson `#EF4444`
- `mindset_agency`: Dark Archival Study — espresso-black `#0E0A08` + parchment ivory `#F5EFE2` + muted crimson/antique gold `#991B1B`/`#C8A252`)

FORMAT ARCHETYPE: **`{format_archetype}`** — MUST include at least ONE dedicated `{fmt_cfg['card_type']}` explainer card matching this episode's format!
Assign strong atmospheric, niche-matched `visual_query` prompts for every scene (2-4 concrete visual nouns).
Recommended visual domain cues for {niche_cfg['name']}: {niche_cfg['broll_cue']}.
NEVER use fruit, food, beach, vacation, party, or pet stock keywords.
For deeper Reels (>=7 scenes / >=75s), attach `article_cutout.show: true` on **2 to 4 scenes** (using REAL non-social `source_id` values with verified dates).
Attach crisp HTML/SVG `explainer` cards on 3-4 scenes using these templates:
- FORMAT CARDS (include `{fmt_cfg['card_type']}`!):
  * `{{"type": "money_trail", "kicker": "MONEY TRAIL", "title": "...", "nodes": [{{"role": "HABIT / NARRATIVE", "actor": "...", "note": "..."}}, {{"role": "FUNDING SOURCE", "actor": "...", "note": "..."}}, {{"role": "WHO PROFITS", "actor": "...", "note": "..."}}], "note": "..."}}`
  * `{{"type": "then_vs_now", "kicker": "THEN VS NOW", "title": "...", "delta_badge": "...", "then_label": "THEN // YEAR", "then_text": "...", "then_source": "...", "now_label": "NOW // 2026", "now_text": "...", "now_source": "..."}}`
  * `{{"type": "what_they_say_vs_mean", "kicker": "DECODED", "title": "...", "say_label": "WHAT THEY SAY", "say_text": "...", "mean_label": "WHAT THE DATA MEANS", "mean_text": "...", "source": "..."}}`
  * `{{"type": "myth_flip", "kicker": "MYTH FLIP", "title": "...", "myth_text": "...", "record_text": "...", "source": "..."}}`
  * `{{"type": "playbook_steps", "kicker": "BLUEPRINT", "title": "...", "steps": [{{"label": "STEP 01", "detail": "..."}}, {{"label": "STEP 02", "detail": "..."}}, {{"label": "STEP 03", "detail": "..."}}, {{"label": "HOW TO BREAK IT", "detail": "..."}}]}}`
- CORE EXPLAINERS:
  * `{{"type": "svg_trend_chart", "kicker": "DATA TREND", "title": "...", "chart_mode": "line|bar", "unit": "%", "delta_badge": "...", "points": [{{"year": "1990", "value": 5.5}}, {{"year": "2025", "value": 6.8}}], "source": "World Bank Open Data"}}`
  * `{{"type": "flowchart", "kicker": "MECHANISM", "title": "...", "steps": [{{"label": "...", "detail": "..."}}]}}`
  * `{{"type": "comparison_bars", "kicker": "DATA SHIFT", "title": "...", "delta_badge": "...", "bars": [{{"label": "...", "value": 10, "display": "10", "highlight": false}}], "note": "..."}}`
  * `{{"type": "stakeholder_map", "kicker": "INCENTIVE MAP", "title": "...", "cost_bearer": "...", "cost_detail": "...", "bottleneck_holder": "...", "bottleneck_detail": "...", "margin_capturer": "...", "margin_detail": "...", "note": "..."}}`
  * `{{"type": "case_timeline", "kicker": "DATE TRAIL", "title": "...", "events": [{{"date": "REAL SOURCE DATE", "label": "...", "source": "...", "is_recent": false}}], "note": "..."}}`
  * `{{"type": "law_card", "badge": "SYSTEM LEVER", "name": "...", "rule": "...", "execution_move_24h": "..."}}`

Preserve ALL 6-12 scenes from FLOW DRAFT (never compress back to 5!).
Set `video_script[].voice_cue` on EVERY scene (`dark_hook` | `tension_drop` | `origin_reveal` | `proof_cold` | `leverage_punch` | `debate_cta`).
Set `is_historical: true` on archival/historical scenes and use `article_cutout.mode = "archival_scan"` with `archival_image_url` when a `loc.gov` public-domain image is present.
Keep `on_screen_text` to **2-5 words MAX** (kinetic beats only).
Design a **minimalist 9:16 Cover** (`cover_config`) — 2-4 BOLD words, 1 accent_word, matte dark macro FLUX prompt with ZERO text/letters.

PILLAR: {pillar['name']} (id {pillar['id']})
LANGUAGE: {language}
RECENCY MODE: {recency['label']}
AUDITED EVIDENCE: {json.dumps(audit, ensure_ascii=False)}
FLOW DRAFT: {json.dumps(flow, ensure_ascii=False)}
VALID SOURCES: {json.dumps(valid_sources_brief, ensure_ascii=False)}

Return STRICT JSON only:
{{
  "pillar_id": {pillar['id']},
  "domain": "{pillar['name']}",
  "subdomain": "concise sub-angle",
  "mode": "Investigation",
  "format_archetype": "{format_archetype}",
  "persona_name": "{persona_name}",
  "visual_theme": "{job.get('visual_theme') or niche_cfg['default_theme']}",
  "recency_mode": "{recency['mode']}",
  "recency_label": "{recency['label']}",
  "event": {{ ... }},
  "editorial": {{ ... }},
  "cross_domain_chain": [],
  "narrative_trap": "Common surface misreading challenged by verified evidence",
  "signal": "Single crisp verified core signal",
  "untangled_reality": "Reconciled reality underneath the headline",
  "tactical_teaching": {{"name": "Memorable rule name", "rule": "1 crisp actionable sentence"}},
  "execution_move_24h": "One concrete move a viewer can execute within 24 hours",
  "self_assessment_cta": "Short 1-word debate prompt",
  "comparison_rows": [
    {{"metric": "Metric / Aspect", "baseline_or_old": "Historical baseline", "current_2026": "2026 live reading", "delta_or_takeaway": "Key delta / takeaway", "dimension": "Metric / Aspect", "baseline_2023_2025": "Historical baseline", "india_angle": "India parallel", "global_angle": "Global benchmark"}}
  ],
  "viewer_takeaway_6_12m": "Concrete 6-12 month practical implication for Indian professionals/builders/investors",
  "verification": {{
    "verified_claims": [],
    "unverified_claims": [],
    "contradictions": [],
    "limitations_and_uncertainty": [],
    "confidence": "",
    "review_required": true
  }},
  "cover_config": {{
    "title": "",
    "accent_word": "",
    "tone_badge": "gold",
    "flux_prompt": ""
  }},
  "video_config": {{
    "format": "reel_1080p",
    "language": "{language}",
    "visual_theme": "{job.get('visual_theme') or niche_cfg['default_theme']}",
    "voice_id": "{'hi-IN-MadhurNeural' if language == 'hinglish' else 'en-IN-PrabhatNeural'}",
    "voice_rate": "{niche_cfg['default_voice_rate']}",
    "voice_pitch": "-1Hz",
    "ambient_audio": true,
    "brand_handle": "@integrate.ais"
  }},
  "video_script": [
    {{
      "scene": 1,
      "time_range": "0:00-0:08",
      "spoken_text": "",
      "spoken_display": "",
      "tts_script": "",
      "on_screen_text": "",
      "accent_word": "",
      "visual_query": "",
      "tone_accent": "gold",
      "metric_badge": "",
      "explainer": null,
      "article_cutout": {{
        "show": false,
        "source_id": "",
        "cutout_type": "proof_crop",
        "highlight_quote": "",
        "highlight_phrase": "",
        "callout_value": "",
        "callout_label": ""
      }}
    }}
  ],
  "social_metadata": {{
    "youtube_title": "",
    "caption": "",
    "pinned_comment": "",
    "tags": []
  }}
}}"""
    final_draft = call_worker(origin, token, "gemini", {
        "prompt": director_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 12000,
    }, timeout=180).get("parsed") or {}

    if script_mode == "verbatim" and custom_script:
        flow_scenes = flow.get("scenes") or []
        final_scenes = final_draft.get("video_script") or []
        if flow_scenes and len(flow_scenes) == len(final_scenes):
            for fs, ds in zip(flow_scenes, final_scenes):
                if fs.get("spoken_text"):
                    ds["spoken_text"] = fs["spoken_text"]
                    ds["spoken_display"] = fs.get("spoken_display") or fs["spoken_text"]
                    ds["tts_script"] = fs.get("tts_script") or fs["spoken_text"]

    final_draft["format_archetype"] = str(final_draft.get("format_archetype") or format_archetype).strip().lower()
    if final_draft["format_archetype"] not in FORMAT_ARCHETYPES:
        final_draft["format_archetype"] = format_archetype
    final_draft["persona_name"] = str(final_draft.get("persona_name") or persona_name).strip()

    final_draft = rewrite_cliches_if_needed(origin, token, final_draft, script_mode)
    final_draft = run_editorial_audit_pass(origin, token, final_draft, sources, script_mode, language)
    hinglish_audit = audit_and_simplify_plain_hinglish(final_draft, script_mode=script_mode)
    print(f"Plain-Hinglish audit v5.3: {json.dumps(hinglish_audit, ensure_ascii=False)}")

    # Lock niche & default theme when explicitly provided
    forced_theme = str(job.get("visual_theme") or "").strip()
    chosen_theme = str(forced_theme or final_draft.get("visual_theme") or niche_cfg["default_theme"]).strip()
    if chosen_theme not in VALID_THEMES:
        chosen_theme = niche_cfg["default_theme"]
    final_draft["niche"] = niche_id
    final_draft["niche_label"] = niche_cfg["name"]
    final_draft["visual_theme"] = chosen_theme
    vcfg = final_draft.setdefault("video_config", {})
    vcfg["visual_theme"] = chosen_theme
    vcfg["language"] = language
    vcfg["voice_rate"] = niche_cfg["default_voice_rate"]
    vcfg.setdefault("brand_handle", "@integrate.ais")
    meta = final_draft.setdefault("metadata", {})
    meta["language"] = language

    # Carry audit verification fields & attach authoritative source dates to every cutout
    final_draft["recency_mode"] = recency["mode"]
    final_draft["recency_label"] = recency["label"]
    src_by_id = {str(s["source_id"]): s for s in sources}
    for s in final_draft.get("video_script") or []:
        if not s.get("spoken_display"):
            s["spoken_display"] = s.get("spoken_text", "")
        if not s.get("tts_script"):
            s["tts_script"] = s.get("spoken_display") or s.get("spoken_text", "")
        cut = s.get("article_cutout")
        if isinstance(cut, dict) and cut.get("show"):
            src = src_by_id.get(str(cut.get("source_id") or "").strip())
            if src:
                if _is_blacklisted_domain(str(src.get("url") or "")) or str(src.get("source_kind") or "").upper() == "VIDEO":
                    s["article_cutout"] = {"show": False}
                    continue
                cut["source_kind"] = src.get("source_kind", "WEB")
                cut["source_type"] = src.get("source_type", "article")
                cut["publisher"] = src.get("publisher")
                cut["headline"] = src.get("title")
                cut["url"] = src.get("url")
                cut["published_date"] = src.get("published_date", "Date unverified")
                cut["date"] = src.get("published_date", "Date unverified")
                cut["date_updated"] = src.get("date_updated", "")
                cut["date_pill"] = src.get("date_pill", "Date unverified")
                cut["date_layer"] = src.get("date_layer", "none")
                if cut.get("highlight_quote"):
                    cut["highlight_quote"] = normalize_excerpt_text(str(cut["highlight_quote"]))

    ver = final_draft.setdefault("verification", {})
    if not ver.get("limitations_and_uncertainty") and audit.get("limitations_and_uncertainty"):
        ver["limitations_and_uncertainty"] = audit["limitations_and_uncertainty"]
    if not ver.get("confidence") and audit.get("confidence"):
        ver["confidence"] = audit["confidence"]
    if not ver.get("contradictions") and audit.get("contradictions"):
        ver["contradictions"] = audit["contradictions"]

    from data_inspector import ensure_amplified_dossier_fields
    ensure_amplified_dossier_fields(final_draft, sources, audit=audit, flow=flow)
    attach_verified_claim_sources(final_draft, sources, audit=audit)

    pron_notes = detect_pronunciation_notes(final_draft)
    if pron_notes:
        lims = list(ver.get("limitations_and_uncertainty") or [])
        lims.extend(pron_notes)
        ver["limitations_and_uncertainty"] = lims[:20]

    final_draft["cover_spec"] = build_dynamic_cover_spec(final_draft, visual_history=job.get("visual_history"))
    final_draft.setdefault("cover_config", {})["flux_prompt"] = final_draft["cover_spec"]["flux_prompt"]
    final_draft["cover_config"].setdefault("title", final_draft["cover_spec"]["hook_headline"])
    return final_draft


DURATION_TIERS = {
    "sharp_expose": {"min_s": 50, "max_s": 70, "min_scenes": 6, "max_scenes": 7, "min_words": 140, "max_words": 185},
    "deep_dossier": {"min_s": 72, "max_s": 105, "min_scenes": 7, "max_scenes": 9, "min_words": 186, "max_words": 275},
    "full_architecture": {"min_s": 106, "max_s": 142, "min_scenes": 9, "max_scenes": 12, "min_words": 276, "max_words": 360},
}


def select_duration_tier(topic: str, instructions: str = "", source_count: int = 0) -> dict[str, Any]:
    """v6.0 dynamic duration tier selector (50s-142s, 6-12 scenes, hard ceiling <=148.0s)."""
    txt = f"{topic} {instructions}".lower()
    if any(k in txt for k in ("full", "history", "architecture", "system", "propaganda", "empire", "policy", "regulation", "playbook", "framework", "deep")) or source_count >= 7:
        tier = "full_architecture" if (source_count >= 9 or "full" in txt or "complete" in txt) else "deep_dossier"
    elif any(k in txt for k in ("quick", "short", "brief", "single", "one ")) and len(txt) < 100 and source_count < 4:
        tier = "sharp_expose"
    else:
        tier = "deep_dossier"
    return {"tier": tier, **DURATION_TIERS[tier]}


ETHICAL_RETENTION_PRINCIPLES = [
    "1. Curiosity gap — open a genuine unanswered question without clickbait",
    "2. Pattern interruption — shatter a conventional assumption in the first 3 seconds",
    "3. Cognitive fluency — plain, sharp language with zero academic jargon",
    "4. Narrative transportation — pull the listener inside a concrete situation",
    "5. Emotional contrast — juxtapose comfortable myth vs uncomfortable reality",
    "6. Zeigarnik effect — open a truthful loop bridging to Chapter N+1",
    "7. Self-relevance — make the mechanism immediately matter to the viewer's decisions",
    "8. Memory encoding — compress the lesson into a memorable named Law Card",
    "9. Verified social proof — cite only real institutional/historical context, never invented stats",
    "10. Identity & community formation — speak to high-agency thinkers who value evidence",
    "11. Concrete storytelling — replace abstractions with one vivid historical or business example",
    "12. Anticipation — telegraph the counter-intuitive twist before revealing it",
    "13. Clear information sequencing — Cause -> Mechanism -> Twist -> Principle -> Law Card + 24H Move",
]

BOOK_DOMAIN_DEFAULT_THEMES = {
    "Business, entrepreneurship and company building": "markets_capital",
    "Power, strategy, leadership and statecraft": "policy_power",
    "Wealth, investing and financial intelligence": "markets_capital",
    "Psychology and behavioural science": "mindset_agency",
    "Science, technology and artificial intelligence": "infra_tech",
    "Hidden Shelf — uncommon and high-leverage knowledge": "policy_power",
}


def _canon_url_for_claim(url: str) -> str:
    raw = str(url or "").strip()
    if not raw.startswith("http"):
        return ""
    try:
        parsed = urlparse(raw)
        host = parsed.netloc.lower().removeprefix("www.")
        path = parsed.path.rstrip("/")
        return f"{host}{path}"
    except Exception:
        return raw.lower().rstrip("/")


def match_claim_to_source(
    claim_text: str,
    sources: list[dict[str, Any]],
    *,
    source_id: str = "",
    source_url: str = "",
) -> dict[str, Any] | None:
    """Strictly match a claim to its exact source by ID, URL, or explicit host/domain mention. Never defaults to sources[0]."""
    srcs = [s for s in (sources or []) if isinstance(s, dict)]
    if not srcs:
        return None
    req_id = str(source_id or "").strip()
    if req_id:
        by_id = next((s for s in srcs if str(s.get("source_id") or "").strip() == req_id), None)
        if by_id:
            return by_id
    req_canon = _canon_url_for_claim(source_url)
    if req_canon:
        by_url = next((s for s in srcs if _canon_url_for_claim(str(s.get("url") or "")) == req_canon), None)
        if by_url:
            return by_url
    low_claim = str(claim_text or "").lower()
    if not low_claim:
        return None
    # Explicit URL inside claim text
    for u_match in re.findall(r"https?://[^\s)\]>]+", low_claim):
        c_u = _canon_url_for_claim(u_match.rstrip(".,;:"))
        if c_u:
            by_u = next((s for s in srcs if _canon_url_for_claim(str(s.get("url") or "")) == c_u), None)
            if by_u:
                return by_u
    # Exact publisher domain match (longest domain wins; require unique match)
    host_hits: list[tuple[int, dict[str, Any]]] = []
    for s in srcs:
        pub = str(s.get("publisher") or "").strip().lower().removeprefix("www.")
        host = ""
        try:
            host = urlparse(str(s.get("url") or "")).netloc.lower().removeprefix("www.")
        except Exception:
            host = ""
        cand_tokens = {t for t in (pub, host) if len(t) >= 4}
        for tok in cand_tokens:
            if tok in low_claim:
                host_hits.append((len(tok), s))
                break
    if host_hits:
        host_hits.sort(key=lambda x: x[0], reverse=True)
        top_len = host_hits[0][0]
        top_matches = [s for ln, s in host_hits if ln == top_len]
        if len(top_matches) == 1:
            return top_matches[0]
    return None


def attach_verified_claim_sources(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    *,
    audit: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Build exact claim -> source mappings in verification.verified_claim_sources without defaulting to sources[0]."""
    ver = draft.setdefault("verification", {})
    srcs = [s for s in (sources or []) if isinstance(s, dict)]
    audit_facts = list((audit or {}).get("verified_facts") or []) if isinstance(audit, dict) else []

    mappings: list[dict[str, Any]] = []
    seen_claims: set[str] = set()

    def _add_mapping(claim_str: str, src: dict[str, Any] | None) -> None:
        clean = re.sub(r"\s+", " ", str(claim_str or "").strip())
        if not clean:
            return
        key = clean.lower()
        if key in seen_claims:
            return
        seen_claims.add(key)
        mappings.append({
            "claim": clean[:320],
            "source_id": str(src.get("source_id") or "") if src else "",
            "publisher": str(src.get("publisher") or "") if src else "",
            "url": str(src.get("url") or "") if src else "",
            "published_date": str(src.get("published_date") or "Date unverified") if src else "",
        })

    # Prefer explicit source_id bindings from Audit Pass 1 verified_facts
    fact_lookup: list[tuple[str, dict[str, Any] | None]] = []
    for vf in audit_facts:
        if not isinstance(vf, dict):
            continue
        f_txt = str(vf.get("fact") or "").strip()
        if not f_txt:
            continue
        matched_src = match_claim_to_source(
            f_txt,
            srcs,
            source_id=str(vf.get("source_id") or ""),
            source_url=str(vf.get("url") or vf.get("source_url") or ""),
        )
        fact_lookup.append((f_txt, matched_src))

    raw_claims = list(ver.get("verified_claims") or [])
    normalized_claim_strings: list[str] = []
    for rc in raw_claims:
        if isinstance(rc, dict):
            c_txt = str(rc.get("claim") or rc.get("fact") or rc.get("text") or "").strip()
            if not c_txt:
                continue
            normalized_claim_strings.append(c_txt)
            matched_src = match_claim_to_source(
                c_txt,
                srcs,
                source_id=str(rc.get("source_id") or ""),
                source_url=str(rc.get("url") or rc.get("source_url") or ""),
            )
            _add_mapping(c_txt, matched_src)
        else:
            c_txt = str(rc or "").strip()
            if not c_txt:
                continue
            normalized_claim_strings.append(c_txt)
            matched_src = match_claim_to_source(c_txt, srcs)
            if not matched_src and fact_lookup:
                c_words = {w for w in re.findall(r"[a-z0-9]{4,}", c_txt.lower())}
                best_score = 0
                best_src: dict[str, Any] | None = None
                tied = False
                for f_txt, f_src in fact_lookup:
                    if not f_src:
                        continue
                    f_words = {w for w in re.findall(r"[a-z0-9]{4,}", f_txt.lower())}
                    overlap = len(c_words & f_words)
                    if overlap > best_score:
                        best_score = overlap
                        best_src = f_src
                        tied = False
                    elif overlap == best_score and overlap > 0 and best_src and best_src.get("url") != f_src.get("url"):
                        tied = True
                if best_score >= 3 and not tied:
                    matched_src = best_src
            _add_mapping(c_txt, matched_src)

    if not normalized_claim_strings and fact_lookup:
        for f_txt, f_src in fact_lookup[:10]:
            normalized_claim_strings.append(f_txt)
            _add_mapping(f_txt, f_src)

    ver["verified_claims"] = normalized_claim_strings[:15]
    ver["verified_claim_sources"] = mappings[:15]
    return mappings


def validate_book_chapter_draft(draft: dict[str, Any]) -> dict[str, Any]:
    """Validate Book Studio v6.0 3.0-4.5 min Dark Systems depth (8-12 scenes, 420-650 words, <=285s, voice_cue)."""
    allowed_cues = ("dark_hook", "origin_reveal", "proof_cold", "leverage_punch")
    script = list(draft.get("video_script") or [])
    scene_count = len(script)
    spoken_text = " ".join(
        str(s.get("spoken_display") or s.get("spoken_text") or "")
        for s in script
        if isinstance(s, dict)
    )
    word_count = len(re.findall(r"[A-Za-z0-9\u0900-\u097F']+", spoken_text))
    # Hinglish narration runs ~2.3-2.5 words/sec at +2% / 0.99x pace -> ~2.35 wps estimate
    est_duration_sec = round(word_count / 2.35, 1) if word_count else 0.0
    missing_voice_cues: list[int] = []
    for idx, sc in enumerate(script, start=1):
        if not isinstance(sc, dict):
            continue
        cue = str(sc.get("voice_cue") or "").strip().lower()
        if cue not in allowed_cues and cue != "tension_drop":
            missing_voice_cues.append(idx)
    issues: list[str] = []
    if not (8 <= scene_count <= 12):
        issues.append(f"scene_count={scene_count} outside target 8-12")
    if not (420 <= word_count <= 650):
        issues.append(f"word_count={word_count} outside target 420-650")
    if est_duration_sec > 285.0:
        issues.append(f"est_duration_sec={est_duration_sec} exceeds hard ceiling 285s")
    elif est_duration_sec < 180.0 and word_count > 0:
        issues.append(f"est_duration_sec={est_duration_sec} below target 180s")
    if missing_voice_cues:
        issues.append(f"missing_voice_cues={missing_voice_cues}")
    return {
        "ok": len(issues) == 0,
        "scene_count": scene_count,
        "word_count": word_count,
        "est_duration_sec": est_duration_sec,
        "hard_cap_sec": 285.0,
        "missing_voice_cues": missing_voice_cues,
        "issues": issues,
    }


def build_book_studio_stage_c_prompt(
    *,
    title: str,
    author: str,
    book_id: str,
    chapter_num: int,
    resolved_ch_title: str,
    book_domain: str,
    resolved_theme: str,
    visual_look_override: str,
    special_instructions: str,
    raw_context: str,
    language: str,
    loc_book_hits: list[dict[str, Any]],
    deconstruction: dict[str, Any],
) -> str:
    """Build the locked v6.0 Dark-Systems 3.0-4.5 min Book Studio Stage C prompt using hidden_library persona."""
    persona_block = format_isolated_persona_prompt("hidden_library")
    voice_block = format_voice_card_prompt(load_voice_style_card(), language)
    storm_brief = build_storm_brief(f"{title} Ch {chapter_num}: {resolved_ch_title}", "hidden_library", deconstruction)
    ch_suffix = f": {resolved_ch_title}" if resolved_ch_title else ""
    return f"""{CREATOR_PERSONA_PROMPT}
{persona_block}
{format_black_box_lens_prompt("hidden_library")}
STORM 3-PERSPECTIVE PRE-WRITING BRIEF (MANDATORY):
{json.dumps(storm_brief, ensure_ascii=False)}
{voice_block}

You are Stage C (Episode Scriptwriter & Widescreen 16:9 Archival Director) for THE HIDDEN LIBRARY (v6.0 Verified Dark Systems Masterclass).
Embody **The Midnight Archivist**: cold, analytical, exposing hidden power laws, psychological engineering, and systemic leverage in plain everyday Hinglish — ZERO generic self-help fluff.
Write a calm, atmospheric, story-rich Hinglish chapter breakdown for **1920x1080 (16:9 Landscape)** video.
TARGET DURATION: **180-270 seconds (3.0-4.5 min)** — HARD CEILING: **<= 285.0s**.
TARGET SPOKEN WORDS: **420-650 Hinglish words** across **8-12 scenes** strictly following the **5-Beat Masterclass flow**.
STRICT CLEAN DELIVERY RULES:
- **NO quizzes**, **NO LMS JSON bundles**, **NO social captions**, **NO hashtags**, **NO 'Neeche comment mein 1 word likho'**, **NO Follow/Like/Subscribe CTAs**, **NO PINNED COMMENT**.
- **NEVER** request generic corporate B-roll! Assign story-driven dark archival visuals per scene directly from the narrative:
  * Historical/real-world beats: `loc.gov` / Wikimedia archival scan (`article_cutout.mode = "archival_scan"`, `is_historical: true`).
  * Conceptual/psychological beats: bespoke Dark Archival noir ink/charcoal illustration metaphor in `visual_query`.
  * Framework/principle beats: `flowchart`, `svg_trend_chart`, `then_vs_now`, `myth_flip`, or stamped `law_card`.
- Persistent frame chrome already renders Top-Left **Author Name** (`{author}`) + Top-Right **Book Title · CH. {chapter_num:02d}** (`{title} · CH. {chapter_num:02d}`).
- Set `video_script[].voice_cue` on EVERY scene using strictly: `dark_hook` | `origin_reveal` | `proof_cold` | `leverage_punch` (for Sarvam story-adaptive prosody).

BOOK: "{title}" by {author} — CHAPTER {chapter_num}{ch_suffix}
DOMAIN: {book_domain}
VISUAL THEME TO APPLY: {resolved_theme} (User override: {visual_look_override or "archival noir default"})
USER SPECIAL INSTRUCTIONS (MUST OBEY): {special_instructions or "None"}
USER RAW CONTEXT TO RESPECT: {raw_context[:1800] or "None"}
LANGUAGE: {language} (dual-script Hinglish: Roman Hinglish `spoken_display` + Devanagari `tts_script` when hinglish; crisp natural English when english).
ARCHIVAL SOURCES (0-credit LOC public-domain hits if found): {json.dumps(loc_book_hits, ensure_ascii=False)}

STAGE B DECONSTRUCTION (keep Author Claims vs Editorial Commentary distinct):
{json.dumps(deconstruction, ensure_ascii=False)}

5-BEAT MASTERCLASS FLOW (8 to 12 scenes, 420-650 words, 180-270s total, hard cap <= 285s):
- Beat 1 — Chapter Title Plate (0-6s, Scene 1): Atmospheric cold-open line + Author/Book/Chapter anchor (`voice_cue: "dark_hook"`).
- Beat 2 — Core Problem / Illusion (Scenes 2-3): Why smart people fall into the psychological/systemic trap this chapter diagnoses (`voice_cue: "dark_hook"` or `"origin_reveal"`).
- Beat 3 — Deep Mechanism & Historical Origin (Scenes 4-6): Primary archival origin, power law mechanism, mental-model diagram, or verified archival scan (`voice_cue: "origin_reveal"` or `"proof_cold"`).
- Beat 4 — Modern System Application (Scenes 7-9): How the exact same mechanism runs inside 2026 institutions, markets, and tech platforms (`svg_trend_chart`, `then_vs_now`, or `myth_flip`; `voice_cue: "proof_cold"`).
- Beat 5 — Chapter Lock-In Law (Final 1-2 scenes): Stamped `law_card` (`name` + `rule` + `execution_move_24h`) + quiet closing reflection leading naturally to Chapter {chapter_num + 1} (`voice_cue: "leverage_punch"`). ZERO comment/like/share CTAs.

Return STRICT JSON only:
{{
  "content_kind": "book_chapter",
  "book_id": "{book_id}",
  "book_title": "{title}",
  "book_author": "{author}",
  "chapter_number": {chapter_num},
  "chapter_title": "{resolved_ch_title}",
  "domain": "{book_domain}",
  "visual_theme": "{resolved_theme}",
  "editorial": {{"headline": "", "summary": "", "why_it_matters": "", "limitations": []}},
  "narrative_trap": "",
  "surface_cliche": "Obvious 1st-order headline everyone already repeats (BANNED from hook/thesis/takeaway)",
  "hidden_plumbing": "Exact 2nd/3rd-order institutional, financial, contractual, or psychological mechanism underneath",
  "silent_beneficiary_and_payer": "Who captures the asymmetric upside vs who silently absorbs the hidden cost",
  "cold_asymmetric_lever": "One concrete non-obvious positioning move or counter-protocol (zero platitudes)",
  "signal": "",
  "untangled_reality": "",
  "tactical_teaching": {{"name": "", "rule": ""}},
  "execution_move_24h": "",
  "cover_config": {{
    "title": "2-4 WORD BOLD TITLE",
    "accent_word": "",
    "tone_badge": "antique_gold",
    "flux_prompt": "dark archival noir ink and charcoal editorial illustration, 16:9 widescreen, zero text, zero letters, negative space for title"
  }},
  "video_config": {{
    "format": "landscape_1080p",
    "language": "{language}",
    "voice_id": "{'hi-IN-MadhurNeural' if language == 'hinglish' else 'en-IN-PrabhatNeural'}",
    "voice_rate": "+2%",
    "voice_pitch": "+0Hz",
    "ambient_audio": true,
    "brand_handle": "@integrate.ais"
  }},
  "video_script": [
    {{
      "scene": 1, "time_range": "0:00-0:06", "beat_label": "CHAPTER PLATE",
      "spoken_text": "", "spoken_display": "", "tts_script": "",
      "on_screen_text": "", "accent_word": "", "visual_query": "",
      "voice_cue": "dark_hook", "is_historical": true,
      "tone_accent": "gold", "metric_badge": "", "explainer": null,
      "article_cutout": {{"show": false}}
    }}
  ],
  "social_metadata": {{"youtube_title": "{title} — Ch. {chapter_num:02d}{ch_suffix}", "caption": "", "pinned_comment": "", "tags": []}}
}}"""


def run_book_chapter_pipeline(
    origin: str,
    token: str,
    job: dict[str, Any],
) -> dict[str, Any]:
    """Book Studio v6.0 ('Verified Dark Systems' — 9:00 PM IST & on-demand): 16:9 5-Beat Masterclass.

    Clean 3-stage modular handoff (0 Tavily credits by default):
    - Stage A: Whole-Book Intelligence (`book_master_map:<book_id>`).
    - Stage B: Chapter Deconstruction + Raw User Context Merge (separates Author Claims vs Editorial Commentary).
    - Stage C: Midnight Archivist 5-Beat Masterclass (180-270s, hard cap <=285s, 420-650 Hinglish words, 8-12 scenes).
    """
    book = job.get("book") or {}
    book_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(book.get("id") or "book"))
    chapter_num = max(1, int(job.get("chapter_number") or 1))
    chapter_title_in = str(job.get("chapter_title") or "").strip()
    title = str(book.get("title") or "").strip()
    author = str(book.get("author") or "").strip()
    edition = book.get("edition") or None
    book_domain = str(book.get("domain") or "Business, entrepreneurship and company building").strip()
    reading_seq = book.get("reading_sequence")
    if not title:
        raise RuntimeError("No approved book found in book_syllabus. Add one via Telegram or free-form prompt.")

    raw_context = str(job.get("raw_context") or "").strip()[:3200]
    visual_look_override = str(job.get("visual_look_override") or "").strip()[:180]
    special_instructions = str(job.get("special_instructions") or "").strip()[:1200]
    combine_active = bool(job.get("combine_with_active_draft"))
    active_draft_ctx = job.get("active_draft_context") if combine_active else None

    default_theme = str(book.get("default_theme") or BOOK_DOMAIN_DEFAULT_THEMES.get(book_domain) or "mindset_agency")
    resolved_theme = str(job.get("resolved_theme") or default_theme).strip()
    if resolved_theme not in VALID_THEMES:
        resolved_theme = default_theme if default_theme in VALID_THEMES else "mindset_agency"

    lang_raw = str(job.get("language_override") or job.get("language") or "hinglish").strip().lower()
    language = "english" if lang_raw == "english" else "hinglish"

    tavily_credits = 0
    routing_log: list[str] = ["deterministic:book_isolation_guard(0)"]

    # Check if chapter title is already verified in syllabus or cached master map
    known_chapters = list(book.get("chapters") or [])
    matched_ch = next((c for c in known_chapters if int(c.get("number") or 0) == chapter_num and c.get("title")), None)
    master_map = job.get("book_master_map")
    has_cached_map = isinstance(master_map, dict) and bool(master_map.get("core_thesis"))
    need_toc_lookup = (not matched_ch) or (not has_cached_map)

    chapter_sources: list[dict[str, Any]] = []
    # v6.0 Zero-Waste Lock: standard Hidden Library Book Studio uses 0 Tavily credits unless explicitly forced with budget > 0!
    if need_toc_lookup and bool(job.get("force_web_lookup")) and int(job.get("tavily_credits_budget") or 0) > 0:
        try:
            sr = call_worker(origin, token, "tavily-search", {
                "query": f'"{title}" "{author}" table of contents chapter {chapter_num} summary',
                "max_results": 4,
                "search_depth": "basic",
                "topic": "general",
                "exclude_domains": TAVILY_EXCLUDE_DOMAINS,
                "include_usage": True,
            })
            tavily_credits += int(sr.get("usage_credits") or 1)
            chapter_sources = sr.get("results") or []
            routing_log.append("tavily_basic:toc_verify(1)")
        except Exception as exc:
            print(f"Book chapter Tavily lookup skipped ({exc.__class__.__name__})")
    else:
        routing_log.append("cache:zero_tavily_book_studio(0)")

    # ------------------------------------------------------------------
    # STAGE A — Whole-Book Intelligence (`book_master_map:<book_id>`)
    # ------------------------------------------------------------------
    if not has_cached_map:
        print(f"Stage A: Synthesizing Whole-Book Master Map for '{title}' ({author})...")
        map_prompt = f"""{CREATOR_PERSONA_PROMPT}
{format_isolated_persona_prompt("hidden_library")}
You are Stage A (Whole-Book Intelligence) for THE HIDDEN LIBRARY (Book Studio v6.0 — Verified Dark Systems).
Zero fabricated quotes, zero invented chapter titles — label any uncertain TOC detail plainly.

BOOK: "{title}" by {author}
EDITION: {edition or "Unverified / standard"}
DOMAIN: {book_domain}
DECLARED CHAPTER COUNT: {book.get('chapter_count') or "unverified"}
KNOWN CHAPTERS: {json.dumps(known_chapters[:20], ensure_ascii=False)}
WEB SNIPPETS (1 basic lookup): {json.dumps(chapter_sources[:4], ensure_ascii=False)}

Return STRICT JSON only:
{{
  "book_id": "{book_id}",
  "title": "{title}",
  "author": "{author}",
  "domain": "{book_domain}",
  "core_thesis": "1-2 sentence complete thesis of the entire book",
  "argument_arc": "How the book builds from opening premise to conclusion",
  "core_frameworks": ["3-6 named mental models or frameworks"],
  "recurring_examples": ["2-5 recurring historical/business cases used in the book"],
  "core_concepts": ["5-8 core concepts across the book"],
  "chapter_map": [{{"number": 1, "title": "verified title or labeled uncertain", "summary": "1 line", "connects_to_next": "1 line logic bridge"}}],
  "uncertainty_note": "State plainly if edition/chapter numbering needs verification"
}}"""
        master_map = call_worker(origin, token, "gemini", {
            "prompt": map_prompt,
            "mode": "deep",
            "response_json": True,
            "max_output_tokens": 4096,
        }, timeout=120).get("parsed") or {}
        routing_log.append("deep_chain:stage_a_book_master_map")
    else:
        routing_log.append("cache:stage_a_book_master_map(0)")

    # Resolve verified chapter title if available
    ch_title = chapter_title_in or (str(matched_ch.get("title") or "") if matched_ch else "")
    if not ch_title:
        for cm in (master_map.get("chapter_map") or []):
            if int(cm.get("number") or 0) == chapter_num and cm.get("title"):
                ch_title = str(cm["title"]).strip()
                break

    # ------------------------------------------------------------------
    # STAGE B — Chapter Deconstruction + Raw User Context Merge
    # ------------------------------------------------------------------
    print(f"Stage B: Deconstructing '{title}' Ch {chapter_num} ({ch_title or 'unverified title'})...")
    decon_prompt = f"""{CREATOR_PERSONA_PROMPT}
{format_isolated_persona_prompt("hidden_library")}
You are Stage B (Chapter Deconstruction & Context Merge) for THE HIDDEN LIBRARY (Book Studio v6.0 — Verified Dark Systems).
Strictly separate the AUTHOR'S CORE ARGUMENTS from EDITORIAL COMMENTARY.
Flag uncertain/disputed historical or scientific claims plainly. Zero full-chapter reproduction, zero fabricated verbatim quotes.

BOOK: "{title}" by {author} | CHAPTER {chapter_num}{f': {ch_title}' if ch_title else ''}
DOMAIN: {book_domain}
WHOLE-BOOK MASTER MAP (Stage A): {json.dumps(master_map, ensure_ascii=False)}
USER RAW CONTEXT / NOTES (integrate faithfully if present): {raw_context or "None supplied"}
USER SPECIAL INSTRUCTIONS: {special_instructions or "None supplied"}
USER VISUAL LOOK OVERRIDE: {visual_look_override or "None supplied"}
EXPLICIT ACTIVE NEWS MERGE (ONLY when owner asked): {json.dumps(active_draft_ctx, ensure_ascii=False) if active_draft_ctx else "ISOLATED — DO NOT REFERENCE ANY NEWS DRAFT"}
WEB SNIPPETS: {json.dumps(chapter_sources[:4], ensure_ascii=False)}

Return STRICT JSON only:
{{
  "chapter_title": "{ch_title}",
  "prior_chapter_callback": "1 line callback if Chapter > 1, else empty string",
  "next_chapter_bridge": "Truthful Zeigarnik teaser leading to Chapter {chapter_num + 1}",
  "logical_spine": {{
    "cause": "",
    "mechanism": "",
    "counter_intuitive_twist": "",
    "psychological_principle": ""
  }},
  "author_arguments": ["3-5 distilled arguments made by {author}, non-verbatim"],
  "editorial_commentary": ["2-4 independent observations, modern limits, or India/global parallels"],
  "narrative_trap": "Common misreading or belief challenged by this chapter",
  "key_concepts": ["3-6 crisp concepts"],
  "transformative_examples": ["1-2 concrete historical or business illustrations (paraphrased, never fabricated quotes)"],
  "tactical_teaching": {{"name": "Memorable named law/rule", "rule": "1 crisp actionable sentence"}},
  "execution_move_24h": "One concrete action a listener can run within 24 hours",
  "disputed_or_uncertain_claims": ["List any disputed empirical claims, survivorship bias, or unverified chapter numbering"]
}}"""
    deconstruction = call_worker(origin, token, "gemini", {
        "prompt": decon_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 4096,
    }, timeout=120).get("parsed") or {}
    routing_log.append("deep_chain:stage_b_chapter_deconstruction")
    resolved_ch_title = str(deconstruction.get("chapter_title") or ch_title or "").strip()

    # ------------------------------------------------------------------
    # STAGE C — Pillar 3 Course-Ready 5-Beat Masterclass (16:9, 180-270s, cap <=285s, 420-650w, 8-12 scenes)
    # ZERO quizzes, ZERO LMS JSON, ZERO captions/hashtags/comment CTAs!
    # ------------------------------------------------------------------
    loc_book_hits = fetch_loc_historical_archives(f"{title} {author} {resolved_ch_title}".strip(), max_results=2, timeout=8)
    if loc_book_hits:
        chapter_sources.extend(loc_book_hits)
        routing_log.append(f"loc_gov_archive:{len(loc_book_hits)}(0)")
    print("Stage C: Writing 5-beat 16:9 masterclass (180-270s, 420-650w, 8-12 scenes, clean archival delivery)...")
    ch_prompt = build_book_studio_stage_c_prompt(
        title=title,
        author=author,
        book_id=book_id,
        chapter_num=chapter_num,
        resolved_ch_title=resolved_ch_title,
        book_domain=book_domain,
        resolved_theme=resolved_theme,
        visual_look_override=visual_look_override,
        special_instructions=special_instructions,
        raw_context=raw_context,
        language=language,
        loc_book_hits=loc_book_hits,
        deconstruction=deconstruction,
    )
    draft = call_worker(origin, token, "gemini", {
        "prompt": ch_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 12000,
    }, timeout=180).get("parsed") or {}
    routing_log.append("deep_chain:stage_c_5beat_masterclass")

    # Enforce strict Book Studio voice_cue defaults & validate 3.0-4.5 min depth
    book_script_items = list(draft.get("video_script") or [])
    total_bk_scenes = len(book_script_items)
    for b_idx, b_sc in enumerate(book_script_items):
        if not isinstance(b_sc, dict):
            continue
        cur_cue = str(b_sc.get("voice_cue") or "").strip().lower()
        if cur_cue not in ("dark_hook", "origin_reveal", "proof_cold", "leverage_punch"):
            if b_idx == 0:
                b_sc["voice_cue"] = "dark_hook"
            elif b_idx == total_bk_scenes - 1:
                b_sc["voice_cue"] = "leverage_punch"
            elif b_idx < max(2, total_bk_scenes // 2):
                b_sc["voice_cue"] = "origin_reveal"
            else:
                b_sc["voice_cue"] = "proof_cold"
    draft["video_script"] = book_script_items
    draft["book_studio_validation"] = validate_book_chapter_draft(draft)

    # Enforce strict Book Studio metadata & isolation fields
    draft["content_kind"] = "book_chapter"
    draft["niche"] = "hidden_library"
    draft["niche_label"] = NICHES["hidden_library"]["name"]
    draft["pillar_id"] = None
    draft["category"] = "book_chapter"
    draft["book_id"] = book_id
    draft["book_title"] = title
    draft["book_author"] = author
    draft["book_edition"] = edition
    draft["reading_sequence"] = reading_seq
    draft["domain"] = book_domain
    draft["chapter_number"] = chapter_num
    draft["chapter_title"] = resolved_ch_title
    draft["visual_theme"] = resolved_theme
    draft["raw_context"] = raw_context[:1200]
    draft["visual_look_override"] = visual_look_override
    draft["special_instructions"] = special_instructions[:800]
    draft["author_arguments"] = deconstruction.get("author_arguments") or []
    draft["editorial_commentary"] = deconstruction.get("editorial_commentary") or []
    draft["key_concepts"] = deconstruction.get("key_concepts") or master_map.get("core_concepts") or []
    draft["psychological_principles"] = [p.split(" — ")[0] for p in ETHICAL_RETENTION_PRINCIPLES]
    draft["transformative_examples"] = deconstruction.get("transformative_examples") or []
    draft["disputed_claims"] = deconstruction.get("disputed_or_uncertain_claims") or []
    draft["narrative_trap"] = draft.get("narrative_trap") or deconstruction.get("narrative_trap") or ""
    if not isinstance(draft.get("tactical_teaching"), dict) or not draft["tactical_teaching"].get("name"):
        draft["tactical_teaching"] = deconstruction.get("tactical_teaching") or {}
    draft["execution_move_24h"] = draft.get("execution_move_24h") or deconstruction.get("execution_move_24h") or ""
    draft["book_master_map"] = master_map
    draft["routing_receipt"] = routing_log
    draft["tavily_credits_est"] = tavily_credits
    draft["tavily_credits_used"] = tavily_credits
    # Minimal Slot-3 Pillar 3 output: NO captions, NO hashtags, NO comment CTAs, NO pinned_comment!
    clean_ch_title = f"{title} — Ch. {chapter_num:02d}{f': {resolved_ch_title}' if resolved_ch_title else ''}"
    draft["social_metadata"] = {"youtube_title": clean_ch_title, "caption": "", "pinned_comment": "", "tags": []}
    draft["self_assessment_cta"] = ""
    draft["persona_name"] = get_niche_persona("hidden_library").get("persona_name") or "The Midnight Archivist"
    draft["advances_cursor"] = bool(job.get("advances_cursor", False))
    draft["is_custom_book"] = bool(book.get("is_custom_book", False))
    draft["cover_spec"] = build_dynamic_cover_spec(draft, visual_history=job.get("visual_history"))
    draft.setdefault("cover_config", {})["flux_prompt"] = draft["cover_spec"]["flux_prompt"]
    draft["cover_config"].setdefault("title", draft["cover_spec"]["hook_headline"])
    attach_verified_claim_sources(draft, chapter_sources)
    print(f"Book Chapter v6.0 routing receipt: {routing_log} | Tavily credits: {tavily_credits} | validation: {draft['book_studio_validation']}")

    delivered = call_worker(origin, token, "deliver", {
        "draft": draft,
        "sources": chapter_sources,
        "niche": "hidden_library",
        "pillar_id": None,
        "creation_mode": "book_chapter",
        "content_kind": "book_chapter",
        "book_id": book_id,
        "chapter_number": chapter_num,
        "book_master_map": master_map,
        "recency_mode": "deep_research",
        "recency_label": f"THE HIDDEN LIBRARY · {title} · Ch {chapter_num}",
        "visual_theme": resolved_theme,
        "language": language,
        "runner": "github_book_studio_v7.0",
    }, timeout=120)
    return delivered


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True, help="Path to job.json")
    args = parser.parse_args()

    token = os.getenv("ENGINE_INTERNAL_SECRET", "").strip() or os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("ENGINE_INTERNAL_SECRET or TELEGRAM_BOT_TOKEN secret is required to sign callbacks to the Cloudflare Worker.")

    job = json.loads(args.job.read_text(encoding="utf-8"))
    raw_origin = str(job.get("worker_origin") or "https://video.peacefulife0.workers.dev").strip()
    origin = validate_worker_origin(raw_origin)
    creation_mode = str(job.get("creation_mode") or "topic").strip().lower()
    if creation_mode == "book_chapter":
        try:
            delivered = run_book_chapter_pipeline(origin, token, job)
            print("BOOK CHAPTER DELIVERED OK:", json.dumps(delivered, ensure_ascii=False))
            return
        except Exception as exc:
            print(f"BOOK CHAPTER RESEARCH FAILED: {exc}")
            try:
                call_worker(origin, token, "error", {"message": str(exc)[:220]})
            except Exception:
                pass
            raise

    pillar_id = int(job.get("pillar_id") or 1)
    pillar = PILLARS.get(pillar_id, PILLARS[1])
    recency = classify_recency_mode(job, pillar)
    dur_tier = select_duration_tier(str(job.get("topic") or ""), str(job.get("user_instructions") or ""))

    try:
        print(f"Starting deep research v5.0 | mode={creation_mode} | pillar={pillar['id']} | tier={dur_tier['tier']} ({dur_tier['min_s']}-{dur_tier['max_s']}s) | lang={job.get('language', 'hinglish')} | {recency['label']}")
        history_resp = call_worker(origin, token, "story-history", {})
        history = history_resp.get("history") or []

        sources, tavily_credits, official_domains = gather_multiplatform_sources(origin, token, job, pillar, recency)
        dur_tier = select_duration_tier(str(job.get("topic") or ""), str(job.get("user_instructions") or ""), len(sources))
        print(
            f"Gathered {len(sources)} unique sources | official_domains={official_domains} | tier={dur_tier['tier']} ({dur_tier['min_words']}-{dur_tier['max_words']}w) | "
            f"counter_evidence: {sum(1 for s in sources if s.get('pass_origin') == 'counter_evidence')} | "
            f"verified dates: {sum(1 for s in sources if s.get('date_status') == 'verified')} | "
            f"videos with captions: {sum(1 for s in sources if s.get('transcript_excerpt'))}"
        )

        if not sources and job.get("creation_mode") != "script_verbatim":
            raise RuntimeError("No credible sources returned from multi-platform research.")

        # 80/20 routing arbitrage receipt: lightweight theme pre-tag on fast_chain
        routing_log = ["deterministic:recency_and_tier(0)", "deterministic:domain_tiering(0)"]
        draft = run_three_pass_gemini(origin, token, {**job, "duration_tier": dur_tier}, pillar, recency, sources, history)
        draft["target_official_domains"] = official_domains
        routing_log.extend(["deep_chain:evidence_audit", "deep_chain:flow_and_matrix", "deep_chain:art_director", "fast_chain:audit_rewrite"])
        draft["duration_tier"] = dur_tier["tier"]
        draft["routing_receipt"] = routing_log
        draft["tavily_credits_est"] = tavily_credits
        draft["tavily_credits_used"] = tavily_credits
        print(f"ROUTING RECEIPT: {routing_log} | Tavily credits: {tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN}")

        # v5.4.1 Independent GitHub Actions Data Quality Inspector (resilient Step A + zero-hallucination Step B)
        from data_inspector import run_inspection
        draft, sources, inspector_report = run_inspection(
            draft,
            sources,
            tavily_credits_used=tavily_credits,
            worker_origin=origin,
            worker_token=token,
            user_urls=list(job.get("source_urls") or []),
            official_domains=official_domains,
            report_path=Path("inspection_report.json"),
        )
        tavily_credits = int(inspector_report.get("tavily_credits_used", tavily_credits) or tavily_credits)
        print(f"Data Inspector stamped: score={inspector_report['score']}/10 verdict={inspector_report['verdict']} tavily={tavily_credits}/{TAVILY_MAX_CREDITS_PER_RUN}")

        dup = compute_duplicate_overlap(
            str((draft.get("editorial") or {}).get("headline") or ""),
            list((draft.get("event") or {}).get("entities") or []),
            [str(s.get("url") or "") for s in sources],
            history,
        )
        if dup["is_duplicate_risk"]:
            msg = f"Duplicate warning (sim={dup['max_similarity']}): overlaps with '{dup['matched_headline']}'"
            print(msg)
            lims = list((draft.setdefault("verification", {})).get("limitations_and_uncertainty") or [])
            lims.append(msg)
            draft["verification"]["limitations_and_uncertainty"] = lims[:20]

        print("Delivering completed draft to Worker (FLUX cover + Amplified 7-Section A4 PDF + Telegram card)...")
        delivered = call_worker(origin, token, "deliver", {
            "draft": draft,
            "sources": sources,
            "niche": draft.get("niche") or pillar.get("niche") or "automation_edge",
            "pillar_id": pillar["id"],
            "creation_mode": job.get("creation_mode") or "topic",
            "content_kind": "reel",
            "recency_mode": recency["mode"],
            "recency_label": recency["label"],
            "visual_theme": draft.get("visual_theme", NICHES.get(pillar.get("niche") or "automation_edge", NICHES["automation_edge"])["default_theme"]),
            "language": (draft.get("metadata") or {}).get("language", "hinglish"),
            "runner": "github_deep_research_v7.0",
        }, timeout=120)
        if delivered.get("news_id"):
            draft["news_id"] = delivered["news_id"]
        save_research_dossier(draft, sources, tavily_credits_est=tavily_credits)
        print("DELIVERED OK:", json.dumps(delivered, ensure_ascii=False))
    except Exception as exc:
        print(f"DEEP RESEARCH FAILED: {exc}")
        try:
            call_worker(origin, token, "error", {"message": str(exc)[:220]})
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
