#!/usr/bin/env python3
"""Deterministic HTML + CSS + GSAP Compositor for Engine 1 v4.2.

Upgrades in v4.2 (strictly preserves all 5 editorial themes & HyperFrames contract):
- Bottom waveform visualizer REMOVED completely.
- Sleek 5-step progress indicator (01..05) moved to top safe margin Y=214..252.
- ALL charts, proof cards, readable captions, and @integrate.ais watermark strictly inside
  middle safe band: X=65..888, Y=260..1320.
- Y=1248..1920 strictly pure continuous full-bleed moving B-roll / texture / depth wash
  (NO text, NO bars, NO waveform, NO ghost index, NO flat black slab).
- Zoomed high-contrast Proof Quote Card (>=38px mobile-readable verbatim excerpt +
  publisher masthead + verified 5-layer date pill) — never tiny 6px desktop tables.
- Node-by-node animated Flowchart (1 active box revealed & zoomed per spoken beat).
- Deterministic animated number counters (0% -> 54%) on comparison bars & metrics.
- Word-synced dynamic captions strictly from spoken_display (2-4 words, <=2.8s hard cap,
  zero frozen on_screen_text fallback, strict non-overlap).
- Audible-on-phone ambient bed dynamically calibrated to -24 dB (-22..-26 dB) under
  narration + crisp micro-SFX (0:00 bass hit, UI click on stats, muted thud per flowchart
  node, transition whoosh, clean abrupt tail cut).
"""

from __future__ import annotations

import html as html_lib
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
THEMES_PATH = REPO_ROOT / "config" / "themes.json"

WIDTH = 1080
HEIGHT = 1920
BOOK_WIDTH = 1920
BOOK_HEIGHT = 1080
SAFE_X0, SAFE_X1 = 65, 888
SAFE_W = SAFE_X1 - SAFE_X0  # 823 px
BOOK_SAFE_X0, BOOK_SAFE_X1 = 96, 1824
BOOK_SAFE_W = BOOK_SAFE_X1 - BOOK_SAFE_X0  # 1728 px
CAPTION_MAX_CHUNK_SEC = 2.8


def format_top_left_book_badge(book_title: str, book_author: str = "", max_chars: int = 44) -> str:
    """Format 'Book Name — Author Name' cleanly, truncating gracefully at word boundary <=max_chars."""
    t = re.sub(r"\s+", " ", str(book_title or "").strip())
    a = re.sub(r"\s+", " ", str(book_author or "").strip())
    full = f"{t} — {a}" if (t and a) else (t or a or "BOOK STUDIO")
    if len(full) <= max_chars:
        return full.upper()
    if a and len(a) < max_chars - 10:
        avail_t = max_chars - len(a) - 4  # ' — ' + '…'
        t_cut = t[:avail_t].rsplit(" ", 1)[0].rstrip(",;:-") if " " in t[:avail_t] else t[:avail_t]
        return f"{t_cut.strip()}… — {a}".upper()
    cut = full[: max_chars - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return f"{cut.rstrip(',;:- ')}…".upper()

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
    pillar_defaults = {1: "infra_tech", 2: "markets_capital", 3: "mindset_agency"}
    return themes.get(pillar_defaults.get(pillar_id, default_id), themes[default_id])


def get_brand_config() -> dict[str, Any]:
    cfg = load_themes_config()
    b = dict(cfg.get("brand") or {})
    env_handle = os.getenv("BRAND_HANDLE", "").strip()
    if env_handle and not re.search(r"keshav(?:ats\.in|vats|\s+vats)", env_handle, re.IGNORECASE):
        b["handle"] = env_handle
    if not b.get("name") or re.search(r"keshav(?:ats\.in|vats|\s+vats)", str(b.get("name") or ""), re.IGNORECASE):
        b["name"] = "INTEGRATED"
    if not b.get("handle") or re.search(r"keshav(?:ats\.in|vats|\s+vats)", str(b.get("handle") or ""), re.IGNORECASE):
        b["handle"] = "@integrate.ais"
    b.setdefault("watermark_opacity", 0.42)
    return b


def locate_gsap_js() -> Path | None:
    global _GSAP_SOURCE_CACHE
    if _GSAP_SOURCE_CACHE and _GSAP_SOURCE_CACHE.exists():
        return _GSAP_SOURCE_CACHE
    for c in (
        REPO_ROOT / "assets" / "vendor" / "gsap.min.js",
        REPO_ROOT / "node_modules" / "gsap" / "dist" / "gsap.min.js",
        Path("node_modules/gsap/dist/gsap.min.js"),
        Path("assets/vendor/gsap.min.js"),
    ):
        if c.exists() and c.stat().st_size > 10_000:
            _GSAP_SOURCE_CACHE = c.resolve()
            return _GSAP_SOURCE_CACHE
    return None


def _esc(s: Any) -> str:
    return html_lib.escape(str(s or ""), quote=True)


def _js_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def build_caption_chunks(
    timings: list[dict[str, Any]],
    max_words: int = 4,
    max_chunk_sec: float = CAPTION_MAX_CHUNK_SEC,
) -> list[dict[str, Any]]:
    """Group strictly spoken_display word timings into dynamic 2-4 word beats, NEVER >2.8s."""
    chunks: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []

    def flush() -> None:
        nonlocal cur
        if not cur:
            return
        chunks.append({
            "start": round(cur[0]["start"], 3),
            "end": round(max(cur[-1]["end"], cur[0]["start"] + 0.14), 3),
            "words": list(cur),
        })
        cur = []

    for item in timings:
        w = str(item.get("word") or "").strip()
        if not w:
            continue
        st = max(0.0, float(item.get("start") or 0.0))
        en = max(st + 0.07, float(item.get("end") or st + 0.14))
        # Split long single-word timestamps defensively so no chunk stalls >max_chunk_sec
        if en - st > max_chunk_sec:
            en = st + max_chunk_sec - 0.15
        if cur and (en - cur[0]["start"] > max_chunk_sec - 0.15):
            flush()
        cur.append({"word": w, "start": round(st, 3), "end": round(en, 3)})
        if len(cur) >= max_words or (len(cur) >= 2 and re.search(r"[.!?,;:—]$", w)):
            flush()
    flush()

    # Final safety pass: force any oversized chunk to split by half or trim end
    safe_chunks: list[dict[str, Any]] = []
    for ch in chunks:
        dur = ch["end"] - ch["start"]
        words = ch["words"]
        if dur > max_chunk_sec and len(words) >= 2:
            mid = len(words) // 2
            left, right = words[:mid], words[mid:]
            safe_chunks.append({"start": left[0]["start"], "end": min(left[-1]["end"], left[0]["start"] + max_chunk_sec - 0.05), "words": left})
            safe_chunks.append({"start": right[0]["start"], "end": min(right[-1]["end"], right[0]["start"] + max_chunk_sec - 0.05), "words": right})
        else:
            if dur > max_chunk_sec:
                ch["end"] = round(ch["start"] + max_chunk_sec - 0.05, 3)
            safe_chunks.append(ch)
    return safe_chunks


def _theme_texture_css(texture_name: str) -> str:
    if texture_name == "halftone_paper":
        return (
            "background-image: "
            "radial-gradient(rgba(40, 30, 18, 0.11) 1.2px, transparent 1.2px), "
            "repeating-linear-gradient(90deg, rgba(26,26,26,0.032) 0 1px, transparent 1px 160px);"
            "background-size: 16px 16px, 100% 100%;"
        )
    if texture_name == "blueprint_grid":
        return (
            "background-image: "
            "linear-gradient(rgba(46,196,182,0.085) 1px, transparent 1px), "
            "linear-gradient(90deg, rgba(46,196,182,0.085) 1px, transparent 1px), "
            "linear-gradient(rgba(240,165,0,0.12) 1px, transparent 1px), "
            "linear-gradient(90deg, rgba(240,165,0,0.12) 1px, transparent 1px);"
            "background-size: 48px 48px, 48px 48px, 192px 192px, 192px 192px;"
        )
    if texture_name == "capital_ledger":
        return (
            "background-image: "
            "repeating-linear-gradient(0deg, rgba(212,175,55,0.07) 0 1px, transparent 1px 44px), "
            "radial-gradient(rgba(94,168,132,0.13) 1px, transparent 1px);"
            "background-size: 100% 44px, 28px 28px;"
        )
    if texture_name == "dossier_stamp":
        return (
            "background-image: "
            "radial-gradient(rgba(60,48,34,0.09) 1px, transparent 1px), "
            "repeating-linear-gradient(0deg, rgba(44,79,107,0.045) 0 1px, transparent 1px 52px);"
            "background-size: 18px 18px, 100% 52px;"
        )
    return (
        "background-image: "
        "radial-gradient(rgba(226,185,85,0.11) 1px, transparent 1px), "
        "linear-gradient(135deg, rgba(217,107,39,0.11) 0%, transparent 45%, rgba(226,185,85,0.08) 100%);"
        "background-size: 24px 24px, 100% 100%;"
    )


def _render_explainer_html(explainer: dict[str, Any] | None, theme: dict[str, Any]) -> tuple[str, str]:
    if not isinstance(explainer, dict) or not explainer.get("type"):
        return "", ""
    etype = str(explainer.get("type") or "").strip().lower()
    title = _esc(explainer.get("title") or "HOW IT WORKS")
    kicker = _esc(explainer.get("kicker") or etype.replace("_", " ").upper())

    if etype in ("svg_trend_chart", "trend_chart"):
        raw_pts = (explainer.get("points") or explainer.get("series") or explainer.get("bars") or [])[:12]
        if not raw_pts:
            return "", ""
        pts = []
        for p in raw_pts:
            try:
                pts.append({
                    "label": str(p.get("year") or p.get("label") or "").strip()[:10],
                    "value": float(p.get("value")),
                })
            except Exception:
                continue
        if len(pts) < 2:
            return "", ""
        chart_mode = str(explainer.get("chart_mode") or "line").strip().lower()
        unit = _esc(explainer.get("unit") or "")
        src_note = _esc(explainer.get("source") or explainer.get("note") or "")
        delta = _esc(explainer.get("delta_badge") or "")
        vals = [p["value"] for p in pts]
        min_v, max_v = min(vals), max(vals)
        span = (max_v - min_v) if max_v != min_v else max(1.0, abs(max_v))
        svg_w, svg_h = 680, 290
        pad_l, pad_r, pad_t, pad_b = 44, 24, 28, 44
        plot_w, plot_h = svg_w - pad_l - pad_r, svg_h - pad_t - pad_b
        grid_lines = "".join(
            f'<line x1="{pad_l}" y1="{pad_t + plot_h * (g / 3.0):.1f}" x2="{svg_w - pad_r}" y2="{pad_t + plot_h * (g / 3.0):.1f}" stroke="rgba(255,255,255,0.12)" stroke-dasharray="4 4"/>'
            for g in range(4)
        )
        if chart_mode == "bar":
            bar_w = max(14.0, (plot_w / len(pts)) * 0.62)
            step_x = plot_w / len(pts)
            shapes = []
            labels = []
            for i, p in enumerate(pts):
                norm = max(0.06, (p["value"] - min(0.0, min_v)) / max(1e-6, (max_v - min(0.0, min_v))))
                bh = norm * plot_h
                bx = pad_l + i * step_x + (step_x - bar_w) / 2.0
                by = pad_t + plot_h - bh
                shapes.append(f'<rect class="tc-bar" id="tc-bar-{i}" x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="5" fill="{theme["accent"]}" style="transform-origin:{bx + bar_w/2:.1f}px {pad_t + plot_h:.1f}px"/>')
                labels.append(f'<text x="{bx + bar_w/2:.1f}" y="{svg_h - 16}" text-anchor="middle" fill="{theme["ink_muted"]}" font-size="14" font-family="JetBrainsMonoHF,monospace">{_esc(p["label"])}</text>')
            svg_body = f'{grid_lines}{"".join(shapes)}{"".join(labels)}'
        else:
            coords = []
            for i, p in enumerate(pts):
                cx = pad_l + (i / max(1, len(pts) - 1)) * plot_w
                cy = pad_t + plot_h - ((p["value"] - min_v) / span) * plot_h
                coords.append((cx, cy, p))
            d_str = " ".join(f"{'M' if i == 0 else 'L'} {cx:.1f} {cy:.1f}" for i, (cx, cy, _) in enumerate(coords))
            area_str = d_str + f" L {coords[-1][0]:.1f} {pad_t + plot_h:.1f} L {coords[0][0]:.1f} {pad_t + plot_h:.1f} Z"
            dots = "".join(
                f'<circle class="tc-dot" cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="{theme["accent"]}" stroke="#0D0F12" stroke-width="2"/>'
                f'<text x="{cx:.1f}" y="{svg_h - 16}" text-anchor="middle" fill="{theme["ink_muted"]}" font-size="13" font-family="JetBrainsMonoHF,monospace">{_esc(p["label"])}</text>'
                for i, (cx, cy, p) in enumerate(coords)
                if i in (0, len(coords) - 1, len(coords) // 2) or len(coords) <= 6
            )
            last_x, last_y, last_p = coords[-1]
            svg_body = (
                f'<defs><filter id="tcGlow"><feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
                f'<linearGradient id="tcArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{theme["accent"]}" stop-opacity="0.32"/><stop offset="100%" stop-color="{theme["accent"]}" stop-opacity="0.02"/></linearGradient></defs>'
                f'{grid_lines}'
                f'<path d="{area_str}" fill="url(#tcArea)"/>'
                f'<path id="tc-line-path" class="tc-line" d="{d_str}" fill="none" stroke="{theme["accent"]}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" filter="url(#tcGlow)"/>'
                f'{dots}'
                f'<text x="{last_x:.1f}" y="{max(18, last_y - 12):.1f}" text-anchor="end" fill="{theme["accent"]}" font-size="16" font-weight="700" font-family="JetBrainsMonoHF,monospace">{last_p["value"]:g}{unit}</text>'
            )
        delta_html = f'<span class="tc-delta">{delta}</span>' if delta else ""
        markup = (
            f'<div class="exp-card exp-trend-chart" id="explainer-card" data-chart-mode="{chart_mode}">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "DATA TREND"}</span>{delta_html}</div>'
            f'  <div class="exp-big-title sm-title">{title}</div>'
            f'  <svg class="tc-svg" viewBox="0 0 {svg_w} {svg_h}" width="100%" preserveAspectRatio="xMidYMid meet">{svg_body}</svg>'
            f'  {f"<div class=\"exp-foot\">{src_note}</div>" if src_note else ""}'
            f'</div>'
        )
        return markup, "svg_trend_chart"

    if etype == "money_trail":
        nodes = (explainer.get("nodes") or [])[:4]
        if not nodes:
            steps_fb = explainer.get("steps") or []
            nodes = [
                {"role": str(st.get("label") or f"NODE 0{i + 1}"), "actor": str(st.get("detail") or st.get("text") or ""), "note": ""}
                for i, st in enumerate(steps_fb[:4])
            ]
        if not nodes:
            return "", ""
        node_html = []
        for i, nd in enumerate(nodes):
            role = _esc(nd.get("role") or nd.get("stage") or f"NODE 0{i + 1}").upper()
            actor = _esc(nd.get("actor") or nd.get("label") or "")
            note_t = _esc(nd.get("note") or nd.get("detail") or "")
            is_end = i == len(nodes) - 1
            cls = "mt-node mt-profit" if is_end else ("mt-node mt-origin" if i == 0 else "mt-node")
            arrow = (
                '<div class="mt-connector"><svg viewBox="0 0 80 28" width="80" height="28">'
                f'<line class="mt-flow-line" x1="40" y1="0" x2="40" y2="20" stroke="{theme["accent"]}" stroke-width="3" stroke-dasharray="5 4"/>'
                f'<polygon points="33,18 47,18 40,27" fill="{theme["accent"]}"/></svg></div>'
            ) if not is_end else ""
            node_html.append(
                f'<div class="{cls}" id="mt-node-{i}">'
                f'  <span class="mt-idx">0{i + 1}</span>'
                f'  <div class="mt-body"><div class="mt-role">{role}</div><div class="mt-actor">{actor}</div>'
                f'  {f"<div class=\"mt-note\">{note_t}</div>" if note_t else ""}</div>'
                f'</div>{arrow}'
            )
        foot = _esc(explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-money-trail" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "MONEY TRAIL"}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="mt-list">{"".join(node_html)}</div>'
            f'  {f"<div class=\"exp-foot\">{foot}</div>" if foot else ""}'
            f'</div>'
        )
        return markup, "money_trail"

    if etype == "then_vs_now":
        then_yr = _esc(explainer.get("then_label") or explainer.get("left_label") or "THEN // BASELINE")
        then_txt = _esc(explainer.get("then_text") or explainer.get("left_text") or "")
        then_src = _esc(explainer.get("then_source") or "")
        now_yr = _esc(explainer.get("now_label") or explainer.get("right_label") or "NOW // 2026")
        now_txt = _esc(explainer.get("now_text") or explainer.get("right_text") or "")
        now_src = _esc(explainer.get("now_source") or "")
        delta = _esc(explainer.get("delta_badge") or explainer.get("shift") or "")
        delta_html = f'<div class="tvn-delta" id="tvn-delta">{delta}</div>' if delta else ""
        markup = (
            f'<div class="exp-card exp-tvn" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "THEN VS NOW"}</span>{delta_html}</div>'
            f'  <div class="exp-big-title sm-title">{title}</div>'
            f'  <div class="tvn-grid">'
            f'    <div class="tvn-col tvn-then" id="tvn-then">'
            f'      <div class="tvn-badge">{then_yr}</div>'
            f'      <div class="tvn-txt">{then_txt}</div>'
            f'      {f"<div class=\"tvn-src\">{then_src}</div>" if then_src else ""}'
            f'    </div>'
            f'    <div class="tvn-divider" id="tvn-divider"><span>&rarr;</span></div>'
            f'    <div class="tvn-col tvn-now" id="tvn-now">'
            f'      <div class="tvn-badge tvn-badge-now">{now_yr}</div>'
            f'      <div class="tvn-txt">{now_txt}</div>'
            f'      {f"<div class=\"tvn-src\">{now_src}</div>" if now_src else ""}'
            f'    </div>'
            f'  </div>'
            f'</div>'
        )
        return markup, "then_vs_now"

    if etype == "what_they_say_vs_mean":
        say_lbl = _esc(explainer.get("say_label") or "WHAT THEY SAY")
        say_txt = _esc(explainer.get("say_text") or explainer.get("left_text") or "")
        mean_lbl = _esc(explainer.get("mean_label") or "WHAT THE DATA MEANS")
        mean_txt = _esc(explainer.get("mean_text") or explainer.get("right_text") or "")
        src_note = _esc(explainer.get("source") or explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-translate" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "DECODED"}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="wt-stack">'
            f'    <div class="wt-half wt-say" id="wt-say">'
            f'      <div class="wt-lbl">{say_lbl}</div>'
            f'      <div class="wt-quote">&ldquo;{say_txt}&rdquo;</div>'
            f'    </div>'
            f'    <div class="wt-wipe-bar" id="wt-bar"><span>REAL TRANSLATION</span></div>'
            f'    <div class="wt-half wt-mean" id="wt-mean">'
            f'      <div class="wt-lbl wt-lbl-mean">{mean_lbl}</div>'
            f'      <div class="wt-txt">{mean_txt}</div>'
            f'    </div>'
            f'  </div>'
            f'  {f"<div class=\"exp-foot\">{src_note}</div>" if src_note else ""}'
            f'</div>'
        )
        return markup, "what_they_say_vs_mean"

    if etype == "myth_flip":
        myth_txt = _esc(explainer.get("myth_text") or explainer.get("myth") or "")
        fact_txt = _esc(explainer.get("record_text") or explainer.get("reality") or explainer.get("fact") or "")
        src_stamp = _esc(explainer.get("source") or explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-myth" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "MYTH FLIP"}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="mf-box mf-myth" id="mf-myth">'
            f'    <div class="mf-tag mf-tag-myth">POPULAR MYTH</div>'
            f'    <div class="mf-txt mf-strike">{myth_txt}</div>'
            f'    <div class="mf-slash" id="mf-slash"></div>'
            f'  </div>'
            f'  <div class="mf-arrow" id="mf-arrow">&#9660; VERIFIED RECORD</div>'
            f'  <div class="mf-box mf-record" id="mf-record">'
            f'    <div class="mf-tag mf-tag-rec">PRIMARY RECORD</div>'
            f'    <div class="mf-txt">{fact_txt}</div>'
            f'    {f"<div class=\"mf-src\">{src_stamp}</div>" if src_stamp else ""}'
            f'  </div>'
            f'</div>'
        )
        return markup, "myth_flip"

    if etype == "playbook_steps":
        steps = (explainer.get("steps") or [])[:4]
        if not steps:
            return "", ""
        rows = []
        for i, st in enumerate(steps):
            lbl = _esc(st.get("label") or f"STEP 0{i + 1}")
            det = _esc(st.get("detail") or st.get("text") or "")
            is_last = (i == len(steps) - 1 and re.search(r"break|lever|counter|defense|exit|move", lbl, re.IGNORECASE))
            cls = "pb-step pb-lever" if is_last else "pb-step"
            rows.append(
                f'<div class="{cls}" id="pb-step-{i}">'
                f'  <span class="pb-num">0{i + 1}</span>'
                f'  <div class="pb-content"><div class="pb-lbl">{lbl}</div><div class="pb-det">{det}</div></div>'
                f'</div>'
            )
        markup = (
            f'<div class="exp-card exp-playbook" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker or "BLUEPRINT"}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="pb-list">{"".join(rows)}</div>'
            f'</div>'
        )
        return markup, "playbook_steps"

    if etype == "flowchart":
        steps = (explainer.get("steps") or [])[:4]
        if not steps:
            return "", ""
        cards = []
        for i, st in enumerate(steps):
            lbl = _esc(st.get("label") or f"STEP {i + 1}")
            val = _esc(st.get("detail") or st.get("text") or "")
            cards.append(
                f'<div class="fc-node" id="fc-node-{i}" data-step="{i}">'
                f'  <div class="fc-top-row"><span class="fc-idx">0{i + 1}</span><span class="fc-lbl">{lbl}</span><span class="fc-state" id="fc-st-{i}"></span></div>'
                f'  <div class="fc-val">{val}</div>'
                f'</div>'
            )
        pips = "".join(f'<span class="fc-pip" id="fc-pip-{i}"></span>' for i in range(len(steps)))
        markup = (
            f'<div class="exp-card exp-flowchart" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><div class="fc-pips">{pips}</div></div>'
            f'  <div class="exp-big-title sm-title">{title}</div>'
            f'  <div class="fc-viewport">'
            f'    <div class="fc-rail-track" id="fc-track">{"".join(cards)}</div>'
            f'  </div>'
            f'</div>'
        )
        return markup, "flowchart"

    if etype == "comparison_bars":
        bars = (explainer.get("bars") or [])[:4]
        if not bars:
            return "", ""
        nums = [float(b.get("value") or 0) for b in bars]
        max_v = max(nums) if nums and max(nums) > 0 else 1.0
        delta = _esc(explainer.get("delta_badge") or "")
        note = _esc(explainer.get("note") or "")
        rows = []
        for i, b in enumerate(bars):
            val = float(b.get("value") or 0)
            pct = max(8.0, min(100.0, (val / max_v) * 100.0))
            unit = str(b.get("display") or f"{val:g}")
            lbl = _esc(b.get("label") or f"Item {i + 1}")
            is_hi = bool(b.get("highlight", i == len(bars) - 1))
            bar_color = theme["accent"] if is_hi else theme["accent_secondary"]
            rows.append(
                f'<div class="cb-row" id="cb-row-{i}">'
                f'  <div class="cb-meta"><span class="cb-lbl">{lbl}</span>'
                f'  <span class="cb-num" id="cb-num-{i}" data-target="{val:g}" data-display="{_esc(unit)}" style="color:{bar_color}">{_esc(unit)}</span></div>'
                f'  <div class="cb-track"><div class="cb-fill" id="cb-fill-{i}" style="background:{bar_color}; width:{pct:.1f}%;"></div></div>'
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
        left_t = _esc(explainer.get("everyday_label") or explainer.get("left_label") or "LOSING SIDE")
        left_b = _esc(explainer.get("everyday_text") or explainer.get("left_text") or "")
        right_t = _esc(explainer.get("mechanism_label") or explainer.get("right_label") or "WINNING SIDE")
        right_b = _esc(explainer.get("mechanism_text") or explainer.get("right_text") or "")
        take = _esc(explainer.get("takeaway") or "")
        markup = (
            f'<div class="exp-card exp-analogy" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="an-grid">'
            f'    <div class="an-box an-left" id="an-left"><div class="an-lbl" style="color:{theme["risk_accent"]}">{left_t}</div><div class="an-txt">{left_b}</div></div>'
            f'    <div class="an-box an-right" id="an-right"><div class="an-lbl" style="color:{theme["accent"]}">{right_t}</div><div class="an-txt">{right_b}</div></div>'
            f'  </div>'
            f'  {f"<div class=\"an-take\" id=\"an-take\">{take}</div>" if take else ""}'
            f'</div>'
        )
        return markup, "analogy_card"

    if etype == "stakeholder_map":
        nodes = explainer.get("nodes") or {}
        cost_actor = _esc(nodes.get("cost_bearer") or explainer.get("cost_bearer") or "Downstream Buyers")
        cost_desc = _esc(nodes.get("cost_detail") or explainer.get("cost_detail") or "Absorbs delay & rising cost")
        gate_actor = _esc(nodes.get("bottleneck_holder") or explainer.get("bottleneck_holder") or "Bottleneck Controller")
        gate_desc = _esc(nodes.get("bottleneck_detail") or explainer.get("bottleneck_detail") or "Controls sign-off / scarce capacity")
        margin_actor = _esc(nodes.get("margin_capturer") or explainer.get("margin_capturer") or "Pricing-Power Winner")
        margin_desc = _esc(nodes.get("margin_detail") or explainer.get("margin_detail") or "Captures higher margin & pay")
        note = _esc(explainer.get("note") or "")
        markup = (
            f'<div class="exp-card exp-stakeholder" id="explainer-card">'
            f'  <div class="exp-header"><span class="exp-tag">{kicker}</span><span class="exp-title">{title}</span></div>'
            f'  <div class="sm-wrap">'
            f'    <svg class="sm-svg" viewBox="0 0 756 410" width="756" height="410">'
            f'      <path id="sm-edge-1" class="draw-path" d="M180 165 C180 220, 325 210, 378 240" stroke="{theme["risk_accent"]}" stroke-width="4" fill="none" stroke-dasharray="10 8"/>'
            f'      <path id="sm-edge-2" class="draw-path" d="M576 165 C576 220, 431 210, 378 240" stroke="{theme["accent_secondary"]}" stroke-width="4" fill="none"/>'
            f'      <path id="sm-edge-3" class="draw-path" d="M352 84 L404 84" stroke="{theme["accent"]}" stroke-width="3.5" fill="none"/>'
            f'      <polygon id="sm-head-3" points="396,76 410,84 396,92" fill="{theme["accent"]}"/>'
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
            f'        <div class="sm-role" style="color:{theme["accent_secondary"]}">CONTROLS BOTTLENECK</div>'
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
        events = (explainer.get("events") or [])[:4]
        if not events:
            return "", ""
        ev_items = []
        for i, ev in enumerate(events):
            d = _esc(ev.get("date") or "Date unverified")
            lbl = _esc(ev.get("label") or ev.get("title") or "")
            src = _esc(ev.get("source") or "")
            is_recent = bool(ev.get("is_recent", i == len(events) - 1))
            cls = "tl-item tl-recent" if is_recent else "tl-item tl-foundational"
            badge = "RECENT" if is_recent else "BASELINE"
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
            f'  <div class="tl-wrap"><div class="tl-line-bg"></div><div class="tl-line-fill" id="tl-line-fill"></div>{"".join(ev_items)}</div>'
            f'  {f"<div class=\"exp-foot\">{note}</div>" if note else ""}'
            f'</div>'
        )
        return markup, "case_timeline"

    if etype == "law_card":
        law_name = _esc(explainer.get("name") or explainer.get("title") or "TACTICAL RULE")
        law_rule = _esc(explainer.get("rule") or explainer.get("detail") or "")
        move_24h = _esc(explainer.get("execution_move_24h") or explainer.get("move_24h") or "")
        num_tag = _esc(explainer.get("badge") or "LAW")
        move_html = (
            f'<div class="law-move" id="law-move">'
            f'  <span class="law-move-stamp">24H MOVE</span>'
            f'  <span class="law-move-txt">{move_24h}</span>'
            f'</div>'
        ) if move_24h else ""
        markup = (
            f'<div class="exp-card exp-law" id="explainer-card">'
            f'  <div class="law-corner-tl"></div><div class="law-corner-br"></div>'
            f'  <div class="exp-header"><span class="exp-tag">{num_tag}</span><span class="law-save-tag">SAVE THIS RULE</span></div>'
            f'  <div class="law-title" id="law-title">{law_name}</div>'
            f'  <div class="law-divider" id="law-divider"></div>'
            f'  <div class="law-rule" id="law-rule">{law_rule}</div>'
            f'  {move_html}'
            f'</div>'
        )
        return markup, "law_card"

    return "", ""


def _build_zoomed_quote_card_html(cap_meta: dict[str, Any], scene: dict[str, Any], theme: dict[str, Any]) -> tuple[str, int]:
    """Mobile-readable (>=38px!) zoomed verbatim proof quote card — zero 6px desktop tables."""
    cutout = scene.get("article_cutout") or {}
    pub = _esc(cap_meta.get("publisher") or cutout.get("publisher") or "VERIFIED SOURCE")
    kind = _esc(cap_meta.get("source_kind") or cutout.get("source_kind") or "REPORT")
    pub_date = _esc(cap_meta.get("published_date") or cutout.get("published_date") or "Date unverified")
    quote_raw = str(cap_meta.get("highlight_quote") or cutout.get("highlight_quote") or "").strip()
    phrase_raw = str(cap_meta.get("highlight_phrase") or cutout.get("highlight_phrase") or "").strip()
    # Keep strictly 1-2 crisp focal sentences (never cramped walls of text)
    if len(quote_raw) > 210:
        sents = re.split(r"(?<=[.!?])\s+", quote_raw)
        quote_raw = " ".join(sents[:2])[:210].rstrip()
        if not quote_raw.endswith("."):
            quote_raw += "…"

    hl_count = 1
    if phrase_raw and phrase_raw.lower() in quote_raw.lower():
        idx = quote_raw.lower().index(phrase_raw.lower())
        pre = _esc(quote_raw[:idx])
        mid = _esc(quote_raw[idx: idx + len(phrase_raw)])
        post = _esc(quote_raw[idx + len(phrase_raw):])
        quote_html = f'{pre}<mark class="zq-hl" id="hl-line-0">{mid}</mark>{post}'
    else:
        quote_html = f'<mark class="zq-hl" id="hl-line-0">{_esc(quote_raw)}</mark>'

    key_fig = _esc(cutout.get("callout_value") or cap_meta.get("key_figure") or "")
    callout_lbl = _esc(cutout.get("callout_label") or scene.get("metric_badge") or pub_date)
    badge_html = (
        f'<div class="zq-badge" id="proof-badge">'
        f'  <span class="zq-fig">{key_fig}</span>'
        f'  <span class="zq-lbl">{callout_lbl[:26]}</span>'
        f'</div>'
    ) if key_fig else ""

    clean_pub = re.sub(r"\s*\([^)]*\)\s*$", "", str(cutout.get("publisher") or cap_meta.get("publisher") or "SOURCE")).strip().upper()[:26]
    src_url = str(cutout.get("url") or cap_meta.get("url") or "").strip()
    domain_lbl = ""
    if src_url.startswith("http"):
        from urllib.parse import urlparse as _up
        domain_lbl = _up(src_url).netloc.replace("www.", "")[:30]
    niche_key = str(scene.get("niche") or "").strip().lower()
    hl_cls = (
        "zq-hl zq-hl-blue" if niche_key == "automation_edge"
        else ("zq-hl zq-hl-crimson" if niche_key == "hidden_library" else "zq-hl zq-hl-yellow")
    )
    quote_html = quote_html.replace('class="zq-hl"', f'class="{hl_cls}"')
    html_out = (
        f'<div class="zq-stage" id="cutout-stage">'
        f'  <div class="zq-card zq-ivory" id="cutout-card">'
        f'    <div class="zq-clip"></div>'
        f'    <div class="zq-browser-bar">'
        f'      <div class="zq-dots"><span></span><span></span><span></span></div>'
        f'      <div class="zq-url">{_esc(domain_lbl or clean_pub.lower())}</div>'
        f'      <div class="zq-date">{pub_date}</div>'
        f'    </div>'
        f'    <div class="zq-accent-bar"></div>'
        f'    <div class="zq-masthead">'
        f'      <div class="zq-pub"><span class="zq-kind">{kind}</span> {_esc(clean_pub)}</div>'
        f'      <div class="zq-verified-tag">VERIFIED EXCERPT</div>'
        f'    </div>'
        f'    <div class="zq-quote">&ldquo;{quote_html}&rdquo;</div>'
        f'    {badge_html}'
        f'  </div>'
        f'</div>'
    )
    return html_out, hl_count


def _build_cutout_html(cutout_rel_src: str, cap_meta: dict[str, Any], scene: dict[str, Any], theme: dict[str, Any]) -> tuple[str, int]:
    """Use crisp zoomed HTML quote card for web fallback/quote mode; real archival scan / cropped image for LOC/Wikimedia/PDF/YT."""
    mode = str(cap_meta.get("mode") or "")
    cutout_obj = scene.get("article_cutout") or {}
    archival_src = cutout_rel_src or str(cap_meta.get("archival_image_url") or cutout_obj.get("archival_image_url") or "").strip()
    if mode == "archival_scan" or (cutout_obj.get("archival_image_url") and archival_src):
        pub = _esc(cap_meta.get("publisher") or cutout_obj.get("publisher") or "LIBRARY OF CONGRESS ARCHIVE")
        pub_date = _esc(cap_meta.get("published_date") or cutout_obj.get("published_date") or "Historical Record")
        hl_txt = _esc(cutout_obj.get("highlight_phrase") or cutout_obj.get("highlight_quote") or "")
        hl_band = f'<div class="archival-hl-band"><mark class="zq-hl" id="hl-line-0">{hl_txt[:140]}</mark></div>' if hl_txt else ""
        markup = (
            f'<div class="cutout-stage archival-scan-stage" id="cutout-stage" data-mode="archival_scan">'
            f'  <div class="cutout-card archival-scan-card" id="cutout-card">'
            f'    <div class="archival-img-wrap"><img class="cutout-img archival-kb-img" id="archival-kb-img" src="{_esc(archival_src)}" alt="{pub}" /></div>'
            f'    <div class="archival-grain-overlay"></div>'
            f'    {hl_band}'
            f'    <div class="cutout-stamp archival-stamp">ARCHIVE &middot; {pub[:28]} &middot; {pub_date}</div>'
            f'  </div>'
            f'</div>'
        )
        return markup, (1 if hl_txt else 0)
    if mode in ("editorial_quote_card", "web_quote_card", "editorial_fallback") or not cutout_rel_src:
        return _build_zoomed_quote_card_html(cap_meta, scene, theme)

    cw = max(1, int(cap_meta.get("width") or 1200))
    ch = max(1, int(cap_meta.get("height") or 800))
    scale = min(790 / cw, 540 / ch)
    dw, dh = int(round(cw * scale)), int(round(ch * scale))

    hl_lines = cap_meta.get("highlight_lines") or []
    if not hl_lines and cap_meta.get("phrase_rects"):
        hl_lines = [{"x": r[0], "y": r[1], "w": max(8, r[2] - r[0]), "h": max(8, r[3] - r[1]), "line_idx": i} for i, r in enumerate(cap_meta["phrase_rects"][:6])]

    hl_divs = []
    for i, ln in enumerate(hl_lines[:6]):
        x_pct = max(0.0, min(98.0, (float(ln["x"]) / cw) * 100.0))
        y_pct = max(0.0, min(98.0, (float(ln["y"]) / ch) * 100.0))
        w_pct = max(2.0, min(100.0 - x_pct, (float(ln["w"]) / cw) * 100.0))
        h_pct = max(2.0, min(30.0, (float(ln["h"]) / ch) * 100.0))
        hl_divs.append(f'<div class="hl-sweep" id="hl-line-{i}" style="left:{x_pct:.2f}%; top:{y_pct:.2f}%; width:{w_pct:.2f}%; height:{h_pct:.2f}%;"><span class="hl-underline"></span></div>')

    ring_svg = ""
    nr = cap_meta.get("number_rect")
    if nr:
        nx0, ny0, nx1, ny1 = [float(v) for v in nr]
        rcx, rcy = ((nx0 + nx1) / 2.0 / cw) * 100.0, ((ny0 + ny1) / 2.0 / ch) * 100.0
        rrx, rry = max(5.5, ((nx1 - nx0) / 2.0 / cw) * 100.0 + 2.4), max(4.2, ((ny1 - ny0) / 2.0 / ch) * 100.0 + 2.8)
        ring_svg = f'<svg class="ring-svg" viewBox="0 0 100 100" preserveAspectRatio="none"><ellipse id="stat-ring" cx="{rcx:.2f}" cy="{rcy:.2f}" rx="{rrx:.2f}" ry="{rry:.2f}" fill="none" stroke="{theme["accent"]}" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg>'

    cutout = scene.get("article_cutout") or {}
    key_fig = _esc(cutout.get("callout_value") or cap_meta.get("key_figure") or "")
    callout_lbl = _esc(cutout.get("callout_label") or scene.get("metric_badge") or cap_meta.get("published_date") or "")
    pub = _esc(cap_meta.get("publisher") or cutout.get("publisher") or "SOURCE")
    kind = _esc(cap_meta.get("source_kind") or cutout.get("source_kind") or "PDF")
    pub_date = _esc(cap_meta.get("published_date") or cutout.get("published_date") or "Date unverified")
    badge_html = (
        f'<div class="proof-badge" id="proof-badge"><div class="pb-val">{key_fig}</div><div class="pb-lbl">{callout_lbl[:24]}</div></div>'
    ) if key_fig else ""
    markup = (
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
        f'</div>'
    )
    return markup, len(hl_divs)


_SCENE_INDEX_HERO_RE = re.compile(
    r"^\s*(?:0?\d{1,2}\s*(?:SYS|ARCH|DOSSIER|LEVER|BEAT|SCENE|STEP|ARCHIVE|PLATE)\s*(?://|/|:|-|\u00b7)?\s*|(?:SCENE|BEAT|STEP)\s*0?\d{1,2}\s*(?://|/|:|-|\u00b7)?\s*|0?\d{1,2}\s*//\s*)$",
    re.IGNORECASE,
)
_SCENE_PREFIX_STRIP_RE = re.compile(
    r"^\s*0?\d{1,2}\s+(?:SYS|ARCH|DOSSIER|LEVER|BEAT|SCENE|STEP|ARCHIVE|PLATE)\s*(?://|/|:|-|\u00b7)?\s*",
    re.IGNORECASE,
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


def _strip_scene_index_hero(raw: str, fallback: str = "") -> str:
    txt = re.sub(r"\s+", " ", str(raw or "").strip())
    if not txt:
        return fallback
    if _SCENE_INDEX_HERO_RE.match(txt):
        return fallback
    cleaned = _SCENE_PREFIX_STRIP_RE.sub("", txt).strip()
    if not cleaned or _SCENE_INDEX_HERO_RE.match(cleaned):
        return fallback
    # Block lone scene index digits like "01", "2", "7 //"
    if re.fullmatch(r"0?\d{1,2}\s*(?://|/)?", cleaned):
        return fallback
    return cleaned


def _load_niche_palette(niche_id: str) -> dict[str, Any]:
    cfg_path = REPO_ROOT / "config" / "niche_personas.json"
    try:
        niches = (json.loads(cfg_path.read_text(encoding="utf-8"))).get("niches") or {}
        entry = niches.get(str(niche_id or "").strip().lower()) or niches.get("automation_edge") or {}
        vw = entry.get("visual_world") or {}
        pal = vw.get("palette") or {}
        return {
            "niche_id": entry.get("id") or "automation_edge",
            "persona_name": entry.get("persona_name") or "Verified Dark Systems",
            "name": entry.get("name") or "INTEGRATED",
            "theme": vw.get("theme") or "infra_tech",
            "bg": pal.get("bg") or "#070B10",
            "accent": pal.get("accent") or "#38BDF8",
            "accent_secondary": pal.get("accent_secondary") or "#00E5FF",
            "risk": pal.get("risk") or "#EF4444",
        }
    except Exception:
        return {
            "niche_id": "automation_edge",
            "persona_name": "The System Architect",
            "name": "THE AUTOMATION EDGE",
            "theme": "infra_tech",
            "bg": "#070B10",
            "accent": "#38BDF8",
            "accent_secondary": "#00E5FF",
            "risk": "#EF4444",
        }


def build_dynamic_cover_html(
    draft: dict[str, Any],
    bg_rel: str = "",
    *,
    is_book: bool | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build one of 6 rotating dynamic HTML/SVG cover templates for both 9:16 (1080x1920) & 16:9 (1920x1080)."""
    explicit_kind = str(draft.get("content_kind") or "").strip().lower()
    eff_book = (explicit_kind == "book_chapter") if is_book is None else bool(is_book)
    niche_id = str(draft.get("niche") or ("hidden_library" if eff_book else ("capital_code" if int(draft.get("pillar_id") or 1) == 2 else "automation_edge"))).strip().lower()
    if niche_id not in ("automation_edge", "capital_code", "hidden_library"):
        niche_id = "hidden_library" if eff_book else "automation_edge"
    pal = _load_niche_palette(niche_id)
    theme = resolve_theme(pal["theme"], pillar_id=(3 if niche_id == "hidden_library" else (2 if niche_id == "capital_code" else 1)))

    spec = draft.get("cover_spec") if isinstance(draft.get("cover_spec"), dict) else {}
    cover_cfg = draft.get("cover_config") if isinstance(draft.get("cover_config"), dict) else {}
    layout = str(spec.get("layout_archetype") or "macro_focal_object").strip().lower()
    if layout not in COVER_LAYOUT_ARCHETYPES:
        layout = COVER_LAYOUT_ARCHETYPES[0]
    angle = str(spec.get("camera_angle") or COVER_CAMERA_ANGLES[0])
    lighting = str(spec.get("lighting_mood") or COVER_LIGHTING_MOODS[0])

    raw_hook = str(spec.get("hook_headline") or cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or "THE HIDDEN LEVER")
    hook = _strip_scene_index_hero(raw_hook, fallback="THE HIDDEN LEVER")
    hook = " ".join(hook.split()[:4]).rstrip(".,:;!?—–-").upper()

    if eff_book:
        b_author = str(draft.get("book_author") or (draft.get("book_master_map") or {}).get("author") or "ARCHIVE").strip().upper()[:36]
        b_title = str(draft.get("book_title") or (draft.get("book_master_map") or {}).get("title") or "HIDDEN LIBRARY").strip().upper()[:32]
        ch_num = int(draft.get("chapter_number") or 1)
        kicker = f"{b_author} · CH. {ch_num:02d}"
        top_left_chrome = b_author
        top_right_chrome = f"{b_title} · CH. {ch_num:02d}"
    else:
        kicker = str(spec.get("kicker_label") or pal["name"]).strip().upper()[:34]
        top_left_chrome = ""
        top_right_chrome = ""

    w, h = (1920, 1080) if eff_book else (1080, 1920)
    focal_subject = str(spec.get("focal_subject") or "minimalist editorial artifact under directional rim light")
    # Clean SVG editorial poster fallback when bg_rel is missing (FLUX failure — NEVER blank black!)
    if bg_rel:
        bg_layer = f'<img class="cov-bg-img" src="{_esc(bg_rel)}" alt="" />'
    else:
        bg_layer = (
            f'<svg class="cov-fallback-svg" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
            f'  <defs>'
            f'    <radialGradient id="covGlow" cx="62%" cy="42%" r="68%">'
            f'      <stop offset="0%" stop-color="{pal["accent"]}" stop-opacity="0.30"/>'
            f'      <stop offset="55%" stop-color="{pal["accent_secondary"]}" stop-opacity="0.08"/>'
            f'      <stop offset="100%" stop-color="{pal["bg"]}" stop-opacity="1"/>'
            f'    </radialGradient>'
            f'  </defs>'
            f'  <rect width="{w}" height="{h}" fill="{pal["bg"]}"/>'
            f'  <rect width="{w}" height="{h}" fill="url(#covGlow)"/>'
            f'  <circle cx="{int(w*0.66)}" cy="{int(h*0.44)}" r="{int(min(w,h)*0.28)}" fill="none" stroke="{pal["accent"]}" stroke-opacity="0.28" stroke-width="2"/>'
            f'  <line x1="0" y1="{int(h*0.72)}" x2="{w}" y2="{int(h*0.28)}" stroke="{pal["accent_secondary"]}" stroke-opacity="0.16" stroke-width="2"/>'
            f'</svg>'
        )

    # Layout-specific visual structure class & focal block
    diptych_html = (
        f'<div class="cov-diptych-seam"></div>'
        if layout == "split_tension_diptych"
        else ""
    )
    cutout_chip = (
        f'<div class="cov-cutout-slip">{_esc(focal_subject[:56])}</div>'
        if layout == "archival_cutout_collage"
        else ""
    )
    spotlight_ring = (
        f'<div class="cov-spotlight-ring"></div>'
        if layout == "dramatic_silhouette_spotlight"
        else ""
    )
    data_shock_badge = (
        f'<div class="cov-shock-pill" data-role="data-shock">{_esc(_strip_scene_index_hero(str(spec.get("data_shock") or hook), hook))}</div>'
        if layout == "data_shock_poster"
        else ""
    )

    if eff_book:
        # 16:9: Top-Left Author + Top-Right Book · CH. XX, bottom-right 330x165px duration-badge exclusion zone!
        safe_style = "position:absolute; left:96px; top:148px; width:1360px; bottom:185px; padding-right:160px;"
        chrome_html = (
            f'<div class="cov-book-tl" id="cov-top-left">{_esc(top_left_chrome)}</div>'
            f'<div class="cov-book-tr" id="cov-top-right">{_esc(top_right_chrome)}</div>'
            f'<div class="cov-yt-duration-safe" data-zone="yt-badge-clear" style="position:absolute; right:0; bottom:0; width:330px; height:165px; pointer-events:none;"></div>'
        )
    else:
        # 9:16: Centered 1080x1440 (3:4) safe title box (clear of top/bottom 240px crop & >=65px side margins!)
        safe_style = "position:absolute; left:68px; right:68px; top:240px; height:1440px; display:flex; flex-direction:column; justify-content:center;"
        chrome_html = ""

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width={w}, initial-scale=1" />
<title>Cover — {_esc(hook)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: {pal["bg"]}; color: {theme.get("ink", "#F5F5F5")}; font-family: {theme.get("font_display", "serif")}; }}
  .cov-canvas {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; background: {pal["bg"]}; }}
  .cov-bg-img, .cov-fallback-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .cov-scrim {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0.28) 0%, rgba(0,0,0,0.58) 52%, rgba(0,0,0,0.82) 100%); }}
  .cov-book-tl {{ position: absolute; left: 96px; top: 64px; font-family: {theme.get("font_mono", "monospace")}; font-size: 24px; letter-spacing: 0.16em; color: {pal["accent"]}; font-weight: 700; }}
  .cov-book-tr {{ position: absolute; right: 96px; top: 64px; font-family: {theme.get("font_mono", "monospace")}; font-size: 24px; letter-spacing: 0.16em; color: {pal["accent_secondary"]}; font-weight: 700; }}
  .cov-kicker {{ font-family: {theme.get("font_mono", "monospace")}; font-size: {26 if eff_book else 28}px; letter-spacing: 0.18em; color: {pal["accent"]}; text-transform: uppercase; margin-bottom: 24px; }}
  .cov-title {{ font-size: {116 if eff_book else 112}px; line-height: 1.02; font-weight: 800; letter-spacing: -0.02em; color: #FFFFFF; text-shadow: 0 10px 36px rgba(0,0,0,0.68); max-width: {1220 if eff_book else 920}px; }}
  .cov-accent-bar {{ width: 140px; height: 7px; background: {pal["accent"]}; margin-top: 28px; }}
  .cov-diptych-seam {{ position: absolute; top: 0; bottom: 0; left: 52%; width: 4px; background: {pal["accent"]}; opacity: 0.8; }}
  .cov-cutout-slip {{ display: inline-block; margin-top: 24px; padding: 12px 20px; border-left: 5px solid {pal["accent"]}; background: rgba(245,239,226,0.92); color: #15120E; font-family: {theme.get("font_body", "sans-serif")}; font-size: 24px; transform: rotate(-1.5deg); max-width: 720px; }}
  .cov-spotlight-ring {{ position: absolute; right: -80px; top: 18%; width: 680px; height: 680px; border-radius: 50%; border: 3px solid {pal["accent"]}; opacity: 0.35; box-shadow: 0 0 120px {pal["accent"]}; pointer-events: none; }}
  .cov-shock-pill {{ font-size: {136 if eff_book else 132}px; line-height: 0.96; font-weight: 900; color: {pal["accent"]}; letter-spacing: -0.03em; margin-bottom: 18px; }}
  .cov-handle {{ position: absolute; left: {96 if eff_book else 68}px; bottom: {64 if eff_book else 264}px; font-family: {theme.get("font_mono", "monospace")}; font-size: 22px; letter-spacing: 0.14em; color: rgba(255,255,255,0.76); }}
</style>
</head>
<body>
  <div class="cov-canvas cov-layout-{_esc(layout)}" data-niche="{_esc(niche_id)}" data-layout="{_esc(layout)}" data-angle="{_esc(angle)}" data-lighting="{_esc(lighting)}" data-aspect="{'16:9' if eff_book else '9:16'}">
    {bg_layer}
    <div class="cov-scrim"></div>
    {diptych_html}
    {spotlight_ring}
    {chrome_html}
    <div class="cov-safe-box" data-safe-box="{'16:9-yt-clear' if eff_book else '1080x1440'}" style="{safe_style}">
      <div class="cov-kicker">{_esc(kicker)}</div>
      {data_shock_badge}
      <div class="cov-title">{_esc(hook)}</div>
      <div class="cov-accent-bar"></div>
      {cutout_chip}
    </div>
    <div class="cov-handle">@INTEGRATE.AIS</div>
  </div>
</body>
</html>"""
    meta = {
        "niche": niche_id,
        "aspect": "16:9" if eff_book else "9:16",
        "width": w,
        "height": h,
        "layout_archetype": layout,
        "camera_angle": angle,
        "lighting_mood": lighting,
        "hook_headline": hook,
        "kicker_label": kicker,
        "safe_zone": "yt_badge_clear_330x165" if eff_book else "centered_1080x1440_margin_68",
        "used_fallback_svg": not bool(bg_rel),
    }
    return html_doc, meta


def _build_kinetic_html(scene: dict[str, Any], is_closing: bool, brand: dict[str, Any], theme: dict[str, Any]) -> str:
    metric = _strip_scene_index_hero(str(scene.get("metric_badge") or "").strip().upper(), fallback="")
    headline = _strip_scene_index_hero(str(scene.get("on_screen_text") or "").strip(), fallback="KEY SHIFT")
    accent_word = str(scene.get("accent_word") or "").strip()
    spoken = str(scene.get("spoken_display") or scene.get("spoken_text") or "").strip()

    def highlight_word_html(txt: str, aw: str) -> str:
        safe = _esc(txt)
        if not aw:
            return safe
        pat = re.compile(rf"(?<!\w)({re.escape(aw)})(?!\w)", re.IGNORECASE)
        return pat.sub(r'<span class="accent-word">\1</span>', safe, count=1)

    if is_closing:
        # Detect topic-specific 1-word binary choice CTA (e.g. 'SAFE' ya 'BUILD') and render crisp 2-pill choice card!
        cta_pair = re.findall(r"['\"]([A-Z]{2,12})['\"]", spoken)
        if len(cta_pair) >= 2:
            opt_a, opt_b = _esc(cta_pair[0]), _esc(cta_pair[1])
            q_lead = re.sub(r"(?:neeche\s+comment|comment\s+mein|neeche\s+(?:sirf\s+)?(?:1|ek)\s+word|neeche\s+sirf|comment\s+1\s+word).*$", "", spoken, flags=re.IGNORECASE).strip()
            if not q_lead:
                q_lead = headline
            elif len(q_lead) > 95:
                q_m = re.findall(r"[^.?!]+\?", q_lead)
                q_lead = q_m[-1].strip() if q_m else _trim_word_boundary(q_lead, 92)
            return (
                f'<div class="kinetic-wrap closing-wrap" id="kinetic-wrap">'
                f'  <div class="k-kicker" id="k-kicker">YOUR CALL</div>'
                f'  <div class="k-question" id="k-main">{_esc(q_lead[:95])}</div>'
                f'  <div class="cta-pills" id="cta-pills">'
                f'    <span class="cta-pill cta-a">{opt_a}</span>'
                f'    <span class="cta-or">YA</span>'
                f'    <span class="cta-pill cta-b">{opt_b}</span>'
                f'  </div>'
                f'  <div class="k-sub-cta">COMMENT 1 WORD BELOW</div>'
                f'  <div class="end-stamp" id="end-stamp">'
                f'    <div class="es-line"></div>'
                f'    <div class="es-name">{_esc(brand["name"])} &middot; <span class="es-handle">{_esc(brand["handle"])}</span></div>'
                f'  </div>'
                f'</div>'
            )
        q_match = re.search(r"([^.?!]*\?)\s*$", spoken)
        display_q = q_match.group(1).strip() if q_match else (headline or spoken[:120])
        if len(display_q.split()) > 20:
            display_q = " ".join(display_q.split()[:20]) + "…"
        return (
            f'<div class="kinetic-wrap closing-wrap" id="kinetic-wrap">'
            f'  <div class="k-kicker" id="k-kicker">YOUR TAKE</div>'
            f'  <div class="k-rule" id="k-rule"></div>'
            f'  <div class="k-question" id="k-main">{_esc(display_q)}</div>'
            f'  <div class="k-sub-cta">COMMENT 1 WORD BELOW</div>'
            f'  <div class="end-stamp" id="end-stamp">'
            f'    <div class="es-line"></div>'
            f'    <div class="es-name">{_esc(brand["name"])} &middot; <span class="es-handle">{_esc(brand["handle"])}</span></div>'
            f'  </div>'
            f'</div>'
        )

    if metric and any(ch.isdigit() for ch in metric):
        m = re.search(r"(?:[₹$]\s*)?([\d,.–-]+)\s*(GW|MW|TW|TWh|CR|%|B|M|×|X)?", metric, re.IGNORECASE)
        big_num = m.group(0).strip() if m else metric
        sub = metric.replace(big_num, "").strip(" ·-+") or " ".join(headline.split()[:4]).upper()
        return (
            f'<div class="kinetic-wrap metric-wrap" id="kinetic-wrap">'
            f'  <div class="metric-halo"></div>'
            f'  <div class="k-kicker" id="k-kicker">{_esc(headline.upper()[:40])}</div>'
            f'  <div class="k-big-num" id="k-main" data-raw="{_esc(big_num)}">{_esc(big_num)}</div>'
            f'  <div class="k-rule" id="k-rule"></div>'
            f'  <div class="k-sub" id="k-sub">{_esc(sub[:30])}</div>'
            f'</div>'
        )

    short = " ".join(headline.split()[:6]) or "WATCH CLOSER"
    raw_kicker = _strip_scene_index_hero(str(scene.get("headline_badge") or scene.get("kicker") or ""), fallback="KEY SHIFT")
    hook_kicker = _esc(raw_kicker.upper())[:32]
    return (
        f'<div class="kinetic-wrap hook-wrap" id="kinetic-wrap">'
        f'  <div class="k-kicker" id="k-kicker">{hook_kicker}</div>'
        f'  <div class="k-headline" id="k-main">{highlight_word_html(short.upper(), accent_word)}</div>'
        f'  <div class="k-rule" id="k-rule"></div>'
        f'</div>'
    )


def _short_domain_label(domain: str) -> str:
    low = str(domain or "").strip().lower()
    if "business" in low:
        return "BUSINESS & COMPANY BUILDING"
    if "power" in low or "statecraft" in low:
        return "POWER & STRATEGY"
    if "wealth" in low or "invest" in low:
        return "WEALTH & INVESTING"
    if "psych" in low or "behav" in low:
        return "PSYCHOLOGY & BEHAVIOUR"
    if "science" in low or "tech" in low or "ai" in low:
        return "SCIENCE, TECH & AI"
    if "hidden" in low:
        return "HIDDEN SHELF"
    return str(domain or "KNOWLEDGE STUDIO").upper()[:32]


def _trim_word_boundary(text: str, max_chars: int) -> str:
    s = re.sub(r"\s+", " ", str(text or "").strip())
    if len(s) <= max_chars:
        return s
    cut = s[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",;:- ")
    return f"{cut}…" if cut else s[: max_chars - 1] + "…"


def _build_book_landscape_stage_html(
    scene: dict[str, Any],
    *,
    scene_index: int,
    total_scenes: int,
    cap_meta: dict[str, Any] | None,
    cutout_rel: str,
    theme: dict[str, Any],
    brand: dict[str, Any],
    book_meta: dict[str, Any],
    is_closing: bool,
) -> tuple[str, str, int]:
    """Dedicated 16:9 widescreen editorial stage for all 6 Book Studio beats (NEVER stretches 9:16!)."""
    book_title = str(book_meta.get("title") or "Book Chapter").strip()
    book_author = str(book_meta.get("author") or "").strip()
    ch_num = int(book_meta.get("chapter_number") or 1)
    ch_title = str(book_meta.get("chapter_title") or "").strip()
    domain = str(book_meta.get("domain") or "KNOWLEDGE STUDIO").strip()
    next_teaser = str(book_meta.get("next_chapter_teaser") or f"Chapter {ch_num + 1} continues the argument").strip()
    headline = str(scene.get("on_screen_text") or "").strip()
    spoken = str(scene.get("spoken_display") or scene.get("spoken_text") or "").strip()
    accent_word = str(scene.get("accent_word") or "").strip()
    metric = str(scene.get("metric_badge") or "").strip().upper()
    explainer_obj = scene.get("explainer") if isinstance(scene.get("explainer"), dict) else None

    def _hl_word(txt: str, aw: str) -> str:
        safe = _esc(txt)
        if not aw:
            return safe
        return re.sub(rf"(?<!\w)({re.escape(aw)})(?!\w)", r'<span class="bk-accent-word">\1</span>', safe, count=1, flags=re.IGNORECASE)

    # Beat 5 / Final Beat: Clean Chapter Lock-In Card (NO comment CTAs, NO YES/NO pills, NO hashtags!)
    if is_closing or scene_index == total_scenes:
        law_obj = explainer_obj if (explainer_obj and str(explainer_obj.get("type") or "").lower() == "law_card") else {}
        lock_name = _esc(law_obj.get("name") or headline or f"CHAPTER {ch_num:02d} LOCK-IN")
        lock_rule = _esc(law_obj.get("rule") or book_meta.get("core_takeaway") or _trim_word_boundary(spoken, 180))
        move_24h = _esc(law_obj.get("execution_move_24h") or book_meta.get("execution_move_24h") or "")
        move_html = f'<div class="bk-lock-move"><span class="bk-move-badge">FIELD PRINCIPLE</span><span class="bk-nt-txt">{move_24h}</span></div>' if move_24h else ""
        html_out = (
            f'<div class="bk-end-card bk-lock-card" id="bk-stage-card" data-beat="chapter_lock_in">'
            f'  <div class="bk-series-badge" id="bk-kicker">CHAPTER {ch_num:02d} LOCK-IN &middot; {_esc(book_author.upper() or "ARCHIVE")}</div>'
            f'  <div class="bk-end-headline" id="bk-main">{lock_name}</div>'
            f'  <div class="bk-law-div" id="law-divider"></div>'
            f'  <div class="bk-lock-rule">{lock_rule}</div>'
            f'  {move_html}'
            f'  <div class="bk-next-teaser" id="bk-next-teaser">'
            f'    <span class="bk-nt-lbl">NEXT &middot; CH {ch_num + 1:02d}</span>'
            f'    <span class="bk-nt-txt">{_esc(_trim_word_boundary(next_teaser, 140))}</span>'
            f'  </div>'
            f'</div>'
        )
        return html_out, "chapter_lock_in", 0

    # Beat 5: Signature Widescreen Law Card + 24H MOVE Split Panel
    if explainer_obj and str(explainer_obj.get("type") or "").lower() == "law_card":
        law_name = _esc(explainer_obj.get("name") or "OPERATING LAW")
        law_rule = _esc(explainer_obj.get("rule") or "")
        move_24h = _esc(explainer_obj.get("execution_move_24h") or book_meta.get("execution_move_24h") or "")
        html_out = (
            f'<div class="bk-split bk-split-law" id="bk-stage-card">'
            f'  <div class="bk-law-panel" id="explainer-card">'
            f'    <div class="law-corner-tl"></div><div class="law-corner-br"></div>'
            f'    <div class="bk-panel-kicker">TACTICAL TEACHING &middot; CH {ch_num:02d}</div>'
            f'    <div class="bk-law-name" id="law-title">{law_name}</div>'
            f'    <div class="bk-law-div" id="law-divider"></div>'
            f'    <div class="bk-law-rule" id="law-rule">{law_rule}</div>'
            f'  </div>'
            f'  <div class="bk-move-panel" id="law-move">'
            f'    <div class="bk-move-badge">24H MOVE</div>'
            f'    <div class="bk-move-title">Run This Test Today</div>'
            f'    <div class="bk-move-body">{move_24h or "Identify one assumption from this chapter and write down the testable alternative before tomorrow."}</div>'
            f'    <div class="bk-move-foot">{_esc(book_title.upper()[:34])} &middot; PRACTICAL PROTOCOL</div>'
            f'  </div>'
            f'</div>'
        )
        return html_out, "law_card", 0

    # Beat 3 & Beat 4 (or any beat with explainer): Widescreen Split-Screen
    expl_html, expl_type = _render_explainer_html(explainer_obj, theme)
    if expl_html:
        spine_items = [
            ("01", "CAUSE", "What forces the shift"),
            ("02", "MECHANISM", "Hidden lever behind it"),
            ("03", "TWIST", "Why consensus misses it"),
            ("04", "LAW", "Rule to act on today"),
        ]
        spine_rows = "".join(
            f'<div class="bk-spine-row{" active" if i == (1 if scene_index == 3 else 2) else ""}">'
            f'  <span class="bk-sp-n">{n}</span>'
            f'  <div class="bk-sp-txt"><div class="bk-sp-k">{k}</div><div class="bk-sp-d">{d}</div></div>'
            f'</div>'
            for i, (n, k, d) in enumerate(spine_items)
        )
        beat_lbl = "CORE CONCEPT" if scene_index == 3 else ("EXAMPLE & PROOF" if scene_index == 4 else "ANALYSIS")
        side_note = str(scene.get("on_screen_text") or "").strip() or ch_title or book_title
        html_out = (
            f'<div class="bk-split bk-split-explainer" id="bk-stage-card">'
            f'  <div class="bk-expl-main">{expl_html}</div>'
            f'  <div class="bk-expl-rail" id="bk-side-rail">'
            f'    <div class="bk-panel-kicker">{beat_lbl} &middot; {_esc(_short_domain_label(domain))}</div>'
            f'    <div class="bk-rail-title">{_esc(_trim_word_boundary(side_note, 72))}</div>'
            f'    <div class="bk-spine-list">{spine_rows}</div>'
            f'  </div>'
            f'</div>'
        )
        return html_out, expl_type, 0

    # Beat 4 (with cutout / verified excerpt note)
    if cap_meta:
        cut_html, hl_cnt = _build_cutout_html(cutout_rel, cap_meta, scene, theme)
        src_note_title = _esc(headline or "Source Context & Illustration")
        pub_disp = _esc(str(cap_meta.get("publisher") or "REFERENCE").upper()[:28])
        html_out = (
            f'<div class="bk-split bk-split-cutout" id="bk-stage-card">'
            f'  <div class="bk-cutout-main">{cut_html}</div>'
            f'  <div class="bk-expl-rail" id="bk-side-rail">'
            f'    <div class="bk-panel-kicker">SOURCE NOTE &middot; {pub_disp}</div>'
            f'    <div class="bk-rail-title">{src_note_title[:70]}</div>'
            f'    <div class="bk-claim-split">'
            f'      <div class="bk-cs-box"><span class="bk-cs-tag">AUTHOR CLAIM</span><span class="bk-cs-txt">Paraphrased thesis distilled from {_esc(book_author or "the author")}.</span></div>'
            f'      <div class="bk-cs-box bk-cs-alt"><span class="bk-cs-tag">EDITORIAL LENS</span><span class="bk-cs-txt">Tested against real-world constraints & modern limits.</span></div>'
            f'    </div>'
            f'  </div>'
            f'</div>'
        )
        return html_out, "source_note", hl_cnt

    # Beat 2: Mystery & Chapter Anchor Split
    if scene_index == 2:
        disp_q = headline or (spoken[:110] + ("…" if len(spoken) > 110 else ""))
        prior_line = f'Callback: Builds on Chapter {ch_num - 1}' if ch_num > 1 else 'Series Opener &middot; Whole-Book Frame'
        html_out = (
            f'<div class="bk-split bk-split-setup" id="bk-stage-card">'
            f'  <div class="bk-ch-anchor" id="bk-anchor">'
            f'    <div class="bk-panel-kicker">{_esc(_short_domain_label(domain))}</div>'
            f'    <div class="bk-ch-big">CH {ch_num:02d}</div>'
            f'    <div class="bk-ch-title">{_esc(ch_title or book_title)}</div>'
            f'    <div class="bk-ch-meta">{_esc(book_title)} &mdash; {_esc(book_author)}</div>'
            f'    <div class="bk-ch-prior">{prior_line}</div>'
            f'  </div>'
            f'  <div class="bk-mystery-panel" id="bk-mystery">'
            f'    <div class="bk-panel-kicker">THE CENTRAL PUZZLE</div>'
            f'    <div class="bk-mystery-q" id="bk-main">{_hl_word(disp_q, accent_word)}</div>'
            f'    <div class="bk-law-div" id="bk-rule"></div>'
            f'    <div class="bk-mystery-sub">Separating author thesis from independent real-world evidence.</div>'
            f'  </div>'
            f'</div>'
        )
        return html_out, "chapter_setup", 0

    # Beat 1: Contrarian Widescreen Hook Hero
    hook_txt = (headline or "WHY MOST PEOPLE MISS THIS SHIFT").upper()
    focal_stat = metric or f"CH {ch_num:02d}"
    focal_sub = ch_title.upper()[:28] if ch_title else book_title.upper()[:28]
    html_out = (
        f'<div class="bk-split bk-split-hook" id="bk-stage-card">'
        f'  <div class="bk-hook-left">'
        f'    <div class="bk-panel-kicker" id="bk-kicker">CH {ch_num:02d} &middot; CONTRARIAN HOOK</div>'
        f'    <div class="bk-hook-headline" id="bk-main">{_hl_word(hook_txt, accent_word)}</div>'
        f'    <div class="bk-hook-rule" id="bk-rule"></div>'
        f'    <div class="bk-hook-meta">{_esc(book_title)} &mdash; {_esc(book_author)}</div>'
        f'  </div>'
        f'  <div class="bk-hook-right" id="bk-emblem">'
        f'    <div class="bk-ring bk-ring-outer"></div>'
        f'    <div class="bk-ring bk-ring-inner"></div>'
        f'    <div class="bk-emblem-num">{_esc(focal_stat)}</div>'
        f'    <div class="bk-emblem-lbl">{_esc(focal_sub)}</div>'
        f'  </div>'
        f'</div>'
    )
    return html_out, "hook", 0


def _prepare_book_landscape_composition_dir(
    project_dir: Path,
    *,
    scene: dict[str, Any],
    scene_index: int,
    total_scenes: int,
    duration: float,
    theme: dict[str, Any],
    brand: dict[str, Any],
    timings: list[dict[str, Any]],
    bg_path: Path | None,
    is_video_bg: bool,
    cap_meta: dict[str, Any] | None,
    is_closing: bool,
    book_meta: dict[str, Any],
) -> Path:
    """True 1920x1080 (16:9) widescreen editorial documentary compositor for Knowledge Book Studio."""
    project_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = project_dir / "assets"
    fonts_dir = assets_dir / "fonts"
    vendor_dir = assets_dir / "vendor"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    vendor_dir.mkdir(parents=True, exist_ok=True)

    src_fonts = REPO_ROOT / "assets" / "fonts"
    for fname in (
        "Inter-Regular.ttf", "DMSans.ttf", "Oswald.ttf", "PlayfairDisplay.ttf",
        "Newsreader.ttf", "Newsreader-Italic.ttf", "JetBrainsMono.ttf",
        "SpaceGrotesk.ttf", "Fraunces.ttf", "Fraunces-Italic.ttf",
        "SourceSerif4.ttf", "SourceSerif4-Italic.ttf",
        "TiroDevanagariHindi.ttf", "TiroDevanagariHindi-Italic.ttf",
    ):
        fp = src_fonts / fname
        if fp.exists():
            shutil.copy2(fp, fonts_dir / fname)

    gsap_src = locate_gsap_js()
    if not gsap_src:
        raise RuntimeError("Local gsap.min.js not found. Place gsap.min.js in assets/vendor/ or run npm install.")
    shutil.copy2(gsap_src, vendor_dir / "gsap.min.js")

    bg_html = ""
    if bg_path and bg_path.exists():
        ext = bg_path.suffix.lower() or (".mp4" if is_video_bg else ".jpg")
        shutil.copy2(bg_path, assets_dir / f"bg{ext}")
        if is_video_bg:
            bg_html = (
                f'<video id="bg-video" class="clip" muted playsinline preload="auto" '
                f'data-start="0" data-duration="{duration:.2f}" src="assets/bg{ext}"></video>'
            )
        else:
            bg_html = f'<img id="bg-photo" class="bg-media-img" src="assets/bg{ext}" alt="" />'

    cutout_rel = ""
    if cap_meta and cap_meta.get("mode") not in ("editorial_quote_card", "web_quote_card", "editorial_fallback"):
        if cap_meta.get("image_path") and Path(cap_meta["image_path"]).exists():
            shutil.copy2(cap_meta["image_path"], assets_dir / "cutout.png")
            cutout_rel = "assets/cutout.png"

    stage_html, stage_type, hl_lines_count = _build_book_landscape_stage_html(
        scene,
        scene_index=scene_index,
        total_scenes=total_scenes,
        cap_meta=cap_meta,
        cutout_rel=cutout_rel,
        theme=theme,
        brand=brand,
        book_meta=book_meta,
        is_closing=is_closing,
    )

    chunks = build_caption_chunks(timings, max_words=5, max_chunk_sec=CAPTION_MAX_CHUNK_SEC)
    # Persistent Pillar 3 Archival Frame Chrome: Top-Left = AUTHOR NAME, Top-Right = BOOK TITLE · CH. XX
    author_badge = str(book_meta.get("author") or "ARCHIVE").strip().upper()[:38]
    book_title_clean = re.sub(r"\s+", " ", str(book_meta.get("title") or "HIDDEN LIBRARY").strip()).upper()
    if len(book_title_clean) > 34:
        book_title_clean = book_title_clean[:32].rsplit(" ", 1)[0].rstrip(",;:-") + "…"
    ch_num_hdr = int(book_meta.get("chapter_number") or 1)
    top_right_book_badge = f"{book_title_clean} · CH. {ch_num_hdr:02d}"
    beat_names = {1: "CHAPTER PLATE", 2: "CORE PROBLEM", 3: "MECHANISM & ORIGIN", 4: "MODERN APPLICATION", 5: "CHAPTER LOCK-IN"}
    if total_scenes <= 5:
        mapped_beat = scene_index
    elif scene_index == 1:
        mapped_beat = 1
    elif scene_index == total_scenes:
        mapped_beat = 5
    else:
        ratio = (scene_index - 2) / max(1, total_scenes - 2)
        mapped_beat = 2 if ratio < 0.30 else (3 if ratio < 0.67 else 4)
    beat_label = str(scene.get("beat_label") or beat_names.get(mapped_beat, "ANALYSIS")).upper()[:22]

    segs_html = []
    for i in range(1, total_scenes + 1):
        cls = "p-seg p-done" if i < scene_index else ("p-seg p-active" if i == scene_index else "p-seg")
        fill_id = ' id="p-fill-active"' if i == scene_index else ""
        segs_html.append(f'<div class="{cls}"><div class="p-seg-fill"{fill_id}></div></div>')

    motes_html = []
    for i in range(16):
        lx = (i * 127 + scene_index * 71) % 1780 + 70
        ly = (i * 93 + scene_index * 53) % 940 + 70
        sz = 4 + (i % 4) * 3
        motes_html.append(f'<div class="depth-mote" id="mote-{i}" style="left:{lx}px; top:{ly}px; width:{sz}px; height:{sz}px;"></div>')

    comp_id = f"scene-{scene_index}"
    tex_css = _theme_texture_css(theme["texture"])
    accent_color = theme["risk_accent"] if scene.get("tone_accent") == "crimson" else theme["accent"]
    font_display = theme.get("font_display") or "'FrauncesHF', 'PlayfairHF', 'TiroDevHF', serif"
    font_body = theme.get("font_body") or "'DMSansHF', 'InterHF', 'TiroDevHF', sans-serif"
    font_mono = theme.get("font_mono") or "'JetBrainsMonoHF', monospace"
    mix_mode = "multiply" if theme["is_light"] else "screen"
    caption_shadow = (
        f"0 1px 0 {theme['caption_stroke']}, 0 2px 10px {theme['caption_halo']}, 0 0 18px {theme['caption_halo']}"
        if theme["is_light"]
        else f"0 3px 14px {theme['caption_stroke']}, 0 0 22px {theme['caption_halo']}"
    )
    card_shadow = (
        f"0 4px 12px rgba(32, 22, 12, 0.14), 0 18px 40px {theme['shadow_color']}, 0 1px 0 rgba(255,255,255,0.72) inset"
        if theme["is_light"]
        else f"0 8px 18px rgba(0, 0, 0, 0.34), 0 24px 52px {theme['shadow_color']}, 0 1px 0 rgba(255,255,255,0.08) inset"
    )
    grain_svg = "data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.88' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E"

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1920, initial-scale=1" />
<title>{_esc(comp_id)}</title>
<script src="assets/vendor/gsap.min.js"></script>
<style>
  @font-face {{ font-family: 'InterHF'; src: url('assets/fonts/Inter-Regular.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'DMSansHF'; src: url('assets/fonts/DMSans.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'OswaldHF'; src: url('assets/fonts/Oswald.ttf') format('truetype'); font-weight: 200 700; }}
  @font-face {{ font-family: 'PlayfairHF'; src: url('assets/fonts/PlayfairDisplay.ttf') format('truetype'); font-weight: 400 900; }}
  @font-face {{ font-family: 'NewsreaderHF'; src: url('assets/fonts/Newsreader.ttf') format('truetype'); font-weight: 200 800; font-style: normal; }}
  @font-face {{ font-family: 'NewsreaderHF'; src: url('assets/fonts/Newsreader-Italic.ttf') format('truetype'); font-weight: 200 800; font-style: italic; }}
  @font-face {{ font-family: 'SpaceGroteskHF'; src: url('assets/fonts/SpaceGrotesk.ttf') format('truetype'); font-weight: 300 700; }}
  @font-face {{ font-family: 'FrauncesHF'; src: url('assets/fonts/Fraunces.ttf') format('truetype'); font-weight: 100 900; font-style: normal; }}
  @font-face {{ font-family: 'FrauncesHF'; src: url('assets/fonts/Fraunces-Italic.ttf') format('truetype'); font-weight: 100 900; font-style: italic; }}
  @font-face {{ font-family: 'SourceSerif4HF'; src: url('assets/fonts/SourceSerif4.ttf') format('truetype'); font-weight: 200 900; font-style: normal; }}
  @font-face {{ font-family: 'SourceSerif4HF'; src: url('assets/fonts/SourceSerif4-Italic.ttf') format('truetype'); font-weight: 200 900; font-style: italic; }}
  @font-face {{ font-family: 'JetBrainsMonoHF'; src: url('assets/fonts/JetBrainsMono.ttf') format('truetype'); font-weight: 100 800; }}
  @font-face {{ font-family: 'TiroDevHF'; src: url('assets/fonts/TiroDevanagariHindi.ttf') format('truetype'); font-weight: 400; font-style: normal; }}
  @font-face {{ font-family: 'TiroDevHF'; src: url('assets/fonts/TiroDevanagariHindi-Italic.ttf') format('truetype'); font-weight: 400; font-style: italic; }}

  :root {{
    --font-display: {font_display}; --font-body: {font_body}; --font-mono: {font_mono};
    --bg-start: {theme["bg_start"]}; --bg-end: {theme["bg_end"]};
    --surface: {theme["surface"]}; --surface-glass: {theme["surface_glass"]};
    --ink: {theme["ink"]}; --ink-muted: {theme["ink_muted"]};
    --accent: {accent_color}; --accent-2: {theme["accent_secondary"]}; --risk: {theme["risk_accent"]};
    --border: {theme["border"]}; --border-strong: {theme["border_strong"]};
    --hl-fill: {theme["highlight_fill"]}; --hl-bar: {theme["highlight_bar"]};
    --cap-active: {theme["caption_active"]}; --cap-ink: {theme["caption_ink"]}; --cap-halo: {theme["caption_halo"]};
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; font-synthesis: none; }}
  html, body {{ width: 1920px; height: 1080px; overflow: hidden; background: var(--bg-start); font-family: var(--font-body); color: var(--ink); }}
  #root {{
    position: relative; width: 1920px; height: 1080px; overflow: hidden;
    background: linear-gradient(135deg, var(--bg-start) 0%, var(--bg-end) 100%);
  }}

  .bg-mover {{ position: absolute; inset: -90px; width: 2100px; height: 1260px; overflow: hidden; z-index: 1; opacity: {0.42 if theme["is_light"] else 0.72}; mix-blend-mode: normal; }}
  #bg-video, .bg-media-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .bg-tint {{
    position: absolute; inset: 0; z-index: 2; pointer-events: none;
    background: {"rgba(244,239,230,0.34)" if theme["is_light"] else "rgba(8,12,16,0.22)"};
  }}
  .texture-layer {{ position: absolute; inset: 0; z-index: 3; pointer-events: none; opacity: 0.28; {tex_css} }}
  .grain-layer {{
    position: absolute; inset: -60px; z-index: 4; pointer-events: none; opacity: 0.085;
    background-image: url("{grain_svg}"); background-size: 220px 220px;
    mix-blend-mode: {"multiply" if theme["is_light"] else "screen"};
  }}
  .archival-scan-card {{ width: 780px; height: 500px; background: #14100C; border: 2px solid var(--accent); }}
  .archival-img-wrap {{ position: absolute; inset: 0; overflow: hidden; }}
  .archival-kb-img {{ width: 100%; height: 100%; object-fit: cover; filter: sepia(0.24) contrast(1.06); transform-origin: center center; }}
  .archival-grain-overlay {{ position: absolute; inset: 0; z-index: 2; pointer-events: none; opacity: 0.14; background-image: repeating-linear-gradient(0deg, rgba(245,239,226,0.05) 0px, rgba(245,239,226,0.05) 1px, transparent 1px, transparent 3px); }}
  .archival-hl-band {{ position: absolute; left: 24px; right: 24px; bottom: 54px; z-index: 4; background: rgba(14,10,8,0.82); padding: 10px 14px; border-radius: 6px; border-left: 3px solid var(--accent); font-family: 'SourceSerif4HF', serif; font-size: 22px; color: #F5EFE2; }}
  .bk-author-sc {{ font-family: 'SourceSerif4HF', 'FrauncesHF', serif; font-variant: small-caps; font-size: 20px; font-weight: 700; letter-spacing: 0.14em; color: var(--ink); }}
  .bk-author-bar {{ display: inline-block; width: 22px; height: 2px; background: var(--accent); margin-right: 10px; vertical-align: middle; }}
  .bk-watermark-bottom {{ position: absolute; bottom: 26px; right: 96px; z-index: 31; font-family: var(--font-mono); font-size: 16px; font-weight: 600; letter-spacing: 0.12em; color: var(--accent); opacity: 0.45; pointer-events: none; }}
  .bk-lock-rule {{ font-family: var(--font-body); font-size: 32px; font-weight: 600; line-height: 1.35; color: var(--ink); max-width: 1100px; }}
  .bk-lock-move {{ display: inline-flex; align-items: center; gap: 14px; padding: 12px 22px; border-radius: 10px; border: 1.5px solid var(--accent); background: var(--surface); max-width: 1080px; }}
  .exp-trend-chart .tc-svg {{ width: 100%; max-height: 310px; margin-top: 8px; overflow: visible; }}
  .tc-delta {{ font-family: var(--font-mono); font-size: 18px; font-weight: 800; color: var(--accent); }}
  .vignette-layer {{
    position: absolute; inset: 0; z-index: 4; pointer-events: none;
    background: {"radial-gradient(ellipse 78% 76% at 50% 46%, rgba(244,239,230,0.08) 0%, rgba(42,30,18,0.26) 100%)" if theme["is_light"] else "radial-gradient(ellipse 76% 74% at 50% 46%, rgba(0,0,0,0.20) 0%, rgba(0,0,0,0.32) 60%, rgba(0,0,0,0.62) 100%)"};
  }}
  .lower-wash {{
    position: absolute; left: 0; right: 0; top: 760px; bottom: 0; z-index: 5; pointer-events: none;
    background: linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.28) 54%, rgba(0,0,0,0.55) 100%); opacity: {0.18 if theme["is_light"] else 0.70};
  }}
  .depth-mote {{ position: absolute; border-radius: 999px; background: var(--accent); opacity: 0.22; z-index: 6; pointer-events: none; }}

  /* Top Safe Header Y=44..92, X=96..1824 (6-segment progress bar + Book/Author TL + @integrate.ais TR) */
  .bk-header {{
    position: absolute; top: 44px; left: 96px; width: 1728px; height: 48px; z-index: 30;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .arc-segs {{ display: grid; grid-template-columns: repeat({total_scenes}, 1fr); gap: 10px; width: 100%; }}
  .p-seg {{ height: 5px; border-radius: 999px; background: var(--border); overflow: hidden; }}
  .p-seg-fill {{ height: 100%; width: 0%; background: var(--accent); border-radius: 999px; }}
  .p-done .p-seg-fill {{ width: 100%; background: var(--accent-2); }}
  .bk-hdr-row {{
    display: flex; align-items: center; justify-content: space-between; height: 34px;
    border-bottom: 1px solid var(--border); padding-bottom: 4px;
  }}
  .bk-hdr-left {{ display: flex; align-items: center; gap: 10px; max-width: 960px; min-width: 0; }}
  .ts-dot {{ width: 9px; height: 9px; border-radius: 999px; background: var(--accent); flex-shrink: 0; }}
  .bk-book-badge {{
    font-family: var(--font-mono); font-size: 18px; font-weight: 700; letter-spacing: 1.1px;
    color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .bk-hdr-mid {{
    font-family: var(--font-mono); font-size: 14px; font-weight: 700; letter-spacing: 1.6px;
    color: var(--ink-muted); font-variant-numeric: tabular-nums;
  }}
  .bk-brand-tr {{
    font-family: var(--font-mono); font-size: 18px; font-weight: 700; letter-spacing: 0.7px;
    color: var(--accent); opacity: 0.90; white-space: nowrap;
  }}

  /* Main Widescreen Stage Y=120..830, X=96..1824 (1728x710) */
  .bk-stage {{ position: absolute; top: 120px; left: 96px; width: 1728px; height: 710px; z-index: 20; display: flex; align-items: center; justify-content: center; }}
  .bk-split {{ width: 100%; height: 100%; display: grid; gap: 38px; align-items: center; }}
  .bk-split-hook {{ grid-template-columns: 1.55fr 0.85fr; }}
  .bk-split-setup {{ grid-template-columns: 0.95fr 1.25fr; }}
  .bk-split-explainer {{ grid-template-columns: 1.58fr 0.82fr; }}
  .bk-split-cutout {{ grid-template-columns: 1.48fr 0.82fr; }}
  .bk-split-law {{ grid-template-columns: 1.38fr 0.92fr; }}

  .bk-panel-kicker {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; letter-spacing: 2.2px; color: var(--accent); text-transform: uppercase; margin-bottom: 14px; }}

  /* Beat 1 Hook */
  .bk-hook-left {{ display: flex; flex-direction: column; justify-content: center; padding: 24px 12px; }}
  .bk-hook-headline {{ font-family: var(--font-display); font-size: 80px; font-weight: 800; line-height: 1.04; letter-spacing: -0.03em; color: var(--ink); text-wrap: balance; }}
  .bk-accent-word {{ color: var(--accent); font-style: italic; text-decoration: underline; text-decoration-thickness: 6px; text-underline-offset: 8px; text-decoration-color: var(--accent-2); }}
  .bk-hook-rule {{ width: 140px; height: 6px; background: var(--accent); border-radius: 3px; margin: 28px 0 18px; transform-origin: left center; }}
  .bk-hook-meta {{ font-family: var(--font-mono); font-size: 20px; font-weight: 600; color: var(--ink-muted); letter-spacing: 0.8px; }}
  .bk-hook-right {{
    position: relative; height: 500px; border-radius: 26px; background: var(--surface-glass);
    border: 2px solid var(--border-strong); box-shadow: {card_shadow};
    display: flex; flex-direction: column; align-items: center; justify-content: center; overflow: hidden;
  }}
  .bk-ring {{ position: absolute; border-radius: 50%; border: 2px solid var(--border-strong); pointer-events: none; }}
  .bk-ring-outer {{ width: 390px; height: 390px; opacity: 0.45; border-style: dashed; }}
  .bk-ring-inner {{ width: 290px; height: 290px; opacity: 0.65; border-color: var(--accent); }}
  .bk-emblem-num {{ font-family: var(--font-display); font-size: 112px; font-weight: 800; color: var(--accent); line-height: 0.96; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }}
  .bk-emblem-lbl {{ margin-top: 14px; font-family: var(--font-mono); font-size: 18px; font-weight: 700; letter-spacing: 2.2px; color: var(--ink); text-align: center; padding: 0 24px; }}

  /* Beat 2 Setup */
  .bk-ch-anchor, .bk-mystery-panel {{
    background: var(--surface-glass); border: 2px solid var(--border-strong); border-radius: 22px;
    padding: 44px 42px; box-shadow: {card_shadow}; min-height: 490px;
    display: flex; flex-direction: column; justify-content: center;
  }}
  .bk-ch-big {{ font-family: var(--font-display); font-size: 98px; font-weight: 800; line-height: 0.95; color: var(--accent); letter-spacing: -0.04em; }}
  .bk-ch-title {{ font-family: var(--font-display); font-size: 44px; font-weight: 700; line-height: 1.15; color: var(--ink); margin-top: 16px; }}
  .bk-ch-meta {{ font-family: var(--font-mono); font-size: 18px; font-weight: 600; color: var(--ink-muted); margin-top: 14px; }}
  .bk-ch-prior {{ margin-top: 26px; display: inline-block; align-self: flex-start; padding: 8px 16px; border-radius: 8px; border: 1.5px solid var(--accent-2); color: var(--accent-2); font-family: var(--font-mono); font-size: 15px; font-weight: 700; letter-spacing: 1.1px; }}
  .bk-mystery-q {{ font-family: var(--font-display); font-size: 56px; font-weight: 700; line-height: 1.16; color: var(--ink); text-wrap: balance; }}
  .bk-mystery-sub {{ font-family: var(--font-body); font-size: 23px; font-weight: 500; color: var(--ink-muted); line-height: 1.38; margin-top: 18px; }}

  /* Beat 3 & 4 Widescreen Explainers / Side Rail */
  .bk-expl-main, .bk-cutout-main {{ width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }}
  .bk-expl-rail {{
    background: var(--surface-glass); border: 2px solid var(--border); border-radius: 20px;
    padding: 36px 32px; box-shadow: {card_shadow}; display: flex; flex-direction: column; justify-content: center; min-height: 520px;
  }}
  .bk-rail-title {{ font-family: var(--font-display); font-size: 36px; font-weight: 700; line-height: 1.18; color: var(--ink); margin-bottom: 28px; }}
  .bk-spine-list {{ display: flex; flex-direction: column; gap: 14px; }}
  .bk-spine-row {{ display: flex; align-items: center; gap: 16px; padding: 14px 16px; border-radius: 12px; border: 1.5px solid var(--border); background: var(--surface); }}
  .bk-spine-row.active {{ border-color: var(--accent); box-shadow: 0 0 0 2px {accent_color}35; }}
  .bk-sp-n {{ font-family: var(--font-mono); font-size: 22px; font-weight: 800; color: var(--accent); }}
  .bk-sp-k {{ font-family: var(--font-mono); font-size: 15px; font-weight: 800; letter-spacing: 1.4px; color: var(--ink); }}
  .bk-sp-d {{ font-family: var(--font-body); font-size: 17px; color: var(--ink-muted); }}
  .bk-claim-split {{ display: flex; flex-direction: column; gap: 16px; margin-top: 12px; }}
  .bk-cs-box {{ padding: 18px 20px; border-radius: 12px; background: var(--surface); border-left: 5px solid var(--accent); display: flex; flex-direction: column; gap: 6px; }}
  .bk-cs-alt {{ border-left-color: var(--accent-2); }}
  .bk-cs-tag {{ font-family: var(--font-mono); font-size: 13px; font-weight: 800; letter-spacing: 1.5px; color: var(--accent); }}
  .bk-cs-alt .bk-cs-tag {{ color: var(--accent-2); }}
  .bk-cs-txt {{ font-family: var(--font-body); font-size: 20px; font-weight: 600; color: var(--ink); line-height: 1.3; }}

  /* Shared Explainer Cards scaled cleanly for 16:9 left panel (~1040x640) */
  .exp-card {{ width: 100%; max-width: 1060px; background: var(--surface-glass); border: 2px solid var(--border-strong); border-radius: 20px; padding: 34px 38px; box-shadow: {card_shadow}; position: relative; }}
  .exp-header {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 1.5px solid var(--border); padding-bottom: 14px; margin-bottom: 20px; }}
  .exp-tag {{ padding: 6px 14px; border-radius: 6px; background: var(--accent); color: {"#FFFFFF" if theme["is_light"] else "#0D1117"}; font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 800; letter-spacing: 1.6px; }}
  .exp-title {{ font-family: 'InterHF', sans-serif; font-size: 20px; font-weight: 800; color: var(--ink); }}
  .exp-big-title {{ font-family: var(--font-display); font-size: 40px; font-weight: 700; color: var(--ink); margin-bottom: 22px; line-height: 1.14; }}
  .exp-foot {{ margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--border); font-size: 19px; color: var(--ink-muted); }}
  .fc-pips {{ display: flex; gap: 8px; }}
  .fc-pip {{ width: 28px; height: 8px; border-radius: 999px; background: var(--border); }}
  .fc-viewport {{ position: relative; height: 370px; overflow: hidden; }}
  .fc-rail-track {{ position: relative; width: 100%; height: 100%; }}
  .fc-node {{ position: absolute; inset: 22px 12px; display: flex; flex-direction: column; justify-content: center; gap: 18px; padding: 38px 42px; border-radius: 16px; background: var(--surface); border: 3px solid var(--accent); box-shadow: {card_shadow}; opacity: 0; visibility: hidden; }}
  .fc-top-row {{ display: flex; align-items: center; gap: 18px; }}
  .fc-idx {{ font-family: 'OswaldHF', sans-serif; font-size: 58px; font-weight: 700; color: var(--accent); line-height: 1; }}
  .fc-lbl {{ font-family: var(--font-mono); font-size: 24px; font-weight: 800; letter-spacing: 2.2px; color: var(--accent-2); }}
  .fc-state {{ margin-left: auto; width: 18px; height: 18px; border-radius: 999px; background: var(--accent); }}
  .fc-val {{ font-family: var(--font-body); font-size: 44px; font-weight: 800; color: var(--ink); line-height: 1.2; }}
  .cb-delta {{ padding: 6px 16px; border-radius: 999px; border: 2px solid var(--accent); color: var(--accent); font-family: 'OswaldHF', sans-serif; font-size: 26px; font-weight: 700; }}
  .cb-list {{ display: flex; flex-direction: column; gap: 24px; }}
  .cb-meta {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }}
  .cb-lbl {{ font-size: 28px; font-weight: 700; color: var(--ink); }}
  .cb-num {{ font-family: 'OswaldHF', sans-serif; font-size: 46px; font-weight: 700; }}
  .cb-track {{ width: 100%; height: 38px; border-radius: 10px; background: var(--border); overflow: hidden; }}
  .cb-fill {{ height: 100%; border-radius: 10px; transform-origin: left center; }}
  .an-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }}
  .an-box {{ background: var(--surface); border: 2px solid var(--border); border-radius: 14px; padding: 28px 24px; }}
  .an-left {{ border-top: 6px solid var(--risk); }}
  .an-right {{ border-top: 6px solid var(--accent); }}
  .an-lbl {{ font-family: var(--font-mono); font-size: 16px; font-weight: 800; letter-spacing: 1.6px; margin-bottom: 12px; }}
  .an-txt {{ font-size: 28px; font-weight: 700; line-height: 1.3; color: var(--ink); }}
  .an-take {{ margin-top: 20px; padding: 14px 18px; border-left: 5px solid var(--accent); background: var(--surface); font-size: 23px; font-weight: 700; color: var(--ink); }}
  .sm-wrap {{ position: relative; width: 756px; height: 410px; margin: 0 auto; }}
  .sm-svg {{ position: absolute; inset: 0; width: 756px; height: 410px; z-index: 1; }}
  .sm-top {{ position: relative; z-index: 2; display: flex; justify-content: space-between; gap: 24px; }}
  .sm-bottom {{ position: relative; z-index: 2; display: flex; justify-content: center; margin-top: 48px; }}
  .sm-node {{ width: 356px; background: var(--surface); border: 2px solid var(--border); border-radius: 14px; padding: 18px 20px; }}
  .sm-role {{ font-size: 15px; font-weight: 800; letter-spacing: 1.5px; margin-bottom: 6px; }}
  .sm-actor {{ font-size: 25px; font-weight: 800; color: var(--ink); }}
  .sm-desc {{ margin-top: 6px; font-size: 18px; color: var(--ink-muted); }}
  .tl-wrap {{ position: relative; display: flex; flex-direction: column; gap: 14px; padding-left: 8px; }}
  .tl-line-bg {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--border); }}
  .tl-line-fill {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--accent); transform-origin: top center; }}
  .tl-item {{ display: flex; align-items: flex-start; gap: 18px; }}
  .tl-rail-col {{ width: 30px; display: flex; justify-content: center; padding-top: 10px; z-index: 2; }}
  .tl-dot {{ width: 18px; height: 18px; border-radius: 999px; background: var(--accent-2); border: 3px solid var(--surface); }}
  .tl-recent .tl-dot {{ width: 22px; height: 22px; background: var(--accent); }}
  .tl-body {{ flex: 1; padding: 12px 18px; border-radius: 10px; background: var(--surface); border: 1.5px solid var(--border); }}
  .tl-top {{ display: flex; justify-content: space-between; margin-bottom: 4px; }}
  .tl-date {{ font-family: 'OswaldHF', sans-serif; font-size: 24px; font-weight: 700; color: var(--ink); }}
  .tl-badge {{ font-size: 14px; font-weight: 800; color: var(--accent); }}
  .tl-lbl {{ font-size: 22px; font-weight: 700; color: var(--ink); }}
  .tl-src {{ font-family: var(--font-mono); font-size: 15px; color: var(--ink-muted); }}

  /* High-Contrast Off-White/Ivory Tactile Press Clipping / Browser Cutout (16:9) */
  .zq-stage {{ width: 100%; display: flex; align-items: center; justify-content: center; }}
  .zq-card {{
    width: 100%; max-width: 1000px; background: linear-gradient(160deg, #FCFBF7 0%, #F3EDE0 100%);
    color: #1A1A1A; border: 1px solid rgba(28, 25, 23, 0.18); border-radius: 14px;
    padding: 0 0 34px; box-shadow: 0 22px 48px rgba(0, 0, 0, 0.48), 0 6px 16px rgba(0, 0, 0, 0.28);
    position: relative; overflow: visible; transform: rotate(-1.2deg);
  }}
  .zq-clip {{ position: absolute; top: -12px; left: 50%; transform: translateX(-50%) rotate(1.5deg); width: 112px; height: 22px; border-radius: 3px; background: rgba(212, 175, 55, 0.56); border: 1px solid rgba(28, 25, 23, 0.22); z-index: 6; }}
  .zq-browser-bar {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 24px; background: #EAE3D2; border-bottom: 1px solid rgba(28, 25, 23, 0.14);
    border-radius: 13px 13px 0 0;
  }}
  .zq-dots {{ display: flex; gap: 7px; }}
  .zq-dots span {{ width: 10px; height: 10px; border-radius: 999px; background: rgba(28, 25, 23, 0.24); display: inline-block; }}
  .zq-dots span:first-child {{ background: #D9534F; }}
  .zq-dots span:nth-child(2) {{ background: #E6A23C; }}
  .zq-dots span:last-child {{ background: #3C9A5F; }}
  .zq-url {{ flex: 1; font-family: var(--font-mono); font-size: 14px; font-weight: 700; color: #3D3832; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; }}
  .zq-accent-bar {{ height: 5px; width: 100%; background: linear-gradient(90deg, var(--accent), #1A1A1A); }}
  .zq-masthead {{ display: flex; align-items: center; justify-content: space-between; padding: 20px 40px 14px; margin-bottom: 14px; border-bottom: 2px solid #1C1917; }}
  .zq-pub {{ font-family: var(--font-mono); font-size: 18px; font-weight: 800; color: #1C1917; display: flex; align-items: center; gap: 10px; }}
  .zq-kind {{ padding: 4px 10px; border-radius: 4px; background: #1C1917; color: #FAF7F0; font-size: 13px; font-weight: 800; letter-spacing: 1px; }}
  .zq-date {{ font-family: var(--font-mono); font-size: 14px; font-weight: 700; color: #4B453E; }}
  .zq-verified-tag {{ display: inline-block; padding: 4px 10px; border-radius: 4px; border: 1.5px solid #1C1917; color: #1C1917; font-family: var(--font-mono); font-size: 12px; font-weight: 800; letter-spacing: 1.4px; }}
  .zq-quote {{ font-family: 'SourceSerif4HF', 'FrauncesHF', 'PlayfairHF', 'TiroDevHF', serif; font-size: 38px; font-weight: 600; line-height: 1.32; color: #1A1A1A; padding: 0 40px; }}
  .zq-hl {{
    background: linear-gradient(to right, rgba(253, 224, 71, 0.62), rgba(253, 224, 71, 0.62)) no-repeat left center / 0% 100%;
    color: #111111; padding: 3px 8px; margin: 0 -2px;
    border-bottom: 4px solid #CA8A04; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
  .zq-hl-blue {{
    background: linear-gradient(to right, rgba(56, 189, 248, 0.42), rgba(56, 189, 248, 0.42)) no-repeat left center / 0% 100%;
    border-bottom-color: #0284C7;
  }}
  .zq-hl-crimson {{
    background: linear-gradient(to right, rgba(153, 27, 27, 0.28), rgba(153, 27, 27, 0.28)) no-repeat left center / 0% 100%;
    border-bottom-color: #991B1B;
  }}
  .zq-badge {{ margin: 22px 40px 0; display: inline-flex; align-items: baseline; gap: 14px; padding: 12px 22px; border-radius: 10px; background: #141413; border: 2px solid var(--accent); }}
  .zq-fig {{ font-family: var(--font-display); font-size: 46px; font-weight: 800; color: var(--accent); }}
  .zq-lbl {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; color: #EAE4D8; }}
  .cutout-stage {{ position: relative; width: 100%; display: flex; align-items: center; justify-content: center; }}
  .cutout-card {{ position: relative; border-radius: 14px; overflow: hidden; background: #FFF; border: 2.5px solid var(--border-strong); box-shadow: {card_shadow}; }}
  .cutout-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: fill; }}
  .cutout-stamp {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 8px 16px; background: rgba(12,16,20,0.88); color: #F4EFE6; font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 700; }}

  /* Beat 5 Law Card + 24H MOVE */
  .bk-law-panel {{ position: relative; background: var(--surface); border: 3px solid var(--accent); border-radius: 22px; padding: 48px 50px; box-shadow: {card_shadow}; min-height: 490px; display: flex; flex-direction: column; justify-content: center; }}
  .law-corner-tl {{ position: absolute; top: 14px; left: 14px; width: 26px; height: 26px; border-top: 3px solid var(--accent); border-left: 3px solid var(--accent); }}
  .law-corner-br {{ position: absolute; bottom: 14px; right: 14px; width: 26px; height: 26px; border-bottom: 3px solid var(--accent); border-right: 3px solid var(--accent); }}
  .bk-law-name {{ font-family: var(--font-display); font-size: 62px; font-weight: 800; font-style: italic; line-height: 1.06; color: var(--ink); }}
  .bk-law-div {{ width: 120px; height: 6px; background: var(--accent); border-radius: 3px; margin: 26px 0; transform-origin: left center; }}
  .bk-law-rule {{ font-family: var(--font-body); font-size: 34px; font-weight: 700; line-height: 1.32; color: var(--ink); }}
  .bk-move-panel {{ background: var(--surface-glass); border: 2.5px solid var(--accent-2); border-radius: 22px; padding: 44px 40px; box-shadow: {card_shadow}; min-height: 490px; display: flex; flex-direction: column; justify-content: center; gap: 18px; }}
  .bk-move-badge {{ align-self: flex-start; padding: 10px 18px; border-radius: 8px; background: var(--accent); color: {"#FFFFFF" if theme["is_light"] else "#0D1117"}; font-family: var(--font-mono); font-size: 20px; font-weight: 800; letter-spacing: 1.8px; }}
  .bk-move-title {{ font-family: var(--font-display); font-size: 40px; font-weight: 700; color: var(--ink); }}
  .bk-move-body {{ font-family: var(--font-body); font-size: 28px; font-weight: 600; line-height: 1.36; color: var(--ink); }}
  .bk-move-foot {{ margin-top: 12px; padding-top: 14px; border-top: 1px solid var(--border); font-family: var(--font-mono); font-size: 15px; font-weight: 700; letter-spacing: 1.4px; color: var(--ink-muted); }}

  /* Beat 6 Re-Centered Widescreen End Card */
  .bk-end-card {{
    width: 100%; max-width: 1320px; padding: 42px 54px; text-align: center;
    background: var(--surface-glass); border: 2.5px solid var(--border-strong); border-radius: 26px;
    box-shadow: {card_shadow}; display: flex; flex-direction: column; align-items: center; gap: 22px;
  }}
  .bk-series-badge {{ padding: 7px 18px; border-radius: 999px; border: 2px solid var(--accent); font-family: var(--font-mono); font-size: 16px; font-weight: 800; letter-spacing: 2.4px; color: var(--accent); }}
  .bk-end-headline {{ font-family: var(--font-display); font-size: 62px; font-weight: 800; line-height: 1.1; color: var(--ink); max-width: 1120px; text-wrap: balance; }}
  .bk-cta-pills {{ display: flex; align-items: center; justify-content: center; gap: 24px; margin-top: 4px; }}
  .bk-pill {{ padding: 14px 40px; border-radius: 14px; font-family: 'OswaldHF', sans-serif; font-size: 46px; font-weight: 700; letter-spacing: 2px; border: 3px solid var(--accent); background: var(--surface); color: var(--ink); }}
  .bk-pill-a {{ background: var(--accent); color: {"#FFFFFF" if theme["is_light"] else "#0B1410"}; }}
  .bk-pill-or {{ font-family: var(--font-mono); font-size: 20px; font-weight: 800; color: var(--ink-muted); letter-spacing: 2px; }}
  .bk-end-cta-sub {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; letter-spacing: 2.2px; color: var(--accent-2); }}
  .bk-next-teaser {{ display: inline-flex; align-items: center; gap: 14px; padding: 12px 24px; border-radius: 12px; background: var(--surface); border: 1.5px solid var(--border-strong); max-width: 1080px; }}
  .bk-nt-lbl {{ font-family: var(--font-mono); font-size: 14px; font-weight: 800; letter-spacing: 1.5px; color: var(--accent); white-space: nowrap; }}
  .bk-nt-txt {{ font-family: var(--font-body); font-size: 22px; font-weight: 600; color: var(--ink); }}
  .bk-end-stamp {{ display: flex; flex-direction: column; align-items: center; gap: 8px; margin-top: 4px; }}
  .bk-es-line {{ width: 88px; height: 2px; background: var(--accent); }}
  .bk-es-brand {{ font-family: var(--font-mono); font-size: 20px; font-weight: 700; letter-spacing: 1.8px; color: var(--ink); }}
  .bk-es-handle {{ color: var(--accent); letter-spacing: 0.4px; }}

  /* Lower-Third Dynamic Word-Synced Captions Y=860..990, X=160..1760 */
  .caption-zone {{ position: absolute; top: 860px; left: 160px; width: 1600px; height: 130px; z-index: 32; display: flex; align-items: center; justify-content: center; pointer-events: none; }}
  .cap-chunk {{ position: absolute; inset: 0; display: none; flex-wrap: wrap; align-content: center; justify-content: center; gap: 8px 14px; text-align: center; opacity: 0; }}
  .cap-word {{
    display: inline-block; font-family: var(--font-body); font-size: 44px; font-weight: 800;
    line-height: 1.14; letter-spacing: -0.02em; color: var(--cap-ink);
    text-shadow: {caption_shadow}; padding: 3px 8px; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
  .cap-word.active {{
    color: var(--cap-active);
    background: var(--hl-fill);
    padding: 3px 8px; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="{duration:.2f}" data-width="1920" data-height="1080">
  <div class="bg-mover" id="bg-mover">{bg_html}</div>
  <div class="bg-tint"></div>
  <div class="texture-layer" id="tex-layer"></div>
  <div class="grain-layer" id="grain-layer"></div>
  <div class="vignette-layer"></div>
  <div class="lower-wash"></div>
  {"".join(motes_html)}

  <!-- Top Safe Header Y=44..92, X=96..1824 -->
  <div class="bk-header" id="top-header">
    <div class="arc-segs">{"".join(segs_html)}</div>
    <div class="bk-hdr-row">
      <div class="bk-hdr-left"><span class="bk-author-bar"></span><span class="bk-book-badge bk-author-sc" id="book-top-left">{_esc(author_badge)}</span></div>
      <div class="bk-hdr-mid">{scene_index:02d}/{total_scenes:02d} &middot; {_esc(beat_label)}</div>
      <div class="bk-brand-tr bk-author-sc" id="book-top-right">{_esc(top_right_book_badge)}</div>
    </div>
  </div>

  <!-- Widescreen Stage Y=120..830, X=96..1824 -->
  <div class="bk-stage" id="primary-stage">{stage_html}</div>

  <!-- Lower-Third Word-Synced Captions Y=860..990 -->
  <div class="caption-zone" id="caption-zone" data-track-kind="captions"></div>
  <div class="bk-watermark-bottom" id="book-brand-watermark">{_esc(brand["handle"]).upper()}</div>
</div>

<script>
(function() {{
  window.__timelines = window.__timelines || {{}};
  const DUR = {duration:.3f};
  const CHUNKS = {_js_json(chunks)};
  const STAGE_TYPE = {_js_json(stage_type)};
  const HL_COUNT = {hl_lines_count};
  const SCENE_DIR = {1 if scene_index % 2 == 1 else -1};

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

  // Continuous smooth Ken Burns drift (1.00 -> 1.06) across full 1920x1080 (<1.0s rolling motion gate guaranteed)
  tl.fromTo('#bg-mover', {{ scale: 1.00, x: SCENE_DIR * -26, y: -14 }}, {{ scale: 1.07, x: SCENE_DIR * 28, y: 16, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#tex-layer', {{ backgroundPosition: '0px 0px' }}, {{ backgroundPosition: (SCENE_DIR * 120) + 'px 90px', duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#grain-layer', {{ x: -12, y: -10 }}, {{ x: 18, y: 16, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#primary-stage', {{ scale: 0.992, y: 4 }}, {{ scale: 1.016, y: -4, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#p-fill-active', {{ width: '0%' }}, {{ width: '100%', duration: DUR, ease: 'none' }}, 0);
  for (let i = 0; i < 16; i++) {{
    const el = document.getElementById('mote-' + i);
    if (!el) continue;
    tl.fromTo(el, {{ x: 0, y: 0, opacity: 0.14 }}, {{ x: (i % 3 === 0 ? 1 : -1) * (42 + (i * 11) % 60), y: (i % 2 === 0 ? -1 : 1) * (34 + (i * 7) % 48), opacity: 0.34, duration: DUR, ease: 'none' }}, 0);
  }}

  tl.fromTo('#bk-stage-card', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power3.out' }}, 0.05);
  const kRule = document.getElementById('bk-rule') || document.getElementById('law-divider');
  if (kRule) tl.fromTo(kRule, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.42, ease: 'power3.out' }}, 0.25);

  if (STAGE_TYPE === 'hook') {{
    tl.fromTo('.bk-ring-outer', {{ rotation: 0 }}, {{ rotation: 55, duration: DUR, ease: 'none' }}, 0);
    tl.fromTo('.bk-ring-inner', {{ scale: 0.96 }}, {{ scale: 1.06, duration: DUR, ease: 'none' }}, 0);
  }} else if (STAGE_TYPE === 'flowchart') {{
    const nodes = Array.from(document.querySelectorAll('.fc-node'));
    const pips = Array.from(document.querySelectorAll('.fc-pip'));
    const beatLen = Math.max(1.8, DUR - 0.6) / Math.max(1, nodes.length);
    nodes.forEach((n, i) => {{
      const at = 0.25 + i * beatLen;
      const out = at + beatLen - 0.16;
      tl.set(n, {{ autoAlpha: 0, visibility: 'hidden' }}, 0);
      if (i > 0) tl.set(nodes[i - 1], {{ autoAlpha: 0, visibility: 'hidden' }}, at);
      tl.set(n, {{ autoAlpha: 1, visibility: 'visible' }}, at);
      tl.fromTo(n, {{ opacity: 0, x: 48, scale: 0.94 }}, {{ opacity: 1, x: 0, scale: 1.02, duration: 0.36, ease: 'power4.out', immediateRender: false }}, at);
      tl.to(n, {{ scale: 1.0, duration: Math.max(0.4, beatLen - 0.6), ease: 'power1.inOut' }}, at + 0.36);
      if (pips[i]) tl.set(pips[i], {{ backgroundColor: 'var(--accent)' }}, at);
      if (i < nodes.length - 1) {{
        tl.to(n, {{ opacity: 0, x: -40, duration: 0.16, ease: 'power2.in' }}, out);
        tl.set(n, {{ autoAlpha: 0, visibility: 'hidden' }}, out + 0.16);
      }}
    }});
  }} else if (STAGE_TYPE === 'comparison_bars') {{
    document.querySelectorAll('.cb-fill').forEach((f, i) => {{
      tl.fromTo(f, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.72, ease: 'power3.out' }}, 0.30 + i * 0.40);
    }});
  }} else if (STAGE_TYPE === 'case_timeline') {{
    tl.fromTo('#tl-line-fill', {{ scaleY: 0 }}, {{ scaleY: 1, duration: Math.min(2.6, Math.max(0.9, DUR - 0.8)), ease: 'power2.out' }}, 0.25);
    document.querySelectorAll('.tl-item').forEach((item, i) => {{
      tl.fromTo(item, {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.36, ease: 'power3.out' }}, 0.3 + i * 0.45);
    }});
  }} else if (STAGE_TYPE === 'source_note') {{
    const kbImg = document.getElementById('archival-kb-img');
    if (kbImg) tl.fromTo(kbImg, {{ scale: 1.0 }}, {{ scale: 1.06, duration: DUR, ease: 'none' }}, 0);
    for (let i = 0; i < Math.max(1, HL_COUNT); i++) {{
      const hEl = document.getElementById('hl-line-' + i);
      if (!hEl) continue;
      if (hEl.tagName.toLowerCase() === 'mark') {{
        tl.fromTo(hEl, {{ backgroundSize: '0% 100%' }}, {{ backgroundSize: '100% 100%', duration: 1.2, ease: 'power2.out' }}, 0.55);
      }} else {{
        tl.fromTo(hEl, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.55, ease: 'power2.out' }}, 0.55 + i * 0.35);
      }}
    }}
  }} else if (STAGE_TYPE === 'law_card') {{
    tl.fromTo('#law-title', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power4.out' }}, 0.18);
    tl.fromTo('#law-rule', {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power3.out' }}, 0.52);
    tl.fromTo('#law-move', {{ opacity: 0, x: 28, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.48, ease: 'back.out(1.25)' }}, 0.85);
  }} else if (STAGE_TYPE === 'chapter_lock_in') {{
    tl.fromTo('#bk-main', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power3.out' }}, 0.16);
    tl.fromTo('#bk-next-teaser', {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power3.out' }}, 0.65);
  }} else if (STAGE_TYPE === 'svg_trend_chart') {{
    const tcLine = document.getElementById('tc-line-path');
    if (tcLine && tcLine.getTotalLength) {{
      const len = tcLine.getTotalLength();
      tl.set(tcLine, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
      tl.to(tcLine, {{ strokeDashoffset: 0, duration: 1.4, ease: 'power2.out' }}, 0.25);
    }}
    document.querySelectorAll('.tc-bar').forEach((b, i) => {{
      tl.fromTo(b, {{ scaleY: 0 }}, {{ scaleY: 1, duration: 0.65, ease: 'power3.out' }}, 0.25 + i * 0.12);
    }});
  }} else if (STAGE_TYPE === 'end_card') {{
    tl.fromTo('#cta-pills', {{ opacity: 0, scale: 0.9, y: 16 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.45, ease: 'back.out(1.35)' }}, 0.35);
    tl.fromTo('#bk-next-teaser', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power3.out' }}, 0.72);
    tl.fromTo('#end-stamp', {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: 'power3.out' }}, Math.max(1.0, DUR - 1.1));
  }}

  // Word-synced dynamic captions (STRICT non-overlap across entire 1920x1080 video!)
  chunkEls.forEach(({{ box }}) => {{ tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, 0); }});
  chunkEls.forEach(({{ box, wEls, ch }}, ci) => {{
    const prevEnd = ci > 0 ? Math.max(0.05, chunkEls[ci - 1].ch.end) : 0.0;
    const rawStart = Math.max(0.04, ch.start - 0.02);
    const cStart = ci > 0 ? Math.max(rawStart, prevEnd + 0.02) : rawStart;
    const nextRawStart = CHUNKS[ci + 1] ? Math.max(0.04, CHUNKS[ci + 1].start - 0.02) : DUR;
    const cEnd = Math.min(DUR - 0.02, Math.min(nextRawStart - 0.02, Math.max(cStart + 0.20, ch.end + 0.12)));
    if (cEnd <= cStart + 0.05) return;
    if (ci > 0) tl.set(chunkEls[ci - 1].box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cStart);
    tl.set(box, {{ display: 'flex', autoAlpha: 1, opacity: 1 }}, cStart);
    tl.fromTo(box, {{ y: 8, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.08, ease: 'power2.out', immediateRender: false }}, cStart);
    ch.words.forEach((w, wi) => {{
      const ws = Math.max(cStart, Math.min(cEnd - 0.05, w.start));
      const we = Math.max(ws + 0.04, Math.min(cEnd - 0.01, w.end));
      tl.set(wEls[wi], {{ className: 'cap-word active' }}, ws);
      tl.fromTo(wEls[wi], {{ scale: 1.0 }}, {{ scale: 1.06, duration: 0.07, ease: 'power2.out', immediateRender: false }}, ws);
      tl.to(wEls[wi], {{ scale: 1.0, duration: 0.08, ease: 'power2.inOut' }}, Math.max(ws + 0.05, we - 0.04));
      tl.set(wEls[wi], {{ className: 'cap-word' }}, we);
    }});
    const fadeOutDur = Math.min(0.07, Math.max(0.03, (cEnd - cStart) * 0.16));
    tl.to(box, {{ opacity: 0, duration: fadeOutDur, ease: 'power2.in' }}, cEnd - fadeOutDur);
    tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cEnd);
  }});

  window.__timelines['{comp_id}'] = tl;
  (async () => {{
    if (document.fonts && document.fonts.load) {{
      try {{
        await Promise.race([
          Promise.all([
            document.fonts.ready,
            document.fonts.load('700 40px NewsreaderHF'),
            document.fonts.load('700 40px FrauncesHF'),
            document.fonts.load('italic 700 40px FrauncesHF'),
            document.fonts.load('700 40px SpaceGroteskHF'),
            document.fonts.load('700 40px SourceSerif4HF'),
            document.fonts.load('700 24px JetBrainsMonoHF'),
            document.fonts.load('400 32px TiroDevHF'),
          ]),
          new Promise((r) => setTimeout(r, 2500)),
        ]);
      }} catch (e) {{}}
    }}
    window.__engine1Ready = true;
  }})();
}})();
</script>
</body>
</html>
"""
    (project_dir / "index.html").write_text(page_html, encoding="utf-8")
    return project_dir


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
    voice_path: Path | None = None,
    is_closing: bool = False,
    content_kind: str = "reel",
    book_meta: dict[str, Any] | None = None,
) -> Path:
    if str(content_kind).lower() == "book_chapter":
        return _prepare_book_landscape_composition_dir(
            project_dir,
            scene=scene,
            scene_index=scene_index,
            total_scenes=total_scenes,
            duration=duration,
            theme=theme,
            brand=brand,
            timings=timings,
            bg_path=bg_path,
            is_video_bg=is_video_bg,
            cap_meta=cap_meta,
            is_closing=is_closing,
            book_meta=book_meta or {},
        )
    project_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = project_dir / "assets"
    fonts_dir = assets_dir / "fonts"
    vendor_dir = assets_dir / "vendor"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    vendor_dir.mkdir(parents=True, exist_ok=True)

    src_fonts = REPO_ROOT / "assets" / "fonts"
    for fname in (
        "Inter-Regular.ttf", "DMSans.ttf", "Oswald.ttf", "PlayfairDisplay.ttf",
        "Newsreader.ttf", "Newsreader-Italic.ttf", "JetBrainsMono.ttf",
        "SpaceGrotesk.ttf", "Fraunces.ttf", "Fraunces-Italic.ttf",
        "SourceSerif4.ttf", "SourceSerif4-Italic.ttf",
        "TiroDevanagariHindi.ttf", "TiroDevanagariHindi-Italic.ttf",
    ):
        fp = src_fonts / fname
        if fp.exists():
            shutil.copy2(fp, fonts_dir / fname)

    gsap_src = locate_gsap_js()
    if not gsap_src:
        raise RuntimeError("Local gsap.min.js not found. Place gsap.min.js in assets/vendor/ or run npm install.")
    shutil.copy2(gsap_src, vendor_dir / "gsap.min.js")

    bg_html = ""
    if bg_path and bg_path.exists():
        ext = bg_path.suffix.lower() or (".mp4" if is_video_bg else ".jpg")
        shutil.copy2(bg_path, assets_dir / f"bg{ext}")
        if is_video_bg:
            bg_html = (
                f'<video id="bg-video" class="clip" muted playsinline preload="auto" '
                f'data-start="0" data-duration="{duration:.2f}" src="assets/bg{ext}"></video>'
            )
        else:
            bg_html = f'<img id="bg-photo" class="bg-media-img" src="assets/bg{ext}" alt="" />'

    cutout_rel = ""
    if cap_meta and cap_meta.get("mode") not in ("editorial_quote_card", "web_quote_card", "editorial_fallback"):
        if cap_meta.get("image_path") and Path(cap_meta["image_path"]).exists():
            shutil.copy2(cap_meta["image_path"], assets_dir / "cutout.png")
            cutout_rel = "assets/cutout.png"

    explainer_html, explainer_type = _render_explainer_html(scene.get("explainer"), theme)
    cutout_html, hl_lines_count = _build_cutout_html(cutout_rel, cap_meta, scene, theme) if cap_meta else ("", 0)
    kinetic_html = _build_kinetic_html(scene, is_closing, brand, theme)

    has_cutout = bool(cutout_html)
    has_explainer = bool(explainer_html)

    niche_labels = {
        "automation_edge": "SYS // CASE FILE",
        "capital_code": "DOSSIER // FOLLOW THE CAPITAL",
        "hidden_library": "ARCHIVE // CHAPTER & LAW",
    }
    pillar_tags = {1: "SYS // CASE FILE", 2: "DOSSIER // FOLLOW THE CAPITAL", 3: "ARCHIVE // CHAPTER & LAW"}
    scene_niche = str(scene.get("niche") or "").strip().lower()
    chrome_style = str(theme.get("chrome_style") or (
        "terminal_cyan" if scene_niche == "automation_edge"
        else ("archival_noir" if scene_niche == "hidden_library" else "dossier_gold")
    ))
    card_radius = str(theme.get("border_radius") or ("6px" if chrome_style == "terminal_cyan" else "10px"))
    fmt_archetype = str(scene.get("format_archetype") or "").strip().lower()
    fmt_tag = fmt_archetype.replace("_", " ").upper() if fmt_archetype else ""
    base_header = str(theme.get("header_tag") or niche_labels.get(scene_niche) or pillar_tags.get(int(scene.get("pillar_id") or 1), "VERIFIED RECORD"))
    if cap_meta:
        raw_pub = str(cap_meta.get("publisher") or "SOURCE").strip()
        raw_pub_clean = re.sub(r"\s*\([^)]*\)\s*$", "", raw_pub).strip() or raw_pub
        pub = raw_pub_clean.upper()[:22]
        pub_date = str(cap_meta.get("published_date") or "Date unverified").upper()
        eyebrow_left = f"{pub} &middot; {pub_date}"
    else:
        eyebrow_left = f"{base_header}{(' &middot; ' + _esc(fmt_tag)) if (fmt_tag and scene_index == 1) else ''}"

    # Shot framing variety across consecutive beats (kills sterile "slide-deck" look!)
    if is_closing or scene_index == total_scenes:
        shot_framing = "comment_endcard"
    elif scene_index == 1:
        shot_framing = "kinetic_fullbleed"
    elif cap_meta and scene_index == 2:
        shot_framing = "archival_zoom"
    elif explainer_type == "law_card":
        shot_framing = "law_panel"
    elif explainer_type in ("flowchart", "comparison_bars", "stakeholder_map", "case_timeline", "analogy_card", "money_trail", "then_vs_now", "what_they_say_vs_mean", "myth_flip", "playbook_steps", "svg_trend_chart", "trend_chart"):
        shot_framing = f"format_{explainer_type}"
    elif str(scene.get("metric_badge") or "").strip() and any(ch.isdigit() for ch in str(scene.get("metric_badge"))):
        shot_framing = "bold_stat"
    else:
        shot_framing = "kinetic_fullbleed"

    # Strictly spoken_display time-synced captions (never on_screen_text!)
    chunks = build_caption_chunks(timings, max_words=4, max_chunk_sec=CAPTION_MAX_CHUNK_SEC)

    # Top sleek 5-step progress indicator (Y=214..252, X=65..888)
    segs_html = []
    for i in range(1, total_scenes + 1):
        cls = "p-seg p-done" if i < scene_index else ("p-seg p-active" if i == scene_index else "p-seg")
        fill_id = f' id="p-fill-active"' if i == scene_index else ""
        segs_html.append(f'<div class="{cls}"><div class="p-seg-fill"{fill_id}></div></div>')

    motes_html = []
    for i in range(12):
        lx = (i * 97 + scene_index * 59) % 960 + 60
        ly = (i * 167 + scene_index * 83) % 1760 + 80
        sz = 4 + (i % 4) * 3
        motes_html.append(f'<div class="depth-mote" id="mote-{i}" style="left:{lx}px; top:{ly}px; width:{sz}px; height:{sz}px;"></div>')

    # Pacing rhythm: pattern interrupt every ~2.5-3.2s
    show_kinetic_first = (not has_cutout and not has_explainer) or (duration >= 5.8 and not is_closing)
    cutout_start = 2.45 if (has_cutout and show_kinetic_first) else 0.18
    explainer_start = (
        max(cutout_start + 2.6, duration * 0.50) if (has_cutout and has_explainer)
        else (2.25 if (has_explainer and show_kinetic_first and duration >= 5.6) else 0.18)
    )

    comp_id = f"scene-{scene_index}"
    tex_css = _theme_texture_css(theme["texture"])
    accent_color = theme["risk_accent"] if scene.get("tone_accent") == "crimson" else theme["accent"]

    caption_shadow = (
        f"0 1px 0 {theme['caption_stroke']}, 0 2px 10px {theme['caption_halo']}, 0 0 18px {theme['caption_halo']}"
        if theme["is_light"]
        else f"0 3px 14px {theme['caption_stroke']}, 0 0 22px {theme['caption_halo']}"
    )
    card_shadow = (
        f"0 4px 10px rgba(32, 22, 12, 0.14), 0 18px 38px {theme['shadow_color']}, 0 42px 72px rgba(26, 18, 10, 0.18), 0 1px 0 rgba(255,255,255,0.72) inset"
        if theme["is_light"]
        else f"0 6px 14px rgba(0, 0, 0, 0.34), 0 22px 48px {theme['shadow_color']}, 0 44px 82px rgba(0, 0, 0, 0.42), 0 1px 0 rgba(255,255,255,0.08) inset"
    )
    font_display = theme.get("font_display") or "'FrauncesHF', 'PlayfairHF', 'TiroDevHF', serif"
    font_body = theme.get("font_body") or "'DMSansHF', 'InterHF', 'TiroDevHF', sans-serif"
    font_mono = theme.get("font_mono") or "'JetBrainsMonoHF', monospace"
    mix_mode = "multiply" if theme["is_light"] else "screen"
    grain_svg = "data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.88' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E"

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080, initial-scale=1" />
<title>{_esc(comp_id)}</title>
<script src="assets/vendor/gsap.min.js"></script>
<style>
  @font-face {{ font-family: 'InterHF'; src: url('assets/fonts/Inter-Regular.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'DMSansHF'; src: url('assets/fonts/DMSans.ttf') format('truetype'); font-weight: 100 900; }}
  @font-face {{ font-family: 'OswaldHF'; src: url('assets/fonts/Oswald.ttf') format('truetype'); font-weight: 200 700; }}
  @font-face {{ font-family: 'PlayfairHF'; src: url('assets/fonts/PlayfairDisplay.ttf') format('truetype'); font-weight: 400 900; }}
  @font-face {{ font-family: 'NewsreaderHF'; src: url('assets/fonts/Newsreader.ttf') format('truetype'); font-weight: 200 800; font-style: normal; }}
  @font-face {{ font-family: 'NewsreaderHF'; src: url('assets/fonts/Newsreader-Italic.ttf') format('truetype'); font-weight: 200 800; font-style: italic; }}
  @font-face {{ font-family: 'SpaceGroteskHF'; src: url('assets/fonts/SpaceGrotesk.ttf') format('truetype'); font-weight: 300 700; }}
  @font-face {{ font-family: 'FrauncesHF'; src: url('assets/fonts/Fraunces.ttf') format('truetype'); font-weight: 100 900; font-style: normal; }}
  @font-face {{ font-family: 'FrauncesHF'; src: url('assets/fonts/Fraunces-Italic.ttf') format('truetype'); font-weight: 100 900; font-style: italic; }}
  @font-face {{ font-family: 'SourceSerif4HF'; src: url('assets/fonts/SourceSerif4.ttf') format('truetype'); font-weight: 200 900; font-style: normal; }}
  @font-face {{ font-family: 'SourceSerif4HF'; src: url('assets/fonts/SourceSerif4-Italic.ttf') format('truetype'); font-weight: 200 900; font-style: italic; }}
  @font-face {{ font-family: 'JetBrainsMonoHF'; src: url('assets/fonts/JetBrainsMono.ttf') format('truetype'); font-weight: 100 800; }}
  @font-face {{ font-family: 'TiroDevHF'; src: url('assets/fonts/TiroDevanagariHindi.ttf') format('truetype'); font-weight: 400; font-style: normal; }}
  @font-face {{ font-family: 'TiroDevHF'; src: url('assets/fonts/TiroDevanagariHindi-Italic.ttf') format('truetype'); font-weight: 400; font-style: italic; }}

  :root {{
    --font-display: {font_display};
    --font-body: {font_body};
    --font-mono: {font_mono};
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

  * {{ box-sizing: border-box; margin: 0; padding: 0; font-synthesis: none; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: var(--bg-start); font-optical-sizing: auto;
    font-family: var(--font-body); color: var(--ink);
  }}
  #root {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background: linear-gradient(155deg, var(--bg-start) 0%, var(--bg-end) 100%);
  }}

  /* Full-bleed motion + crisp radial edge-vignette (ZERO heavy foggy wash over B-roll!) */
  .bg-mover {{
    position: absolute; inset: -90px; width: 1260px; height: 2100px;
    overflow: hidden; z-index: 1; opacity: {0.42 if theme["is_light"] else 0.78};
    mix-blend-mode: normal;
  }}
  #bg-video, .bg-media-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .bg-tint {{
    position: absolute; inset: 0; z-index: 2; pointer-events: none;
    background: {"rgba(244,239,230,0.34)" if theme["is_light"] else "rgba(8,12,16,0.22)"};
  }}
  .texture-layer {{ position: absolute; inset: 0; z-index: 3; pointer-events: none; opacity: 0.24; {tex_css} }}
  .grain-layer {{
    position: absolute; inset: -60px; z-index: 4; pointer-events: none;
    opacity: {0.085 if (chrome_style == "archival_noir" or (chrome_style == "dossier_gold" and (bool(scene.get("is_historical")) or fmt_archetype == "then_vs_now" or str((cap_meta or {}).get("mode") or "") == "archival_scan"))) else 0.04};
    background-image: url("{grain_svg}"); background-size: 220px 220px;
    mix-blend-mode: {"multiply" if theme["is_light"] else "screen"};
  }}
  .archival-scan-card {{ width: 790px; height: 500px; background: #14100C; border: 2px solid var(--accent); }}
  .archival-img-wrap {{ position: absolute; inset: 0; overflow: hidden; }}
  .archival-kb-img {{ width: 100%; height: 100%; object-fit: cover; filter: sepia(0.24) contrast(1.06); transform-origin: center center; }}
  .archival-grain-overlay {{ position: absolute; inset: 0; z-index: 2; pointer-events: none; opacity: 0.14; background-image: repeating-linear-gradient(0deg, rgba(245,239,226,0.05) 0px, rgba(245,239,226,0.05) 1px, transparent 1px, transparent 3px); }}
  .archival-hl-band {{ position: absolute; left: 20px; right: 20px; bottom: 48px; z-index: 4; background: rgba(14,10,8,0.82); padding: 10px 14px; border-radius: 6px; border-left: 3px solid var(--accent); font-family: 'SourceSerif4HF', serif; font-size: 22px; color: #F5EFE2; }}
  .exp-trend-chart .tc-svg {{ width: 100%; max-height: 310px; margin-top: 8px; overflow: visible; }}
  .tc-delta {{ font-family: var(--font-mono); font-size: 18px; font-weight: 800; color: var(--accent); }}
  .vignette-layer {{
    position: absolute; inset: 0; z-index: 4; pointer-events: none;
    background: {"radial-gradient(ellipse 78% 76% at 50% 46%, rgba(244,239,230,0.08) 0%, rgba(42,30,18,0.28) 100%)" if theme["is_light"] else "radial-gradient(ellipse 74% 72% at 50% 44%, rgba(0,0,0,0.20) 0%, rgba(0,0,0,0.32) 58%, rgba(0,0,0,0.62) 100%)"};
  }}
  .lower-wash {{
    position: absolute; left: 0; right: 0; top: 1060px; bottom: 0;
    z-index: 5; pointer-events: none;
    background: linear-gradient(to bottom, transparent 0%, rgba(0,0,0,0.30) 48%, rgba(0,0,0,0.58) 100%);
    opacity: {0.16 if theme["is_light"] else 0.72};
  }}
  .depth-mote {{
    position: absolute; border-radius: 999px; background: var(--accent);
    opacity: 0.22; z-index: 6; pointer-events: none;
  }}

  /* Top 5/6-step progress indicator Y=216..252, X=65..888 */
  .top-arc-bar {{
    position: absolute; top: 218px; left: 65px; width: 823px; height: 32px;
    display: flex; align-items: center; gap: 12px; z-index: 30;
  }}
  .arc-tag {{
    font-family: var(--font-mono); font-size: 19px; font-weight: 700;
    font-variant-numeric: tabular-nums; letter-spacing: 0.6px;
    color: var(--accent); width: 66px; flex-shrink: 0;
  }}
  .arc-segs {{ flex: 1; display: grid; grid-template-columns: repeat({total_scenes}, 1fr); gap: {5 if total_scenes >= 9 else 8}px; }}
  .p-seg {{ height: 7px; border-radius: 999px; background: var(--border); overflow: hidden; }}
  .p-seg-fill {{ height: 100%; width: 0%; background: var(--accent); border-radius: 999px; }}
  .p-done .p-seg-fill {{ width: 100%; background: var(--accent-2); }}
  .p-active .p-seg-fill {{ width: 0%; background: var(--accent); }}

  /* Clean safe-band micro-strip + watermark Y=260..304, X=65..888 */
  .top-strip {{
    position: absolute; top: 260px; left: 65px; width: 823px; height: 42px;
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--border); z-index: 26;
  }}
  .ts-left {{ display: flex; align-items: center; gap: 10px; max-width: 620px; }}
  .ts-dot {{ width: 8px; height: 8px; border-radius: 999px; background: var(--accent); flex-shrink: 0; }}
  .ts-label {{
    font-family: var(--font-mono); font-size: 16px; font-weight: 700;
    font-variant-numeric: tabular-nums; letter-spacing: 1.1px; color: var(--ink-muted);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .brand-watermark {{
    font-family: var(--font-mono); font-size: 16px; font-weight: 700;
    letter-spacing: 0.9px; color: var(--ink); opacity: {brand["watermark_opacity"]};
    white-space: nowrap;
  }}

  /* Primary Visual Stage ~Y=318..1080, X=65..888 (taller hero presence!) */
  .stage {{ position: absolute; top: 318px; left: 65px; width: 823px; height: 762px; z-index: 20; }}
  .stage-layer {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }}
  .closing-wrap {{ padding-top: 230px; }}

  /* Kinetic beats */
  .kinetic-wrap {{
    width: 100%; padding: 20px 14px; text-align: center;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; position: relative;
  }}
  .k-kicker {{ font-family: 'InterHF', sans-serif; font-size: 22px; font-weight: 800; letter-spacing: 4px; color: var(--accent); text-transform: uppercase; }}
  .k-headline {{
    font-family: var(--font-display); font-size: 76px; font-weight: 700; line-height: 1.06;
    letter-spacing: -0.032em; color: var(--ink); max-width: 790px; text-wrap: balance;
  }}
  .k-headline .accent-word {{
    color: var(--accent); font-style: italic; font-weight: 700;
    text-decoration: underline; text-decoration-thickness: 6px;
    text-underline-offset: 8px; text-decoration-color: var(--accent-2);
  }}
  .k-big-num {{
    font-family: var(--font-display); font-size: 164px; font-weight: 800; line-height: 0.94;
    letter-spacing: -0.04em; font-variant-numeric: tabular-nums; color: var(--accent);
  }}
  .metric-halo {{
    position: absolute; width: 520px; height: 320px; border-radius: 50%;
    background: radial-gradient(circle, {accent_color}30 0%, transparent 68%); z-index: -1;
  }}
  .k-sub {{ font-family: 'InterHF', sans-serif; font-size: 30px; font-weight: 800; letter-spacing: 2.8px; color: var(--ink); }}
  .k-rule {{ width: 110px; height: 6px; background: var(--accent); border-radius: 3px; }}
  .k-question {{
    font-family: 'PlayfairHF', serif; font-size: 56px; font-weight: 700; line-height: 1.18;
    color: var(--ink); max-width: 780px; text-wrap: balance;
  }}
  .cta-pills {{ display: flex; align-items: center; justify-content: center; gap: 22px; margin-top: 12px; }}
  .cta-pill {{
    padding: 16px 36px; border-radius: 14px; font-family: 'OswaldHF', sans-serif;
    font-size: 46px; font-weight: 700; letter-spacing: 2px;
    border: 3px solid var(--accent); background: var(--surface-glass); color: var(--ink);
    box-shadow: {card_shadow};
  }}
  .cta-a {{ background: var(--accent); color: {"#FFFFFF" if theme["is_light"] else "#0B1410"}; }}
  .cta-or {{ font-family: 'InterHF', sans-serif; font-size: 24px; font-weight: 800; color: var(--ink-muted); letter-spacing: 2px; }}
  .k-sub-cta {{ font-family: 'InterHF', sans-serif; font-size: 21px; font-weight: 700; color: var(--accent-2); letter-spacing: 2px; text-transform: uppercase; }}
  .end-stamp {{ margin-top: 28px; display: flex; flex-direction: column; align-items: center; gap: 10px; opacity: 0; }}
  .es-line {{ width: 64px; height: 2px; background: var(--accent); }}
  .es-name {{ font-family: var(--font-mono); font-size: 20px; font-weight: 700; letter-spacing: 1.8px; color: var(--ink); }}
  .es-handle {{ color: var(--accent); text-transform: none; letter-spacing: 0.4px; }}

  /* High-Contrast Off-White/Ivory Tactile Press Clipping / Browser Cutout (9:16, >=38px!) */
  .zq-stage {{ width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }}
  .zq-card {{
    width: 812px; background: linear-gradient(160deg, #FCFBF7 0%, #F3EDE0 100%);
    color: #1A1A1A; border: 1px solid rgba(28, 25, 23, 0.18); border-radius: 14px;
    padding: 0 0 34px; box-shadow: 0 24px 54px rgba(0, 0, 0, 0.54), 0 6px 18px rgba(0, 0, 0, 0.30);
    position: relative; overflow: visible; transform: rotate(-1.2deg);
  }}
  .zq-clip {{
    position: absolute; top: -12px; left: 50%; transform: translateX(-50%) rotate(1.6deg);
    width: 118px; height: 22px; border-radius: 3px;
    background: rgba(212, 175, 55, 0.58);
    border: 1px solid rgba(28, 25, 23, 0.22); z-index: 6;
  }}
  .zq-browser-bar {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 24px; background: #EAE3D2; border-bottom: 1px solid rgba(28, 25, 23, 0.14);
    border-radius: 13px 13px 0 0;
  }}
  .zq-dots {{ display: flex; gap: 7px; }}
  .zq-dots span {{ width: 11px; height: 11px; border-radius: 999px; background: rgba(28, 25, 23, 0.24); display: inline-block; }}
  .zq-dots span:first-child {{ background: #D9534F; }}
  .zq-dots span:nth-child(2) {{ background: #E6A23C; }}
  .zq-dots span:last-child {{ background: #3C9A5F; }}
  .zq-url {{ flex: 1; font-family: var(--font-mono); font-size: 14px; font-weight: 700; color: #3D3832; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; }}
  .zq-accent-bar {{ height: 6px; width: 100%; background: linear-gradient(90deg, var(--accent), #1C1917); }}
  .zq-masthead {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 20px 38px 14px; margin-bottom: 16px; border-bottom: 2px solid #1C1917;
  }}
  .zq-pub {{ font-family: var(--font-mono); font-size: 18px; font-weight: 800; letter-spacing: 0.6px; color: #1C1917; display: flex; align-items: center; gap: 10px; }}
  .zq-kind {{ padding: 4px 10px; border-radius: 4px; background: #1C1917; color: #FAF7F0; font-size: 13px; font-weight: 800; letter-spacing: 1.2px; }}
  .zq-date {{ font-family: var(--font-mono); font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums; color: #4B453E; letter-spacing: 0.4px; }}
  .zq-verified-tag {{
    display: inline-block; padding: 4px 10px; border-radius: 4px;
    border: 1.5px solid #1C1917; color: #1C1917;
    font-family: var(--font-mono); font-size: 12px; font-weight: 800; letter-spacing: 1.4px;
  }}
  .zq-quote {{
    font-family: 'SourceSerif4HF', 'FrauncesHF', 'PlayfairHF', 'TiroDevHF', serif;
    font-size: 40px; font-weight: 600; line-height: 1.32; padding: 0 38px;
    letter-spacing: -0.02em; color: #1A1A1A; text-wrap: pretty;
  }}
  .zq-hl {{
    background: linear-gradient(to right, rgba(253, 224, 71, 0.62), rgba(253, 224, 71, 0.62)) no-repeat left center / 0% 100%;
    color: #111111; padding: 3px 8px; margin: 0 -2px;
    border-bottom: 4px solid #CA8A04; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
  .zq-hl-blue {{
    background: linear-gradient(to right, rgba(56, 189, 248, 0.42), rgba(56, 189, 248, 0.42)) no-repeat left center / 0% 100%;
    border-bottom-color: #0284C7;
  }}
  .zq-hl-crimson {{
    background: linear-gradient(to right, rgba(153, 27, 27, 0.28), rgba(153, 27, 27, 0.28)) no-repeat left center / 0% 100%;
    border-bottom-color: #991B1B;
  }}
  .zq-badge {{
    margin: 24px 38px 0; display: inline-flex; align-items: baseline; gap: 14px;
    padding: 12px 22px; border-radius: 10px; background: #141413;
    border: 2px solid var(--accent);
  }}
  .zq-fig {{ font-family: var(--font-display); font-size: 48px; font-weight: 800; font-variant-numeric: tabular-nums; color: var(--accent); line-height: 1; }}
  .zq-lbl {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; letter-spacing: 1.2px; color: #EAE4D8; text-transform: uppercase; }}

  /* Real PDF / tight cutout */
  .cutout-stage {{ position: relative; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }}
  .cutout-card {{
    position: relative; border-radius: 14px; overflow: hidden; background: #FFF;
    border: 2.5px solid var(--border-strong); box-shadow: {card_shadow};
  }}
  .cutout-tape {{ position: absolute; top: -1px; left: 50%; transform: translateX(-50%); width: 120px; height: 10px; background: var(--accent); opacity: 0.8; z-index: 6; }}
  .cutout-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: fill; }}
  .cutout-dim {{ position: absolute; inset: 0; background: {"rgba(20,14,10,0.06)" if theme["is_light"] else "rgba(6,9,15,0.30)"}; opacity: 0; z-index: 2; }}
  .hl-layer {{ position: absolute; inset: 0; z-index: 3; pointer-events: none; }}
  .hl-sweep {{ position: absolute; background: var(--hl-fill); border-radius: 6px; padding: 0 6px; margin-left: -6px; box-sizing: content-box; transform-origin: left center; }}
  .hl-underline {{ position: absolute; left: 0; right: 0; bottom: -2px; height: 4px; background: var(--hl-bar); }}
  .ring-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 4; pointer-events: none; }}
  .cutout-stamp {{
    position: absolute; left: 0; right: 0; bottom: 0; padding: 8px 16px;
    background: rgba(12,16,20,0.88); color: #F4EFE6;
    font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 700; letter-spacing: 1.4px; z-index: 5;
  }}
  .proof-badge {{
    position: absolute; top: 18px; right: 4px; background: var(--surface);
    border: 2.5px solid var(--accent); border-left: 8px solid var(--accent);
    border-radius: 12px; padding: 10px 20px; box-shadow: {card_shadow}; z-index: 12;
  }}
  .pb-val {{ font-family: 'OswaldHF', sans-serif; font-size: 44px; font-weight: 700; line-height: 1; color: var(--accent); }}
  .pb-lbl {{ margin-top: 4px; font-family: 'InterHF', sans-serif; font-size: 15px; font-weight: 800; letter-spacing: 1.4px; color: var(--ink-muted); text-transform: uppercase; }}

  /* Shared Explainer Card (strictly fits 823x716!) */
  .exp-card {{
    width: 816px; background: var(--surface); border: 1.5px solid var(--border-strong);
    border-radius: {card_radius}; padding: 28px 30px; box-shadow: {card_shadow}; position: relative;
  }}
  /* v6.0 3-Niche Identity Chrome Differentiators */
  .chrome-terminal_cyan .exp-card {{ border-left: 4px solid #00E5FF; box-shadow: 0 0 28px rgba(0,229,255,0.14), {card_shadow}; }}
  .chrome-terminal_cyan .p-seg {{ border-radius: 2px; height: 6px; }}
  .chrome-terminal_cyan .top-strip {{ border-bottom-color: rgba(0,229,255,0.40); }}
  .chrome-terminal_cyan .fc-node {{ border-radius: 4px; box-shadow: 0 0 22px rgba(0,229,255,0.22), {card_shadow}; }}
  .chrome-dossier_gold .exp-card {{ border-top: 4px solid #EAB308; }}
  .chrome-dossier_gold .top-strip {{ border-bottom-color: rgba(234,179,8,0.42); }}
  .chrome-archival_noir .exp-card {{ border: 2px solid #C8A252; outline: 1px solid rgba(153,27,27,0.55); outline-offset: -8px; }}
  .chrome-archival_noir .top-strip {{ border-bottom-color: rgba(200,162,82,0.42); }}

  /* v6.0 Format Layout 1: Money-Trail Node Map */
  .mt-list {{ display: flex; flex-direction: column; align-items: stretch; gap: 0; }}
  .mt-node {{ display: flex; align-items: center; gap: 16px; padding: 14px 18px; border-radius: {card_radius}; background: var(--surface-glass); border: 1.5px solid var(--border); }}
  .mt-origin {{ border-left: 5px solid var(--accent-2); }}
  .mt-profit {{ border: 2px solid var(--accent); background: rgba(234,179,8,0.10); }}
  .mt-idx {{ font-family: var(--font-mono); font-size: 28px; font-weight: 800; color: var(--accent); width: 46px; flex-shrink: 0; }}
  .mt-role {{ font-family: var(--font-mono); font-size: 13px; font-weight: 800; letter-spacing: 1.8px; color: var(--ink-muted); }}
  .mt-actor {{ font-family: var(--font-body); font-size: 25px; font-weight: 800; color: var(--ink); line-height: 1.18; }}
  .mt-note {{ font-family: var(--font-body); font-size: 17px; color: var(--ink-muted); margin-top: 2px; }}
  .mt-connector {{ display: flex; justify-content: center; height: 28px; }}

  /* v6.0 Format Layout 2: Then vs. Now Split Comparison */
  .tvn-delta {{ padding: 6px 14px; border-radius: 6px; border: 2px solid var(--accent); color: var(--accent); font-family: var(--font-mono); font-size: 18px; font-weight: 800; }}
  .tvn-grid {{ display: grid; grid-template-columns: 1fr 42px 1fr; gap: 10px; align-items: stretch; }}
  .tvn-col {{ padding: 22px 20px; border-radius: {card_radius}; border: 1.5px solid var(--border); background: var(--surface-glass); display: flex; flex-direction: column; gap: 14px; min-height: 290px; }}
  .tvn-then {{ border-top: 5px solid var(--ink-muted); opacity: 0.92; }}
  .tvn-now {{ border-top: 5px solid var(--accent); border-color: var(--border-strong); }}
  .tvn-badge {{ align-self: flex-start; padding: 5px 11px; border-radius: 4px; background: rgba(255,255,255,0.08); font-family: var(--font-mono); font-size: 14px; font-weight: 800; letter-spacing: 1.4px; color: var(--ink-muted); }}
  .tvn-badge-now {{ background: var(--accent); color: #090B0E; }}
  .tvn-txt {{ font-family: var(--font-body); font-size: 27px; font-weight: 700; line-height: 1.28; color: var(--ink); }}
  .tvn-src {{ margin-top: auto; font-family: var(--font-mono); font-size: 14px; color: var(--ink-muted); border-top: 1px solid var(--border); padding-top: 10px; }}
  .tvn-divider {{ display: flex; align-items: center; justify-content: center; font-family: var(--font-mono); font-size: 32px; font-weight: 800; color: var(--accent); }}

  /* v6.0 Format Layout 3: 50/50 What They Say vs. What Data Means */
  .wt-stack {{ display: flex; flex-direction: column; gap: 0; border: 1.5px solid var(--border-strong); border-radius: {card_radius}; overflow: hidden; }}
  .wt-half {{ padding: 26px 26px; display: flex; flex-direction: column; gap: 10px; }}
  .wt-say {{ background: rgba(255,255,255,0.04); }}
  .wt-mean {{ background: rgba(234,179,8,0.10); border-top: 2px solid var(--accent); }}
  .chrome-terminal_cyan .wt-mean {{ background: rgba(0,229,255,0.10); }}
  .chrome-archival_noir .wt-mean {{ background: rgba(153,27,27,0.16); }}
  .wt-lbl {{ font-family: var(--font-mono); font-size: 15px; font-weight: 800; letter-spacing: 2px; color: var(--ink-muted); }}
  .wt-lbl-mean {{ color: var(--accent); }}
  .wt-quote {{ font-family: var(--font-display); font-size: 34px; font-style: italic; font-weight: 600; color: var(--ink-muted); line-height: 1.25; }}
  .wt-txt {{ font-family: var(--font-body); font-size: 32px; font-weight: 800; color: var(--ink); line-height: 1.25; }}
  .wt-wipe-bar {{ background: var(--accent); color: #090B0E; font-family: var(--font-mono); font-size: 13px; font-weight: 800; letter-spacing: 2.2px; padding: 6px 20px; text-align: center; transform-origin: left center; }}

  /* v6.0 Format Layout 4: Myth -> Verified Record Flip */
  .mf-box {{ position: relative; padding: 24px 26px; border-radius: {card_radius}; display: flex; flex-direction: column; gap: 10px; }}
  .mf-myth {{ background: rgba(239,68,68,0.10); border: 1.5px solid var(--risk); }}
  .mf-record {{ background: var(--surface-glass); border: 2px solid var(--accent); }}
  .mf-tag {{ align-self: flex-start; padding: 4px 10px; border-radius: 4px; font-family: var(--font-mono); font-size: 13px; font-weight: 800; letter-spacing: 1.8px; }}
  .mf-tag-myth {{ background: var(--risk); color: #FFF; }}
  .mf-tag-rec {{ background: var(--accent); color: #090B0E; }}
  .mf-txt {{ font-family: var(--font-body); font-size: 30px; font-weight: 800; color: var(--ink); line-height: 1.26; }}
  .mf-strike {{ color: var(--ink-muted); text-decoration: line-through; text-decoration-color: var(--risk); text-decoration-thickness: 4px; }}
  .mf-arrow {{ text-align: center; font-family: var(--font-mono); font-size: 15px; font-weight: 800; letter-spacing: 2px; color: var(--accent); padding: 12px 0; }}
  .mf-src {{ margin-top: 4px; font-family: var(--font-mono); font-size: 14px; color: var(--accent-2); }}

  /* v6.0 Format Layout 5: Villain's Playbook Steps */
  .pb-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .pb-step {{ display: flex; align-items: flex-start; gap: 16px; padding: 16px 18px; border-radius: {card_radius}; background: var(--surface-glass); border: 1.5px solid var(--border); }}
  .pb-lever {{ border: 2px solid var(--accent); background: rgba(56,189,248,0.10); }}
  .chrome-dossier_gold .pb-lever {{ background: rgba(234,179,8,0.12); }}
  .chrome-archival_noir .pb-lever {{ background: rgba(200,162,82,0.14); }}
  .pb-num {{ font-family: var(--font-mono); font-size: 30px; font-weight: 800; color: var(--accent); flex-shrink: 0; line-height: 1.05; }}
  .pb-lbl {{ font-family: var(--font-mono); font-size: 15px; font-weight: 800; letter-spacing: 1.6px; color: var(--accent-2); }}
  .pb-det {{ font-family: var(--font-body); font-size: 24px; font-weight: 700; color: var(--ink); line-height: 1.24; margin-top: 3px; }}
  .exp-header {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    border-bottom: 1.5px solid var(--border); padding-bottom: 14px; margin-bottom: 18px;
  }}
  .exp-tag {{
    padding: 6px 14px; border-radius: 6px; background: var(--accent);
    color: {"#FFFFFF" if theme["is_light"] else "#0D1117"};
    font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 800; letter-spacing: 1.6px;
  }}
  .exp-title {{ font-family: 'InterHF', sans-serif; font-size: 20px; font-weight: 800; color: var(--ink); text-align: right; }}
  .exp-big-title {{ font-family: 'PlayfairHF', serif; font-size: 38px; font-weight: 700; color: var(--ink); margin-bottom: 22px; line-height: 1.15; }}
  .sm-title {{ font-size: 34px; margin-bottom: 18px; }}
  .exp-foot {{ margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--border); font-family: 'InterHF', sans-serif; font-size: 18px; font-weight: 600; color: var(--ink-muted); }}

  /* Node-by-Node Flowchart (1 active focal card revealed per beat!) */
  .fc-pips {{ display: flex; gap: 8px; }}
  .fc-pip {{ width: 22px; height: 8px; border-radius: 999px; background: var(--border); }}
  .fc-viewport {{ position: relative; height: 390px; overflow: hidden; display: flex; align-items: center; justify-content: center; }}
  .fc-rail-track {{ position: relative; width: 100%; height: 100%; }}
  .fc-node {{
    position: absolute; inset: 34px 12px; display: flex; flex-direction: column; justify-content: center; gap: 18px;
    padding: 36px 34px; border-radius: 16px; background: var(--surface);
    border: 3px solid var(--accent); box-shadow: {card_shadow};
    opacity: 0; visibility: hidden;
  }}
  .fc-top-row {{ display: flex; align-items: center; gap: 16px; }}
  .fc-idx {{ font-family: 'OswaldHF', sans-serif; font-size: 56px; font-weight: 700; color: var(--accent); line-height: 1; }}
  .fc-lbl {{ font-family: 'InterHF', sans-serif; font-size: 24px; font-weight: 800; letter-spacing: 2.6px; color: var(--accent-2); text-transform: uppercase; }}
  .fc-state {{ margin-left: auto; width: 16px; height: 16px; border-radius: 999px; background: var(--accent); }}
  .fc-val {{ font-family: 'DMSansHF', sans-serif; font-size: 42px; font-weight: 800; color: var(--ink); line-height: 1.18; }}

  /* Comparison Bars */
  .cb-delta {{ padding: 6px 14px; border-radius: 999px; border: 2px solid var(--accent); color: var(--accent); font-family: 'OswaldHF', sans-serif; font-size: 26px; font-weight: 700; }}
  .cb-list {{ display: flex; flex-direction: column; gap: 26px; }}
  .cb-meta {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }}
  .cb-lbl {{ font-family: 'DMSansHF', sans-serif; font-size: 26px; font-weight: 700; color: var(--ink); }}
  .cb-num {{ font-family: 'OswaldHF', sans-serif; font-size: 46px; font-weight: 700; }}
  .cb-track {{ width: 100%; height: 42px; border-radius: 10px; background: var(--border); overflow: hidden; }}
  .cb-fill {{ height: 100%; border-radius: 10px; transform-origin: left center; }}

  /* Split Losers vs Winners / Analogy Card */
  .an-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .an-box {{ background: var(--surface); border: 2px solid var(--border); border-radius: 14px; padding: 24px 20px; }}
  .an-left {{ border-top: 6px solid var(--risk); }}
  .an-right {{ border-top: 6px solid var(--accent); border-color: var(--border-strong); }}
  .an-lbl {{ font-family: 'InterHF', sans-serif; font-size: 16px; font-weight: 800; letter-spacing: 1.6px; margin-bottom: 12px; }}
  .an-txt {{ font-family: 'DMSansHF', sans-serif; font-size: 28px; font-weight: 700; line-height: 1.28; color: var(--ink); }}
  .an-take {{ margin-top: 20px; padding: 14px 18px; border-left: 5px solid var(--accent); background: var(--surface); font-size: 23px; font-weight: 700; color: var(--ink); border-radius: 0 10px 10px 0; }}

  /* Stakeholder Map */
  .sm-wrap {{ position: relative; width: 756px; height: 410px; }}
  .sm-svg {{ position: absolute; inset: 0; width: 756px; height: 410px; z-index: 1; pointer-events: none; }}
  .sm-top {{ position: relative; z-index: 2; display: flex; justify-content: space-between; gap: 24px; }}
  .sm-bottom {{ position: relative; z-index: 2; display: flex; justify-content: center; margin-top: 48px; }}
  .sm-node {{ width: 356px; background: var(--surface); border: 2px solid var(--border); border-radius: 14px; padding: 18px 20px; }}
  .sm-gate {{ width: 430px; border-color: var(--accent-2); }}
  .sm-margin {{ border-color: var(--accent); }}
  .sm-cost {{ border-color: var(--risk); }}
  .sm-role {{ font-family: 'InterHF', sans-serif; font-size: 15px; font-weight: 800; letter-spacing: 1.6px; margin-bottom: 6px; }}
  .sm-actor {{ font-family: 'DMSansHF', sans-serif; font-size: 26px; font-weight: 800; color: var(--ink); line-height: 1.15; }}
  .sm-desc {{ margin-top: 6px; font-family: 'InterHF', sans-serif; font-size: 19px; font-weight: 500; color: var(--ink-muted); line-height: 1.25; }}

  /* Case Timeline */
  .tl-wrap {{ position: relative; display: flex; flex-direction: column; gap: 16px; padding-left: 8px; }}
  .tl-line-bg {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--border); border-radius: 2px; }}
  .tl-line-fill {{ position: absolute; left: 21px; top: 18px; bottom: 18px; width: 4px; background: var(--accent); border-radius: 2px; transform-origin: top center; }}
  .tl-item {{ display: flex; align-items: flex-start; gap: 20px; position: relative; }}
  .tl-rail-col {{ width: 30px; display: flex; justify-content: center; padding-top: 10px; z-index: 2; flex-shrink: 0; }}
  .tl-dot {{ width: 18px; height: 18px; border-radius: 999px; background: var(--accent-2); border: 3px solid var(--surface); }}
  .tl-recent .tl-dot {{ width: 22px; height: 22px; background: var(--accent); box-shadow: 0 0 0 6px {accent_color}30; }}
  .tl-body {{ flex: 1; padding: 12px 16px; border-radius: 10px; background: var(--surface); border: 1.5px solid var(--border); }}
  .tl-recent .tl-body {{ border-color: var(--border-strong); }}
  .tl-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }}
  .tl-date {{ font-family: 'OswaldHF', sans-serif; font-size: 24px; font-weight: 700; color: var(--ink); }}
  .tl-badge {{ font-family: 'InterHF', sans-serif; font-size: 14px; font-weight: 800; letter-spacing: 1.4px; color: var(--ink-muted); }}
  .tl-recent .tl-badge {{ color: var(--accent); }}
  .tl-lbl {{ font-family: 'DMSansHF', sans-serif; font-size: 23px; font-weight: 700; color: var(--ink); line-height: 1.22; }}
  .tl-src {{ margin-top: 4px; font-family: var(--font-mono); font-size: 15px; color: var(--ink-muted); }}

  /* Tactical Teaching Law Card + 24H MOVE stamp */
  .exp-law {{ border: 2.5px solid var(--accent); background: var(--surface); padding: 34px 36px 32px; overflow: hidden; }}
  .law-corner-tl {{ position: absolute; top: 10px; left: 10px; width: 22px; height: 22px; border-top: 3px solid var(--accent); border-left: 3px solid var(--accent); }}
  .law-corner-br {{ position: absolute; bottom: 10px; right: 10px; width: 22px; height: 22px; border-bottom: 3px solid var(--accent); border-right: 3px solid var(--accent); }}
  .law-save-tag {{ font-family: var(--font-mono); font-size: 15px; font-weight: 700; letter-spacing: 1.8px; color: var(--accent-2); }}
  .law-title {{ font-family: var(--font-display); font-size: 52px; font-weight: 800; font-style: italic; line-height: 1.08; letter-spacing: -0.028em; color: var(--ink); margin-top: 6px; text-wrap: balance; }}
  .law-divider {{ width: 96px; height: 5px; background: var(--accent); border-radius: 3px; margin: 20px 0 22px; transform-origin: left center; }}
  .law-rule {{ font-family: var(--font-body); font-size: 32px; font-weight: 700; line-height: 1.32; color: var(--ink); }}
  .law-move {{ margin-top: 26px; display: flex; align-items: center; gap: 16px; padding: 14px 18px; border-radius: 12px; background: var(--surface-glass); border: 2px solid var(--accent-2); }}
  .law-move-stamp {{ flex-shrink: 0; padding: 6px 12px; border-radius: 6px; background: var(--accent); color: {"#FFFFFF" if theme["is_light"] else "#0D1117"}; font-family: var(--font-mono); font-size: 15px; font-weight: 800; letter-spacing: 1.2px; }}
  .law-move-txt {{ font-family: var(--font-body); font-size: 22px; font-weight: 700; color: var(--ink); line-height: 1.24; }}

  /* Dynamic Roman-Hinglish Captions ~Y=1140..1320 (31% bottom clearance, reduces lower void!) */
  .caption-zone {{
    position: absolute; top: 1140px; left: 65px; width: 823px; height: 180px;
    z-index: 32; display: flex; align-items: center; justify-content: center; pointer-events: none;
  }}
  .cap-chunk {{
    position: absolute; inset: 0; display: none; flex-wrap: wrap; align-content: center;
    justify-content: center; gap: 8px 16px; text-align: center; opacity: 0;
  }}
  .cap-word {{
    display: inline-block; font-family: var(--font-body); font-size: 50px; font-weight: 800;
    font-variant-numeric: tabular-nums;
    line-height: 1.14; letter-spacing: -0.02em; color: var(--cap-ink);
    text-shadow: {caption_shadow}; transform-origin: center center; padding: 3px 8px; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
  .cap-word.active {{
    color: var(--cap-active);
    background: var(--hl-fill);
    padding: 3px 8px; border-radius: 5px;
    -webkit-box-decoration-break: clone; box-decoration-break: clone;
  }}
</style>
</head>
<body>
<div id="root" class="chrome-{chrome_style}" data-composition-id="{comp_id}" data-shot-framing="{shot_framing}" data-format="{_esc(fmt_archetype)}" data-start="0" data-duration="{duration:.2f}" data-width="1080" data-height="1920">
  <div class="bg-mover" id="bg-mover">{bg_html}</div>
  <div class="bg-tint"></div>
  <div class="texture-layer" id="tex-layer"></div>
  <div class="grain-layer" id="grain-layer"></div>
  <div class="vignette-layer"></div>
  <div class="lower-wash"></div>
  {"".join(motes_html)}

  <!-- Dynamic progress indicator Y=218..250 (supports 5-12 scenes cleanly) -->
  <div class="top-arc-bar" id="top-arc-bar">
    <div class="arc-tag">{scene_index:02d}/{total_scenes:02d}</div>
    <div class="arc-segs">{"".join(segs_html)}</div>
  </div>

  <!-- Safe-band source strip + @integrate.ais watermark Y=260..302 -->
  <div class="top-strip" id="top-strip">
    <div class="ts-left"><span class="ts-dot"></span><span class="ts-label">{eyebrow_left}</span></div>
    <div class="brand-watermark">{_esc(brand["handle"])}</div>
  </div>

  <!-- Primary Visual Stage Y=312..1028, X=65..888 -->
  <div class="stage" id="primary-stage">
    <div class="stage-layer" id="layer-kinetic">{kinetic_html if show_kinetic_first else ""}</div>
    <div class="stage-layer" id="layer-cutout">{cutout_html}</div>
    <div class="stage-layer" id="layer-explainer">{explainer_html}</div>
  </div>

  <!-- Word-Synced Dynamic Captions STRICTLY inside X=65..888, Y=1038..1242 -->
  <div class="caption-zone" id="caption-zone" data-track-kind="captions"></div>
</div>

<script>
(function() {{
  window.__timelines = window.__timelines || {{}};
  const DUR = {duration:.3f};
  const CHUNKS = {_js_json(chunks)};
  const HAS_CUTOUT = {str(has_cutout).lower()};
  const HAS_EXPLAINER = {str(has_explainer).lower()};
  const EXPLAINER_TYPE = {_js_json(explainer_type)};
  const CUTOUT_START = {cutout_start:.3f};
  const EXPLAINER_START = {explainer_start:.3f};
  const HL_COUNT = {hl_lines_count};
  const IS_CLOSING = {str(is_closing).lower()};
  const SCENE_DIR = {1 if scene_index % 2 == 1 else -1};
  const SHOW_KIN = {str(show_kinetic_first).lower()};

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

  // 1. Continuous smooth Ken Burns drift (1.00 -> 1.06) + subtle grain + parallax (ZERO static 1.0s windows!)
  tl.fromTo('#bg-mover',
    {{ scale: 1.00, x: SCENE_DIR * -22, y: -16 }},
    {{ scale: 1.07, x: SCENE_DIR * 24, y: 18, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#tex-layer',
    {{ backgroundPosition: '0px 0px' }},
    {{ backgroundPosition: (SCENE_DIR * 96) + 'px 128px', duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#grain-layer',
    {{ x: -12, y: -12 }},
    {{ x: 18, y: 24, duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#primary-stage',
    {{ scale: 0.992, y: 4 }},
    {{ scale: 1.022, y: -6, duration: DUR, ease: 'none' }}, 0);
  for (let i = 0; i < 12; i++) {{
    const el = document.getElementById('mote-' + i);
    if (!el) continue;
    tl.fromTo(el,
      {{ x: 0, y: 0, opacity: 0.14 }},
      {{ x: (i % 3 === 0 ? 1 : -1) * (34 + (i * 9) % 52), y: (i % 2 === 0 ? -1 : 1) * (54 + (i * 13) % 72), opacity: 0.34, duration: DUR, ease: 'none' }}, 0);
  }}

  // Top progress active segment fill
  tl.fromTo('#p-fill-active', {{ width: '0%' }}, {{ width: '100%', duration: DUR, ease: 'none' }}, 0);
  tl.fromTo('#top-strip', {{ opacity: 0, y: -8 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'power3.out' }}, 0);

  // 2. Stage Visual Activity (pattern interrupts every 2.2-3.2s)
  if (SHOW_KIN) {{
    tl.fromTo('#k-kicker', {{ opacity: 0, y: -8 }}, {{ opacity: 1, y: 0, duration: 0.28, ease: 'power3.out' }}, 0.04);
    tl.fromTo('#k-main', {{ opacity: 0, y: 22, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.42, ease: 'power4.out' }}, 0.10);
    const kRule = document.getElementById('k-rule');
    if (kRule) tl.fromTo(kRule, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.38, ease: 'power3.out' }}, 0.24);
    const kSub = document.getElementById('k-sub');
    if (kSub) tl.fromTo(kSub, {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'power2.out' }}, 0.34);

    // Numeric count-up on kinetic metric (e.g. 0% -> 54%)
    const kMain = document.getElementById('k-main');
    if (kMain && kMain.dataset.raw) {{
      const m = kMain.dataset.raw.match(/([0-9]+(?:\\.[0-9]+)?)/);
      if (m) {{
        const target = parseFloat(m[1]);
        const isFloat = m[1].includes('.');
        const raw = kMain.dataset.raw;
        const steps = 10;
        for (let s = 0; s <= steps; s++) {{
          const v = (target * (s / steps));
          const txt = raw.replace(m[1], isFloat ? v.toFixed(1) : String(Math.round(v)));
          tl.set(kMain, {{ textContent: txt }}, 0.10 + (s * 0.075));
        }}
      }}
    }}

    if (IS_CLOSING) {{
      const cta = document.getElementById('cta-pills');
      if (cta) tl.fromTo(cta, {{ opacity: 0, scale: 0.88, y: 16 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.42, ease: 'back.out(1.4)' }}, 0.45);
      tl.fromTo('#end-stamp', {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: 'power3.out' }}, Math.max(0.8, DUR - 0.95));
    }} else if (HAS_CUTOUT || HAS_EXPLAINER) {{
      const exitAt = HAS_CUTOUT ? CUTOUT_START - 0.25 : EXPLAINER_START - 0.25;
      tl.to('#layer-kinetic', {{ autoAlpha: 0, y: -22, scale: 0.96, duration: 0.25, ease: 'power2.in' }}, Math.max(0.9, exitAt));
    }} else if (DUR > 2.8) {{
      tl.to('#k-main', {{ scale: 1.07, duration: 0.55, ease: 'power2.out' }}, Math.min(2.4, DUR * 0.45));
    }}
  }}

  if (HAS_CUTOUT) {{
    tl.set('#layer-cutout', {{ autoAlpha: 0 }}, 0);
    tl.fromTo('#layer-cutout', {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: 0.12 }}, Math.max(0, CUTOUT_START - 0.04));
    tl.fromTo('#cutout-card',
      {{ opacity: 0, y: 40, rotation: -3.2, scale: 0.94 }},
      {{ opacity: 1, y: 0, rotation: -1.2, scale: 1.0, duration: 0.48, ease: 'power4.out' }}, CUTOUT_START);
    const dim = document.getElementById('cutout-dim');
    const hasSweepBoxes = document.querySelectorAll('.hl-sweep').length > 0;
    if (dim && hasSweepBoxes) tl.fromTo(dim, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.35, ease: 'power2.inOut' }}, CUTOUT_START + 0.38);
    const img = document.getElementById('cutout-img') || document.getElementById('archival-kb-img');
    if (img) tl.fromTo(img, {{ scale: 1.0 }}, {{ scale: 1.06, duration: Math.max(1.5, DUR - CUTOUT_START - 0.3), ease: 'none' }}, CUTOUT_START + 0.2);

    // Progressive left-to-right highlight sweep (both zoomed quote <mark> & crop overlay!)
    const kbImg = document.getElementById('archival-kb-img');
    if (kbImg) tl.fromTo(kbImg, {{ scale: 1.0 }}, {{ scale: 1.06, duration: DUR, ease: 'none' }}, 0);
    for (let i = 0; i < Math.max(1, HL_COUNT); i++) {{
      const hEl = document.getElementById('hl-line-' + i);
      if (!hEl) continue;
      if (hEl.tagName.toLowerCase() === 'mark') {{
        tl.fromTo(hEl, {{ backgroundSize: '0% 100%' }}, {{ backgroundSize: '100% 100%', duration: 1.15, ease: 'power2.out' }}, CUTOUT_START + 0.48);
      }} else {{
        tl.fromTo(hEl, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.55, ease: 'power2.out' }}, CUTOUT_START + 0.48 + i * 0.35);
      }}
    }}
    const ring = document.getElementById('stat-ring');
    if (ring && ring.getTotalLength) {{
      const len = ring.getTotalLength();
      tl.set(ring, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
      tl.to(ring, {{ strokeDashoffset: 0, duration: 0.55, ease: 'power3.out' }}, CUTOUT_START + 0.9);
    }}
    const badge = document.getElementById('proof-badge');
    if (badge) tl.fromTo(badge, {{ opacity: 0, scale: 0.84, y: 12 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.38, ease: 'back.out(1.4)' }}, CUTOUT_START + 0.95);
    if (HAS_EXPLAINER) {{
      tl.to('#layer-cutout', {{ autoAlpha: 0, y: -24, scale: 0.96, duration: 0.28, ease: 'power2.in' }}, Math.max(CUTOUT_START + 1.8, EXPLAINER_START - 0.28));
    }}
  }}

  if (HAS_EXPLAINER) {{
    tl.set('#layer-explainer', {{ autoAlpha: 0 }}, 0);
    tl.fromTo('#layer-explainer', {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: 0.1 }}, Math.max(0, EXPLAINER_START - 0.04));
    tl.fromTo('#explainer-card', {{ opacity: 0, y: 36, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.42, ease: 'power4.out' }}, EXPLAINER_START);

    if (EXPLAINER_TYPE === 'flowchart') {{
      // Reveal ONE box per spoken beat (zoom/pan feel — NEVER a static 4-box wall!)
      const nodes = Array.from(document.querySelectorAll('.fc-node'));
      const pips = Array.from(document.querySelectorAll('.fc-pip'));
      const span = Math.max(1.6, DUR - EXPLAINER_START - 0.25);
      const beatLen = span / Math.max(1, nodes.length);
      nodes.forEach((n, i) => {{
        const at = EXPLAINER_START + i * beatLen;
        const out = at + beatLen - 0.14;
        tl.set(n, {{ autoAlpha: 0, visibility: 'hidden' }}, 0);
        if (i > 0) tl.set(nodes[i - 1], {{ autoAlpha: 0, visibility: 'hidden' }}, at);
        tl.set(n, {{ autoAlpha: 1, visibility: 'visible' }}, at);
        tl.fromTo(n,
          {{ opacity: 0, x: 56, scale: 0.92 }},
          {{ opacity: 1, x: 0, scale: 1.03, duration: 0.36, ease: 'power4.out', immediateRender: false }}, at);
        tl.to(n, {{ scale: 1.0, duration: Math.max(0.4, beatLen - 0.6), ease: 'power1.inOut' }}, at + 0.36);
        if (pips[i]) tl.set(pips[i], {{ backgroundColor: 'var(--accent)' }}, at);
        if (i < nodes.length - 1) {{
          tl.to(n, {{ opacity: 0, x: -48, scale: 0.94, duration: 0.14, ease: 'power2.in' }}, out);
          tl.set(n, {{ autoAlpha: 0, visibility: 'hidden' }}, out + 0.14);
        }}
      }});
    }} else if (EXPLAINER_TYPE === 'comparison_bars') {{
      document.querySelectorAll('.cb-fill').forEach((f, i) => {{
        tl.fromTo(f, {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.68, ease: 'power3.out' }}, EXPLAINER_START + 0.25 + i * 0.36);
      }});
      document.querySelectorAll('.cb-num').forEach((el, i) => {{
        const target = parseFloat(el.dataset.target || '0');
        const disp = el.dataset.display || '';
        const m = disp.match(/([0-9]+(?:\\.[0-9]+)?)/);
        if (m && target > 0) {{
          const isFloat = m[1].includes('.');
          const at = EXPLAINER_START + 0.25 + i * 0.36;
          for (let s = 0; s <= 10; s++) {{
            const v = target * (s / 10);
            tl.set(el, {{ textContent: disp.replace(m[1], isFloat ? v.toFixed(1) : String(Math.round(v))) }}, at + s * 0.068);
          }}
        }}
      }});
      const delta = document.getElementById('cb-delta');
      if (delta) tl.fromTo(delta, {{ opacity: 0, scale: 0.72 }}, {{ opacity: 1, scale: 1, duration: 0.38, ease: 'back.out(1.6)' }}, EXPLAINER_START + 0.85);
    }} else if (EXPLAINER_TYPE === 'analogy_card') {{
      tl.fromTo('#an-left', {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.38, ease: 'power3.out' }}, EXPLAINER_START + 0.2);
      tl.fromTo('#an-right', {{ opacity: 0, x: 24 }}, {{ opacity: 1, x: 0, duration: 0.38, ease: 'power3.out' }}, EXPLAINER_START + 0.55);
      const take = document.getElementById('an-take');
      if (take) tl.fromTo(take, {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 1.0);
    }} else if (EXPLAINER_TYPE === 'stakeholder_map') {{
      [0, 1, 2].forEach((idx, ord) => {{
        const n = document.getElementById('sm-node-' + idx);
        if (n) tl.fromTo(n, {{ opacity: 0, y: 20, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.38, ease: 'power3.out' }}, EXPLAINER_START + 0.22 + ord * 0.5);
      }});
      ['sm-edge-1', 'sm-edge-2', 'sm-edge-3'].forEach((id, ord) => {{
        const p = document.getElementById(id);
        if (p && p.getTotalLength) {{
          const len = p.getTotalLength();
          tl.set(p, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
          tl.to(p, {{ strokeDashoffset: 0, duration: 0.48, ease: 'power2.out' }}, EXPLAINER_START + 0.55 + ord * 0.45);
        }}
      }});
      const hd = document.getElementById('sm-head-3');
      if (hd) tl.fromTo(hd, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.18 }}, EXPLAINER_START + 1.75);
    }} else if (EXPLAINER_TYPE === 'svg_trend_chart') {{
      const tcLine = document.getElementById('tc-line-path');
      if (tcLine && tcLine.getTotalLength) {{
        const len = tcLine.getTotalLength();
        tl.set(tcLine, {{ strokeDasharray: len, strokeDashoffset: len }}, 0);
        tl.to(tcLine, {{ strokeDashoffset: 0, duration: 1.4, ease: 'power2.out' }}, EXPLAINER_START + 0.25);
      }}
      document.querySelectorAll('.tc-bar').forEach((b, i) => {{
        tl.fromTo(b, {{ scaleY: 0 }}, {{ scaleY: 1, duration: 0.65, ease: 'power3.out' }}, EXPLAINER_START + 0.25 + i * 0.12);
      }});
    }} else if (EXPLAINER_TYPE === 'case_timeline') {{
      tl.fromTo('#tl-line-fill', {{ scaleY: 0 }}, {{ scaleY: 1, duration: Math.min(2.2, Math.max(0.8, DUR - EXPLAINER_START - 0.6)), ease: 'power2.out' }}, EXPLAINER_START + 0.2);
      document.querySelectorAll('.tl-item').forEach((item, i) => {{
        tl.fromTo(item, {{ opacity: 0, x: -18 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: 'power3.out' }}, EXPLAINER_START + 0.28 + i * 0.34);
      }});
    }} else if (EXPLAINER_TYPE === 'money_trail') {{
      document.querySelectorAll('.mt-node').forEach((n, i) => {{
        tl.fromTo(n, {{ opacity: 0, y: 20, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 0.16 + i * 0.42);
      }});
      document.querySelectorAll('.mt-connector').forEach((c, i) => {{
        tl.fromTo(c, {{ opacity: 0, scaleY: 0 }}, {{ opacity: 1, scaleY: 1, duration: 0.24, ease: 'power2.out' }}, EXPLAINER_START + 0.38 + i * 0.42);
      }});
    }} else if (EXPLAINER_TYPE === 'then_vs_now') {{
      tl.fromTo('#tvn-then', {{ opacity: 0, x: -28 }}, {{ opacity: 1, x: 0, duration: 0.38, ease: 'power3.out' }}, EXPLAINER_START + 0.16);
      tl.fromTo('#tvn-divider', {{ opacity: 0, scale: 0.5 }}, {{ opacity: 1, scale: 1, duration: 0.28, ease: 'back.out(1.6)' }}, EXPLAINER_START + 0.48);
      tl.fromTo('#tvn-now', {{ opacity: 0, x: 28 }}, {{ opacity: 1, x: 0, duration: 0.40, ease: 'power4.out' }}, EXPLAINER_START + 0.62);
      const td = document.getElementById('tvn-delta');
      if (td) tl.fromTo(td, {{ opacity: 0, scale: 0.75 }}, {{ opacity: 1, scale: 1, duration: 0.34, ease: 'back.out(1.5)' }}, EXPLAINER_START + 0.92);
    }} else if (EXPLAINER_TYPE === 'what_they_say_vs_mean') {{
      tl.fromTo('#wt-say', {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 0.16);
      tl.fromTo('#wt-bar', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.38, ease: 'power3.out' }}, EXPLAINER_START + 0.54);
      tl.fromTo('#wt-mean', {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power4.out' }}, EXPLAINER_START + 0.78);
    }} else if (EXPLAINER_TYPE === 'myth_flip') {{
      tl.fromTo('#mf-myth', {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'power3.out' }}, EXPLAINER_START + 0.14);
      tl.fromTo('#mf-arrow', {{ opacity: 0, y: -8 }}, {{ opacity: 1, y: 0, duration: 0.28, ease: 'power2.out' }}, EXPLAINER_START + 0.56);
      tl.fromTo('#mf-record', {{ opacity: 0, y: 22, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.42, ease: 'power4.out' }}, EXPLAINER_START + 0.72);
    }} else if (EXPLAINER_TYPE === 'playbook_steps') {{
      document.querySelectorAll('.pb-step').forEach((st, i) => {{
        tl.fromTo(st, {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 0.18 + i * 0.45);
      }});
    }} else if (EXPLAINER_TYPE === 'law_card') {{
      tl.fromTo('#law-title', {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: 'power4.out' }}, EXPLAINER_START + 0.14);
      tl.fromTo('#law-divider', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.36, ease: 'power3.out' }}, EXPLAINER_START + 0.36);
      tl.fromTo('#law-rule', {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.40, ease: 'power3.out' }}, EXPLAINER_START + 0.50);
      const lm = document.getElementById('law-move');
      if (lm) tl.fromTo(lm, {{ opacity: 0, scale: 0.92, y: 16 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.42, ease: 'back.out(1.3)' }}, EXPLAINER_START + 0.85);
    }}
  }}

  // 3. v6.0 Millisecond-locked dynamic captions (exact pre-shifted timestamps, zero artificial lag!)
  chunkEls.forEach(({{ box }}) => {{
    tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, 0);
  }});
  chunkEls.forEach(({{ box, wEls, ch }}, ci) => {{
    const prevEnd = ci > 0 ? Math.max(0.0, chunkEls[ci - 1].ch.end) : 0.0;
    const cStart = ci > 0 ? Math.max(ch.start, prevEnd + 0.005) : Math.max(0.0, ch.start);
    const nextStart = CHUNKS[ci + 1] ? Math.max(0.0, CHUNKS[ci + 1].start) : DUR;
    const cEnd = Math.min(DUR - 0.008, Math.min(nextStart > cStart + 0.08 ? nextStart - 0.004 : DUR, Math.max(cStart + 0.16, ch.end + 0.02)));
    if (cEnd <= cStart + 0.04) return;
    if (ci > 0) tl.set(chunkEls[ci - 1].box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cStart);
    tl.set(box, {{ display: 'flex', autoAlpha: 1, opacity: 1 }}, cStart);
    tl.fromTo(box, {{ y: 6, opacity: 0.85 }}, {{ y: 0, opacity: 1, duration: 0.045, ease: 'power2.out', immediateRender: false }}, cStart);
    ch.words.forEach((w, wi) => {{
      const ws = Math.max(cStart, Math.min(cEnd - 0.03, w.start));
      const we = Math.max(ws + 0.03, Math.min(cEnd - 0.004, w.end));
      tl.set(wEls[wi], {{ className: 'cap-word active' }}, ws);
      tl.fromTo(wEls[wi], {{ scale: 1.0 }}, {{ scale: 1.07, duration: 0.045, ease: 'power2.out', immediateRender: false }}, ws);
      tl.to(wEls[wi], {{ scale: 1.0, duration: 0.055, ease: 'power2.inOut' }}, Math.max(ws + 0.03, we - 0.03));
      tl.set(wEls[wi], {{ className: 'cap-word' }}, we);
    }});
    tl.set(box, {{ display: 'none', autoAlpha: 0, opacity: 0 }}, cEnd);
  }});

  window.__timelines['{comp_id}'] = tl;
  (async () => {{
    if (document.fonts && document.fonts.load) {{
      try {{
        await Promise.race([
          Promise.all([
            document.fonts.ready,
            document.fonts.load('700 40px NewsreaderHF'),
            document.fonts.load('700 40px FrauncesHF'),
            document.fonts.load('italic 700 40px FrauncesHF'),
            document.fonts.load('700 40px SpaceGroteskHF'),
            document.fonts.load('700 40px SourceSerif4HF'),
            document.fonts.load('700 24px JetBrainsMonoHF'),
            document.fonts.load('400 32px TiroDevHF'),
          ]),
          new Promise((r) => setTimeout(r, 2500)),
        ]);
      }} catch (e) {{}}
    }}
    window.__engine1Ready = true;
  }})();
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
    if os.getenv("ENGINE1_COMPOSITOR", "").strip().lower() == "playwright_gsap":
        return False
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["DO_NOT_TRACK"] = "1"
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
        proc = subprocess.run(cmd, cwd=str(project_dir), env=env, capture_output=True, text=True, timeout=timeout_sec)
        if proc.returncode == 0 and output_mp4.exists() and output_mp4.stat().st_size > 15_000:
            print(f"Compositor [hyperframes] rendered {output_mp4.name} ({output_mp4.stat().st_size // 1024} KB)", flush=True)
            return True
        print(f"HyperFrames CLI returned {proc.returncode}; falling back to playwright_gsap. Detail: {(proc.stderr or proc.stdout)[-200:]}")
    except Exception as exc:
        print(f"HyperFrames CLI skipped ({exc.__class__.__name__}); falling back to playwright_gsap.")
    return False


def _launch_args() -> list[str]:
    return [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--use-gl=angle",
        "--use-angle=swiftshader-webgl",
        "--enable-unsafe-swiftshader",
    ]


def _render_via_playwright_gsap(
    project_dir: Path,
    output_mp4: Path,
    *,
    duration: float,
    comp_id: str,
    fps: int = 30,
    exact_frames: int | None = None,
    snapshot_times: dict[float, Path] | None = None,
    canvas_w: int = WIDTH,
    canvas_h: int = HEIGHT,
) -> None:
    from playwright.sync_api import sync_playwright  # type: ignore

    url = (project_dir / "index.html").resolve().as_uri()
    total_frames = max(1, int(exact_frames)) if exact_frames is not None else max(1, int(round(duration * fps)))
    exact_dur = total_frames / float(fps)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        custom_exe = os.getenv("CHROME_EXECUTABLE_PATH", "").strip()
        browser = None
        last_err = None
        for opts in ([{"executable_path": custom_exe}] if custom_exe else []) + [{}, {"channel": "chrome"}, {"channel": "msedge"}]:
            try:
                browser = p.chromium.launch(headless=True, args=_launch_args(), **opts)
                break
            except Exception as exc:
                last_err = exc
        if browser is None:
            raise last_err or RuntimeError("No Chromium executable available for playwright_gsap")

        try:
            # Default native 1x DPR for 30fps multi-scene video speed (4.5x faster than 4K capture; override RENDER_VIDEO_DPR=2 if desired).
            video_dpr = max(1, min(2, int(os.getenv("RENDER_VIDEO_DPR", "1") or 1)))
            page = browser.new_page(viewport={"width": canvas_w, "height": canvas_h}, device_scale_factor=video_dpr)
            page.goto(url, wait_until="load", timeout=25_000)
            page.wait_for_function("() => window.__engine1Ready === true && window.__timelines", timeout=15_000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            if snapshot_times:
                from PIL import Image as _PILImage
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
                    if video_dpr > 1:
                        tmp_2x = png_path.with_suffix(".2x.png")
                        page.screenshot(path=str(tmp_2x), type="png", timeout=30_000)
                        with _PILImage.open(tmp_2x) as _im:
                            _im.resize((canvas_w, canvas_h), _PILImage.Resampling.LANCZOS).save(png_path, format="PNG", optimize=True)
                        tmp_2x.unlink(missing_ok=True)
                    else:
                        page.screenshot(path=str(png_path), type="png", timeout=30_000)

            ffmpeg_err_path = output_mp4.with_suffix(".ffmpeg.log")
            with ffmpeg_err_path.open("wb") as err_fh:
                proc = subprocess.Popen(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps),
                        "-i", "-",
                        "-vf", f"scale={canvas_w}:{canvas_h}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p",
                        "-color_range", "tv",
                        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2",
                        "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-r", str(fps),
                        "-movflags", "+faststart",
                        str(output_mp4),
                    ],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_fh,
                )
                assert proc.stdin is not None
                try:
                    for idx in range(total_frames):
                        t = min(max(duration, exact_dur) - 0.002, idx / float(fps))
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
                        proc.stdin.write(page.screenshot(type="jpeg", quality=95, timeout=30_000))
                    proc.stdin.close()
                    rc = proc.wait(timeout=180)
                    if rc != 0:
                        raise RuntimeError(f"FFmpeg encode failed ({rc}): {ffmpeg_err_path.read_text(encoding='utf-8', errors='ignore')[-300:]}")
                except Exception:
                    proc.kill()
                    raise
            ffmpeg_err_path.unlink(missing_ok=True)
            print(f"Compositor [playwright_gsap] rendered {output_mp4.name} ({total_frames} frames @ {fps}fps, {output_mp4.stat().st_size // 1024} KB)", flush=True)
        finally:
            browser.close()


def render_scene_snapshots_png(
    project_dir: Path,
    comp_id: str,
    duration: float,
    times: dict[float, Path],
    *,
    canvas_w: int = WIDTH,
    canvas_h: int = HEIGHT,
) -> None:
    from playwright.sync_api import sync_playwright  # type: ignore

    url = (project_dir / "index.html").resolve().as_uri()
    with sync_playwright() as p:
        browser = None
        for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
            try:
                browser = p.chromium.launch(headless=True, args=_launch_args(), **opts)
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("No Chromium available for PNG snapshot capture.")
        try:
            from PIL import Image as _PILImage
            page = browser.new_page(viewport={"width": canvas_w, "height": canvas_h}, device_scale_factor=2)
            page.goto(url, wait_until="load", timeout=25_000)
            page.wait_for_function("() => window.__engine1Ready === true", timeout=15_000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            for t_val, out_png in times.items():
                out_png.parent.mkdir(parents=True, exist_ok=True)
                page.evaluate("([cid, t]) => { const tl = window.__timelines[cid]; if (tl) tl.seek(t, true); }", [comp_id, max(0.0, min(duration - 0.01, t_val))])
                tmp_2x = out_png.with_suffix(".2x.png")
                page.screenshot(path=str(tmp_2x), type="png", timeout=30_000)
                with _PILImage.open(tmp_2x) as _im:
                    _im.resize((canvas_w, canvas_h), _PILImage.Resampling.LANCZOS).save(out_png, format="PNG", optimize=True)
                tmp_2x.unlink(missing_ok=True)
        finally:
            browser.close()


def render_scene_visual_mp4(
    project_dir: Path,
    output_mp4: Path,
    *,
    duration: float,
    comp_id: str,
    fps: int = 30,
    exact_frames: int | None = None,
    snapshot_times: dict[float, Path] | None = None,
    canvas_w: int = WIDTH,
    canvas_h: int = HEIGHT,
) -> str:
    if _try_hyperframes_cli_render(project_dir, output_mp4, quality=os.getenv("HYPERFRAMES_QUALITY", "draft")):
        if snapshot_times:
            render_scene_snapshots_png(project_dir, comp_id, duration, snapshot_times, canvas_w=canvas_w, canvas_h=canvas_h)
        return "hyperframes"
    _render_via_playwright_gsap(
        project_dir, output_mp4, duration=duration, comp_id=comp_id, fps=fps,
        exact_frames=exact_frames, snapshot_times=snapshot_times, canvas_w=canvas_w, canvas_h=canvas_h,
    )
    return "playwright_gsap"


def _measure_mean_db(audio_path: Path | None) -> float:
    if not audio_path or not audio_path.exists():
        return -20.0
    try:
        proc = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(audio_path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
        )
        m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", proc.stderr or "")
        return float(m.group(1)) if m else -20.0
    except Exception:
        return -20.0


def mux_scene_audio(
    visual_mp4: Path,
    voice_path: Path | None,
    output_mp4: Path,
    *,
    duration: float,
    theme: dict[str, Any],
    scene_index: int = 1,
    ambient_audio: bool = True,
    music_track_path: Path | None = None,
    has_cutout: bool = False,
    has_explainer: bool = False,
    explainer_type: str = "",
    flowchart_steps: int = 0,
    is_closing: bool = False,
    audio_sample_rate: int = 44100,
    target_lufs: float = -14.5,
) -> dict[str, Any]:
    """Mix voiceover + gentle non-continuous micro-SFX (v5.4: ZERO synthetic sine/noise drone!).

    When `music_track_path` is passed directly, mixes real CC0/PD music with FFmpeg sidechaincompress
    ducking (-20 dB under speech, rising to -15 dB in pauses). Otherwise render.py applies one seamless
    ducked music bed across the full concatenated video so music never restarts at scene cuts.
    """
    inputs = ["-i", str(visual_mp4)]
    filters: list[str] = []
    mix_inputs: list[str] = []
    sr = int(audio_sample_rate)
    next_input_idx = 1

    if voice_path and voice_path.exists():
        inputs += ["-i", str(voice_path)]
        next_input_idx += 1
        # v6.0 Broadcast Audio Chain + Zero Priming Lag (`aresample=async=1:first_pts=0`)
        filters.append(
            f"[1:a]aresample=async=1:first_pts=0,apad=pad_dur=0.65,atrim=0:{duration:.4f},"
            f"highpass=f=80,equalizer=f=3200:t=q:w=1.2:g=2,"
            f"acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=2,"
            f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=7,aresample={sr}:async=1:first_pts=0,"
            f"aformat=sample_rates={sr}:channel_layouts=stereo[sp]"
        )
        mix_inputs.append("[sp]")
    else:
        filters.append(f"anullsrc=r={sr}:cl=stereo:d={duration:.4f}[sp]")
        mix_inputs.append("[sp]")

    sfx_count = 0
    # 0:00 soft brief accent hit on Scene 1 (non-continuous, 0.35s)
    if scene_index == 1:
        filters.append(
            f"aevalsrc='0.26*sin(2*PI*(92-36*t)*t)*exp(-10*t)+0.12*sin(2*PI*176*t)*exp(-24*t)':s={sr}:d=0.35,"
            f"lowpass=f=340,volume=0.34,aformat=sample_rates={sr}:channel_layouts=stereo[bass]"
        )
        mix_inputs.append("[bass]")
        sfx_count += 1
    else:
        # Subtle short transition air brush on scene cut (0.24s)
        filters.append(
            f"anoisesrc=c=pink:r={sr}:d=0.24,bandpass=f=1300:w=850,"
            f"afade=t=in:st=0:d=0.04,afade=t=out:st=0.10:d=0.14,"
            f"volume=0.16,aformat=sample_rates={sr}:channel_layouts=stereo[whoosh]"
        )
        mix_inputs.append("[whoosh]")
        sfx_count += 1

    # Soft UI click on proof cutout or data chart (0.08s)
    if has_cutout or explainer_type in ("comparison_bars", "stakeholder_map", "case_timeline"):
        click_ms = 2480 if duration >= 5.8 else 650
        filters.append(
            f"aevalsrc='0.22*sin(2*PI*960*t)*exp(-56*t)':s={sr}:d=0.08,"
            f"adelay={click_ms}|{click_ms},volume=0.18,aformat=sample_rates={sr}:channel_layouts=stereo[uiclick]"
        )
        mix_inputs.append("[uiclick]")
        sfx_count += 1

    # Soft muted thud on EACH flowchart node reveal beat (0.18s)
    if explainer_type == "flowchart" and flowchart_steps > 0:
        exp_start = 2.25 if duration >= 5.6 else 0.18
        beat_len = max(1.6, duration - exp_start - 0.25) / flowchart_steps
        for si in range(flowchart_steps):
            ms = int(round((exp_start + si * beat_len) * 1000))
            filters.append(
                f"aevalsrc='0.24*sin(2*PI*(124-40*t)*t)*exp(-22*t)':s={sr}:d=0.18,"
                f"adelay={ms}|{ms},volume=0.22,aformat=sample_rates={sr}:channel_layouts=stereo[fth{si}]"
            )
            mix_inputs.append(f"[fth{si}]")
            sfx_count += 1

    # Optional per-scene real music bed (ONLY when music_track_path is explicitly provided; ZERO synthetic sine drone!)
    used_music_file = ""
    if ambient_audio and music_track_path and Path(music_track_path).exists():
        inputs += ["-stream_loop", "-1", "-i", str(music_track_path)]
        m_idx = next_input_idx
        used_music_file = Path(music_track_path).stem
        filters.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0,asplit=2[vo_main][vo_sc]")
        filters.append(
            f"[{m_idx}:a]atrim=0:{duration:.4f},aresample={sr}:async=1:first_pts=0,aformat=sample_rates={sr}:channel_layouts=stereo,"
            f"volume=-15dB,afade=t=in:st=0:d=0.25,afade=t=out:st={max(0.2, duration - 0.25):.2f}:d=0.25[mus_raw]"
        )
        filters.append("[mus_raw][vo_sc]sidechaincompress=threshold=0.025:ratio=6:attack=60:release=420:makeup=1[mus_duck]")
        filters.append(f"[vo_main][mus_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=7,aresample={sr}:async=1:first_pts=0,atrim=0:{duration:.4f}[afinal]")
    else:
        filters.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0,aresample={sr}:async=1:first_pts=0,atrim=0:{duration:.4f}[afinal]")

    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "0:v", "-map", "[afinal]",
            "-vf", "scale=in_range=auto:out_range=tv,format=yuv420p",
            "-color_range", "tv",
            "-t", f"{duration:.4f}", "-r", "30", "-fps_mode", "cfr",
            "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2",
            "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(sr), "-ac", "2",
            "-movflags", "+faststart",
            str(output_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180,
    )
    voice_db = _measure_mean_db(voice_path)
    out_db = _measure_mean_db(output_mp4)
    return {
        "voice_mean_db": round(voice_db, 2),
        "mixed_mean_db": round(out_db, 2),
        "ambient_enabled": ambient_audio,
        "synthetic_drone_removed": True,
        "music_track": used_music_file or "applied_at_concat",
        "music_ducking": bool(used_music_file),
        "sfx_count": sfx_count,
    }
