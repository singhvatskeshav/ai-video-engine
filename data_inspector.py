#!/usr/bin/env python3
"""Independent Data Quality Inspector for Engine 1 v5.4 (GitHub Actions).

Runs AFTER Gemini synthesizes the Master Research JSON + draft script and BEFORE
delivering the Amplified A4 Dossier PDF or Telegram preview.

Active Dec 2026 Free-Tier Live Verification Protocol (0 Extra Tavily Credits):
- Step A — Independent Real-Time Web Re-Verification (NO `response_format`, compact <4,500 tokens):
  Groq `openai/gpt-oss-120b` (fallback `openai/gpt-oss-20b` on HTTP 429) with
  `tools=[{"type": "browser_search"}]`.
- Step B — Structured Modification & Patcher (JSON mode, NO `browser_search`):
  Groq `qwen/qwen3.8-27b` -> fallback `openai/gpt-oss-120b` -> fallback Cloudflare Worker
  signed `/api/research-step/ai-patch` (`@cf/openai/gpt-oss-120b`).

Auto-applies structured patches if confidence score < 7.5/10 and re-validates once.
Always enforces:
- Weak-blog stripping (github.io, plainenglish.io, medium.com, businessplusai.com, dailyaiibite.com, substack.com)
- Explicit spoken 1-word comment CTA in final scene ("Neeche comment mein 1 word likho.")
- Full 1-sentence debate PINNED COMMENT ending with the two 1-word choices
- GitHub Actions `::group::` logs, `inspection_report.json`, and `$GITHUB_STEP_SUMMARY` Markdown table.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import requests

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
STEP_A_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
STEP_B_MODELS = ("qwen/qwen3.8-27b", "openai/gpt-oss-120b")
MIN_PASS_SCORE = 7.5
MAX_STEP_A_CHARS = 14000  # Strictly < ~4,500 tokens for Groq 8K TPM free tier!

WEAK_BLOG_DOMAINS = (
    "github.io",
    "plainenglish.io",
    "medium.com",
    "businessplusai.com",
    "dailyaiibite.com",
    "substack.com",
    "quora.com",
    "reddit.com",
    "scribd.com",
    "slideshare.net",
)


def _is_weak_domain(url: str, allowed_user_domains: set[str] | None = None) -> bool:
    try:
        host = urlparse(str(url or "")).netloc.lower().replace("www.", "")
    except Exception:
        return False
    if not host:
        return False
    if allowed_user_domains and any(host == d or host.endswith("." + d) for d in allowed_user_domains):
        return False
    return any(host == bad or host.endswith("." + bad) for bad in WEAK_BLOG_DOMAINS)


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
    """Keep Step A payload tightly under ~4,500 tokens (<=14,000 chars)."""
    scenes_compact = [
        {
            "scene": s.get("scene"),
            "spoken_display": str(s.get("spoken_display") or s.get("spoken_text") or "")[:360],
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
        "summary": str((draft.get("editorial") or {}).get("summary") or "")[:450],
        "verified_claims": [str(c)[:180] for c in ((draft.get("verification") or {}).get("verified_claims") or [])[:8]],
        "contradictions": [str(c)[:160] for c in ((draft.get("verification") or {}).get("contradictions") or [])[:4]],
        "scenes": scenes_compact,
        "pinned_comment": str((draft.get("social_metadata") or {}).get("pinned_comment") or "")[:200],
        "sources": sources_compact,
    }
    raw = json.dumps(payload, ensure_ascii=False)
    return raw[:MAX_STEP_A_CHARS]


def _call_groq_step_a(
    draft_compact_json: str,
    groq_api_key: str,
    *,
    http_post: Callable[..., Any] | None = None,
    timeout: int = 45,
) -> tuple[str, str]:
    """Step A: Groq `openai/gpt-oss-120b` (fallback `openai/gpt-oss-20b` on 429) with browser_search, NO response_format."""
    post_fn = http_post or requests.post
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    prompt = (
        f"You are an independent fact-checker verifying a short documentary draft on {today}.\n"
        "Use browser_search to independently verify live web facts. Do NOT output JSON schema blocks; reply in concise bullet findings.\n"
        "Verify ALL 4 checks:\n"
        "1. Every headline statistic, figure, and publish date (flag outdated or inaccurate numbers + give verified live number & source).\n"
        "2. Real-world counter-evidence (e.g., active 2026 layoffs vs 'no job loss', cost/regulatory failures) missing from the draft.\n"
        "3. Any weak/unverified blog domains that should be stripped (github.io, medium.com, plainenglish.io, businessplusai.com, dailyaiibite.com, substack.com).\n"
        "4. Historical (2023-2025) data mislabeled as current 2026 news.\n\n"
        f"DRAFT:\n{draft_compact_json}"
    )[:MAX_STEP_A_CHARS]

    headers = {"Authorization": f"Bearer {groq_api_key}", "Content-Type": "application/json"}
    last_err = ""
    for model in STEP_A_MODELS:
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [{"type": "browser_search"}],
            "temperature": 0.2,
            "max_completion_tokens": 1200,
        }
        try:
            resp = post_fn(GROQ_CHAT_URL, headers=headers, json=body, timeout=timeout)
            if resp.status_code == 429:
                last_err = f"{model}: HTTP 429 rate-limited"
                continue
            if not getattr(resp, "ok", False):
                last_err = f"{model}: HTTP {resp.status_code}"
                continue
            data = resp.json()
            text = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "").strip()
            if text:
                return text, model
        except Exception as exc:
            last_err = f"{model}: {exc.__class__.__name__}"
    raise RuntimeError(f"Groq Step A live search unavailable ({last_err or 'no response'})")


def _sign_worker_body(token: str, raw_body: str) -> str:
    return hmac.new(
        token.encode("utf-8"),
        f"video-engine:research-step:{raw_body}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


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


def _call_step_b_patcher(
    draft_compact_json: str,
    live_findings: str,
    groq_api_key: str,
    *,
    worker_origin: str = "",
    worker_token: str = "",
    http_post: Callable[..., Any] | None = None,
    timeout: int = 45,
) -> tuple[dict[str, Any], str]:
    """Step B: JSON mode, NO browser_search. Groq qwen/qwen3.8-27b -> openai/gpt-oss-120b -> CF env.AI."""
    post_fn = http_post or requests.post
    prompt = (
        "You are a senior fact-check patcher. Convert the LIVE VERIFICATION FINDINGS below into STRICT JSON ONLY.\n"
        "Return exact keys:\n"
        '{\n'
        '  "score": 8.2,\n'
        '  "verdict": "PASS|PATCHED|NEEDS_REVIEW",\n'
        '  "verified_claims_count": 3,\n'
        '  "flagged_issues": ["short issue"],\n'
        '  "weak_domains_to_strip": ["domain.com"],\n'
        '  "counter_evidence_note": "1-2 crisp sentences reconciling counter-evidence",\n'
        '  "headline_patch": "",\n'
        '  "scene_patches": [{"scene": 1, "spoken_display": "plain Hinglish replacement (<=14 words/sent)", "reason": ""}],\n'
        '  "pinned_comment_patch": "Full 1-sentence debate question ending with two 1-word choices?",\n'
        '  "summary_verdict": "1 line summary"\n'
        '}\n'
        "RULES:\n"
        "- Score 0.0 to 10.0 honestly. Use < 7.5 if ANY inaccurate/outdated figure, weak blog, missing counter-evidence, or broken CTA exists.\n"
        "- Keep spoken_display patches in plain everyday Hinglish (8-14 words/sentence, zero unexplained jargon).\n"
        "- Never include banned phrases like 'Follow me', 'Like and subscribe', or 'Share karo'.\n"
        "- `pinned_comment_patch` must be a FULL 1-sentence question ending with the two 1-word options (never 1 word!).\n\n"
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
                "max_completion_tokens": 1200,
            }
            try:
                resp = post_fn(GROQ_CHAT_URL, headers=headers, json=body, timeout=timeout)
                if resp.status_code == 429 or not getattr(resp, "ok", False):
                    continue
                data = resp.json()
                content = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
                parsed = _extract_json_object(content)
                if parsed:
                    return parsed, model
            except Exception:
                continue

    if worker_origin and worker_token:
        return _call_worker_cf_ai_fallback(prompt, worker_origin, worker_token, http_post=post_fn, timeout=timeout)
    return {}, "deterministic_only"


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
    has_comment_instr = bool(re.search(r"\bcomment\b.*\b(1|ek|one)\s*word\b|\b(1|ek|one)\s*word\b.*\bcomment\b|\bcomment\s+mein\b|\bneeche\s+(?:comment|1\s+word|ek\s+word)", last_spoken, flags=re.IGNORECASE))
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
) -> tuple[list[dict[str, Any]], list[str], int]:
    patches_applied: list[str] = []

    # 1. Strip weak-blog domains deterministically + anything inspector flagged
    extra_weak = {str(d).lower().replace("www.", "") for d in (patch_obj.get("weak_domains_to_strip") or []) if d}
    clean_sources: list[dict[str, Any]] = []
    stripped_count = 0
    for s in sources:
        url = str(s.get("url") or "")
        host = urlparse(url).netloc.lower().replace("www.", "") if url else ""
        if _is_weak_domain(url, allowed_user_domains) or (host and host in extra_weak and (not allowed_user_domains or host not in allowed_user_domains)):
            stripped_count += 1
            patches_applied.append(f"Stripped weak blog citation: {host}")
            continue
        clean_sources.append(s)
    if not clean_sources and sources:
        # Never wipe 100% of sources if only 1 weak source existed; just flag it!
        clean_sources = sources
        patches_applied.append("Retained sole source with low-authority warning (no replacement URL).")
    elif stripped_count:
        for i, s in enumerate(clean_sources, start=1):
            s["source_id"] = str(i)

    # 2. Apply headline patch
    hl_patch = str(patch_obj.get("headline_patch") or "").strip()
    if hl_patch and len(hl_patch) >= 12:
        draft.setdefault("editorial", {})["headline"] = hl_patch[:160]
        patches_applied.append("Updated headline per live verification.")

    # 3. Apply counter-evidence note
    counter_note = str(patch_obj.get("counter_evidence_note") or "").strip()
    if counter_note:
        ver = draft.setdefault("verification", {})
        contras = list(ver.get("contradictions") or [])
        if counter_note not in contras:
            contras.insert(0, counter_note[:280])
            ver["contradictions"] = contras[:8]
            patches_applied.append("Added live-verified counter-evidence note.")

    # 4. Apply scene rewrites
    scenes = draft.get("video_script") or []
    for sp in (patch_obj.get("scene_patches") or [])[:4]:
        if not isinstance(sp, dict):
            continue
        sc_no = int(sp.get("scene") or 0)
        new_disp = str(sp.get("spoken_display") or "").strip()
        if 1 <= sc_no <= len(scenes) and len(new_disp.split()) >= 5:
            scenes[sc_no - 1]["spoken_display"] = new_disp[:420]
            scenes[sc_no - 1]["spoken_text"] = new_disp[:420]
            patches_applied.append(f"Patched Scene {sc_no}: {str(sp.get('reason') or 'fact/balance update')[:80]}")

    # 5. Apply pinned comment patch if valid full question
    pc_patch = str(patch_obj.get("pinned_comment_patch") or "").strip()
    if pc_patch and len(re.findall(r"[A-Za-z0-9']+", pc_patch)) >= 6 and "?" in pc_patch:
        draft.setdefault("social_metadata", {})["pinned_comment"] = pc_patch[:280]
        patches_applied.append("Updated PINNED COMMENT with full 1-sentence debate question.")

    # 6. Always enforce final spoken CTA + full-sentence PINNED COMMENT deterministically
    patches_applied.extend(ensure_cta_and_pinned_comment(draft))
    return clean_sources, patches_applied, stripped_count


def _write_github_step_summary(report: dict[str, Any]) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        rows = [
            "### Data Quality Inspector Audit (Engine 1 v5.4)",
            "",
            "| Check | Value |",
            "| --- | --- |",
            f"| **Verdict** | `{report.get('verdict', 'UNKNOWN')}` |",
            f"| **Confidence Score** | `{report.get('score', 0):.1f} / 10` |",
            f"| **Live Search Verifier (Step A)** | `{report.get('step_a_model', 'none')}` |",
            f"| **Structured Patcher (Step B)** | `{report.get('step_b_model', 'none')}` |",
            f"| **Live-Checked Claims** | `{report.get('verified_claims_count', 0)}` |",
            f"| **Auto-Patches Applied** | `{report.get('patches_count', 0)}` |",
            f"| **Weak Blogs Stripped** | `{report.get('weak_blogs_stripped', 0)}` |",
            f"| **Tavily Credits Used** | `{report.get('tavily_credits_used', 0)} / 3` |",
            "",
        ]
        if report.get("patches_applied"):
            rows.append("**Applied Patches:**")
            for p in report["patches_applied"][:8]:
                rows.append(f"- {p}")
            rows.append("")
        Path(summary_path).parent.mkdir(parents=True, exist_ok=True)
        with Path(summary_path).open("a", encoding="utf-8") as fh:
            fh.write("\n".join(rows) + "\n")
    except Exception:
        pass


def run_inspection(
    draft: dict[str, Any],
    sources: list[dict[str, Any]],
    *,
    tavily_credits_used: int = 0,
    groq_api_key: str | None = None,
    worker_origin: str = "",
    worker_token: str = "",
    user_urls: list[str] | None = None,
    report_path: Path | None = Path("inspection_report.json"),
    http_post: Callable[..., Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """Run independent 2-step live verification, auto-patch if score < 7.5/10, and re-validate once."""
    api_key = (groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
    allowed_user_domains = {
        urlparse(u).netloc.lower().replace("www.", "")
        for u in (user_urls or [])
        if str(u).startswith("http")
    }

    print("::group::Data Quality Inspector (Independent Live Verification)")
    all_patches: list[str] = []
    total_stripped = 0
    step_a_model = "skipped"
    step_b_model = "deterministic_only"
    live_findings = ""
    score = 7.5
    verdict = "PASS_DETERMINISTIC"
    verified_claims_count = len((draft.get("verification") or {}).get("verified_claims") or [])
    flagged_issues: list[str] = []
    summary_verdict = ""
    passes_run = 0
    cur_sources = list(sources or [])

    for attempt in range(2):
        passes_run += 1
        compact = _compact_draft_summary_for_inspector(draft, cur_sources)
        patch_obj: dict[str, Any] = {}

        if api_key:
            try:
                live_findings, step_a_model = _call_groq_step_a(compact, api_key, http_post=http_post)
                print(f"Pass {passes_run} Step A OK [{step_a_model}]: {len(live_findings)} chars")
            except Exception as exc:
                step_a_model = f"unavailable ({exc.__class__.__name__})"
                live_findings = f"Live browser_search unavailable ({exc}). Run deterministic authority, counter-evidence, and CTA checks."
                print(f"Pass {passes_run} Step A skipped: {exc}")
        else:
            step_a_model = "skipped (GROQ_API_KEY unset)"
            live_findings = "GROQ_API_KEY not configured in runner environment. Audit claims, weak blogs, and CTA deterministically."
            print("Step A skipped: GROQ_API_KEY unset (will use deterministic checks + Step B CF fallback if available).")

        if api_key or (worker_origin and worker_token):
            try:
                patch_obj, step_b_model = _call_step_b_patcher(
                    compact, live_findings, api_key,
                    worker_origin=worker_origin, worker_token=worker_token, http_post=http_post,
                )
                print(f"Pass {passes_run} Step B OK [{step_b_model}]: score={patch_obj.get('score')}")
            except Exception as exc:
                step_b_model = f"fallback_deterministic ({exc.__class__.__name__})"
                print(f"Pass {passes_run} Step B skipped: {exc}")

        if patch_obj:
            try:
                score = max(0.0, min(10.0, float(patch_obj.get("score", 7.5))))
            except Exception:
                score = 7.5
            verdict = str(patch_obj.get("verdict") or ("PASS" if score >= MIN_PASS_SCORE else "PATCHED")).upper()
            verified_claims_count = int(patch_obj.get("verified_claims_count") or verified_claims_count)
            flagged_issues = [str(x)[:180] for x in (patch_obj.get("flagged_issues") or [])[:8]]
            summary_verdict = str(patch_obj.get("summary_verdict") or "")[:240]

        # Apply patches deterministically (+ Step B patches when score < 7.5 or weak blogs/issues exist)
        cur_sources, pass_patches, stripped = _apply_inspector_patches(
            draft, cur_sources, patch_obj if (score < MIN_PASS_SCORE or attempt == 0) else {},
            allowed_user_domains=allowed_user_domains,
        )
        all_patches.extend(pass_patches)
        total_stripped += stripped

        if score >= MIN_PASS_SCORE or not api_key:
            break
        print(f"Score {score:.1f} < {MIN_PASS_SCORE} — applied {len(pass_patches)} auto-patch(es), re-validating once...")

    if all_patches and verdict == "PASS":
        verdict = "PATCHED" if score < MIN_PASS_SCORE else "PASS_WITH_PATCHES"
    if not patch_obj_present(step_b_model):
        # Deterministic baseline check score
        weak_left = sum(1 for s in cur_sources if _is_weak_domain(str(s.get("url") or ""), allowed_user_domains))
        has_contra = bool((draft.get("verification") or {}).get("contradictions"))
        score = round(max(5.5, 8.2 - (1.2 if weak_left else 0.0) - (0.6 if not has_contra else 0.0)), 1)
        verdict = "PASS_DETERMINISTIC" if score >= MIN_PASS_SCORE else "NEEDS_REVIEW"
        summary_verdict = "Deterministic source-tier, counter-evidence, and CTA verification completed."

    report = {
        "score": round(score, 1),
        "verdict": verdict,
        "passes_run": passes_run,
        "step_a_model": step_a_model,
        "step_b_model": step_b_model,
        "verified_claims_count": verified_claims_count,
        "patches_count": len(all_patches),
        "patches_applied": all_patches[:16],
        "weak_blogs_stripped": total_stripped,
        "flagged_issues": flagged_issues,
        "tavily_credits_used": int(tavily_credits_used),
        "summary_verdict": summary_verdict,
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    draft["inspector_audit"] = report
    draft["tavily_credits_used"] = int(tavily_credits_used)

    if report_path:
        try:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    _write_github_step_summary(report)
    print(f"Inspector Final: score={report['score']}/10 | verdict={verdict} | patches={len(all_patches)} | stripped={total_stripped}")
    print("::endgroup::")
    return draft, cur_sources, report


def patch_obj_present(step_b_model: str) -> bool:
    return bool(step_b_model and not step_b_model.startswith("deterministic") and not step_b_model.startswith("fallback_deterministic"))
