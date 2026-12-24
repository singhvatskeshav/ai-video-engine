#!/usr/bin/env python3
"""Deterministic HTML + CSS + GSAP Compositor for Engine 1 v4.

Supports two identical rendering backends driven from the exact same composition:
1. Primary: HeyGen HyperFrames CLI (`npx hyperframes render`, Apache-2.0, Node 22.19+)
   with `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1`.
2. Automatic Fallback: Deterministic Playwright Chromium frame-seek (`window.__timelines`)
   piped straight into FFmpeg (zero React, zero dropped frames, exact CSS/GSAP parity).

Features:
- 5 rich topic-matched editorial themes loaded from `config/themes.json`
- Full-bleed 1080x1920 multi-layer depth (zero flat default black, zero blank Y=1248..1920)
- Top Micro-Strip (Y=190..260), Primary Stage (Y=280..1070, X=56..960),
  Roman-Hinglish Captions (Y=1090..1310, X=110..895), Living Lower Deck (Y=1310..1920)
- Progressive line-by-line left-to-right quote highlighter synced to narration timing
- 5 animated HTML/SVG/GSAP visual explainers:
  flowchart, comparison_bars, analogy_card, stakeholder_map, case_timeline
- Deterministic audio-reactive waveform bars driven from real audio RMS amplitude envelope
- Story-arc chapter dots (1..5) + quiet 0.8s minimal brand end-card stamp
"""

from __future__ import annotations

import html as html_lib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
THEMES_PATH = REPO_ROOT / "config" / "themes.json"

WIDTH = 1080
HEIGHT = 1920
CHAPTER_LABELS = ["HOOK", "PROOF", "MECHANISM", "LEVERAGE", "TAKEAWAY"]

_THEMES_CACHE: dict[str, Any] | None = None
_GSAP_SOURCE_CACHE: Path | None = None


def load_themes_config() -> dict[str, Any]:
    global _THEMES_CACHE
    if _THEMES_CACHE is None:
        _THEMES_CACHE = json.loads(THEMES_PATH.read_text(encoding="utf-8"))
    return _THEMES_CACHE


def resolve_theme(theme_hint: str | None = None, pillar_id: int = 1) -> dict[str, Any]:
    cfg = load_themes_config()
    themes: dict[str, dict[str, Any]] = cfg["themes"]
    default_id = cfg.get("default_theme", "editorial_news")

    if theme_hint:
        norm = re.sub(r"[^a-z0-9_]+", "_", str(theme_hint).strip().lower()).strip("_")
        if norm in themes:
            return themes[norm]
        raw_low = str(theme_hint).strip().lower()
        for tid, tdata in themes.items():
            if tid in raw_low or any(alias in raw_low for alias in tdata.get("aliases", [])):
                return tdata

    # Sensible pillar fallback if hint omitted
    pillar_defaults = {
        1: "editorial_news",
        2: "markets_capital",
        3: "mindset_agency",
    }
    return themes.get(pillar_defaults.get(pillar_id, default_id), themes[default_id])


def get_brand_config() -> dict[str, Any]:
    cfg = load_themes_config()
    b = dict(cfg.get("brand") or {})
    env_handle = os.getenv("BRAND_HANDLE", "").strip()
    if env_handle:
        b["handle"] = env_handle
    b.setdefault("name", "Keshav Vats")
    b.setdefault("handle", "@keshavvats")
    b.setdefault("watermark_opacity", 0.40)
    return b


def locate_gsap_js() -> Path | None:
    """Locate local gsap.min.js (zero CDN network dependency during render)."""
    global _GSAP_SOURCE_CACHE
    if _GSAP_SOURCE_CACHE and _GSAP_SOURCE_CACHE.exists():
        return _GSAP_SOURCE_CACHE
    candidates = [
        REPO_ROOT / "assets" / "vendor" / "gsap.min.js",
        REPO_ROOT / "node_modules" / "gsap" / "dist" / "gsap.min.js",
        Path("node_modules/gsap/dist/gsap.min.js"),
        Path("assets/vendor/gsap.min.js"),
    ]
    for c in candidates:
        if c.exists() and c.stat().st_size > 10_000:
            _GSAP_SOURCE_CACHE = c.resolve()
            return _GSAP_SOURCE_CACHE
    return None


def _esc(s: Any) -> str:
    return html_lib.escape(str(s or ""), quote=True)


def _js_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def extract_audio_envelope(audio_path: Path | None, duration: float, bins_per_sec: int = 8, bars: int = 32) -> list[list[float]]:
    """Deterministically extract normalized RMS bar amplitudes from real audio via FFmpeg PCM."""
    total_steps = max(4, int(math.ceil(duration * bins_per_sec)))
    if not audio_path or not audio_path.exists() or shutil.which("ffmpeg") is None:
        return [
            [round(0.22 + 0.55 * abs(math.sin((s * 0.42) + b * 0.55)), 2) for b in range(bars)]
            for s in range(total_steps)
        ]

    sample_rate = 4000
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-i", str(audio_path),
                "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "-",
            ],
            check=True,
            capture_output=True,
            timeout=25,
        )
        raw = proc.stdout
        n_samples = len(raw) // 2
        if n_samples < 100:
            raise ValueError("too few samples")
        samples = struct.unpack(f"<{n_samples}h", raw[: n_samples * 2])
        win = max(1, sample_rate // bins_per_sec)
        rms_vals: list[float] = []
        for s in range(total_steps):
            a = s * win
            b = min(n_samples, a + win)
            if a >= n_samples:
                rms_vals.append(0.08)
                continue
            chunk = samples[a:b]
            acc = sum(x * x for x in chunk)
            rms = math.sqrt(acc / max(1, len(chunk))) / 16000.0
            rms_vals.append(min(1.0, max(0.08, rms * 2.2)))
        peak = max(rms_vals) or 1.0
        norm = [min(1.0, max(0.10, v / peak)) for v in rms_vals]
        frames: list[list[float]] = []
        for s in range(total_steps):
            amp = norm[s]
            row = []
            for bi in range(bars):
                center_weight = 1.0 - abs(bi - (bars - 1) / 2.0) / ((bars + 1) / 2.0)
                wave = 0.45 + 0.55 * abs(math.sin(s * 0.55 + bi * 0.48))
                val = max(0.12, min(1.0, amp * (0.35 + 0.65 * center_weight) * wave + 0.08))
                row.append(round(val, 2))
            frames.append(row)
        return frames
    except Exception:
        return [
            [round(0.20 + 0.58 * abs(math.sin((s * 0.40) + b * 0.52)), 2) for b in range(bars)]
            for s in range(total_steps)
        ]


def build_caption_chunks(timings: list[dict[str, Any]], max_words: int = 4) -> list[dict[str, Any]]:
    """Group word timings into punchy 2-4 word Roman-Hinglish caption beats."""
    chunks: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    for item in timings:
        w = str(item.get("word") or "").strip()
        if not w:
            continue
        cur.append({
            "word": w,
            "start": max(0.0, float(item.get("start") or 0.0)),
            "end": max(float(item.get("start") or 0.0) + 0.08, float(item.get("end") or 0.12)),
        })
        if len(cur) >= max_words or (len(cur) >= 2 and re.search(r"[.!?,;:—]$", w)):
            chunks.append({
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
                "words": cur,
            })
            cur = []
    if cur:
        chunks.append({"start": cur[0]["start"], "end": cur[-1]["end"], "words": cur})
    return chunks


def _theme_texture_css(texture_name: str, is_light: bool, accent: str, accent2: str) -> str:
    if texture_name == "halftone_paper":
        return (
            "background-image: "
            "radial-gradient(rgba(40, 30, 18, 0.11) 1.2px, transparent 1.2px), "
            "repeating-linear-gradient(90deg, rgba(26,26,26,0.035) 0 1px, transparent 1px 180px), "
            "linear-gradient(135deg, rgba(255,252,244,0.38) 0%, rgba(184,41,47,0.04) 65%, rgba(197,150,36,0.08) 100%);"
            "background-size: 16px 16px, 100% 100%, 100% 100%;"
        )
    if texture_name == "blueprint_grid":
        return (
            "background-image: "
            "linear-gradient(rgba(46,196,182,0.085) 1px, transparent 1px), "
            "linear-gradient(90deg, rgba(46,196,182,0.085) 1px, transparent 1px), "
            "linear-gradient(rgba(240,165,0,0.13) 1px, transparent 1px), "
            "linear-gradient(90deg, rgba(240,165,0,0.13) 1px, transparent 1px);"
            "background-size: 48px 48px, 48px 48px, 192px 192px, 192px 192px;"
        )
    if texture_name == "capital_ledger":
        return (
            "background-image: "
            "repeating-linear-gradient(0deg, rgba(212,175,55,0.065) 0 1px, transparent 1px 44px), "
            "radial-gradient(rgba(94,168,132,0.14) 1px, transparent 1px), "
            "linear-gradient(125deg, rgba(212,175,55,0.08) 0%, transparent 48%, rgba(94,168,132,0.06) 100%);"
            "background-size: 100% 44px, 32px 32px, 100% 100%;"
        )
    if texture_name == "dossier_stamp":
        return (
            "background-image: "
            "radial-gradient(rgba(60,48,34,0.085) 1px, transparent 1px), "
            "repeating-linear-gradient(0deg, rgba(44,79,107,0.045) 0 1px, transparent 1px 56px), "
            "linear-gradient(140deg, rgba(255,250,242,0.34) 0%, rgba(200,75,49,0.045) 100%);"
            "background-size: 18px 18px, 100% 56px, 100% 100%;"
        )
    # studio_grain (mindset_agency)
    return (
        "background-image: "
        "radial-gradient(rgba(226,185,85,0.11) 1px, transparent 1px), "
        "linear-gradient(135deg, rgba(217,107,39,0.12) 0%, transparent 44%, rgba(226,185,85,0.08) 100%);"
        "background-size: 26px 26px, 100% 100%;"
    )


def _render_explainer_html(explainer: dict[str, Any] | None, theme: dict[str, Any]) -> tuple[str, str]:
    """Return (html_markup, explainer_type) for one of 5 HTML/SVG/GSAP explainer cards."""
    if not isinstance(explainer, dict) or not explainer.get("type"):
        return "", ""

    etype = str(explainer.get("type") or "").strip().lower()
    title = _esc(explainer.get("title") or "HOW IT WORKS")
    kicker = _esc(explainer.get("kicker") or etype.replace("_", " ").upper())

    if etype == "flowchart":
        steps = explainer.get("steps") or []
        if not steps:
            return "", ""
        cards = []
        for i, st in enumerate(steps[:4]):
            lbl = _esc(st.get("label") or f"STEP {i + 1}")
            val = _esc(st.get("detail") or st.get("text") or "")
            arrow = (
                f'<div class="fc-connector" data-step="{i}">'
                f'<svg viewBox="0 0 40 36" width="40" height="36">'
                f'<path class="draw-path" d="M20 2 L20 28 M11 20 L20 30 L29 20" stroke="{theme["accent"]}" stroke-width="3.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
                f'</svg></div>'
            ) if i < min(len(steps), 4) - 1 else ""
            cards.append(
                f'<div class="fc-node" id="fc-node-{i}" data-step="{i}">'
                f'  <div class="fc-idx">0{i + 1}</div>'
                f'  <div class="fc-body">'
                f'    <div class="fc-lbl">{lbl}</div>'
                f'    <div class="fc-val">{val}</div>'
                f'  </div>'
                f'  <div class="fc-dot"></div>'
                f'</div>{arrow}'
            )
        markup = (
            f'<div class="exp-card exp-flowchart" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="fc-stack">{"".join(cards)}</div>'
            f'</div>'
        )
        return markup, "flowchart"

    if etype == "comparison_bars":
        bars = explainer.get("bars") or []
        if not bars:
            return "", ""
        nums = [float(b.get("value") or 0) for b in bars[:4]]
        max_v = max(nums) if nums and max(nums) > 0 else 1.0
        delta = _esc(explainer.get("delta_badge") or "")
        note = _esc(explainer.get("note") or "")
        rows = []
        for i, b in enumerate(bars[:4]):
            val = float(b.get("value") or 0)
            pct = max(8.0, min(100.0, (val / max_v) * 100.0))
            unit = _esc(b.get("display") or f"{val:g}")
            lbl = _esc(b.get("label") or f"Item {i + 1}")
            is_hi = bool(b.get("highlight", i == len(bars[:4]) - 1))
            bar_color = theme["accent"] if is_hi else theme["accent_secondary"]
            rows.append(
                f'<div class="cb-row" id="cb-row-{i}">'
                f'  <div class="cb-meta"><span class="cb-lbl">{lbl}</span><span class="cb-num" style="color:{bar_color}">{unit}</span></div>'
                f'  <div class="cb-track"><div class="cb-fill" id="cb-fill-{i}" data-pct="{pct:.1f}" style="background:{bar_color}; width:{pct:.1f}%;"></div></div>'
                f'</div>'
            )
        delta_html = f'<div class="cb-delta" id="cb-delta">{delta}</div>' if delta else ""
        note_html = f'<div class="exp-foot">{note}</div>' if note else ""
        markup = (
            f'<div class="exp-card exp-bars" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span>{delta_html}</div>'
            f'  <div class="exp-big-title">{title}</div>'
            f'  <div class="cb-list">{"".join(rows)}</div>'
            f'  {note_html}'
            f'</div>'
        )
        return markup, "comparison_bars"

    if etype == "analogy_card":
        left_t = _esc(explainer.get("everyday_label") or "EVERYDAY ANALOGY")
        left_b = _esc(explainer.get("everyday_text") or "")
        right_t = _esc(explainer.get("mechanism_label") or "REAL MECHANISM")
        right_b = _esc(explainer.get("mechanism_text") or "")
        take = _esc(explainer.get("takeaway") or "")
        markup = (
            f'<div class="exp-card exp-analogy" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="an-grid">'
            f'    <div class="an-box an-left" id="an-left"><div class="an-lbl">{left_t}</div><div class="an-txt">{left_b}</div></div>'
            f'    <div class="an-bridge" id="an-bridge"><span>&harr;</span></div>'
            f'    <div class="an-box an-right" id="an-right"><div class="an-lbl">{right_t}</div><div class="an-txt">{right_b}</div></div>'
            f'  </div>'
            f'  {f"<div class=\"an-take\" id=\"an-take\">{take}</div>" if take else ""}'
            f'</div>'
        )
        return markup, "analogy_card"

    if etype == "stakeholder_map":
        nodes = explainer.get("nodes") or {}
        cost_actor = _esc(nodes.get("cost_bearer") or explainer.get("cost_bearer") or "Downstream Buyers")
        cost_desc = _esc(nodes.get("cost_detail") or explainer.get("cost_detail") or "Absorbs delay & rising tariff burden")
        gate_actor = _esc(nodes.get("bottleneck_holder") or explainer.get("bottleneck_holder") or "Bottleneck Controller")
        gate_desc = _esc(nodes.get("bottleneck_detail") or explainer.get("bottleneck_detail") or "Controls scarce physical lead times")
        margin_actor = _esc(nodes.get("margin_capturer") or explainer.get("margin_capturer") or "Pricing-Power Winner")
        margin_desc = _esc(nodes.get("margin_detail") or explainer.get("margin_detail") or "Expands backlog & realized margin")
        note = _esc(explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-stakeholder" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="sm-wrap">'
            f'    <svg class="sm-svg" viewBox="0 0 820 430" width="820" height="430">'
            f'      <path id="sm-edge-1" class="draw-path" d="M210 156 C210 218, 355 204, 410 236" stroke="{theme["risk_accent"]}" stroke-width="4" fill="none" stroke-dasharray="10 8"/>'
            f'      <path id="sm-edge-2" class="draw-path" d="M610 156 C610 218, 465 204, 410 236" stroke="{theme["accent_secondary"]}" stroke-width="4" fill="none"/>'
            f'      <path id="sm-edge-3" class="draw-path" d="M380 86 L438 86" stroke="{theme["accent"]}" stroke-width="3.5" fill="none"/>'
            f'      <polygon id="sm-head-3" points="430,78 446,86 430,94" fill="{theme["accent"]}"/>'
            f'    </svg>'
            f'    <div class="sm-top">'
            f'      <div class="sm-node sm-cost" id="sm-node-0">'
            f'        <div class="sm-role" style="color:{theme["risk_accent"]}">BEARS THE COST</div>'
            f'        <div class="sm-actor">{cost_actor}</div>'
            f'        <div class="sm-desc">{cost_desc}</div>'
            f'      </div>'
            f'      <div class="sm-node sm-margin" id="sm-node-2">'
            f'        <div class="sm-role" style="color:{theme["accent"]}">CAPTURES MARGIN</div>'
            f'        <div class="sm-actor">{margin_actor}</div>'
            f'        <div class="sm-desc">{margin_desc}</div>'
            f'      </div>'
            f'    </div>'
            f'    <div class="sm-bottom">'
            f'      <div class="sm-node sm-gate" id="sm-node-1">'
            f'        <div class="sm-role" style="color:{theme["accent_secondary"]}">CONTROLS THE BOTTLENECK</div>'
            f'        <div class="sm-actor">{gate_actor}</div>'
            f'        <div class="sm-desc">{gate_desc}</div>'
            f'      </div>'
            f'    </div>'
            f'  </div>'
            f'  {f"<div class=\"exp-foot\">{note}</div>" if note else ""}'
            f'</div>'
        )
        return markup, "stakeholder_map"

    if etype == "case_timeline":
        events = explainer.get("events") or []
        if not events:
            return "", ""
        ev_items = []
        for i, ev in enumerate(events[:5]):
            d = _esc(ev.get("date") or "Date unverified")
            lbl = _esc(ev.get("label") or ev.get("title") or "")
            src = _esc(ev.get("source") or "")
            is_recent = bool(ev.get("is_recent", i == len(events[:5]) - 1))
            cls = "tl-item tl-recent" if is_recent else "tl-item tl-foundational"
            badge = "RECENT UPDATE" if is_recent else "FOUNDATIONAL"
            ev_items.append(
                f'<div class="{cls}" id="tl-item-{i}">'
                f'  <div class="tl-rail-col"><div class="tl-dot"></div></div>'
                f'  <div class="tl-body">'
                f'    <div class="tl-top"><span class="tl-date">{d}</span><span class="tl-badge">{badge}</span></div>'
                f'    <div class="tl-lbl">{lbl}</div>'
                f'    {f"<div class=\"tl-src\">{src}</div>" if src else ""}'
                f'  </div>'
                f'</div>'
            )
        note = _esc(explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-timeline" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="tl-wrap">'
            f'    <div class="tl-line-bg"></div>'
            f'    <div class="tl-line-fill" id="tl-line-fill"></div>'
            f'    {"".join(ev_items)}'
            f'  </div>'
            f'  {f"<div class=\"exp-foot\">{note}</div>" if note else ""}'
            f'</div>'
        )
        return markup, "case_timeline"

    return "", ""


def _build_cutout_html(
    cutout_rel_src: str,
    cap_meta: dict[str, Any],
    scene: dict[str, Any],
    theme: dict[str, Any],
) -> str:
    """Build real screenshot/PDF/YouTube cutout with progressive line-by-line highlighter."""
    cw = max(1, int(cap_meta.get("width") or 1200))
    ch = max(1, int(cap_meta.get("height") or 800))
    stage_max_w = 860
    stage_max_h = 560
    scale = min(stage_max_w / cw, stage_max_h / ch)
    dw = int(round(cw * scale))
    dh = int(round(ch * scale))

    # Build progressive left-to-right highlight strip overlays positioned in % of image box
    hl_lines = cap_meta.get("highlight_lines") or []
    if not hl_lines and cap_meta.get("phrase_rects"):
        hl_lines = [
            {"x": r[0], "y": r[1], "w": max(8, r[2] - r[0]), "h": max(8, r[3] - r[1]), "line_idx": i}
            for i, r in enumerate(cap_meta["phrase_rects"][:6])
        ]

    hl_divs = []
    for i, ln in enumerate(hl_lines[:8]):
        x_pct = max(0.0, min(98.0, (float(ln["x"]) / cw) * 100.0))
        y_pct = max(0.0, min(98.0, (float(ln["y"]) / ch) * 100.0))
        w_pct = max(2.0, min(100.0 - x_pct, (float(ln["w"]) / cw) * 100.0))
        h_pct = max(2.0, min(30.0, (float(ln["h"]) / ch) * 100.0))
        hl_divs.append(
            f'<div class="hl-sweep" id="hl-line-{i}" '
            f'style="left:{x_pct:.2f}%; top:{y_pct:.2f}%; width:{w_pct:.2f}%; height:{h_pct:.2f}%;">'
            f'  <span class="hl-underline"></span>'
            f'</div>'
        )

    # Hand-drawn SVG ring around key figure/number
    ring_svg = ""
    nr = cap_meta.get("number_rect")
    if nr:
        nx0, ny0, nx1, ny1 = [float(v) for v in nr]
        rcx = ((nx0 + nx1) / 2.0 / cw) * 100.0
        rcy = ((ny0 + ny1) / 2.0 / ch) * 100.0
        rrx = max(5.5, ((nx1 - nx0) / 2.0 / cw) * 100.0 + 2.4)
        rry = max(4.2, ((ny1 - ny0) / 2.0 / ch) * 100.0 + 2.8)
        ring_svg = (
            f'<svg class="ring-svg" viewBox="0 0 100 100" preserveAspectRatio="none">'
            f'  <ellipse id="stat-ring" cx="{rcx:.2f}" cy="{rcy:.2f}" rx="{rrx:.2f}" ry="{rry:.2f}" '
            f'  fill="none" stroke="{theme["accent"]}" stroke-width="1.05" vector-effect="non-scaling-stroke"/>'
            f'</svg>'
        )

    cutout = scene.get("article_cutout") or {}
    key_fig = _esc(cutout.get("callout_value") or cap_meta.get("key_figure") or "")
    callout_lbl = _esc(cutout.get("callout_label") or scene.get("metric_badge") or cap_meta.get("published_date") or "")
    pub = _esc(cap_meta.get("publisher") or cutout.get("publisher") or "SOURCE")
    kind = _esc(cap_meta.get("source_kind") or cutout.get("source_kind") or "NEWS")
    pub_date = _esc(cap_meta.get("published_date") or cutout.get("published_date") or "Date unverified")

    badge_html = ""
    if key_fig:
        badge_html = (
            f'<div class="proof-badge" id="proof-badge">'
            f'  <div class="pb-val">{key_fig}</div>'
            f'  <div class="pb-lbl">{callout_lbl[:28]}</div>'
            f'</div>'
        )
        arrow_svg = (
            f'<svg class="ptr-arrow" id="ptr-arrow" viewBox="0 0 140 90" width="140" height="90">'
            f'  <path id="ptr-path" d="M126 10 Q 72 18, 22 76" fill="none" stroke="{theme["accent"]}" stroke-width="4.5" stroke-linecap="round"/>'
            f'  <polygon id="ptr-head" points="16,80 34,74 23,60" fill="{theme["accent"]}"/>'
            f'</svg>'
        )
    else:
        arrow_svg = ""

    return (
        f'<div class="cutout-stage" id="cutout-stage">'
        f'  <div class="cutout-card" id="cutout-card" style="width:{dw}px; height:{dh}px;">'
        f'    <div class="cutout-tape"></div>'
        f'    <img class="cutout-img" id="cutout-img" src="{cutout_rel_src}" alt="{pub}" />'
        f'    <div class="cutout-dim" id="cutout-dim"></div>'
        f'    <div class="hl-layer">{"".join(hl_divs)}</div>'
        f'    {ring_svg}'
        f'    <div class="cutout-stamp">{kind} &middot; {pub[:22]} &middot; {pub_date}</div>'
        f'  </div>'
        f'  {badge_html}'
        f'  {arrow_svg}'
        f'</div>'
    )


def _build_kinetic_html(scene: dict[str, Any], is_closing: bool, brand: dict[str, Any], theme: dict[str, Any]) -> str:
    metric = str(scene.get("metric_badge") or "").strip().upper()
    headline = str(scene.get("on_screen_text") or "").strip()
    accent_word = str(scene.get("accent_word") or "").strip()
    spoken = str(scene.get("spoken_display") or scene.get("spoken_text") or "").strip()

    def highlight_word_html(txt: str, aw: str) -> str:
        safe = _esc(txt)
        if not aw:
            return safe
        pat = re.compile(rf"(?<!\w)({re.escape(aw)})(?!\w)", re.IGNORECASE)
        return pat.sub(r'<span class="accent-word">\1</span>', safe, count=1)

    if is_closing:
        q_match = re.search(r"([^.?!]*\?)\s*$", spoken)
        display_q = q_match.group(1).strip() if q_match else (headline or spoken[:130])
        if len(display_q.split()) > 22:
            display_q = " ".join(display_q.split()[:22]) + "…"
        return (
            f'<div class="kinetic-wrap closing-wrap" id="kinetic-wrap">'
            f'  <div class="k-kicker" id="k-kicker">CONSIDER THIS</div>'
            f'  <div class="k-rule" id="k-rule"></div>'
            f'  <div class="k-question" id="k-main">{_esc(display_q)}</div>'
            f'  <div class="end-stamp" id="end-stamp">'
            f'    <div class="es-line"></div>'
            f'    <div class="es-name">{_esc(brand["name"])}</div>'
            f'    <div class="es-handle">{_esc(brand["handle"])}</div>'
            f'  </div>'
            f'</div>'
        )

    if metric and any(ch.isdigit() for ch in metric):
        m = re.search(r"(?:[₹$]\s*)?[\d,.–-]+\s*(?:GW|MW|TW|TWh|CR|%|B|M|×|X)?", metric, re.IGNORECASE)
        big_num = m.group(0).strip() if m else metric
        sub = metric.replace(big_num, "").strip(" ·-+") or " ".join(headline.split()[:4]).upper()
        return (
            f'<div class="kinetic-wrap metric-wrap" id="kinetic-wrap">'
            f'  <div class="metric-halo"></div>'
            f'  <div class="k-kicker" id="k-kicker">{_esc(headline.upper()[:42])}</div>'
            f'  <div class="k-big-num" id="k-main">{_esc(big_num)}</div>'
            f'  <div class="k-rule" id="k-rule"></div>'
            f'  <div class="k-sub" id="k-sub">{_esc(sub[:34])}</div>'
            f'</div>'
        )

    short = " ".join(headline.split()[:6]) or "WATCH CLOSER"
    return (
        f'<div class="kinetic-wrap hook-wrap" id="kinetic-wrap">'
        f'  <div class="k-kicker" id="k-kicker">KEY INSIGHT</div>'
        f'  <div class="k-headline" id="k-main">{highlight_word_html(short.upper(), accent_word)}</div>'
        f'  <div class="k-rule" id="k-rule"></div>'
        f'</div>'
    )


def prepare_scene_composition_dir(
    project_dir: Path,
    *,
    scene: dict[str, Any],
    scene_index: int,
    total_scenes: int,
    duration: float,
    global_offset: float,
    total_duration: float,
    theme: dict[str, Any],
    brand: dict[str, Any],
    timings: list[dict[str, Any]],
    bg_path: Path | None,
    is_video_bg: bool,
    cap_meta: dict[str, Any] | None,
    voice_path: Path | None,
    is_closing: bool = False,
) -> Path:
    """Create a self-contained, offline, deterministic HyperFrames + GSAP scene folder."""
    project_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = project_dir / "assets"
    fonts_dir = assets_dir / "fonts"
    vendor_dir = assets_dir / "vendor"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    vendor_dir.mkdir(parents=True, exist_ok=True)

    # Copy bundled fonts
    src_fonts = REPO_ROOT / "assets" / "fonts"
    for fname in ("Inter-Regular.ttf", "DMSans.ttf", "Oswald.ttf", "PlayfairDisplay.ttf"):
        fp = src_fonts / fname
        if fp.exists():
            shutil.copy2(fp, fonts_dir / fname)

    # Copy local GSAP (zero CDN fetch)
    gsap_src = locate_gsap_js()
    if gsap_src:
        shutil.copy2(gsap_src, vendor_dir / "gsap.min.js")
        gsap_tag = '<script src="assets/vendor/gsap.min.js"></script>'
    else:
        raise RuntimeError(
            "Local gsap.min.js not found. Run `npm install` (or place gsap.min.js in assets/vendor/)."
        )

    # Copy background media
    bg_html = ""
    if bg_path and bg_path.exists():
        ext = bg_path.suffix.lower() or (".mp4" if is_video_bg else ".jpg")
        bg_dest = assets_dir / f"bg{ext}"
        shutil.copy2(bg_path, bg_dest)
        if is_video_bg:
            bg_html = (
                f'<video id="bg-video" class="clip" muted playsinline preload="auto" '
                f'data-start="0" data-duration="{duration:.2f}" src="assets/bg{ext}"></video>'
            )
        else:
            bg_html = f'<img id="bg-photo" class="bg-media-img" src="assets/bg{ext}" alt="" />'

    # Copy cutout PNG if present
    cutout_rel = ""
    if cap_meta and cap_meta.get("image_path") and Path(cap_meta["image_path"]).exists():
        shutil.copy2(cap_meta["image_path"], assets_dir / "cutout.png")
        cutout_rel = "assets/cutout.png"

    # Optional secondary visual rotation inside the same scene (pattern interrupt <=2.5s!)
    explainer_html, explainer_type = _render_explainer_html(scene.get("explainer"), theme)
    cutout_html = _build_cutout_html(cutout_rel, cap_meta, scene, theme) if cutout_rel else ""
    kinetic_html = _build_kinetic_html(scene, is_closing, brand, theme)

    # Decide stage sequencing for constant human-retention visual activity
    has_cutout = bool(cutout_html)
    has_explainer = bool(explainer_html)

    # Header eyebrow metadata
    pillar_tags = {1: "HIDDEN SHIFTS", 2: "LEVERAGE & STRATEGY", 3: "PSYCHOLOGY & HABITS"}
    if cap_meta:
        pub = str(cap_meta.get("publisher") or "SOURCE").upper()[:22]
        pub_date = str(cap_meta.get("published_date") or "Date unverified").upper()
        kind = str(cap_meta.get("source_kind") or "NEWS").upper()
        eyebrow_left = f"{pub} &middot; {pub_date}"
        eyebrow_pill = kind
    else:
        eyebrow_left = pillar_tags.get(int(scene.get("pillar_id") or 1), "INTELLIGENCE BRIEF")
        eyebrow_pill = str(scene.get("date_pill") or theme["label"]).upper()[:26]

    # Captions (Roman Hinglish word-synced chunks)
    chunks = build_caption_chunks(timings, max_words=4)

    # Deterministic audio-reactive waveform bars
    wave_bars = 28
    envelope = extract_audio_envelope(voice_path, duration, bins_per_sec=4, bars=wave_bars)
    bar_divs = "".join(f'<span class="wf-bar" id="wf-b-{i}"></span>' for i in range(wave_bars))

    # Story-arc chapter dots (1..total_scenes)
    dots_html = []
    for i in range(1, total_scenes + 1):
        lbl = CHAPTER_LABELS[i - 1] if i - 1 < len(CHAPTER_LABELS) else f"PT {i}"
        state = "done" if i < scene_index else ("active" if i == scene_index else "upcoming")
        dots_html.append(
            f'<div class="arc-step arc-{state}">'
            f'  <span class="arc-dot"></span>'
            f'  <span class="arc-lbl">{i:02d} {lbl}</span>'
            f'</div>'
        )

    # Ambient editorial collage motes (deterministic seeded positions)
    motes_html = []
    for i in range(10):
        lx = (i * 107 + scene_index * 53) % 960 + 60
        ly = (i * 191 + scene_index * 89) % 1760 + 80
        sz = 4 + (i % 4) * 3
        motes_html.append(f'<div class="depth-mote" id="mote-{i}" style="left:{lx}px; top:{ly}px; width:{sz}px; height:{sz}px;"></div>')

    # Decorative faint giant editorial index number in lower deck (depth & magazine balance)
    ghost_num = f"0{scene_index}"
    lower_kicker = _esc(
        (scene.get("on_screen_text") or "").upper()[:38]
        if not is_closing
        else f"{brand['name'].upper()} · ENGINE 1"
    )
    comp_id = f"scene-{scene_index}"
    tex_css = _theme_texture_css(theme["texture"], bool(theme["is_light"]), theme["accent"], theme["accent_secondary"])
    accent_color = theme["risk_accent"] if scene.get("tone_accent") == "crimson" else theme["accent"]

    # Highlight sweep window: align to quote mention if present, else smooth 1.1s..3.2s inside cutout beat
    cutout_start = 1.65 if (has_cutout and not has_explainer and duration >= 6.0 and not is_closing) else 0.25
    explainer_start = (
        max(3.6, min(duration * 0.50, 5.2)) if (has_cutout and has_explainer)
        else (1.55 if (has_explainer and duration >= 4.8 and not is_closing) else 0.20)
    )
    hl_lines_count = len((cap_meta or {}).get("highlight_lines") or (cap_meta or {}).get("phrase_rects") or [])

    prog_start_pct = max(2.0, min(98.0, (global_offset / max(1.0, total_duration)) * 100.0))
    prog_end_pct = max(prog_start_pct, min(100.0, ((global_offset + duration) / max(1.0, total_duration)) * 100.0))

    caption_shadow = (
        f"0 1px 0 {theme['caption_stroke']}, 0 2px 10px {theme['caption_halo']}, 0 0 18px {theme['caption_halo']}"
        if theme["is_light"]
        else f"0 3px 14px {theme['caption_stroke']}, 0 0 22px {theme['caption_halo']}"
    )
    paper_torn_shadow = (
        f"0 18px 42px {theme['shadow_color']}, 0 2px 0 rgba(255,255,255,0.65)"
        if theme["is_light"]
        else f"0 24px 56px {theme['shadow_color']}"
    )
    mix_mode = "multiply" if theme["is_light"] else "screen"

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080, initial-scale=1" />
<title>{_esc(comp_id)}</title>
{gsap_tag}
<style>
  @font-face {{ font-family: 'InterHF'; src: url('assets/fonts/Inter-Regular.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'DMSansHF'; src: url('assets/fonts/DMSans.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'OswaldHF'; src: url('assets/fonts/Oswald.ttf') format('truetype'); font-weight: 200 700; }}
  @font-face {{ font-family: 'PlayfairHF'; src: url('assets/fonts/PlayfairDisplay.ttf') format('truetype'); font-weight: 400 900; }}

  :root {{
    --bg-start: {theme["bg_start"]};
    --bg-end: {theme["bg_end"]};
    --surface: {theme["surface"]};
    --surface-glass: {theme["surface_glass"]};
    --ink: {theme["ink"]};
    --ink-muted: {theme["ink_muted"]};
    --accent: {accent_color};
    --accent-2: {theme["accent_secondary"]};
    --risk: {theme["risk_accent"]};
    --border: {theme["border"]};
    --border-strong: {theme["border_strong"]};
    --hl-fill: {theme["highlight_fill"]};
    --hl-bar: {theme["highlight_bar"]};
    --cap-active: {theme["caption_active"]};
    --cap-ink: {theme["caption_ink"]};
    --cap-halo: {theme["caption_halo"]};
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: var(--bg-start);
    font-family: 'DMSansHF', 'InterHF', sans-serif;
    color: var(--ink);
  }}
  #root {{
    position: relative;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: linear-gradient(155deg, var(--bg-start) 0%, var(--bg-end) 100%);
  }}

  /* Full-bleed depth layers Y=0..1920 */
  .bg-mover {{
    position: absolute;
    inset: -80px;
    width: 1240px;
    height: 2080px;
    overflow: hidden;
    z-index: 1;
    opacity: {theme["broll_opacity"]};
    mix-blend-mode: {mix_mode};
  }}
  #bg-video, .bg-media-img {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }}
  .bg-tint {{
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
    background:
      radial-gradient(ellipse 760px 640px at 52% 36%, {theme["accent"]}1E 0%, transparent 72%),
      radial-gradient(ellipse 840px 680px at 42% 84%, {theme["accent_secondary"]}22 0%, transparent 70%);
  }}
  .texture-layer {{
    position: absolute;
    inset: 0;
    z-index: 3;
    pointer-events: none;
    opacity: 0.92;
    {tex_css}
  }}
  .collage-accent-band {{
    position: absolute;
    left: -120px;
    right: -120px;
    top: 1280px;
    height: 680px;
    z-index: 4;
    background: {theme["lower_wash"]};
    border-top: 1px solid var(--border);
  }}
  .lower-geo-lines {{
    position: absolute;
    inset: 1280px 0 0 0;
    z-index: 5;
    pointer-events: none;
    overflow: hidden;
  }}
  .ghost-index {{
    position: absolute;
    right: 48px;
    bottom: 84px;
    font-family: 'OswaldHF', sans-serif;
    font-size: 320px;
    font-weight: 700;
    line-height: 0.86;
    letter-spacing: -8px;
    color: var(--ink);
    opacity: {"0.065" if theme["is_light"] else "0.055"};
  }}
  .lower-corner-rule {{
    position: absolute;
    left: 60px;
    bottom: 132px;
    width: 520px;
    height: 2px;
    background: linear-gradient(90deg, var(--accent), transparent);
    opacity: 0.42;
  }}
  .lower-editorial-line {{
    position: absolute;
    left: 60px;
    bottom: 84px;
    font-family: 'InterHF', sans-serif;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 3.4px;
    color: var(--ink-muted);
    opacity: 0.56;
  }}
  .depth-mote {{
    position: absolute;
    border-radius: 999px;
    background: var(--accent);
    opacity: 0.16;
    z-index: 6;
    pointer-events: none;
  }}
  .top-progress-track {{
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 7px;
    background: var(--border);
    z-index: 40;
  }}
  .top-progress-fill {{
    height: 100%;
    width: {prog_start_pct:.2f}%;
    background: linear-gradient(90deg, var(--accent), var(--accent-2));
  }}

  /* Top Micro-Strip Y=190..260 */
  .top-strip {{
    position: absolute;
    top: 192px;
    left: 56px;
    width: 904px;
    height: 62px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1.5px solid var(--border);
    z-index: 25;
  }}
  .ts-left {{
    display: flex;
    align-items: center;
    gap: 14px;
    max-width: 660px;
  }}
  .ts-bar {{
    width: 6px;
    height: 28px;
    background: var(--accent);
    border-radius: 2px;
  }}
  .ts-label {{
    font-family: 'InterHF', sans-serif;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 1.8px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .ts-pill {{
    padding: 5px 12px;
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background: var(--surface-glass);
    color: var(--accent);
    font-family: 'InterHF', sans-serif;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 1.5px;
    white-space: nowrap;
  }}
  .brand-watermark {{
    font-family: 'InterHF', sans-serif;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 1.4px;
    color: var(--ink);
    opacity: {brand["watermark_opacity"]};
    white-space: nowrap;
  }}

  /* Primary Visual Stage Y=280..1070, X=56..960 */
  .stage {{
    position: absolute;
    top: 280px;
    left: 56px;
    width: 904px;
    height: 790px;
    z-index: 20;
  }}
  .stage-layer {{
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  /* Kinetic beats */
  .kinetic-wrap {{
    width: 100%;
    padding: 24px 18px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 20px;
    position: relative;
  }}
  .k-kicker {{
    font-family: 'InterHF', sans-serif;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 4.5px;
    color: var(--accent);
    text-transform: uppercase;
  }}
  .k-headline {{
    font-family: 'DMSansHF', sans-serif;
    font-size: 86px;
    font-weight: 800;
    line-height: 1.06;
    letter-spacing: -1.8px;
    color: var(--ink);
    max-width: 840px;
    text-wrap: balance;
  }}
  .k-headline .accent-word {{
    color: var(--accent);
    text-decoration: underline;
    text-decoration-thickness: 8px;
    text-underline-offset: 10px;
    text-decoration-color: var(--accent-2);
  }}
  .k-big-num {{
    font-family: 'OswaldHF', sans-serif;
    font-size: 168px;
    font-weight: 700;
    line-height: 0.94;
    letter-spacing: 1px;
    color: var(--accent);
  }}
  .metric-halo {{
    position: absolute;
    width: 560px;
    height: 360px;
    border-radius: 50%;
    background: radial-gradient(circle, {accent_color}30 0%, transparent 68%);
    z-index: -1;
  }}
  .k-sub {{
    font-family: 'InterHF', sans-serif;
    font-size: 32px;
    font-weight: 800;
    letter-spacing: 3.2px;
    color: var(--ink);
  }}
  .k-rule {{
    width: 120px;
    height: 6px;
    background: var(--accent);
    border-radius: 3px;
  }}
  .k-question {{
    font-family: 'PlayfairHF', serif;
    font-size: 62px;
    font-weight: 700;
    line-height: 1.18;
    color: var(--ink);
    max-width: 820px;
    text-wrap: balance;
  }}
  .end-stamp {{
    margin-top: 28px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    opacity: 0;
  }}
  .es-line {{ width: 72px; height: 2px; background: var(--accent); margin-bottom: 4px; }}
  .es-name {{ font-family: 'InterHF', sans-serif; font-size: 23px; font-weight: 800; letter-spacing: 3.2px; text-transform: uppercase; color: var(--ink); }}
  .es-handle {{ font-family: 'InterHF', sans-serif; font-size: 20px; font-weight: 600; letter-spacing: 2px; color: var(--accent); }}

  /* Real Cutout Stage */
  .cutout-stage {{
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .cutout-card {{
    position: relative;
    border-radius: 14px;
    overflow: hidden;
    background: #FFFFFF;
    border: 2.5px solid var(--border-strong);
    box-shadow: {paper_torn_shadow};
  }}
  .cutout-tape {{
    position: absolute;
    top: -1px; left: 50%; transform: translateX(-50%);
    width: 128px; height: 12px;
    background: var(--accent);
    opacity: 0.78;
    z-index: 6;
  }}
  .cutout-img {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: fill;
  }}
  .cutout-dim {{
    position: absolute;
    inset: 0;
    background: {"rgba(20, 14, 10, 0.06)" if theme["is_light"] else "rgba(6, 9, 15, 0.32)"};
    opacity: 0;
    z-index: 2;
  }}
  .hl-layer {{ position: absolute; inset: 0; z-index: 3; pointer-events: none; }}
  .hl-sweep {{
    position: absolute;
    background: var(--hl-fill);
    border-radius: 4px;
    transform-origin: left center;
  }}
  .hl-underline {{
    position: absolute;
    left: 0; right: 0; bottom: -2px; height: 4px;
    background: var(--hl-bar);
  }}
  .ring-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 4; pointer-events: none; }}
  .cutout-stamp {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    padding: 8px 16px;
    background: {"rgba(26,22,18,0.86)" if theme["is_light"] else "rgba(8,12,20,0.88)"};
    color: #F4EFE6;
    font-family: 'InterHF', sans-serif;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 1.4px;
    z-index: 5;
  }}
  .proof-badge {{
    position: absolute;
    top: 26px;
    right: 6px;
    background: var(--surface);
    border: 2.5px solid var(--accent);
    border-left: 8px solid var(--accent);
    border-radius: 12px;
    padding: 12px 22px;
    box-shadow: {paper_torn_shadow};
    z-index: 12;
  }}
  .pb-val {{
    font-family: 'OswaldHF', sans-serif;
    font-size: 46px;
    font-weight: 700;
    line-height: 1.0;
    color: var(--accent);
  }}
  .pb-lbl {{
    margin-top: 4px;
    font-family: 'InterHF', sans-serif;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 1.5px;
    color: var(--ink-muted);
    text-transform: uppercase;
  }}
  .ptr-arrow {{
    position: absolute;
    top: 108px;
    right: 165px;
    z-index: 11;
    pointer-events: none;
  }}

  /* Shared Explainer Card Styles */
  .exp-card {{
    width: 884px;
    background: var(--surface-glass);
    border: 2px solid var(--border-strong);
    border-radius: 18px;
    padding: 32px 34px;
    box-shadow: {paper_torn_shadow};
    position: relative;
  }}
  .exp-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    border-bottom: 1.5px solid var(--border);
    padding-bottom: 16px;
    margin-bottom: 22px;
  }}
  .exp-tag {{
    display: inline-block;
    padding: 6px 14px;
    border-radius: 6px;
    background: var(--accent);
    color: {"#FFFFFF" if theme["is_light"] else "#0D1117"};
    font-family: 'InterHF', sans-serif;
    font-size: 17px;
    font-weight: 800;
    letter-spacing: 1.8px;
  }}
  .exp-title {{
    font-family: 'InterHF', sans-serif;
    font-size: 22px;
    font-weight: 800;
    color: var(--ink);
    letter-spacing: 0.4px;
    text-align: right;
  }}
  .exp-big-title {{
    font-family: 'PlayfairHF', serif;
    font-size: 40px;
    font-weight: 700;
    color: var(--ink);
    margin-bottom: 26px;
    line-height: 1.15;
  }}
  .exp-foot {{
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid var(--border);
    font-family: 'InterHF', sans-serif;
    font-size: 19px;
    font-weight: 600;
    color: var(--ink-muted);
  }}

  /* Flowchart */
  .fc-stack {{ display: flex; flex-direction: column; align-items: stretch; }}
  .fc-node {{
    display: flex; align-items: center; gap: 18px;
    padding: 18px 22px;
    border-radius: 12px;
    background: var(--surface);
    border: 1.8px solid var(--border);
    position: relative;
  }}
  .fc-idx {{
    font-family: 'OswaldHF', sans-serif; font-size: 32px; font-weight: 700;
    color: var(--accent); width: 48px; flex-shrink: 0;
  }}
  .fc-body {{ flex: 1; }}
  .fc-lbl {{ font-family: 'InterHF', sans-serif; font-size: 18px; font-weight: 800; letter-spacing: 1.6px; color: var(--accent-2); text-transform: uppercase; }}
  .fc-val {{ font-family: 'DMSansHF', sans-serif; font-size: 27px; font-weight: 700; color: var(--ink); margin-top: 2px; line-height: 1.18; }}
  .fc-dot {{ width: 16px; height: 16px; border-radius: 999px; background: var(--border); flex-shrink: 0; }}
  .fc-connector {{ display: flex; justify-content: center; height: 34px; }}

  /* Comparison Bars */
  .cb-delta {{
    padding: 6px 14px; border-radius: 999px;
    border: 2px solid var(--accent); color: var(--accent);
    font-family: 'OswaldHF', sans-serif; font-size: 26px; font-weight: 700;
  }}
  .cb-list {{ display: flex; flex-direction: column; gap: 28px; }}
  .cb-meta {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }}
  .cb-lbl {{ font-family: 'DMSansHF', sans-serif; font-size: 27px; font-weight: 700; color: var(--ink); }}
  .cb-num {{ font-family: 'OswaldHF', sans-serif; font-size: 46px; font-weight: 700; }}
  .cb-track {{ width: 100%; height: 40px; border-radius: 10px; background: var(--border); overflow: hidden; }}
  .cb-fill {{ height: 100%; border-radius: 10px; transform-origin: left center; }}

  /* Analogy Card */
  .an-grid {{ display: grid; grid-template-columns: 1fr 54px 1fr; gap: 14px; align-items: stretch; }}
  .an-box {{ background: var(--surface); border: 1.8px solid var(--border); border-radius: 14px; padding: 24px 20px; }}
  .an-right {{ border-color: var(--border-strong); }}
  .an-lbl {{ font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 800; letter-spacing: 1.6px; color: var(--accent); margin-bottom: 12px; }}
  .an-txt {{ font-family: 'DMSansHF', sans-serif; font-size: 28px; font-weight: 700; line-height: 1.28; color: var(--ink); }}
  .an-bridge {{ display: flex; align-items: center; justify-content: center; font-size: 38px; font-weight: 800; color: var(--accent-2); }}
  .an-take {{ margin-top: 22px; padding: 16px 20px; border-left: 5px solid var(--accent); background: var(--surface); font-size: 24px; font-weight: 700; color: var(--ink); border-radius: 0 10px 10px 0; }}

  /* Stakeholder Map */
  .sm-wrap {{ position: relative; width: 100%; height: 430px; }}
  .sm-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 1; pointer-events: none; }}
  .sm-top {{ position: relative; z-index: 2; display: flex; justify-content: space-between; gap: 28px; }}
  .sm-bottom {{ position: relative; z-index: 2; display: flex; justify-content: center; margin-top: 56px; }}
  .sm-node {{
    width: 376px;
    background: var(--surface);
    border: 2px solid var(--border);
    border-radius: 14px;
    padding: 20px 22px;
  }}
  .sm-gate {{ width: 450px; border-color: var(--accent-2); }}
  .sm-margin {{ border-color: var(--accent); }}
  .sm-cost {{ border-color: var(--risk); }}
  .sm-role {{ font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 800; letter-spacing: 1.8px; margin-bottom: 8px; }}
  .sm-actor {{ font-family: 'DMSansHF', sans-serif; font-size: 28px; font-weight: 800; color: var(--ink); line-height: 1.15; }}
  .sm-desc {{ margin-top: 8px; font-family: 'InterHF', sans-serif; font-size: 20px; font-weight: 500; color: var(--ink-muted); line-height: 1.28; }}

  /* Case Timeline */
  .tl-wrap {{ position: relative; display: flex; flex-direction: column; gap: 18px; padding-left: 8px; }}
  .tl-line-bg {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--border); border-radius: 2px; }}
  .tl-line-fill {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--accent); border-radius: 2px; transform-origin: top center; }}
  .tl-item {{ display: flex; align-items: flex-start; gap: 22px; position: relative; }}
  .tl-rail-col {{ width: 30px; display: flex; justify-content: center; padding-top: 10px; z-index: 2; flex-shrink: 0; }}
  .tl-dot {{ width: 18px; height: 18px; border-radius: 999px; background: var(--accent-2); border: 3px solid var(--surface); }}
  .tl-recent .tl-dot {{ width: 22px; height: 22px; background: var(--accent); box-shadow: 0 0 0 6px {accent_color}30; }}
  .tl-body {{ flex: 1; padding: 12px 18px; border-radius: 10px; background: var(--surface); border: 1.5px solid var(--border); }}
  .tl-recent .tl-body {{ border-color: var(--border-strong); }}
  .tl-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }}
  .tl-date {{ font-family: 'OswaldHF', sans-serif; font-size: 24px; font-weight: 700; color: var(--ink); letter-spacing: 0.8px; }}
  .tl-badge {{ font-family: 'InterHF', sans-serif; font-size: 14px; font-weight: 800; letter-spacing: 1.4px; color: var(--ink-muted); }}
  .tl-recent .tl-badge {{ color: var(--accent); }}
  .tl-lbl {{ font-family: 'DMSansHF', sans-serif; font-size: 24px; font-weight: 700; color: var(--ink); line-height: 1.22; }}
  .tl-src {{ margin-top: 4px; font-family: 'InterHF', sans-serif; font-size: 17px; color: var(--ink-muted); }}

  /* Designed Roman-Hinglish Caption Track Y=1090..1310, X=110..895 */
  .caption-zone {{
    position: absolute;
    top: 1090px;
    left: 110px;
    width: 785px;
    height: 220px;
    z-index: 32;
    display: flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
  }}
  .cap-chunk {{
    position: absolute;
    inset: 0;
    display: flex;
    flex-wrap: wrap;
    align-content: center;
    justify-content: center;
    gap: 10px 16px;
    text-align: center;
    opacity: 0;
    visibility: hidden;
  }}
  .cap-word {{
    display: inline-block;
    font-family: 'DMSansHF', sans-serif;
    font-size: 52px;
    font-weight: 800;
    line-height: 1.14;
    letter-spacing: -0.5px;
    color: var(--cap-ink);
    text-shadow: {caption_shadow};
    transform-origin: center center;
    padding: 2px 6px;
    border-radius: 8px;
  }}
  .cap-word.active {{
    color: var(--cap-active);
    background: {"rgba(184,41,47,0.09)" if theme["is_light"] else "rgba(255,255,255,0.08)"};
  }}

  /* Living Lower Deck Y=1310..1920 */
  .story-arc {{
    position: absolute;
    top: 1344px;
    left: 60px;
    width: 896px;
    height: 76px;
    z-index: 26;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .arc-rail {{
    position: absolute;
    left: 28px;
    right: 28px;
    top: 18px;
    height: 3px;
    background: var(--border);
  }}
  .arc-rail-fill {{
    height: 100%;
    width: {prog_start_pct:.2f}%;
    background: var(--accent);
  }}
  .arc-step {{
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    width: 140px;
  }}
  .arc-dot {{
    width: 16px;
    height: 16px;
    border-radius: 999px;
    background: var(--surface);
    border: 3px solid var(--border-strong);
  }}
  .arc-done .arc-dot {{ background: var(--accent-2); border-color: var(--accent-2); }}
  .arc-active .arc-dot {{
    width: 22px; height: 22px;
    background: var(--accent);
    border-color: var(--surface);
    box-shadow: 0 0 0 5px {accent_color}38;
  }}
  .arc-lbl {{
    font-family: 'InterHF', sans-serif;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 1.5px;
    color: var(--ink-muted);
    opacity: 0.72;
  }}
  .arc-active .arc-lbl {{ color: var(--accent); opacity: 1.0; }}

  /* Quiet audio-reactive waveform Y=1462..1560 */
  .waveform {{
    position: absolute;
    top: 1468px;
    left: 60px;
    width: 896px;
    height: 88px;
    z-index: 24;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    opacity: 0.72;
  }}
  .wf-bar {{
    flex: 1;
    height: 68px;
    border-radius: 999px;
    background: linear-gradient(180deg, var(--accent) 0%, var(--accent-2) 100%);
    transform-origin: center center;
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="{duration:.2f}" data-width="1080" data-height="1920">
  <div class="top-progress-track"><div class="top-progress-fill" id="top-prog"></div></div>

  <div class="bg-mover" id="bg-mover">{bg_html}</div>
  <div class="bg-tint"></div>
  <div class="texture-layer" id="tex-layer"></div>

  <div class="collage-accent-band"></div>
  <div class="lower-geo-lines">
    <div class="ghost-index" id="ghost-idx">{ghost_num}</div>
    <div class="lower-corner-rule"></div>
    <div class="lower-editorial-line">{lower_kicker}</div>
  </div>
  {"".join(motes_html)}

  <div class="top-strip" id="top-strip">
    <div class="ts-left">
      <div class="ts-bar"></div>
      <div class="ts-label">{eyebrow_left}</div>
      <div class="ts-pill">{eyebrow_pill}</div>
    </div>
    <div class="brand-watermark">{_esc(brand["handle"])}</div>
  </div>

  <div class="stage" id="primary-stage">
    <div class="stage-layer" id="layer-kinetic">{kinetic_html if (not has_cutout and not has_explainer) or (has_cutout and cutout_start > 0.5) or (has_explainer and not has_cutout and explainer_start > 0.5) else ""}</div>
    <div class="stage-layer" id="layer-cutout">{cutout_html}</div>
    <div class="stage-layer" id="layer-explainer">{explainer_html}</div>
  </div>

  <div class="caption-zone" id="caption-zone" data-track-kind="captions"></div>

  <div class="story-arc" id="story-arc">
    <div class="arc-rail"><div class="arc-rail-fill" id="arc-fill"></div></div>
    {"".join(dots_html)}
  </div>
  <div class="waveform" id="waveform">{bar_divs}</div>
</div>

<script>
(function() {{
  window.__timelines = window.__timelines || {{}};
  const DUR = {duration:.3f};
  const CHUNKS = {_js_json(chunks)};
  const ENVELOPE = {_js_json(envelope)};
  const HAS_CUTOUT = {str(has_cutout).lower()};
  const HAS_EXPLAINER = {str(has_explainer).lower()};
  const EXPLAINER_TYPE = {_js_json(explainer_type)};
  const CUTOUT_START = {cutout_start:.3f};
  const EXPLAINER_START = {explainer_start:.3f};
  const HL_COUNT = {hl_lines_count};
  const IS_CLOSING = {str(is_closing).lower()};
  const SCENE_DIR = {1 if scene_index % 2 == 1 else -1};
  const PROG_START = {prog_start_pct:.2f};
  const PROG_END = {prog_end_pct:.2f};

  // Build deterministic caption DOM nodes
  const capZone = document.getElementById('caption-zone');
  const chunkEls = CHUNKS.map((ch, ci) => {{
    const box = document.createElement('div');
    box.className = 'cap-chunk';
    box.id = 'cap-c-' + ci;
    const wEls = ch.words.map((w, wi) => {{
      const sp = document.createElement('span');
      sp.className = 'cap-word';
      sp.id = 'cap-w-' + ci + '-' + wi;
      sp.textContent = w.word.toUpperCase();
      box.appendChild(sp);
      return sp;
    }});
    capZone.appendChild(box);
    return {{ box, wEls, ch }};
  }});

  const tl = gsap.timeline({{ paused: true }});

  // 1. Continuous ambient camera & texture drift (never static >2.5s)
  tl.fromTo('#bg-mover',
    {{ scale: 1.02, x: SCENE_DIR * -18, y: -14 }},
    {{ scale: 1.11, x: SCENE_DIR * 22, y: 18, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#tex-layer',
    {{ backgroundPosition: '0px 0px' }},
    {{ backgroundPosition: (SCENE_DIR * 64) + 'px 92px', duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#ghost-idx',
    {{ y: 20, opacity: {"0.05" if theme["is_light"] else "0.04"} }},
    {{ y: -26, opacity: {"0.09" if theme["is_light"] else "0.08"}, duration: DUR, ease: 'none' }}, 0);

  // Drifting subtle depth motes
  for (let i = 0; i < 10; i++) {{
    const el = document.getElementById('mote-' + i);
    if (!el) continue;
    const dy = (i % 2 === 0 ? -1 : 1) * (42 + (i * 11) % 64);
    const dx = (i % 3 === 0 ? 1 : -1) * (24 + (i * 7) % 44);
    tl.fromTo(el,
      {{ x: 0, y: 0, opacity: 0.10 }},
      {{ x: dx, y: dy, opacity: 0.28, duration: DUR, ease: 'none' }}, 0);
  }}

  // Progress rail fills continuously across top & lower story-arc ticker
  tl.fromTo('#top-prog', {{ width: PROG_START + '%' }}, {{ width: PROG_END + '%', duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#arc-fill', {{ width: PROG_START + '%' }}, {{ width: PROG_END + '%', duration: DUR, ease: 'none' }}, 0);

  // Top micro-strip crisp arrival
  tl.fromTo('#top-strip', {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: 'power3.out' }}, 0);

  // 2. Waveform audio-reactive bars (sampled deterministically from real audio envelope)
  const stepSec = DUR / Math.max(1, ENVELOPE.length);
  const barEls = Array.from(document.querySelectorAll('.wf-bar'));
  barEls.forEach((b, bi) => {{
    tl.set(b, {{ scaleY: (ENVELOPE[0] && ENVELOPE[0][bi]) || 0.2 }}, 0);
  }});
  for (let s = 1; s < ENVELOPE.length; s++) {{
    const row = ENVELOPE[s];
    const tAt = Math.min(DUR - 0.05, s * stepSec);
    barEls.forEach((b, bi) => {{
      tl.to(b, {{ scaleY: row[bi] || 0.18, duration: stepSec * 0.92, ease: 'power1.out' }}, tAt);
    }});
  }}

  // 3. Stage Visual Activity (Pattern Interrupts every ~1.8-2.4s)
  const kinLayer = document.getElementById('layer-kinetic');
  const hasKinMarkup = kinLayer && kinLayer.innerHTML.trim().length > 0;
  if (hasKinMarkup) {{
    tl.fromTo('#k-kicker', {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'power3.out' }}, 0.05);
    tl.fromTo('#k-main', {{ opacity: 0, y: 26, scale: 0.95 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.45, ease: 'power4.out' }}, 0.12);
    const kRule = document.getElementById('k-rule');
    if (kRule) tl.fromTo(kRule, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.42, ease: 'power3.out' }}, 0.28);
    const kSub = document.getElementById('k-sub');
    if (kSub) tl.fromTo(kSub, {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: 'power2.out' }}, 0.38);
    if (!IS_CLOSING && (HAS_CUTOUT || HAS_EXPLAINER)) {{
      const exitAt = HAS_CUTOUT ? CUTOUT_START - 0.28 : EXPLAINER_START - 0.28;
      tl.to(kinLayer, {{ opacity: 0, y: -22, scale: 0.96, duration: 0.28, ease: 'power2.in' }}, Math.max(0.6, exitAt));
    }} else if (IS_CLOSING) {{
      // Subtle punch-in during closing contemplation + quiet 0.8s brand end-card stamp
      tl.to('#k-main', {{ scale: 1.04, duration: Math.max(1.2, DUR - 1.2), ease: 'power1.inOut' }}, 0.9);
      const stampStart = Math.max(0.8, DUR - 1.05);
      tl.fromTo('#end-stamp', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power3.out' }}, stampStart);
    }} else {{
      // Gentle secondary emphasis punch so hook/metric stays alive past 2s
      if (DUR > 2.4) {{
        tl.to('#k-main', {{ scale: 1.06, duration: 0.55, ease: 'power2.out' }}, Math.min(2.1, DUR * 0.45));
      }}
    }}
  }}

  if (HAS_CUTOUT) {{
    const card = document.getElementById('cutout-card');
    const dim = document.getElementById('cutout-dim');
    const img = document.getElementById('cutout-img');
    const badge = document.getElementById('proof-badge');
    const arrow = document.getElementById('ptr-arrow');
    const tiltStart = SCENE_DIR * 2.2;
    tl.fromTo('#layer-cutout', {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: 0.08 }}, Math.max(0, CUTOUT_START - 0.05));
    tl.fromTo(card,
      {{ opacity: 0, y: 52, rotation: tiltStart, scale: 0.94 }},
      {{ opacity: 1, y: 0, rotation: 0, scale: 1.0, duration: 0.52, ease: 'power4.out' }}, CUTOUT_START);
    if (dim) tl.fromTo(dim, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.42, ease: 'power2.inOut' }}, CUTOUT_START + 0.42);
    if (img) tl.fromTo(img, {{ scale: 1.0 }}, {{ scale: 1.07, duration: Math.max(1.8, DUR - CUTOUT_START - 0.4), ease: 'power1.inOut' }}, CUTOUT_START + 0.6);

    // Progressive word-synced left-to-right highlighter sweep across exact lines
    const sweepTotalDur = Math.min(2.2, Math.max(0.8, (DUR - CUTOUT_START - 0.9) * 0.6));
    const perLine = sweepTotalDur / Math.max(1, HL_COUNT);
    for (let i = 0; i < HL_COUNT; i++) {{
      const hEl = document.getElementById('hl-line-' + i);
      if (hEl) {{
        tl.fromTo(hEl, {{ scaleX: 0 }}, {{ scaleX: 1, duration: Math.max(0.32, perLine), ease: 'power2.out' }}, CUTOUT_START + 0.72 + i * (perLine * 0.85));
      }}
    }}

    // Hand-drawn SVG ring around cited stat
    const ring = document.getElementById('stat-ring');
    if (ring) {{
      const len = ring.getTotalLength ? ring.getTotalLength() : 260;
      tl.set(ring, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
      tl.to(ring, {{ strokeDashoffset: 0, duration: 0.65, ease: 'power3.out' }}, CUTOUT_START + 1.25);
    }}
    if (badge) {{
      tl.fromTo(badge, {{ opacity: 0, scale: 0.82, y: -14 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.42, ease: 'back.out(1.4)' }}, CUTOUT_START + 1.40);
    }}
    const ptrPath = document.getElementById('ptr-path');
    const ptrHead = document.getElementById('ptr-head');
    if (ptrPath) {{
      const plen = ptrPath.getTotalLength ? ptrPath.getTotalLength() : 140;
      tl.set(ptrPath, {{ strokeDasharray: plen, strokeDashoffset: plen }}, 0);
      tl.to(ptrPath, {{ strokeDashoffset: 0, duration: 0.48, ease: 'power2.out' }}, CUTOUT_START + 1.48);
    }}
    if (ptrHead) tl.fromTo(ptrHead, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.16 }}, CUTOUT_START + 1.88);
    if (arrow) tl.fromTo(arrow, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.1 }}, CUTOUT_START + 1.46);

    if (HAS_EXPLAINER) {{
      tl.to('#layer-cutout', {{ autoAlpha: 0, y: -26, scale: 0.96, duration: 0.32, ease: 'power2.in' }}, Math.max(CUTOUT_START + 2.2, EXPLAINER_START - 0.30));
    }}
  }}

  if (HAS_EXPLAINER) {{
    tl.fromTo('#layer-explainer', {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: 0.08 }}, Math.max(0, EXPLAINER_START - 0.04));
    tl.fromTo('#explainer-card', {{ opacity: 0, y: 40, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.48, ease: 'power4.out' }}, EXPLAINER_START);

    if (EXPLAINER_TYPE === 'flowchart') {{
      const nodes = document.querySelectorAll('.fc-node');
      const conns = document.querySelectorAll('.fc-connector .draw-path');
      const gap = Math.min(0.85, Math.max(0.45, (DUR - EXPLAINER_START - 0.8) / Math.max(1, nodes.length)));
      nodes.forEach((n, i) => {{
        const at = EXPLAINER_START + 0.25 + i * gap;
        tl.fromTo(n, {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, borderColor: 'var(--accent)', duration: 0.38, ease: 'power3.out' }}, at);
        const dot = n.querySelector('.fc-dot');
        if (dot) tl.to(dot, {{ backgroundColor: 'var(--accent)', scale: 1.25, duration: 0.26 }}, at + 0.15);
      }});
      conns.forEach((p, i) => {{
        const len = p.getTotalLength ? p.getTotalLength() : 60;
        tl.set(p, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
        tl.to(p, {{ strokeDashoffset: 0, duration: 0.32, ease: 'power2.out' }}, EXPLAINER_START + 0.52 + i * gap);
      }});
    }} else if (EXPLAINER_TYPE === 'comparison_bars') {{
      document.querySelectorAll('.cb-fill').forEach((f, i) => {{
        tl.fromTo(f, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.72, ease: 'power3.out' }}, EXPLAINER_START + 0.32 + i * 0.38);
      }});
      const delta = document.getElementById('cb-delta');
      if (delta) tl.fromTo(delta, {{ opacity: 0, scale: 0.75 }}, {{ opacity: 1, scale: 1, duration: 0.4, ease: 'back.out(1.6)' }}, EXPLAINER_START + 0.92);
    }} else if (EXPLAINER_TYPE === 'analogy_card') {{
      tl.fromTo('#an-left', {{ opacity: 0, x: -26 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: 'power3.out' }}, EXPLAINER_START + 0.26);
      tl.fromTo('#an-bridge', {{ opacity: 0, scale: 0.5 }}, {{ opacity: 1, scale: 1, duration: 0.36, ease: 'back.out(1.5)' }}, EXPLAINER_START + 0.58);
      tl.fromTo('#an-right', {{ opacity: 0, x: 26 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: 'power3.out' }}, EXPLAINER_START + 0.72);
      const take = document.getElementById('an-take');
      if (take) tl.fromTo(take, {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.40, ease: 'power3.out' }}, EXPLAINER_START + 1.15);
    }} else if (EXPLAINER_TYPE === 'stakeholder_map') {{
      [0, 1, 2].forEach((idx, ord) => {{
        const n = document.getElementById('sm-node-' + idx);
        if (n) tl.fromTo(n, {{ opacity: 0, y: 24, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: 'power3.out' }}, EXPLAINER_START + 0.28 + ord * 0.55);
      }});
      ['sm-edge-1', 'sm-edge-2', 'sm-edge-3'].forEach((id, ord) => {{
        const p = document.getElementById(id);
        if (p && p.getTotalLength) {{
          const len = p.getTotalLength();
          tl.set(p, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
          tl.to(p, {{ strokeDashoffset: 0, duration: 0.52, ease: 'power2.out' }}, EXPLAINER_START + 0.65 + ord * 0.48);
        }}
      }});
      const hd = document.getElementById('sm-head-3');
      if (hd) tl.fromTo(hd, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2 }}, EXPLAINER_START + 1.95);
    }} else if (EXPLAINER_TYPE === 'case_timeline') {{
      tl.fromTo('#tl-line-fill', {{ scaleY: 0 }}, {{ scaleY: 1, duration: Math.min(2.4, Math.max(0.8, DUR - EXPLAINER_START - 0.8)), ease: 'power2.out' }}, EXPLAINER_START + 0.24);
      document.querySelectorAll('.tl-item').forEach((item, i) => {{
        tl.fromTo(item, {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 0.32 + i * 0.36);
      }});
    }}
  }}

  // 4. Word-synced Roman-Hinglish captions (STRICT non-overlap — only 1 chunk ever visible!)
  chunkEls.forEach(({{ box }}) => {{
    tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, 0);
  }});
  chunkEls.forEach(({{ box, wEls, ch }}, ci) => {{
    const prevEnd = ci > 0 ? Math.max(0.05, chunkEls[ci - 1].ch.end) : 0.0;
    const rawStart = Math.max(0.05, ch.start - 0.02);
    const cStart = ci > 0 ? Math.max(rawStart, prevEnd + 0.03) : rawStart;
    const nextRawStart = CHUNKS[ci + 1] ? Math.max(0.05, CHUNKS[ci + 1].start - 0.02) : DUR;
    const cEnd = Math.min(DUR - 0.02, Math.min(nextRawStart - 0.03, Math.max(cStart + 0.24, ch.end + 0.14)));
    if (cEnd <= cStart + 0.05) return;
    // Guarantee previous chunk is completely hidden before opening this chunk
    if (ci > 0) {{
      tl.set(chunkEls[ci - 1].box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cStart);
    }}
    tl.set(box, {{ display: 'flex', autoAlpha: 1, opacity: 1 }}, cStart);
    tl.fromTo(box, {{ y: 10, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.09, ease: 'power2.out', immediateRender: false }}, cStart);
    ch.words.forEach((w, wi) => {{
      const ws = Math.max(cStart, Math.min(cEnd - 0.05, w.start));
      const we = Math.max(ws + 0.05, Math.min(cEnd - 0.01, w.end));
      tl.set(wEls[wi], {{ className: 'cap-word active' }}, ws);
      tl.fromTo(wEls[wi], {{ scale: 1.0 }}, {{ scale: 1.07, duration: 0.07, ease: 'power2.out', immediateRender: false }}, ws);
      tl.to(wEls[wi], {{ scale: 1.0, duration: 0.08, ease: 'power2.inOut' }}, Math.max(ws + 0.05, we - 0.04));
      tl.set(wEls[wi], {{ className: 'cap-word' }}, we);
    }});
    const fadeOutDur = Math.min(0.07, Math.max(0.03, (cEnd - cStart) * 0.18));
    tl.to(box, {{ opacity: 0, duration: fadeOutDur, ease: 'power2.in' }}, cEnd - fadeOutDur);
    tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cEnd);
  }});

  window.__timelines['{comp_id}'] = tl;
  window.__engine1Ready = true;
}})();
</script>
</body>
</html>
"""
    (project_dir / "index.html").write_text(page_html, encoding="utf-8")
    return project_dir


def _find_playwright_chromium_path() -> str | None:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore

        with sync_playwright() as p:
            exe = p.chromium.executable_path
            if exe and Path(exe).exists():
                return exe
    except Exception:
        pass
    return None


def _try_hyperframes_cli_render(project_dir: Path, output_mp4: Path, *, quality: str = "draft", timeout_sec: int = 240) -> bool:
    """Attempt deterministic HyperFrames CLI render (telemetry strictly disabled)."""
    if os.getenv("ENGINE1_COMPOSITOR", "").strip().lower() == "playwright_gsap":
        return False

    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["DO_NOT_TRACK"] = "1"

    # Reuse Playwright Chromium if available to skip redundant browser download on CI
    pw_exe = _find_playwright_chromium_path()
    if pw_exe and not env.get("HYPERFRAMES_BROWSER_PATH"):
        env["HYPERFRAMES_BROWSER_PATH"] = pw_exe

    local_bin = REPO_ROOT / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    if local_bin.exists():
        cmd = [str(local_bin), "render", "--quality", quality, "-o", str(output_mp4.resolve())]
    elif shutil.which("hyperframes"):
        cmd = [shutil.which("hyperframes") or "hyperframes", "render", "--quality", quality, "-o", str(output_mp4.resolve())]
    else:
        return False

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(project_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if proc.returncode == 0 and output_mp4.exists() and output_mp4.stat().st_size > 15_000:
            print(f"Compositor [hyperframes] rendered {output_mp4.name} ({output_mp4.stat().st_size // 1024} KB)")
            return True
        print(f"HyperFrames CLI returned {proc.returncode}; falling back to Playwright+GSAP. Detail: {(proc.stderr or proc.stdout)[-240:]}")
    except Exception as exc:
        print(f"HyperFrames CLI skipped ({exc.__class__.__name__}); falling back to Playwright+GSAP.")
    return False


def _render_via_playwright_gsap(
    project_dir: Path,
    output_mp4: Path,
    *,
    duration: float,
    comp_id: str,
    fps: int = 24,
    snapshot_times: dict[float, Path] | None = None,
) -> None:
    """Deterministic frame-by-frame GSAP seek (`window.__timelines`) via Playwright Chromium -> FFmpeg."""
    from playwright.sync_api import sync_playwright  # type: ignore

    url = (project_dir / "index.html").resolve().as_uri()
    total_frames = max(1, int(math.ceil(duration * fps)))
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        launch_args = [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--use-gl=angle",
            "--use-angle=swiftshader-webgl",
            "--enable-unsafe-swiftshader",
        ]
        custom_exe = os.getenv("CHROME_EXECUTABLE_PATH", "").strip()
        attempts = ([{"executable_path": custom_exe}] if custom_exe else []) + [{}, {"channel": "chrome"}, {"channel": "msedge"}]
        browser = None
        last_err = None
        for opts in attempts:
            try:
                browser = p.chromium.launch(headless=True, args=launch_args, **opts)
                break
            except Exception as exc:
                last_err = exc
        if browser is None:
            raise last_err or RuntimeError("No Chromium executable available for Playwright+GSAP compositor")

        try:
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.goto(url, wait_until="load", timeout=25_000)
            page.wait_for_function("() => window.__engine1Ready === true && window.__timelines", timeout=15_000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            # If snapshot-only requested, export crisp PNGs
            if snapshot_times:
                for t_val, png_path in snapshot_times.items():
                    png_path.parent.mkdir(parents=True, exist_ok=True)
                    page.evaluate(
                        """([cid, t]) => {
                            const tl = window.__timelines[cid];
                            if (tl) tl.seek(t, true);
                            const v = document.getElementById('bg-video');
                            if (v && v.readyState >= 2 && isFinite(v.duration) && v.duration > 0.2) {
                                v.currentTime = t % v.duration;
                            }
                        }""",
                        [comp_id, max(0.0, min(duration - 0.01, t_val))],
                    )
                    page.screenshot(path=str(png_path), type="png", timeout=30_000)

            ffmpeg_err_path = output_mp4.with_suffix(".ffmpeg.log")
            with ffmpeg_err_path.open("wb") as err_fh:
                proc = subprocess.Popen(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps),
                        "-i", "-",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart",
                        str(output_mp4),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=err_fh,
                )
                assert proc.stdin is not None
                try:
                    for idx in range(total_frames):
                        t = min(duration - 0.005, idx / float(fps))
                        page.evaluate(
                            """([cid, t]) => {
                                const tl = window.__timelines[cid];
                                if (tl) tl.seek(t, true);
                                const v = document.getElementById('bg-video');
                                if (v && v.readyState >= 2 && isFinite(v.duration) && v.duration > 0.2) {
                                    v.currentTime = t % v.duration;
                                }
                            }""",
                            [comp_id, t],
                        )
                        jpg_bytes = page.screenshot(type="jpeg", quality=92, timeout=30_000)
                        proc.stdin.write(jpg_bytes)
                    proc.stdin.close()
                    rc = proc.wait(timeout=180)
                    if rc != 0:
                        stderr = ffmpeg_err_path.read_text(encoding="utf-8", errors="ignore")
                        raise RuntimeError(f"FFmpeg encode failed ({rc}): {stderr[-300:]}")
                except Exception:
                    proc.kill()
                    raise
            ffmpeg_err_path.unlink(missing_ok=True)
            print(f"Compositor [playwright_gsap] rendered {output_mp4.name} ({total_frames} frames @ {fps}fps, {output_mp4.stat().st_size // 1024} KB)", flush=True)
        finally:
            browser.close()


def render_scene_snapshots_png(project_dir: Path, comp_id: str, duration: float, times: dict[float, Path]) -> None:
    """Capture crisp deterministic PNG frames at exact GSAP timeline instants."""
    from playwright.sync_api import sync_playwright  # type: ignore

    url = (project_dir / "index.html").resolve().as_uri()
    with sync_playwright() as p:
        launch_args = [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--use-gl=angle",
            "--use-angle=swiftshader-webgl",
            "--enable-unsafe-swiftshader",
        ]
        browser = None
        for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
            try:
                browser = p.chromium.launch(headless=True, args=launch_args, **opts)
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("No Chromium available for PNG snapshot capture.")
        try:
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.goto(url, wait_until="load", timeout=25_000)
            page.wait_for_function("() => window.__engine1Ready === true", timeout=15_000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            for t_val, out_png in times.items():
                out_png.parent.mkdir(parents=True, exist_ok=True)
                page.evaluate(
                    """([cid, t]) => {
                        const tl = window.__timelines[cid];
                        if (tl) tl.seek(t, true);
                    }""",
                    [comp_id, max(0.0, min(duration - 0.01, t_val))],
                )
                page.screenshot(path=str(out_png), type="png", timeout=30_000)
        finally:
            browser.close()


def render_scene_visual_mp4(
    project_dir: Path,
    output_mp4: Path,
    *,
    duration: float,
    comp_id: str,
    fps: int = 24,
    snapshot_times: dict[float, Path] | None = None,
) -> str:
    """Render scene HTML+GSAP project via HyperFrames CLI (primary) or Playwright+GSAP fallback.
    Returns backend name ('hyperframes' or 'playwright_gsap').
    """
    used = "playwright_gsap"
    if _try_hyperframes_cli_render(project_dir, output_mp4, quality=os.getenv("HYPERFRAMES_QUALITY", "draft")):
        used = "hyperframes"
        if snapshot_times:
            render_scene_snapshots_png(project_dir, comp_id, duration, snapshot_times)
    else:
        _render_via_playwright_gsap(
            project_dir, output_mp4, duration=duration, comp_id=comp_id, fps=fps, snapshot_times=snapshot_times,
        )
    return used


def mux_scene_audio(
    visual_mp4: Path,
    voice_path: Path | None,
    output_mp4: Path,
    *,
    duration: float,
    theme: dict[str, Any],
    ambient_audio: bool = True,
    has_cutout: bool = False,
    has_explainer: bool = False,
) -> None:
    """Mix normalized voiceover + quiet tactile micro-SFX + theme-matched ducked ambient bed."""
    inputs = ["-i", str(visual_mp4)]
    filters: list[str] = []
    mix_inputs: list[str] = []

    if voice_path and voice_path.exists():
        inputs += ["-i", str(voice_path)]
        filters.append(
            f"[1:a]apad=pad_dur=0.95,atrim=0:{duration:.2f},"
            f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100,"
            f"aformat=sample_rates=44100:channel_layouts=stereo[sp]"
        )
        mix_inputs.append("[sp]")
    else:
        filters.append(f"anullsrc=r=44100:cl=stereo:d={duration:.2f}[sp]")
        mix_inputs.append("[sp]")

    # Subtle paper-slide / soft whoosh at scene open
    filters.append(
        "anoisesrc=c=pink:r=44100:d=0.28,bandpass=f=1200:w=850,"
        "afade=t=in:st=0:d=0.05,afade=t=out:st=0.14:d=0.14,"
        "volume=0.075,aformat=sample_rates=44100:channel_layouts=stereo[openw]"
    )
    mix_inputs.append("[openw]")

    if has_cutout:
        # Quiet marker-sweep at highlight start + soft tick on proof badge
        filters.append(
            "anoisesrc=c=pink:r=44100:d=0.42,bandpass=f=1900:w=900,"
            "afade=t=in:st=0:d=0.08,afade=t=out:st=0.22:d=0.20,"
            "adelay=950|950,volume=0.08,aformat=sample_rates=44100:channel_layouts=stereo[swp]"
        )
        filters.append(
            "aevalsrc='0.16*sin(2*PI*690*t)*exp(-40*t)':s=44100:d=0.12,"
            "adelay=1620|1620,volume=0.09,aformat=sample_rates=44100:channel_layouts=stereo[tick]"
        )
        mix_inputs.extend(["[swp]", "[tick]"])

    if has_explainer:
        # Gentle mechanical tick as explainer node lights up
        filters.append(
            "aevalsrc='0.14*sin(2*PI*520*t)*exp(-36*t)':s=44100:d=0.12,"
            "adelay=600|600,volume=0.08,aformat=sample_rates=44100:channel_layouts=stereo[etick]"
        )
        mix_inputs.append("[etick]")

    if ambient_audio:
        freqs = theme.get("ambient_freq") or [73.42, 110.0, 146.83]
        f0, f1, f2 = float(freqs[0]), float(freqs[1]), float(freqs[2])
        fade_out_start = max(0.2, duration - 0.75)
        filters.append(
            f"aevalsrc='0.34*sin(2*PI*{f0:.2f}*t)+0.22*sin(2*PI*{f1:.2f}*t)+0.14*sin(2*PI*{f2:.2f}*t)"
            f"*(0.65+0.35*sin(2*PI*0.18*t))':s=44100:d={duration:.2f},"
            f"lowpass=f=320,volume=0.052,"
            f"afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_start:.2f}:d=0.75,"
            f"aformat=sample_rates=44100:channel_layouts=stereo[amb]"
        )
        mix_inputs.append("[amb]")

    filters.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0[afinal]")

    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "0:v", "-map", "[afinal]",
            "-t", f"{duration:.2f}", "-r", "30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            str(output_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=180,
    )
