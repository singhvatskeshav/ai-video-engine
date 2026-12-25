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

PILLARS = {
    1: {
        "id": 1,
        "name": "Hidden Shifts & Power Structures",
        "short_name": "Pillar 1 · Hidden Shifts",
        "focus": (
            "Hidden structural shifts, power structures, capital flows, policy incentives, "
            "supply chains, AI bottlenecks, and second-order global/India consequences — "
            "grounded strictly in primary evidence, never conspiracy claims."
        ),
        "search_seed": "AI infrastructure energy supply chain policy shift primary report dataset institutional analysis",
        "tone_hint": "Calm investigative observatory documentary — reveal the hidden mechanism with cold clarity.",
    },
    2: {
        "id": 2,
        "name": "Leverage, Business & Future-Proof Strategy",
        "short_name": "Pillar 2 · Leverage & Strategy",
        "focus": (
            "Asymmetric opportunities, boring high-margin industries, business moats, pricing tactics, "
            "career positioning, and concrete future-proof strategy built for the next 10 years."
        ),
        "search_seed": "business moat pricing power emerging industry talent shortage economic report study",
        "tone_hint": "Sharp strategic advisor — turn awareness of shifts into grounded, realistic leverage.",
    },
    3: {
        "id": 3,
        "name": "High-Agency Psychology & Execution Habits",
        "short_name": "Pillar 3 · Psychology & Habits",
        "focus": (
            "Anti-fluff cognitive biases, decision frameworks, deep focus systems, mental models, "
            "inversion, second-order thinking, and execution habits grounded in behavioral science and real case studies."
        ),
        "search_seed": "cognitive bias behavioral economics decision making research study focus psychology",
        "tone_hint": "Quiet, piercing mental clarity — expose the trap and give one crisp operating principle.",
    },
}

CREATOR_PERSONA_PROMPT = """
CREATOR PERSONA & EDITORIAL STANDARD (NON-NEGOTIABLE):
- Personality: High-agency, mentally tough, calm, observant, unsentimental, focused on real-world leverage rather than passive complaints or hype.
- Thinking pattern: Second-order systems thinking — trace Trigger -> Physical/Structural Constraint -> Hidden Power or Margin Shift -> Consequence rather than repeating surface headlines.
- Voice & cadence: Sharp, analytical, concise, varied sentence length, grounded in verified numbers and real publication dates — human investigative-documentary tone, zero robotic cadence.
- Fact discipline: Separate verified facts from projections, caveats, and early-stage plans plainly. Always name whether a number is an actual, a forecast, or a single company disclosure.
- Anti-cliché enforcement: ZERO generic AI/finance tropes — never use clickbait exaggeration, fake urgency, or canned hooks like "Here is what most investors miss", "In gold rushes", "What nobody talks about", "In today's fast-paced world", "game-changer", or "let's dive in".
- Pronunciation care: When Indian financial/unit terms appear (crore, lakh, Indian entities/ministries), write them clearly so voiceover reads naturally (e.g., "33,000 crore rupees" alongside compact visual labels like "₹33,000 cr", and clear acronyms).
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

DOMAIN_TIER1_PRIMARY = {
    "citigroup.com", "citi.com", "jpmorgan.com", "jpmorganchase.com", "rbi.org.in",
    "sebi.gov.in", "pib.gov.in", "imf.org", "oecd.org", "worldbank.org", "bis.org",
    "sec.gov", "federalreserve.gov", "nber.org", "cea.nic.in", "powermin.gov.in",
    "finmin.nic.in", "mospi.gov.in", "nature.com", "science.org", "arxiv.org",
    "iea.org", "ecb.europa.eu", "bankofengland.co.uk", "imf.org", "ssrn.com",
}
DOMAIN_TIER2_INSTITUTIONAL = {
    "reuters.com", "bloomberg.com", "ft.com", "economist.com", "livemint.com",
    "business-standard.com", "thehindu.com", "economictimes.indiatimes.com",
    "cnbc.com", "apnews.com", "wsj.com", "bbc.com", "mckinsey.com", "bcg.com",
    "goldmansachs.com", "morganstanley.com", "pwc.com", "deloitte.com", "brookings.edu",
    "carnegieendowment.org", "indianexpress.com", "moneycontrol.com", "hbr.org",
}
DOMAIN_TIER3_DEMOTED = {
    "quintedge.com", "note.com", "linkedin.com", "medium.com", "ensureias.com",
    "legacyias.com", "drishtiias.com", "scribd.com", "quora.com", "slideshare.net",
    "geeksforgeeks.org", "brainly.in", "toppr.com", "substack.com",
}

DEFAULT_WORKER_ORIGIN_ALLOWLIST = ("video.peacefulife0.workers.dev",)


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


def score_domain_authority(url: str) -> int:
    """P1-01: Rank primary institutions above coaching/SEO blogs (e.g. quintedge.com)."""
    host = (urlparse(str(url or "")).hostname or "").lower().removeprefix("www.")
    if not host:
        return 0
    if any(host == d or host.endswith("." + d) for d in DOMAIN_TIER3_DEMOTED):
        return -8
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
    return 1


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
- Preserve `visual_theme`, `explainer`, `article_cutout`, `cover_config`, and EXACTLY 5 scenes.
- Return STRICT JSON matching the exact input draft schema.

VERIFIED SOURCES: {json.dumps(src_brief, ensure_ascii=False)}
DRAFT JSON: {json.dumps(draft, ensure_ascii=False)}"""
    try:
        res = call_worker(origin, token, "gemini", {
            "prompt": audit_prompt,
            "mode": "fast",
            "response_json": True,
            "max_output_tokens": 8192,
        }, timeout=90).get("parsed")
        if isinstance(res, dict) and len(res.get("video_script") or []) == 5:
            print("Editorial audit pass: completed cleanly.")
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

    cutout_quotes = []
    for s in draft.get("video_script") or []:
        cut = s.get("article_cutout") or {}
        if cut.get("show") and cut.get("highlight_quote"):
            cutout_quotes.append({
                "publisher": cut.get("publisher", ""),
                "published_date": cut.get("published_date") or cut.get("date") or "Date unverified",
                "url": cut.get("url", ""),
                "highlight_quote": cut.get("highlight_quote", ""),
                "highlight_phrase": cut.get("highlight_phrase", ""),
            })

    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    dossier = {
        "schema": "engine1_dossier_v2",
        "content_kind": "book_chapter" if is_book else "research_dossier",
        "brand": {"name": "KESHAV", "handle": "@keshavats.in"},
        "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "news_id": nid,
        "pillar_id": draft.get("pillar_id"),
        "domain": draft.get("domain", ""),
        "visual_theme": draft.get("visual_theme", "editorial_news"),
        "language": (draft.get("metadata") or {}).get("language", "hinglish"),
        "recency_mode": draft.get("recency_mode", ""),
        "recency_label": draft.get("recency_label", ""),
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
        "sources": [
            {
                "source_id": s.get("source_id", ""),
                "source_kind": s.get("source_kind", "WEB"),
                "authority_score": s.get("authority_score", score_domain_authority(str(s.get("url") or ""))),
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
- Preserve ALL verified facts, numbers, dates, source_id values, article_cutout blocks, visual_query, cover_config, and scene count (EXACTLY 5 scenes).
- Replace tropes like "Here is what most investors miss" or "In gold rushes..." or "Nobody talks about" with direct, concrete observational phrasing grounded in the facts.
- Return STRICT JSON matching the exact input schema.

DRAFT JSON:
{json.dumps(draft, ensure_ascii=False)}"""
    try:
        rewritten = call_worker(origin, token, "gemini", {
            "prompt": rewrite_prompt,
            "mode": "fast",
            "response_json": True,
            "max_output_tokens": 8192,
        }, timeout=90).get("parsed")
        if isinstance(rewritten, dict) and len(rewritten.get("video_script") or []) == 5:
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
    if news_signals or (creation_mode == "pillar" and int(pillar.get("id") or 1) in (1, 2)):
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

def gather_multiplatform_sources(
    origin: str,
    token: str,
    job: dict[str, Any],
    pillar: dict[str, Any],
    recency: dict[str, Any],
) -> tuple[list[dict[str, Any]], int]:
    _SUPADATA_STATE["used"] = 0
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip()
    custom_script = str(job.get("custom_script") or "").strip()
    user_urls = [str(u) for u in (job.get("source_urls") or []) if str(u).startswith("http")]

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

    # Tavily credit-budget mode: smart (default) = advanced only on Pass 1 primary, basic on Pass 2/3
    depth_mode = os.getenv("TAVILY_SEARCH_DEPTH", "smart").strip().lower()
    if depth_mode not in ("smart", "basic", "advanced"):
        depth_mode = "smart"
    p1_depth = "basic" if depth_mode == "basic" else "advanced"
    p2_depth = "advanced" if depth_mode == "advanced" else "basic"
    p3_depth = "advanced" if depth_mode == "advanced" else "basic"
    tavily_credits = 0

    search_topic = custom_script[:180] if creation_mode == "script_verbatim" and custom_script else topic
    primary_list: list[dict[str, Any]] = []
    video_list: list[dict[str, Any]] = []
    counter_list: list[dict[str, Any]] = []
    user_list: list[dict[str, Any]] = []

    search_opts: dict[str, Any] = {
        "topic": recency["tavily_topic"],
        "filter_by_published_date": recency["filter_by_published_date"],
    }
    if recency.get("time_range"):
        search_opts["time_range"] = recency["time_range"]

    # Pass 1: Primary Web, Institutional Reports & Official Datasets
    print(f"Pass 1 ({p1_depth}): Primary search ({recency['label']}) for '{search_topic[:70]}'")
    p1 = call_worker(origin, token, "tavily-search", {
        "query": f"{search_topic} primary report dataset official study analysis",
        "max_results": 7,
        "search_depth": p1_depth,
        **search_opts,
    })
    tavily_credits += 2 if p1_depth == "advanced" else 1
    for r in (p1.get("results") or []):
        r["pass_origin"] = "primary"
        primary_list.append(r)

    # Pass 2 & 3: Videos + Counter-evidence (reserved quotas — fixes P0-05 truncation!)
    if creation_mode != "script_verbatim":
        print(f"Pass 2 ({p2_depth}): YouTube video/interview search")
        p2 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} interview analysis documentary explanation",
            "max_results": 4,
            "include_domains": ["youtube.com", "youtu.be"],
            "topic": "general",
            "search_depth": p2_depth,
        })
        tavily_credits += 2 if p2_depth == "advanced" else 1
        for r in (p2.get("results") or []):
            r["pass_origin"] = "video"
            video_list.append(r)

        print(f"Pass 3 ({p3_depth}): Counter-evidence & independent verification search")
        p3 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} risks limitations counterargument India global data",
            "max_results": 4,
            "search_depth": p3_depth,
            **search_opts,
        })
        tavily_credits += 2 if p3_depth == "advanced" else 1
        for r in (p3.get("results") or []):
            r["pass_origin"] = "counter_evidence"
            counter_list.append(r)

    # P1-01: Rank Pass 1 & Pass 3 by domain authority tier BEFORE slicing quotas!
    def _rank_key(item: dict[str, Any]) -> tuple[int, int]:
        auth = score_domain_authority(str(item.get("url") or ""))
        has_date = 1 if normalize_date_str(str(item.get("published_date") or ""))[0] else 0
        return (auth, has_date)

    primary_list.sort(key=_rank_key, reverse=True)
    counter_list.sort(key=_rank_key, reverse=True)

    # Reserve explicit per-pass quotas BEFORE slicing (guarantees counter-evidence reaches Gemini!)
    collected: list[dict[str, Any]] = []
    collected.extend(user_list)
    collected.extend(primary_list[:6])
    collected.extend(counter_list[:3])
    collected.extend(video_list[:3])
    # Fill any slack up to 14 with remaining primary/counter/video results
    for extra in (primary_list[6:] + counter_list[3:] + video_list[3:]):
        if len(collected) >= 14:
            break
        collected.append(extra)

    # Extract full text from user-supplied URLs + top 2 institutional articles
    extract_candidates: list[str] = []
    for u in user_urls:
        if not extract_youtube_video_id(u):
            extract_candidates.append(u)
    for item in collected:
        u = str(item.get("url") or "")
        if u and not extract_youtube_video_id(u) and u not in extract_candidates:
            extract_candidates.append(u)
        if len(extract_candidates) >= 3:
            break

    if extract_candidates:
        print(f"Pass 4: Deep content extraction on {len(extract_candidates)} URL(s)")
        try:
            ext = call_worker(origin, token, "tavily-extract", {"urls": extract_candidates})
            tavily_credits += 1
            ext_map = {str(r.get("url")): str(r.get("raw_content") or "") for r in (ext.get("results") or [])}
            existing_urls = {str(i.get("url")) for i in collected}
            for item in collected:
                raw = ext_map.get(str(item.get("url")), "")
                if raw:
                    item["deep_excerpt"] = normalize_excerpt_text(raw[:2000])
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
                        "deep_excerpt": normalize_excerpt_text(ext_map[u][:2000]),
                    })
        except Exception as exc:
            print(f"Tavily extract skipped ({exc.__class__.__name__})")

    # Retrieve real YouTube captions/transcripts (Supadata fallback capped at <=1 per Reel)
    yt_urls: list[str] = [u for u in user_urls if extract_youtube_video_id(u)]
    for item in collected:
        u = str(item.get("url") or "")
        if extract_youtube_video_id(u) and u not in yt_urls:
            yt_urls.append(u)
        if len(yt_urls) >= 3:
            break

    yt_with_caps = 0
    for yt_url in yt_urls:
        transcript = fetch_youtube_captions(yt_url, max_chars=1500)
        if not transcript:
            continue
        yt_with_caps += 1
        matched = False
        for item in collected:
            if str(item.get("url")) == yt_url:
                item["source_type"] = "video"
                item["transcript_excerpt"] = transcript
                if not item.get("excerpt") or len(str(item.get("excerpt"))) < 120:
                    item["excerpt"] = transcript[:900]
                matched = True
                break
        if not matched:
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

    # P0-06: Cap YouTube items at 2 when zero captions were extracted so dead YT links don't crowd primary reports
    if yt_with_caps == 0:
        kept_yt = 0
        pruned: list[dict[str, Any]] = []
        for item in collected:
            if extract_youtube_video_id(str(item.get("url") or "")):
                if kept_yt >= 2:
                    continue
                kept_yt += 1
            pruned.append(item)
        collected = pruned

    deduped = dedupe_sources(collected)[:14]
    print(f"Tavily credit estimate (depth={depth_mode}): ~{tavily_credits} credit(s) | supadata_used={_SUPADATA_STATE['used']}/{SUPADATA_CALLS_CAP}")
    print("Pass 5: Running 5-layer real publication date extraction chain...")
    verified: list[dict[str, Any]] = []
    for item in deduped:
        enriched = extract_verified_source_date(item, recency_mode=recency["mode"], allow_network=True)
        enriched["authority_score"] = score_domain_authority(str(enriched.get("url") or ""))
        print(
            f"  [{enriched['source_id']}] ({enriched.get('pass_origin', 'primary')}, auth={enriched['authority_score']}) {enriched['source_kind']} | {enriched['published_date']} "
            f"(layer={enriched['date_layer']}{', updated=' + enriched['date_updated'] if enriched['date_updated'] else ''}) | {enriched['publisher']}"
        )
        verified.append(enriched)
    return verified, tavily_credits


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
    if script_mode == "verbatim" and custom_script:
        script_directive = f"""CRITICAL VERBATIM LOCK: Keep the user's EXACT spoken words untouched — split cleanly into EXACTLY 5 timed scenes covering <=52 seconds. DO NOT rewrite, paraphrase, or add spoken words!
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    elif script_mode == "polish" and custom_script:
        script_directive = f"""LIGHT POLISH MODE: Preserve the user's exact ideas, voice, and narrative sequence while tightening pacing strictly to 42-50 seconds (~100-122 spoken words across EXACTLY 5 scenes) and verifying any stats.
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    else:
        dtier = job.get("duration_tier") or select_duration_tier(topic, instructions, len(sources))
        script_directive = (
            f"Write an original, calm, piercing **{dtier['min_s']}-{dtier['max_s']}s** script "
            f"(tier=`{dtier['tier']}`, **STRICTLY {dtier['min_words']}-{dtier['max_words']} spoken words** across EXACTLY 5 scenes)."
        )

    flow_prompt = f"""{CREATOR_PERSONA_PROMPT}
{voice_card_block}

You are a world-class investigative documentary scriptwriter (calm Nitish Rajput clarity + editorial restraint).
TONE: {pillar['tone_hint']}
RECENCY CONTEXT: {recency['label']} (current date: {CURRENT_MONTH_YEAR}). Prefer {NOW_UTC.year - 1}-{NOW_UTC.year} primary sources; if citing a 2024 landmark study, state its year explicitly as baseline.
BANNED AI CLICHES & JARGON (ZERO tolerance): {", ".join(BANNED_CLICHES)}.

{lang_directive}

v5.0 SOVEREIGN MATRIX, RETENTION & HONESTY RULES (NON-NEGOTIABLE):
- Include Matrix fields in JSON: `narrative_trap`, `signal`, `untangled_reality`, `tactical_teaching`: {{"name": "...", "rule": "..."}}, `execution_move_24h`, `self_assessment_cta`.
- NO academic opening jargon (ban "task homogenization", "structural bifurcation").
- NO stiff English-Hindi hybrids (write "zyada salary le rahe hain", NOT "wage premium command").
- India bridge: when citing a US regulator (like SEC), include 1 crisp honest line noting the SEBI/RBI parallel without fabricating facts.
- Rule A10/A11 truthfulness: sharp tension WITHOUT fake fear-bait (never claim "salary zero" or fake jail threats!).
- Scene 1: `narrative_trap` Zeigarnik contradiction hook.
- Scene 2: `signal` verified proof anchored to primary report/filing.
- Scene 3: `untangled_reality` node-by-node Chain-of-Consequence.
- Scene 4: `tactical_teaching` Law Card + `execution_move_24h` + India bridge.
- Scene 5: `self_assessment_cta` **1-word binary choice CTA** (e.g., Comment mein ek word likho: 'SHEET' ya 'SIGN'!).

{script_directive}
USER GUIDANCE: {instructions or "None"}
AUDITED EVIDENCE: {json.dumps(audit, ensure_ascii=False)}

Return STRICT JSON only:
{{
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
  "cross_domain_chain": ["Trigger", "Constraint", "Power/Margin Shift", "Leverage"],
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
        "max_output_tokens": 8192,
    }, timeout=180).get("parsed") or {}

    # Gemini Pass 3: Art Director (Theme-Adaptive + Explainers + Real Cutouts + FROZEN FLUX Cover)
    print("Gemini Pass 3/3: Editorial theme, HTML/SVG explainers, real cutouts & FLUX cover brief")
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

You are an elite Editorial Art Director for Engine 1 v4 (full-bleed 1080x1920 vertical HTML/CSS/GSAP documentary — NEVER flat black).
Choose the single best topic-matched `visual_theme`:
- `editorial_news` (warm newsprint cream, crimson + antique gold — news, public stories, broadsheet explainers)
- `infra_tech` (Prussian slate-navy blueprint, electric amber + cyan-teal — grid, chips, AI, energy, telecom)
- `markets_capital` (deep forest-emerald, brushed brass — capital flows, earnings, valuations, margins)
- `policy_power` (stone parchment dossier, vermilion + steel blue — RBI/SEBI circulars, regulation, law, courts)
- `mindset_agency` (warm smoked-espresso ochre, terracotta + gold — psychology, habits, biases, decision frameworks)

Assign strong stock-friendly `visual_query` prompts for every scene (2-4 concrete visual nouns).
Attach `article_cutout.show: true` on 2 scenes (using REAL `source_id` values with verified dates when available).
Attach crisp HTML/SVG `explainer` cards on 2-3 scenes choosing from these 5 templates:
1. `{{"type": "flowchart", "kicker": "MECHANISM", "title": "...", "steps": [{{"label": "Trigger", "detail": "..."}}, {{"label": "Constraint", "detail": "..."}}, {{"label": "Shift", "detail": "..."}}, {{"label": "Outcome", "detail": "..."}}]}}`
2. `{{"type": "comparison_bars", "kicker": "FORECAST SHIFT", "title": "...", "delta_badge": "+94%", "bars": [{{"label": "...", "value": 13.56, "display": "13.56 GW", "highlight": false}}, {{"label": "...", "value": 26.3, "display": "26.3 GW", "highlight": true}}], "note": "..."}}`
3. `{{"type": "analogy_card", "kicker": "MENTAL MODEL", "title": "...", "everyday_label": "EVERYDAY ANALOGY", "everyday_text": "...", "mechanism_label": "SYSTEM MECHANISM", "mechanism_text": "...", "takeaway": "..."}}`
4. `{{"type": "stakeholder_map", "kicker": "INCENTIVE MAP", "title": "...", "cost_bearer": "...", "cost_detail": "...", "bottleneck_holder": "...", "bottleneck_detail": "...", "margin_capturer": "...", "margin_detail": "...", "note": "..."}}`
5. `{{"type": "case_timeline", "kicker": "DATE TRAIL", "title": "...", "events": [{{"date": "REAL SOURCE DATE", "label": "...", "source": "...", "is_recent": false}}, {{"date": "REAL SOURCE DATE", "label": "...", "source": "...", "is_recent": true}}], "note": "..."}}`

Keep `on_screen_text` to **2-5 words MAX** (kinetic beats only).
Design a **minimalist 9:16 Cover** (`cover_config`) — 2-4 BOLD words, 1 accent_word, matte-black `#0A0A0A` FLUX prompt with ZERO text/letters.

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
  "mode": "Analysis",
  "visual_theme": "editorial_news|infra_tech|markets_capital|policy_power|mindset_agency",
  "recency_mode": "{recency['mode']}",
  "recency_label": "{recency['label']}",
  "event": {{ ... }},
  "editorial": {{ ... }},
  "cross_domain_chain": [],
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
    "visual_theme": "matching visual_theme above",
    "voice_id": "{'hi-IN-MadhurNeural' if language == 'hinglish' else 'en-IN-PrabhatNeural'}",
    "voice_rate": "+2%",
    "voice_pitch": "-2Hz",
    "ambient_audio": true,
    "brand_handle": "@keshavats.in"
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
        "max_output_tokens": 8192,
    }, timeout=180).get("parsed") or {}

    if script_mode == "verbatim" and custom_script:
        flow_scenes = flow.get("scenes") or []
        final_scenes = final_draft.get("video_script") or []
        if len(flow_scenes) == 5 and len(final_scenes) == 5:
            for fs, ds in zip(flow_scenes, final_scenes):
                if fs.get("spoken_text"):
                    ds["spoken_text"] = fs["spoken_text"]
                    ds["spoken_display"] = fs.get("spoken_display") or fs["spoken_text"]
                    ds["tts_script"] = fs.get("tts_script") or fs["spoken_text"]

    final_draft = rewrite_cliches_if_needed(origin, token, final_draft, script_mode)
    final_draft = run_editorial_audit_pass(origin, token, final_draft, sources, script_mode, language)

    # Validate theme & language defaults
    chosen_theme = str(final_draft.get("visual_theme") or audit.get("recommended_theme") or "editorial_news").strip()
    if chosen_theme not in VALID_THEMES:
        chosen_theme = "editorial_news"
    final_draft["visual_theme"] = chosen_theme
    vcfg = final_draft.setdefault("video_config", {})
    vcfg["visual_theme"] = chosen_theme
    vcfg["language"] = language
    vcfg.setdefault("brand_handle", "@keshavats.in")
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

    pron_notes = detect_pronunciation_notes(final_draft)
    if pron_notes:
        lims = list(ver.get("limitations_and_uncertainty") or [])
        lims.extend(pron_notes)
        ver["limitations_and_uncertainty"] = lims[:20]

    return final_draft


DURATION_TIERS = {
    "tight_insight": {"min_s": 30, "max_s": 38, "min_words": 75, "max_words": 95},
    "standard_breakdown": {"min_s": 39, "max_s": 48, "min_words": 98, "max_words": 120},
    "deep_chain": {"min_s": 49, "max_s": 58, "min_words": 122, "max_words": 145},
}


def select_duration_tier(topic: str, instructions: str = "", source_count: int = 0) -> dict[str, Any]:
    """Deterministic 0-token duration tier selector (strictly 30s-58s)."""
    txt = f"{topic} {instructions}".lower()
    if any(k in txt for k in ("deep", "system", "chain", "policy", "regulation", "history", "war", "insolvency", "architecture", "framework")) or source_count >= 10:
        tier = "deep_chain"
    elif any(k in txt for k in ("quick", "stat", "myth", "single", "brief", "habit", "bias", "rule", "one ")) and len(txt) < 120:
        tier = "tight_insight"
    else:
        tier = "standard_breakdown"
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


def run_book_chapter_pipeline(
    origin: str,
    token: str,
    job: dict[str, Any],
) -> dict[str, Any]:
    """Knowledge Reel Studio v5.2 (9:00 PM IST & on-demand): 16:9 6-beat 75-110s breakdown.

    Clean 3-stage modular handoff:
    - Stage A: Whole-Book Intelligence (`book_master_map:<book_id>`) — at most 1 basic Tavily lookup when unverified.
    - Stage B: Chapter Deconstruction + Raw User Context Merge (strictly separates Author Claims vs Editorial Commentary).
    - Stage C: Deep Logical & Psychological 6-Beat Episode Script (13 ethical principles, 190-255 words, 60.5-119.5s hard bounds).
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
    if need_toc_lookup:
        try:
            sr = call_worker(origin, token, "tavily-search", {
                "query": f'"{title}" "{author}" table of contents chapter {chapter_num} summary',
                "max_results": 4,
                "search_depth": "basic",
                "topic": "general",
            })
            tavily_credits += 1
            chapter_sources = sr.get("results") or []
            routing_log.append("tavily_basic:toc_verify(1)")
        except Exception as exc:
            print(f"Book chapter Tavily lookup skipped ({exc.__class__.__name__})")
    else:
        routing_log.append("cache:verified_chapter(0)")

    # ------------------------------------------------------------------
    # STAGE A — Whole-Book Intelligence (`book_master_map:<book_id>`)
    # ------------------------------------------------------------------
    if not has_cached_map:
        print(f"Stage A: Synthesizing Whole-Book Master Map for '{title}' ({author})...")
        map_prompt = f"""{CREATOR_PERSONA_PROMPT}
You are Stage A (Whole-Book Intelligence) for Knowledge Reel Studio v5.2.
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
You are Stage B (Chapter Deconstruction & Context Merge) for Knowledge Reel Studio v5.2.
Strictly separate the AUTHOR'S CORE ARGUMENTS from KESHAV'S EDITORIAL COMMENTARY.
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
    # STAGE C — Deep Logical & Psychological 6-Beat Episode Script (16:9, 75-110s)
    # ------------------------------------------------------------------
    print(f"Stage C: Writing 6-beat 16:9 script (75-110s, 190-255w, 13 retention principles)...")
    principles_block = "\n".join(ETHICAL_RETENTION_PRINCIPLES)
    ch_prompt = f"""{CREATOR_PERSONA_PROMPT}
{format_voice_card_prompt(load_voice_style_card(), language)}

You are Stage C (Episode Scriptwriter & Widescreen 16:9 Visual Director) for Knowledge Reel Studio v5.2.
Write a dense, zero-fluff transformative Book Chapter Breakdown for **1920x1080 (16:9 Landscape)** video.
TARGET DURATION: **75-110 seconds** (HARD BOUNDS: strictly >=60.5s AND <=119.5s).
TARGET SPOKEN WORDS: **190-255 words** total across EXACTLY 6 beats (sized for ~75-110s after silenceremove + brisk pace).

BOOK: "{title}" by {author} — CHAPTER {chapter_num}{f': {resolved_ch_title}' if resolved_ch_title else ''}
DOMAIN: {book_domain}
VISUAL THEME TO APPLY: {resolved_theme} (User override: {visual_look_override or "domain default"})
USER SPECIAL INSTRUCTIONS (MUST OBEY): {special_instructions or "None"}
USER RAW CONTEXT TO RESPECT: {raw_context[:1800] or "None"}
LANGUAGE: {language} (dual-script Hinglish: Roman Hinglish `spoken_display` + Devanagari/English `tts_script` when hinglish; crisp natural English when english).

STAGE B DECONSTRUCTION (use faithfully; keep Author Claims vs Editorial Commentary distinct):
{json.dumps(deconstruction, ensure_ascii=False)}

13 ETHICAL RETENTION PSYCHOLOGY PRINCIPLES (weave natively into the 6 beats):
{principles_block}

LOGICAL SPINE: Cause -> Mechanism -> Counter-Intuitive Twist -> Psychological Principle -> Law Card + 24H MOVE.

COPYRIGHT & TRUTHFULNESS GUARDRAILS:
- Transformative educational analysis ONLY — ZERO full-chapter reproduction, ZERO fabricated verbatim quotes, ZERO false scarcity, ZERO fake authority.
- Flag uncertain claims plainly.
- Zero AI clichés ({", ".join(BANNED_CLICHES[:12])}).

EXACT 6 VISUAL BEATS (01/06 .. 06/06):
- Beat 1 (0:00-0:05) HOOK: Contrarian belief/trap challenged immediately (~18-24 words). Zero academic throat-clearing.
- Beat 2 (0:05-0:15) MYSTERY & CHAPTER INTRO: Central puzzle + Book/Author/Chapter anchor + callback to prior chapter if Ch > 1 (~28-36 words).
- Beat 3 (0:15-0:35) CORE CONCEPT: Include `explainer` (`type`: "flowchart", "comparison_bars", "case_timeline", or "stakeholder_map") rendered on 16:9 widescreen split-screen (~40-52 words).
- Beat 4 (0:35-1:00) STORY / EXAMPLE: Concrete historical or practical illustration; use `explainer` (`analogy_card` or `case_timeline`) OR `article_cutout` only if real source snippet exists (~42-56 words).
- Beat 5 (1:00-1:22) PRACTICAL APPLICATION: Signature `law_card` explainer (`name` + `rule` + `execution_move_24h`) (~34-46 words).
- Beat 6 (1:22-1:50) TAKEAWAY & NEXT-CHAPTER BRIDGE: Memorable insight, Zeigarnik teaser for Chapter {chapter_num + 1}, and 1-word binary choice CTA (e.g. Comment 'ZERO' ya 'ONE'!) (~28-40 words).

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
  "signal": "",
  "untangled_reality": "",
  "tactical_teaching": {{"name": "", "rule": ""}},
  "execution_move_24h": "",
  "self_assessment_cta": "",
  "cover_config": {{
    "title": "2-4 WORD BOLD TITLE",
    "accent_word": "",
    "tone_badge": "gold",
    "flux_prompt": "widescreen 16:9 documentary thumbnail background, cinematic lighting, zero text, zero letters, negative space for title"
  }},
  "video_config": {{
    "format": "landscape_1080p",
    "language": "{language}",
    "voice_id": "{'hi-IN-MadhurNeural' if language == 'hinglish' else 'en-IN-PrabhatNeural'}",
    "voice_rate": "+10%",
    "voice_pitch": "+1Hz",
    "ambient_audio": true,
    "brand_handle": "@keshavats.in"
  }},
  "video_script": [
    {{
      "scene": 1, "time_range": "0:00-0:05",
      "spoken_text": "", "spoken_display": "", "tts_script": "",
      "on_screen_text": "", "accent_word": "", "visual_query": "",
      "tone_accent": "gold", "metric_badge": "", "explainer": null,
      "article_cutout": {{"show": false}}
    }}
  ],
  "social_metadata": {{"youtube_title": "", "caption": "", "pinned_comment": "", "tags": []}}
}}"""
    draft = call_worker(origin, token, "gemini", {
        "prompt": ch_prompt,
        "mode": "deep",
        "response_json": True,
        "max_output_tokens": 8192,
    }, timeout=180).get("parsed") or {}
    routing_log.append("deep_chain:stage_c_6beat_script")

    # Enforce strict Book Studio metadata & isolation fields
    draft["content_kind"] = "book_chapter"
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
    print(f"Book Chapter v5.2 routing receipt: {routing_log} | Tavily credits: ~{tavily_credits}")

    delivered = call_worker(origin, token, "deliver", {
        "draft": draft,
        "sources": chapter_sources,
        "pillar_id": None,
        "creation_mode": "book_chapter",
        "content_kind": "book_chapter",
        "book_id": book_id,
        "chapter_number": chapter_num,
        "book_master_map": master_map,
        "recency_mode": "deep_research",
        "recency_label": f"Knowledge Book Studio · {title} · Ch {chapter_num}",
        "visual_theme": resolved_theme,
        "language": language,
        "runner": "github_book_studio_v5.2",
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

        sources, tavily_credits = gather_multiplatform_sources(origin, token, job, pillar, recency)
        dur_tier = select_duration_tier(str(job.get("topic") or ""), str(job.get("user_instructions") or ""), len(sources))
        print(
            f"Gathered {len(sources)} unique sources | tier={dur_tier['tier']} ({dur_tier['min_words']}-{dur_tier['max_words']}w) | "
            f"counter_evidence: {sum(1 for s in sources if s.get('pass_origin') == 'counter_evidence')} | "
            f"verified dates: {sum(1 for s in sources if s.get('date_status') == 'verified')} | "
            f"videos with captions: {sum(1 for s in sources if s.get('transcript_excerpt'))}"
        )

        if not sources and job.get("creation_mode") != "script_verbatim":
            raise RuntimeError("No credible sources returned from multi-platform research.")

        # 80/20 routing arbitrage receipt: lightweight theme pre-tag on fast_chain
        routing_log = ["deterministic:recency_and_tier(0)", "deterministic:domain_tiering(0)"]
        draft = run_three_pass_gemini(origin, token, {**job, "duration_tier": dur_tier}, pillar, recency, sources, history)
        routing_log.extend(["deep_chain:evidence_audit", "deep_chain:flow_and_matrix", "deep_chain:art_director", "fast_chain:audit_rewrite"])
        draft["duration_tier"] = dur_tier["tier"]
        draft["routing_receipt"] = routing_log
        draft["tavily_credits_est"] = tavily_credits
        print(f"ROUTING RECEIPT: {routing_log} | Tavily credits est: ~{tavily_credits}")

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

        print("Delivering completed draft to Worker (FLUX cover + A4 PDF + Telegram card)...")
        delivered = call_worker(origin, token, "deliver", {
            "draft": draft,
            "sources": sources,
            "pillar_id": pillar["id"],
            "creation_mode": job.get("creation_mode") or "topic",
            "content_kind": "reel",
            "recency_mode": recency["mode"],
            "recency_label": recency["label"],
            "visual_theme": draft.get("visual_theme", "editorial_news"),
            "language": (draft.get("metadata") or {}).get("language", "hinglish"),
            "runner": "github_deep_research_v5.0",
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
