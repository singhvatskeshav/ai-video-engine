#!/usr/bin/env python3
"""Engine 1 Deep Multi-Platform Research Runner (GitHub Actions).

Uses HMAC-signed calls back to the Cloudflare Worker proxy so ZERO extra GitHub
Secrets (like GEMINI_API_KEY or TAVILY_API_KEY) are needed. Only TELEGRAM_BOT_TOKEN
is required to authenticate callbacks, and all API keys stay inside Cloudflare.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests

PILLARS = {
    1: {
        "id": 1,
        "name": "Hidden Shifts & Power Structures",
        "short_name": "Pillar 1 · Hidden Shifts",
        "focus": "Hidden structural shifts, power structures, capital flows, policy incentives, supply chains, AI bottlenecks, and second-order global/India consequences — grounded strictly in primary evidence, never conspiracy claims.",
        "search_seed": "AI infrastructure energy supply chain policy shift primary report dataset institutional analysis",
        "tone_hint": "Calm investigative observatory documentary — reveal the hidden mechanism with cold clarity.",
    },
    2: {
        "id": 2,
        "name": "Leverage, Business & Future-Proof Strategy",
        "short_name": "Pillar 2 · Leverage & Strategy",
        "focus": "Asymmetric opportunities, boring high-margin industries, business moats, pricing tactics, career positioning, and concrete future-proof strategy built for the next 10 years.",
        "search_seed": "business moat pricing power emerging industry talent shortage economic report study",
        "tone_hint": "Sharp strategic advisor — turn awareness of shifts into grounded, realistic leverage.",
    },
    3: {
        "id": 3,
        "name": "High-Agency Psychology & Execution Habits",
        "short_name": "Pillar 3 · Psychology & Habits",
        "focus": "Anti-fluff cognitive biases, decision frameworks, deep focus systems, mental models, inversion, second-order thinking, and execution habits grounded in behavioral science and real case studies.",
        "search_seed": "cognitive bias behavioral economics decision making research study focus psychology",
        "tone_hint": "Quiet, piercing mental clarity — expose the trap and give one crisp operating principle.",
    },
}

HARD_EXCLUSIONS = (
    "Sports scores, celebrity/entertainment gossip, shallow breaking news with no structural lesson, "
    "generic motivational fluff ('wake up at 5 AM'), or unverified conspiracy theories lacking primary evidence."
)

BANNED_CLICHES = [
    "in today's fast-paced world",
    "delve",
    "game-changer",
    "unlock",
    "tapestry",
    "revolutionize",
    "let's dive in",
    "buckle up",
    "ever wondered",
]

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
    """Retrieve real verbatim captions/transcript snippets from a YouTube video (non-fatal if blocked)."""
    vid = extract_youtube_video_id(video_url)
    if not vid:
        return None
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore

        entries = None
        # Support both youtube-transcript-api v1+ and legacy <1.0 APIs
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
            if not txt or txt.startswith("[") and txt.endswith("]"):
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
        return transcript[:max_chars] if len(transcript) >= 80 else None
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


def gather_multiplatform_sources(origin: str, token: str, job: dict[str, Any], pillar: dict[str, Any]) -> list[dict[str, Any]]:
    """Stay strictly within ~6-8 Tavily credits per deep Reel while gathering web + YouTube captions."""
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip() or pillar["search_seed"]
    custom_script = str(job.get("custom_script") or "").strip()
    user_urls = [str(u) for u in (job.get("source_urls") or []) if str(u).startswith("http")]

    search_topic = custom_script[:180] if creation_mode == "script_verbatim" and custom_script else topic
    collected: list[dict[str, Any]] = []

    # Pass 1: Primary Web, Institutional Reports & Official Datasets (~2 Tavily credits)
    print(f"Pass 1: Primary web & institutional search for '{search_topic[:70]}'")
    p1 = call_worker(origin, token, "tavily-search", {
        "query": f"{search_topic} primary report dataset official study analysis",
        "max_results": 7,
    })
    collected.extend(p1.get("results") or [])

    # Pass 2: Videos, Interviews & Cross-Platform Signals (~2 Tavily credits)
    if creation_mode != "script_verbatim":
        print("Pass 2: YouTube video/interview search")
        p2 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} interview analysis documentary explanation",
            "max_results": 5,
            "include_domains": ["youtube.com", "youtu.be"],
        })
        collected.extend(p2.get("results") or [])

        # Pass 3: Counter-evidence / India-global context (~2 Tavily credits)
        print("Pass 3: Counter-evidence & independent verification search")
        p3 = call_worker(origin, token, "tavily-search", {
            "query": f"{search_topic} risks limitations counterargument India global data",
            "max_results": 4,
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
                    item["deep_excerpt"] = raw[:2000]
            for u in user_urls:
                if u in ext_map and u not in existing_urls:
                    host = urlparse(u).netloc.replace("www.", "") or "User Source"
                    collected.insert(0, {
                        "source_type": "article",
                        "title": f"User-supplied source ({host})",
                        "url": u,
                        "publisher": host,
                        "published_date": "User provided",
                        "excerpt": ext_map[u][:1400],
                        "deep_excerpt": ext_map[u][:2000],
                    })
        except Exception as exc:
            print(f"Tavily extract skipped ({exc.__class__.__name__})")

    # Retrieve real YouTube captions/transcripts on user video URLs + top 2 discovered videos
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
                "published_date": "Video transcript",
                "excerpt": transcript[:900],
                "transcript_excerpt": transcript,
            })

    return dedupe_sources(collected)[:12]


def run_three_pass_gemini(
    origin: str,
    token: str,
    job: dict[str, Any],
    pillar: dict[str, Any],
    sources: list[dict[str, Any]],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """3 dedicated, unrushed Gemini passes: (1) Evidence Auditor, (2) Documentary Flow, (3) Visual & Cover Director."""
    creation_mode = str(job.get("creation_mode") or "topic")
    topic = str(job.get("topic") or "").strip()
    instructions = str(job.get("user_instructions") or "").strip()
    custom_script = str(job.get("custom_script") or "").strip()
    script_mode = str(job.get("script_mode") or "").strip()
    recent_titles = [str(h.get("headline") or "") for h in history[-12:]]

    # Gemini Pass 1: Evidence & Fact Auditor
    print("Gemini Pass 1/3: Evidence & 50-rule fact audit")
    audit_prompt = f"""You are the senior investigative Evidence & Fact Auditor for Engine 1 (Daily 60-Second 9:16 Reels).
Audit every web report, institutional excerpt, and YouTube caption/transcript snippet below.

HARD EXCLUSIONS (reject/avoid): {HARD_EXCLUSIONS}
50 EDITORIAL RULES:
{EDITORIAL_50_RULES}

PILLAR: {pillar['short_name']} — {pillar['focus']}
CREATION MODE: {creation_mode}
TOPIC: {topic or "Choose the sharpest structural insight backed by the strongest primary evidence."}
USER GUIDANCE: {instructions or "None"}
CUSTOM SCRIPT (if provided): {custom_script[:2000] if custom_script else "None"}
RECENT EPISODES (do not repeat): {json.dumps(recent_titles, ensure_ascii=False)}
GATHERED SOURCES (web + videos + captions): {json.dumps(sources, ensure_ascii=False)}

Return STRICT JSON only:
{{
  "chosen_angle": "",
  "core_thesis": "",
  "chain_of_consequence": ["Step 1", "Step 2", "Step 3", "Leverage"],
  "verified_facts": [
    {{
      "fact": "",
      "source_id": "1",
      "source_type": "article|video",
      "verbatim_excerpt": "exact quote/snippet copied strictly from that source",
      "highlight_phrase": "short 4-9 word phrase inside verbatim_excerpt to sweep in gold",
      "is_risk_or_danger": false,
      "metric_badge": "optional short stat like '+240% POWER' or ''"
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
        "max_output_tokens": 5000,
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

    flow_prompt = f"""You are a world-class documentary scriptwriter blending calm Nitish Rajput investigative clarity with @wealth dark-luxury restraint.
TONE: {pillar['tone_hint']}
BANNED AI CLICHES (ZERO tolerance): {", ".join(BANNED_CLICHES)}.
OBSERVATORY FLOW (strictly 9:16, 45-58s, NEVER over 60s):
- Scene 1 (0:00-0:08): First 3-second high-value disruption hook.
- Scene 2 (0:08-0:20): Verified proof anchored to a primary report, article, or verbatim YouTube caption.
- Scene 3 (0:20-0:33): Hidden second-order Chain-of-Consequence that makes viewers say "I never saw that."
- Scene 4 (0:33-0:46): Real leverage / concrete solution / positioning (plus nuance/counterpoint).
- Scene 5 (0:46-0:55): Calm authority reflection + comment-debate question.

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
  "cross_domain_chain": ["A", "B", "C", "Leverage"],
  "scenes": [
    {{
      "scene": 1, "time_range": "0:00-0:08",
      "spoken_text": "",
      "on_screen_text": "Short punchy 4-7 word line",
      "accent_word": "1 exact word inside on_screen_text"
    }}
  ],
  "social_metadata": {{
    "youtube_title": "Shorts title <= 68 chars",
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

    # Gemini Pass 3: Visual, Poster-Cutout & Minimalist FLUX Cover Art Director
    print("Gemini Pass 3/3: Poster cutouts, B-roll cues & minimalist FLUX cover brief")
    director_prompt = f"""You are an elite dark-editorial Art Director designing a Nitish Rajput-caliber 9:16 documentary Reel (#0A0A0A matte black, #FFFFFF crisp white, #D4AF37 muted gold, optional #B23A3A muted crimson ONLY for genuine risk/danger stats).
ZERO paper animations. ZERO cheesy clichés. Strip any accidental banned AI clichés ({", ".join(BANNED_CLICHES)}).

Combine the audited evidence and the 5-scene flow into the final Engine 1 Draft JSON:
- Assign strong, moody coverr-friendly visual_query prompts for every scene (2-4 concrete visual nouns, e.g. "server room dark moody", "city skyline night aerial", "power lines sunset dramatic").
- For 2 scenes (typically Scene 2 and Scene 3 or 4), enable `article_cutout.show: true` using a REAL `source_id` from the audited facts / sources below, with `highlight_quote` (exact excerpt/caption quote) and `highlight_phrase` (exact 4-9 word phrase inside it for the animated gold highlighter sweep!).
- Design a **minimalist, butter-clean 9:16 Cover** (`cover_config`):
  * `title`: **2-4 BOLD WORDS ONLY** (huge, unmistakable, zero filler!)
  * `accent_word`: 1 exact word inside `title` for gold/crimson accent
  * `tone_badge`: `"crimson"` ONLY if genuine danger/risk story, else `"gold"`
  * `flux_prompt`: iconic single physical subject on matte black `#0A0A0A` background, dramatic warm rim lighting, generous negative space at top/bottom for typography, **ZERO text, ZERO letters, ZERO words, ZERO watermark**.

PILLAR: {pillar['name']} (id {pillar['id']})
AUDITED EVIDENCE: {json.dumps(audit, ensure_ascii=False)}
FLOW DRAFT: {json.dumps(flow, ensure_ascii=False)}
VALID SOURCE IDS: {json.dumps([{"source_id": s["source_id"], "source_type": s.get("source_type", "article"), "publisher": s.get("publisher"), "title": s.get("title")} for s in sources], ensure_ascii=False)}

Return STRICT JSON only:
{{
  "pillar_id": {pillar['id']},
  "domain": "{pillar['name']}",
  "subdomain": "concise sub-angle",
  "mode": "Analysis",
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
        "highlight_quote": "",
        "highlight_phrase": ""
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
        "max_output_tokens": 7000,
    }, timeout=180).get("parsed") or {}

    # Hard safeguard for verbatim lock mode: enforce exact scene spoken words intact if Gemini drifted
    if script_mode == "verbatim" and custom_script:
        flow_scenes = flow.get("scenes") or []
        final_scenes = final_draft.get("video_script") or []
        if len(flow_scenes) == 5 and len(final_scenes) == 5:
            for fs, ds in zip(flow_scenes, final_scenes):
                if fs.get("spoken_text"):
                    ds["spoken_text"] = fs["spoken_text"]

    # Carry audit verification fields safely if omitted
    ver = final_draft.setdefault("verification", {})
    if not ver.get("limitations_and_uncertainty") and audit.get("limitations_and_uncertainty"):
        ver["limitations_and_uncertainty"] = audit["limitations_and_uncertainty"]
    if not ver.get("confidence") and audit.get("confidence"):
        ver["confidence"] = audit["confidence"]
    if not ver.get("contradictions") and audit.get("contradictions"):
        ver["contradictions"] = audit["contradictions"]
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

    try:
        print(f"Starting deep research | mode={job.get('creation_mode')} | pillar={pillar['id']}")
        history_resp = call_worker(origin, token, "story-history", {})
        history = history_resp.get("history") or []

        sources = gather_multiplatform_sources(origin, token, job, pillar)
        print(f"Gathered {len(sources)} unique sources (videos with captions: {sum(1 for s in sources if s.get('transcript_excerpt'))})")

        if not sources and job.get("creation_mode") != "script_verbatim":
            raise RuntimeError("No credible sources returned from multi-platform research.")

        draft = run_three_pass_gemini(origin, token, job, pillar, sources, history)

        print("Delivering completed draft to Worker (FLUX cover + A4 PDF + Telegram card)...")
        delivered = call_worker(origin, token, "deliver", {
            "draft": draft,
            "sources": sources,
            "pillar_id": pillar["id"],
            "creation_mode": job.get("creation_mode") or "topic",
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
