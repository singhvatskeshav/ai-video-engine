#!/usr/bin/env python3
"""Engine 1 Deep Multi-Platform Research Runner (GitHub Actions).

Upgrades:
- Shared CREATOR_PERSONA_PROMPT enforced across all 3 Gemini passes + cliché rewrite lint
- Mode-aware recency filtering (News vs Deep Research — foundational dates allowed)
- 5-layer real publication date extraction chain (zero fabricated/crawl dates):
  1. Tavily published_date metadata
  2. htmldate (original_date=True + updated_date) / trafilatura metadata
  3. PyMuPDF (fitz) PDF metadata + cover/header date text parsing
  4. URL path date patterns (/2026-07-28/, /2026/04/, 11-october-2026, 202611)
  5. YouTube upload_date via yt-dlp (+ excerpt Published: fallback)
- Cue/callout metadata for Playwright/PyMuPDF real screenshot cutouts & active pointers
- HMAC-signed calls back to Cloudflare Worker (zero extra GitHub secrets required)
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
]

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
    data = resp.json() if resp.content else {}
    if not resp.ok or not data.get("ok"):
        raise RuntimeError(f"Worker step '{step}' failed ({resp.status_code}): {data.get('error', 'unknown')}")
    return data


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
        r"\b(today|yesterday|this\s+week|breaking|latest|just\s+announced|current\s+event|news|update|this\s+month|"
        r"recent|2026|now|announcement|earnings|budget|policy\s+just|surge|crisis)\b",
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
    return 1990 <= year <= 2027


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


def extract_date_via_ytdlp(video_url: str, timeout: int = 12) -> tuple[str | None, str]:
    """Layer 5: YouTube upload_date via yt-dlp CLI (graceful fallback if blocked)."""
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
    except Exception:
        pass
    return None, "none"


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
            return None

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
        return normalize_excerpt_text(transcript[:max_chars]) if len(transcript) >= 80 else None
    except Exception as exc:
        print(f"Caption fetch skipped for {vid} ({exc.__class__.__name__})")
        return None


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
) -> list[dict[str, Any]]:
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip() or pillar["search_seed"]
    custom_script = str(job.get("custom_script") or "").strip()
    user_urls = [str(u) for u in (job.get("source_urls") or []) if str(u).startswith("http")]

    search_topic = custom_script[:180] if creation_mode == "script_verbatim" and custom_script else topic
    collected: list[dict[str, Any]] = []

    search_opts: dict[str, Any] = {
        "topic": recency["tavily_topic"],
        "search_depth": "advanced",
        "filter_by_published_date": recency["filter_by_published_date"],
    }
    if recency.get("time_range"):
        search_opts["time_range"] = recency["time_range"]

    # Pass 1: Primary Web, Institutional Reports & Official Datasets (~2 Tavily credits)
    print(f"Pass 1: Primary search ({recency['label']}) for '{search_topic[:70]}'")
    p1 = call_worker(origin, token, "tavily-search", {
        "query": f"{search_topic} primary report dataset official study analysis",
        "max_results": 7,
        **search_opts,
    })
    collected.extend(p1.get("results") or [])

    # Pass 2 & 3: Videos + Counter-evidence (~4 Tavily credits)
    if creation_mode != "script_verbatim":
        print("Pass 2: YouTube video/interview search")
        p2 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} interview analysis documentary explanation",
            "max_results": 5,
            "include_domains": ["youtube.com", "youtu.be"],
            "topic": "general",
            "search_depth": "advanced",
        })
        collected.extend(p2.get("results") or [])

        print("Pass 3: Counter-evidence & independent verification search")
        p3 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} risks limitations counterargument India global data",
            "max_results": 4,
            **search_opts,
        })
        collected.extend(p3.get("results") or [])

    # Extract full text from user-supplied URLs + top 2 institutional articles (~1 Tavily credit)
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
                        "title": f"User-supplied source ({host})",
                        "url": u,
                        "publisher": host,
                        "published_date": "",
                        "excerpt": normalize_excerpt_text(ext_map[u][:1400]),
                        "deep_excerpt": normalize_excerpt_text(ext_map[u][:2000]),
                    })
        except Exception as exc:
            print(f"Tavily extract skipped ({exc.__class__.__name__})")

    # Retrieve real YouTube captions/transcripts
    yt_urls: list[str] = [u for u in user_urls if extract_youtube_video_id(u)]
    for item in collected:
        u = str(item.get("url") or "")
        if extract_youtube_video_id(u) and u not in yt_urls:
            yt_urls.append(u)
        if len(yt_urls) >= 3:
            break

    for yt_url in yt_urls:
        transcript = fetch_youtube_captions(yt_url, max_chars=1500)
        if not transcript:
            continue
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
                "title": f"User-supplied YouTube video ({extract_youtube_video_id(yt_url)})",
                "url": yt_url,
                "publisher": "youtube.com",
                "published_date": "",
                "excerpt": transcript[:900],
                "transcript_excerpt": transcript,
            })

    deduped = dedupe_sources(collected)[:12]
    print("Pass 5: Running 5-layer real publication date extraction chain...")
    verified: list[dict[str, Any]] = []
    for item in deduped:
        enriched = extract_verified_source_date(item, recency_mode=recency["mode"], allow_network=True)
        print(
            f"  [{enriched['source_id']}] {enriched['source_kind']} | {enriched['published_date']} "
            f"(layer={enriched['date_layer']}{', updated=' + enriched['date_updated'] if enriched['date_updated'] else ''}) | {enriched['publisher']}"
        )
        verified.append(enriched)
    return verified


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
    recent_titles = [str(h.get("headline") or "") for h in history[-12:]]

    # Gemini Pass 1: Evidence & Fact Auditor
    print("Gemini Pass 1/3: Evidence & 50-rule fact audit")
    audit_prompt = f"""{CREATOR_PERSONA_PROMPT}

You are the senior investigative Evidence & Fact Auditor for Engine 1 (Daily 60-Second 9:16 Reels).
Audit every web report, PDF study excerpt, and YouTube caption/transcript snippet below.

RECENCY CONTEXT: {recency['label']} (current date: December 2026). Always preserve each source's true publication date — never present an old study as breaking news.
HARD EXCLUSIONS (reject/avoid): {HARD_EXCLUSIONS}
50 EDITORIAL RULES:
{EDITORIAL_50_RULES}

PILLAR: {pillar['short_name']} — {pillar['focus']}
CREATION MODE: {creation_mode}
TOPIC: {topic or "Choose the sharpest structural insight backed by the strongest primary evidence."}
USER GUIDANCE: {instructions or "None"}
CUSTOM SCRIPT (if provided): {custom_script[:2000] if custom_script else "None"}
RECENT EPISODES (do not repeat): {json.dumps(recent_titles, ensure_ascii=False)}
GATHERED SOURCES (with verified dates): {json.dumps(sources, ensure_ascii=False)}

Return STRICT JSON only:
{{
  "chosen_angle": "",
  "core_thesis": "",
  "chain_of_consequence": ["Trigger", "Physical/Structural Constraint", "Hidden Power or Margin Shift", "Consequence / Leverage"],
  "verified_facts": [
    {{
      "fact": "",
      "source_id": "1",
      "source_kind": "NEWS|REPORT/PDF|WEB|VIDEO",
      "published_date": "copied strictly from source",
      "verbatim_excerpt": "exact quote/snippet copied strictly from that source with clean spaces",
      "highlight_phrase": "short 4-9 word phrase inside verbatim_excerpt to sweep in gold",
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
        "max_output_tokens": 5500,
    }, timeout=180).get("parsed") or {}

    # Gemini Pass 2: Documentary Flow Restructurer
    print("Gemini Pass 2/3: Observatory documentary flow restructuring")
    if script_mode == "verbatim" and custom_script:
        script_directive = f"""CRITICAL VERBATIM LOCK: Keep the user's EXACT spoken words untouched — split cleanly into EXACTLY 5 timed scenes covering <=58 seconds. DO NOT rewrite, paraphrase, or add spoken words!
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    elif script_mode == "polish" and custom_script:
        script_directive = f"""LIGHT POLISH MODE: Preserve the user's exact ideas, voice, and narrative sequence while tightening pacing strictly to 45-58 seconds (~115-145 spoken words across EXACTLY 5 scenes) and verifying any stats.
USER SCRIPT: \"\"\"{custom_script}\"\"\""""
    else:
        script_directive = "Write an original, calm, piercing 45-58 second observatory documentary script (~115-145 spoken words total across EXACTLY 5 scenes)."

    flow_prompt = f"""{CREATOR_PERSONA_PROMPT}

You are a world-class investigative documentary scriptwriter (calm Nitish Rajput clarity + dark-luxury restraint).
TONE: {pillar['tone_hint']}
RECENCY CONTEXT: {recency['label']} (current date: December 2026).
BANNED AI CLICHES (ZERO tolerance): {", ".join(BANNED_CLICHES)}.

OBSERVATORY FLOW (strictly 9:16, 45-58s, NEVER over 60s):
- Scene 1 (0:00-0:08): First 3-second high-value disruption hook (no clickbait trope).
- Scene 2 (0:08-0:20): Verified proof anchored to a primary report, dated news article, PDF, or YouTube caption.
- Scene 3 (0:20-0:33): Hidden second-order constraint / Chain-of-Consequence.
- Scene 4 (0:33-0:46): Real leverage / margin shift / positioning (with caveat or counterpoint).
- Scene 5 (0:46-0:55): Calm authority reflection + sharp comment-debate question.

{script_directive}
USER GUIDANCE: {instructions or "None"}
AUDITED EVIDENCE: {json.dumps(audit, ensure_ascii=False)}

IMPORTANT: on_screen_text MUST be ultra-short kinetic micro-text (2-5 words MAX, e.g. "26.3 GW Power Wall", "Not A Chip Problem") — NEVER a full sentence or slide heading.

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
      "spoken_text": "",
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
        "max_output_tokens": 5500,
    }, timeout=180).get("parsed") or {}

    # Gemini Pass 3: Visual, Real Screenshot Cutouts & Minimalist FLUX Cover Director
    print("Gemini Pass 3/3: Real screenshot cutouts, active pointers & FLUX cover brief")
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

You are an elite dark-editorial Art Director designing a human-edited investigative 9:16 documentary Reel (#0A0A0A matte black, #FFFFFF crisp white, #D4AF37 muted gold, optional #B23A3A muted crimson ONLY for genuine risk/danger stats).
ZERO topic slides. ZERO paper animations. ZERO banned AI clichés ({", ".join(BANNED_CLICHES)}).

Combine the audited evidence and the 5-scene flow into the final Engine 1 Draft JSON:
- Assign strong, moody coverr-friendly `visual_query` prompts for every scene (2-4 concrete visual nouns).
- For 2 scenes (typically Scene 2 and Scene 4, or Scene 2 and Scene 3), enable `article_cutout.show: true` using a REAL `source_id` from VALID SOURCES below:
  * Prefer **primary NEWS, REPORT/PDF, or authoritative WEB/VIDEO sources** that have a verified publication date.
  * `cutout_type`: `"masthead"` (real publication masthead + headline + date) or `"proof_crop"` (zoomed passage/table/stat highlight).
  * `highlight_quote`: exact clean excerpt/caption quote (no merged words!).
  * `highlight_phrase`: exact 4-9 word phrase inside the source text for the gold highlighter sweep.
  * `callout_value`: crisp key figure inside the quote (e.g. `"26.3 GW"`, `"₹33,000 cr"`, `"0-250 MW"`), or `""`.
  * `callout_label`: short 2-3 word context (e.g. `"2031-32 forecast"`, `"Order backlog"`), or `""`.
- Keep `on_screen_text` to **2-5 words MAX** (kinetic beats only). Put `metric_badge` on stat scenes (e.g. `"26.3 GW"`, `"₹33,000 CR"`).
- Design a **minimalist, butter-clean 9:16 Cover** (`cover_config`):
  * `title`: **2-4 BOLD WORDS ONLY**
  * `accent_word`: 1 exact word inside `title`
  * `tone_badge`: `"crimson"` ONLY if genuine danger/risk story, else `"gold"`
  * `flux_prompt`: iconic single physical subject on matte black `#0A0A0A`, dramatic rim light, negative space top/bottom, **ZERO text/letters/watermark**.

PILLAR: {pillar['name']} (id {pillar['id']})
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
    "voice_id": "en-US-AndrewMultilingualNeural",
    "voice_rate": "+2%",
    "voice_pitch": "-2Hz",
    "ambient_audio": true
  }},
  "video_script": [
    {{
      "scene": 1,
      "time_range": "0:00-0:08",
      "spoken_text": "",
      "on_screen_text": "",
      "accent_word": "",
      "visual_query": "",
      "tone_accent": "gold",
      "metric_badge": "",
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
        "max_output_tokens": 7500,
    }, timeout=180).get("parsed") or {}

    # Preserve verbatim lock mode if requested
    if script_mode == "verbatim" and custom_script:
        flow_scenes = flow.get("scenes") or []
        final_scenes = final_draft.get("video_script") or []
        if len(flow_scenes) == 5 and len(final_scenes) == 5:
            for fs, ds in zip(flow_scenes, final_scenes):
                if fs.get("spoken_text"):
                    ds["spoken_text"] = fs["spoken_text"]

    # Post-generation anti-cliché lint & 1-shot persona rewrite
    final_draft = rewrite_cliches_if_needed(origin, token, final_draft, script_mode)

    # Carry audit verification fields & attach authoritative source dates to every cutout
    final_draft["recency_mode"] = recency["mode"]
    final_draft["recency_label"] = recency["label"]
    src_by_id = {str(s["source_id"]): s for s in sources}
    for s in final_draft.get("video_script") or []:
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True, help="Path to job.json")
    args = parser.parse_args()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN secret is required to sign callbacks to the Cloudflare Worker.")

    job = json.loads(args.job.read_text(encoding="utf-8"))
    origin = str(job.get("worker_origin") or "https://video.peacefulife0.workers.dev").strip()
    pillar_id = int(job.get("pillar_id") or 1)
    pillar = PILLARS.get(pillar_id, PILLARS[1])
    recency = classify_recency_mode(job, pillar)

    try:
        print(f"Starting deep research | mode={job.get('creation_mode')} | pillar={pillar['id']} | {recency['label']}")
        history_resp = call_worker(origin, token, "story-history", {})
        history = history_resp.get("history") or []

        sources = gather_multiplatform_sources(origin, token, job, pillar, recency)
        print(
            f"Gathered {len(sources)} unique sources | "
            f"verified dates: {sum(1 for s in sources if s.get('date_status') == 'verified')} | "
            f"videos with captions: {sum(1 for s in sources if s.get('transcript_excerpt'))}"
        )

        if not sources and job.get("creation_mode") != "script_verbatim":
            raise RuntimeError("No credible sources returned from multi-platform research.")

        draft = run_three_pass_gemini(origin, token, job, pillar, recency, sources, history)

        print("Delivering completed draft to Worker (FLUX cover + A4 PDF + Telegram card)...")
        delivered = call_worker(origin, token, "deliver", {
            "draft": draft,
            "sources": sources,
            "pillar_id": pillar["id"],
            "creation_mode": job.get("creation_mode") or "topic",
            "recency_mode": recency["mode"],
            "recency_label": recency["label"],
            "runner": "github_deep_research",
        }, timeout=120)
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
