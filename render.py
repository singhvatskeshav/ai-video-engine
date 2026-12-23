#!/usr/bin/env python3
"""Engine 1 Renderer v3 — Investigative Documentary 9:16 (1080x1920, <=60s).

Hard Freeze (preserved unchanged):
- Minimalist FLUX + razor-sharp typography 9:16 Cover PNG (render_minimalist_cover)
- Copy-ready 3rd Telegram output: Publishing Pack (build_publishing_pack)

Upgrades in v3:
- Real Playwright Chromium screenshot cutouts (Masthead+Headline & Deep-Insight Proof Crop)
  with DOM Range.getClientRects() pixel bounding boxes (14s timeout, graceful fallback)
- PyMuPDF (fitz) high-DPI PDF passage crops with page.search_for() exact bounding boxes
- YouTube real thumbnail (i.ytimg.com) dark evidence cards (never depends on live playback)
- Universal IG Reels / YT Shorts safe box (X=65..888, Y=288..1248, caption Y=1040..1220)
- Editorial font pairing (Inter, DM Sans, Oswald, Playfair Display) with tracking & balance
- Zero topic slides: kinetic 2-5 word beats + edge-to-edge graded B-roll + atmospheric motion
- Active "pointing out" cutout animations: tilt-to-level entrance, spotlight dim, animated
  #D4AF37 gold highlighter sweep, hand-drawn ring/arrow pointer, floating stat tag & punch-in
- Tactile audio feel: ambient bed ducked under voice + subtle synthesized micro-SFX
- Verified publication dates inside cutout header + minimal timestamp attribution pill
- Optional --export-qa <dir> and --no-telegram flags for visual QA verification
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Canvas, Palette & Universal 9:16 Safe Zones (IG Reels + YT Shorts)
# ---------------------------------------------------------------------------
WIDTH = 1080
HEIGHT = 1920
SAFE_LEFT = 65
SAFE_RIGHT = 888
SAFE_TOP = 288
SAFE_BOT = 1248  # 672 px bottom clearance

EYEBROW_Y0, EYEBROW_Y1 = 296, 350
FOCUS_X0, FOCUS_X1 = 76, 878   # width = 802 px
FOCUS_Y0, FOCUS_Y1 = 365, 1010 # height = 645 px
FOCUS_W = FOCUS_X1 - FOCUS_X0
FOCUS_H = FOCUS_Y1 - FOCUS_Y0

CAP_Y0, CAP_Y1 = 1040, 1220
CAP_CENTER_X = 540
CAP_MAX_W = 696  # X=192..888 (stays cleanly inside SAFE_RIGHT=888)
CAP_X0 = CAP_CENTER_X - CAP_MAX_W // 2
CAP_X1 = CAP_CENTER_X + CAP_MAX_W // 2

MATTE_BLACK = (10, 10, 10)  # #0A0A0A
WHITE = (255, 255, 255, 255)
GOLD = (212, 175, 55, 255)  # #D4AF37
GOLD_RGB = (212, 175, 55)
GOLD_SOFT = (248, 229, 162, 255)
CRIMSON = (178, 58, 58, 255)  # #B23A3A strictly for risk/danger stats
CRIMSON_RGB = (178, 58, 58)
MUTED = (206, 210, 216, 255)
DIM_MUTED = (152, 158, 166, 255)

MAX_REEL_SECONDS = 58.8
MAX_TELEGRAM_BYTES = int(44.5 * 1024 * 1024)
CAPTURE_TIMEOUT_S = 14
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

FONT_CACHE: dict[tuple[str, int, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
CUTOUT_FALLBACK_LOG: list[str] = []


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=check, text=True, capture_output=True)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def even_int(value: float) -> int:
    n = int(round(value))
    return n if n % 2 == 0 else n + 1


# ---------------------------------------------------------------------------
# Editorial Font Pairing (Inter, DM Sans, Oswald, Playfair Display)
# ---------------------------------------------------------------------------

def get_font(family: str, size: int, weight: int = 400) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = (family, size, weight)
    if key in FONT_CACHE:
        return FONT_CACHE[key]

    script_dir = Path(__file__).resolve().parent / "assets" / "fonts"
    local_dir = Path("assets/fonts")

    family_map = {
        "inter": [
            script_dir / "Inter-Regular.ttf",
            local_dir / "Inter-Regular.ttf",
            Path("/usr/share/fonts/truetype/inter/Inter-Regular.ttf"),
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
        ],
        "dmsans": [
            script_dir / "DMSans.ttf",
            local_dir / "DMSans.ttf",
            script_dir / "Inter-Regular.ttf",
            local_dir / "Inter-Regular.ttf",
            Path("C:/Windows/Fonts/bahnschrift.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf" if weight >= 600 else "C:/Windows/Fonts/arial.ttf"),
        ],
        "oswald": [
            script_dir / "Oswald.ttf",
            local_dir / "Oswald.ttf",
            script_dir / "Montserrat-Bold.ttf",
            Path("C:/Windows/Fonts/bahnschrift.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf"),
        ],
        "playfair": [
            script_dir / "PlayfairDisplay.ttf",
            local_dir / "PlayfairDisplay.ttf",
            Path("C:/Windows/Fonts/georgiab.ttf" if weight >= 600 else "C:/Windows/Fonts/georgia.ttf"),
            Path("C:/Windows/Fonts/timesbd.ttf" if weight >= 600 else "C:/Windows/Fonts/times.ttf"),
        ],
    }

    candidates = family_map.get(family, family_map["dmsans"])
    for cand in candidates:
        if not cand.exists():
            continue
        try:
            font = ImageFont.truetype(str(cand), size)
            # Configure variable font axes reliably
            if hasattr(font, "get_variation_axes"):
                try:
                    axes = font.get_variation_axes()
                    if axes:
                        vals = []
                        for ax in axes:
                            name = (ax.get("name") or b"").decode("ascii", "ignore").lower()
                            if "weight" in name or "wght" in name:
                                vals.append(max(ax["minimum"], min(ax["maximum"], weight)))
                            elif "optical" in name or "opsz" in name:
                                vals.append(max(ax["minimum"], min(ax["maximum"], size)))
                            else:
                                vals.append(ax["default"])
                        font.set_variation_by_axes(vals)
                except Exception:
                    try:
                        label = "ExtraBold" if weight >= 800 else ("Bold" if weight >= 700 else ("SemiBold" if weight >= 600 else "Regular"))
                        font.set_variation_by_name(label)
                    except Exception:
                        pass
            FONT_CACHE[key] = font
            return font
        except Exception:
            continue

    fallback = ImageFont.load_default()
    FONT_CACHE[key] = fallback
    return fallback


def resized_font(size: int, bold: bool = False, extra_bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Back-compat helper used by frozen render_minimalist_cover()."""
    weight = 800 if extra_bold else (700 if bold else 400)
    fam = "dmsans" if (bold or extra_bold) else "inter"
    return get_font(fam, size, weight=weight)


def text_width_tracked(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, tracking: float = 0.0) -> float:
    if not text:
        return 0.0
    if abs(tracking) < 0.05:
        return float(draw.textlength(text, font=font))
    return sum(float(draw.textlength(ch, font=font)) for ch in text) + tracking * (len(text) - 1)


def draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    tracking: float = 0.0,
) -> float:
    x, y = xy
    if abs(tracking) < 0.05:
        draw.text((x, y), text, font=font, fill=fill)
        return x + float(draw.textlength(text, font=font))
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += float(draw.textlength(ch, font=font)) + tracking
    return x


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def balanced_two_lines(words: list[str], draw: ImageDraw.ImageDraw, font: ImageFont.ImageFont, max_width: int) -> list[list[str]]:
    """Wrap 2-4 words into 1 or 2 visually balanced lines (never 1 tiny orphan word on line 2)."""
    full = " ".join(words)
    if len(words) <= 2 or draw.textlength(full, font=font) <= max_width:
        return [words]
    best_split = max(1, len(words) // 2)
    best_score = float("inf")
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        w1 = draw.textlength(l1, font=font)
        w2 = draw.textlength(l2, font=font)
        penalty = 0.0
        if w1 > max_width or w2 > max_width:
            penalty += 10000.0
        if k == len(words) - 1 and len(words[k]) <= 3:
            penalty += 400.0
        score = abs(w1 - w2) + penalty
        if score < best_score:
            best_score = score
            best_split = k
    return [words[:best_split], words[best_split:]]


def normalize_excerpt_text(text: str) -> str:
    """Clean merged whitespace like '26.3 GWUp from' -> '26.3 GW Up from'."""
    s = str(text or "").replace("\u00a0", " ")
    s = re.sub(r"(\d\s?(?:GW|MW|TW|TWh|GWh|MWh|kW|cr|bn|tn|%|Rs))([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([a-z])([A-Z][a-z]{2,})", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Z][a-z]{2,})", r"\1 \2", s)
    return re.sub(r"\s+", " ", s).strip()


def draw_accented_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    accent_word: str,
    accent_color: tuple[int, int, int, int],
    xy: tuple[int, int],
    font: ImageFont.ImageFont,
    line_gap: int,
    center: bool = False,
    canvas_w: int = WIDTH,
) -> int:
    x_base, y = xy
    line_h = (font.size if hasattr(font, "size") else 48) + line_gap
    accent = re.sub(r"\s+", " ", str(accent_word or "").strip())
    pattern = re.compile(rf"(?<!\w)({re.escape(accent)})(?!\w)", re.IGNORECASE) if accent else None

    for line in lines:
        total_w = draw.textlength(line, font=font)
        cursor_x = (canvas_w - total_w) / 2.0 if center else float(x_base)
        if not pattern:
            draw.text((cursor_x, y), line, font=font, fill=WHITE)
        else:
            parts = pattern.split(line)
            for idx, part in enumerate(parts):
                if not part:
                    continue
                color = accent_color if idx % 2 == 1 else WHITE
                draw.text((cursor_x, y), part, font=font, fill=color)
                cursor_x += draw.textlength(part, font=font)
        y += line_h
    return y


def sanitize_rate(value: Any) -> str:
    raw = str(value or "+2%").strip()
    return raw if re.fullmatch(r"[+-]?\d{1,2}%", raw) else "+2%"


def sanitize_pitch(value: Any) -> str:
    raw = str(value or "-2Hz").strip()
    return raw if re.fullmatch(r"[+-]?\d{1,2}Hz", raw, flags=re.IGNORECASE) else "-2Hz"


def probe_duration(path: Path) -> float:
    result = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return max(0.5, float(result.stdout.strip()))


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


def recover_display_date(cutout: dict[str, Any]) -> str:
    """Use verified cutout date; fall back to honest 'Date unverified' (never 'Date not provided')."""
    for k in ("published_date", "date"):
        val = str(cutout.get(k) or "").strip()
        if val and val.lower() not in {"date not provided", "date unverified", "recent", "none", "null"}:
            return val
    url = str(cutout.get("url") or "")
    m = re.search(r"\b(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])\b", url)
    if m:
        months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return f"{int(m.group(3))} {months[int(m.group(2))]} {m.group(1)}"
    m = re.search(r"\b(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])\b", url)
    if m:
        months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return f"{months[int(m.group(2))]} {m.group(1)}"
    return "Date unverified"


def format_pill_date(display_date: str, source_kind: str = "WEB") -> str:
    if not display_date or display_date.lower().startswith("date unverified"):
        return "Date unverified"
    m = re.fullmatch(r"\d{1,2}\s+([A-Za-z]{3})\s+(\d{4})", display_date.strip())
    if m:
        return f"{m.group(1)} {m.group(2)}"
    if re.fullmatch(r"\d{4}", display_date.strip()) and source_kind == "REPORT/PDF":
        return f"{display_date.strip()} Study"
    return display_date


def extract_key_figure(text: str, explicit_value: str = "") -> str:
    if explicit_value and str(explicit_value).strip():
        return str(explicit_value).strip()
    s = normalize_excerpt_text(text)
    patterns = [
        r"(?:₹|Rs\.?\s*)\s*[\d,]+(?:\.\d+)?\s*(?:cr(?:ore)?|lakh|bn|billion)?",
        r"\$\s*[\d,]+(?:\.\d+)?\s*(?:B|M|T|bn|mn|billion|trillion)?",
        r"\b\d+(?:\.\d+)?\s*(?:–|-|to)\s*\d+(?:\.\d+)?\s*(?:GW|MW|TW|TWh|%)\b",
        r"\b\d+(?:\.\d+)?\s*(?:GW|MW|TW|TWh|GWh|%|crore|lakh)\b",
        r"\b\d{1,3}(?:,\d{2,3})+\s*(?:cr|crore|mw|gw|MW|GW)?\b",
    ]
    for pat in patterns:
        m = re.search(pat, s, re.IGNORECASE)
        if m:
            return m.group(0).strip()
    return ""


# ---------------------------------------------------------------------------
# 1. FROZEN: Minimalist 9:16 Cover PNG (DO NOT MODIFY)
# ---------------------------------------------------------------------------

def download_flux_cover_bg(draft: dict[str, Any], dest: Path) -> bool:
    url = str((draft.get("cover_config") or {}).get("cover_asset_url") or "").strip()
    if not url.startswith("http"):
        return False
    try:
        resp = requests.get(url, timeout=30)
        if resp.ok and len(resp.content) > 10_000:
            dest.write_bytes(resp.content)
            print(f"Downloaded FLUX cover art ({len(resp.content):,} bytes).")
            return True
    except requests.RequestException as exc:
        print(f"FLUX cover download skipped ({exc.__class__.__name__}).")
    return False


def make_procedural_canvas(size: tuple[int, int], destination: Path, seed_offset: int, crimson_hint: bool = False) -> Path:
    width, height = size
    base = Image.new("RGB", (width, height), MATTE_BLACK)
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)

    rng = random.Random(2026 + seed_offset * 31)
    cx = int(width * (0.28 + 0.44 * ((seed_offset * 37) % 100) / 100.0))
    cy = int(height * (0.30 + 0.42 * ((seed_offset * 53) % 100) / 100.0))
    max_r = int(max(width, height) * 0.56)
    tint = (178, 58, 58) if crimson_hint else (212, 175, 55)
    for step in range(28, 0, -1):
        r = int(max_r * (step / 28.0))
        alpha = max(1, int(7 * (1.0 - step / 30.0)))
        gdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*tint, alpha))

    # Secondary cool counter-glow for rich cinematic depth (never plain flat black)
    cx2 = int(width * (0.72 - 0.35 * ((seed_offset * 19) % 100) / 100.0))
    cy2 = int(height * 0.72)
    r2_max = int(max(width, height) * 0.42)
    for step in range(20, 0, -1):
        r = int(r2_max * (step / 20.0))
        alpha = max(1, int(5 * (1.0 - step / 22.0)))
        gdraw.ellipse((cx2 - r, cy2 - r, cx2 + r, cy2 + r), fill=(36, 48, 66, alpha))

    # Very restrained editorial hairline architectural grid
    step = max(110, width // 9)
    for x in range(0, width, step):
        gdraw.line([(x, 0), (x, height)], fill=(255, 255, 255, 8), width=1)
    for y in range(0, height, step):
        gdraw.line([(0, y), (width, y)], fill=(255, 255, 255, 8), width=1)

    for _ in range(3200):
        px = rng.randrange(0, width)
        py = rng.randrange(0, height)
        s = rng.randrange(22, 58)
        gdraw.point((px, py), fill=(s, s, s, 52))

    # Subtle glowing bokeh dust motes
    for _ in range(26):
        bx = rng.randrange(60, width - 60)
        by = rng.randrange(120, height - 120)
        br = rng.randrange(2, 6)
        gdraw.ellipse((bx - br, by - br, bx + br, by + br), fill=(*tint, rng.randrange(18, 52)))

    composited = Image.alpha_composite(base.convert("RGBA"), glow).convert("RGB")
    destination.parent.mkdir(parents=True, exist_ok=True)
    composited.save(destination, format="PNG")
    return destination


def render_minimalist_cover(draft: dict[str, Any], cover_bg_path: Path | None, output_png: Path) -> Path:
    """FROZEN: Create razor-sharp minimalist 1080x1920 Reel/Shorts Cover PNG (zero AI-rendered text)."""
    cover_cfg = draft.get("cover_config") or {}
    is_crimson = cover_cfg.get("tone_badge") == "crimson"
    accent_color = CRIMSON if is_crimson else GOLD

    if cover_bg_path and cover_bg_path.exists():
        raw = Image.open(cover_bg_path).convert("RGB")
        src_ratio = raw.width / max(1, raw.height)
        dst_ratio = WIDTH / HEIGHT
        if src_ratio > dst_ratio:
            new_h = HEIGHT
            new_w = int(round(new_h * src_ratio))
        else:
            new_w = WIDTH
            new_h = int(round(new_w / src_ratio))
        raw = raw.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - WIDTH) // 2
        top = (new_h - HEIGHT) // 2
        canvas = raw.crop((left, top, left + WIDTH, top + HEIGHT)).convert("RGBA")
    else:
        fallback = output_png.with_name("cover-fallback-bg.png")
        make_procedural_canvas((WIDTH, HEIGHT), fallback, seed_offset=int(draft.get("pillar_id") or 1) + 10, crimson_hint=is_crimson)
        canvas = Image.open(fallback).convert("RGBA")
        fallback.unlink(missing_ok=True)

    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for row in range(0, HEIGHT, 4):
        y_norm = row / float(HEIGHT)
        if y_norm < 0.42:
            a = int(175 * ((1.0 - y_norm / 0.42) ** 1.35) + 32)
        elif y_norm > 0.62:
            a = int(205 * (((y_norm - 0.62) / 0.38) ** 1.25) + 32)
        else:
            a = 38
        sdraw.rectangle((0, row, WIDTH, min(HEIGHT, row + 4)), fill=(10, 10, 10, min(230, a)))

    img = Image.alpha_composite(canvas, scrim)
    draw = ImageDraw.Draw(img, "RGBA")

    pillar_names = {1: "HIDDEN SHIFTS", 2: "LEVERAGE & STRATEGY", 3: "PSYCHOLOGY & HABITS"}
    eyebrow = pillar_names.get(int(draft.get("pillar_id") or 1), "INTELLIGENCE BRIEF")
    brand = str((draft.get("video_config") or {}).get("brand_handle") or "").strip().upper()
    eyebrow_text = f"{brand}  ·  {eyebrow}" if brand else eyebrow

    eyebrow_font = resized_font(30, bold=True)
    title_font = resized_font(124, extra_bold=True)
    raw_title = str(cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or "WATCH CLOSER").upper()
    title_text = " ".join(raw_title.split()[:4])

    lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)
    if len(lines) > 3:
        title_font = resized_font(98, extra_bold=True)
        lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)[:3]

    bar_w = 120
    draw.rectangle(((WIDTH - bar_w) // 2, 230, (WIDTH + bar_w) // 2, 237), fill=accent_color)
    ew = draw.textlength(eyebrow_text, font=eyebrow_font)
    draw.text(((WIDTH - ew) / 2.0, 262), eyebrow_text, font=eyebrow_font, fill=accent_color)

    line_h = title_font.size + 14
    block_h = len(lines) * line_h
    title_y = max(380, int(HEIGHT * 0.56) - block_h // 2)
    end_y = draw_accented_lines(
        draw, lines, str(cover_cfg.get("accent_word") or ""), accent_color,
        (70, title_y), title_font, line_gap=14, center=True, canvas_w=WIDTH,
    )
    draw.rectangle(((WIDTH - 140) // 2, end_y + 24, (WIDTH + 140) // 2, end_y + 32), fill=accent_color)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(output_png, format="PNG", optimize=True)
    print(f"Generated minimalist 9:16 cover: {output_png}")
    return output_png


# ---------------------------------------------------------------------------
# 2. Continuous Real Video B-Roll Fetcher (Coverr + Wikimedia Photo Fallback)
# ---------------------------------------------------------------------------

def coverr_background(query: str, destination: Path, clip_offset: int = 0) -> bool:
    api_key = os.getenv("COVERR_API_KEY", "").strip()
    if not api_key:
        return False

    params = {"query": query[:140], "page_size": 8, "urls": "true", "filter": "is_premium:false,is_vertical:true"}
    try:
        resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=20)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        if not hits:
            params["filter"] = "is_premium:false"
            resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=20)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])
        if not hits:
            return False
        ordered = hits[clip_offset % len(hits):] + hits[:clip_offset % len(hits)]
        for video in ordered:
            url = (video.get("urls") or {}).get("mp4_download") or (video.get("urls") or {}).get("mp4")
            if not url:
                continue
            with requests.get(url, stream=True, timeout=60) as dl:
                dl.raise_for_status()
                with destination.open("wb") as fh:
                    for chunk in dl.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            fh.write(chunk)
            if destination.exists() and destination.stat().st_size > 80_000:
                print(f"Using Coverr clip: {video.get('title', 'stock')}")
                return True
    except requests.RequestException as exc:
        print(f"Coverr lookup skipped ({exc.__class__.__name__})")
    return False


def wikimedia_archival_image(query: str, destination: Path) -> bool:
    """Contextual high-res CC archival photo fallback (animated with slow Ken Burns pan/zoom)."""
    try:
        resp = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrsearch": f"{query} filetype:bitmap",
                "gsrnamespace": 6,
                "gsrlimit": 6,
                "prop": "imageinfo",
                "iiprop": "url|size|mime",
                "iiurlwidth": 1600,
            },
            headers={"User-Agent": "AIVideoEngine1/3.0 (editorial documentary fallback)"},
            timeout=12,
        )
        if not resp.ok:
            return False
        pages = (resp.json().get("query") or {}).get("pages") or {}
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            mime = str(info.get("mime") or "")
            w = int(info.get("width") or 0)
            h = int(info.get("height") or 0)
            img_url = str(info.get("thumburl") or info.get("url") or "")
            if not img_url or "jpeg" not in mime and "png" not in mime:
                continue
            if w < 900 or h < 600:
                continue
            r = requests.get(img_url, headers={"User-Agent": DESKTOP_UA}, timeout=15)
            if r.ok and len(r.content) > 40_000:
                destination.write_bytes(r.content)
                print(f"Using Wikimedia archival image ({w}x{h}) for '{query[:40]}'")
                return True
    except Exception as exc:
        print(f"Wikimedia image fallback skipped ({exc.__class__.__name__})")
    return False


# ---------------------------------------------------------------------------
# 3. Real Screenshot Capture Engine (Playwright + PyMuPDF + YouTube + Fallback)
# ---------------------------------------------------------------------------

def is_blocked_html(html: str, status_code: int) -> str | None:
    if status_code in (401, 403, 429, 451, 503):
        return f"HTTP {status_code}"
    sample = html[:6000].lower()
    if any(k in sample for k in (
        "just a moment...",
        "cf-browser-verification",
        "attention required! | cloudflare",
        "verify you are human",
        "enable javascript and cookies to continue",
        "subscribe to continue reading",
        "access denied",
        "bot protection",
    )):
        return "anti-bot/paywall challenge"
    return None


def _normalize_rects(rects: list[dict[str, float]], clip_w: float, clip_h: float) -> list[tuple[int, int, int, int]]:
    out: list[tuple[int, int, int, int]] = []
    for r in rects or []:
        x0 = max(0, min(int(clip_w), int(round(r.get("x", 0)))))
        y0 = max(0, min(int(clip_h), int(round(r.get("y", 0)))))
        x1 = max(0, min(int(clip_w), int(round(r.get("x", 0) + r.get("w", 0)))))
        y1 = max(0, min(int(clip_h), int(round(r.get("y", 0) + r.get("h", 0)))))
        if x1 - x0 >= 8 and y1 - y0 >= 8:
            out.append((x0, y0, x1, y1))
    # Merge adjacent/overlapping rects on the same line
    out.sort(key=lambda t: (t[1] // 14, t[0]))
    merged: list[tuple[int, int, int, int]] = []
    for box in out:
        if merged and abs(box[1] - merged[-1][1]) < 14 and box[0] <= merged[-1][2] + 18:
            prev = merged[-1]
            merged[-1] = (min(prev[0], box[0]), min(prev[1], box[1]), max(prev[2], box[2]), max(prev[3], box[3]))
        else:
            merged.append(box)
    return merged[:8]


def _pick_search_tokens(phrase: str, quote: str) -> list[str]:
    for cand in (phrase, quote):
        clean = normalize_excerpt_text(cand)
        if len(clean) >= 12:
            # Prefer a 4-7 word contiguous chunk that matches reliably
            words = clean.split()
            if len(words) > 7:
                return [" ".join(words[:6]), " ".join(words[:4]), clean[:45]]
            return [clean]
    return []


def capture_web_cutout(cutout: dict[str, Any], out_img: Path) -> dict[str, Any] | None:
    """Capture real webpage screenshot via Playwright + headless Chromium with DOM Range bboxes."""
    url = str(cutout.get("url") or "").strip()
    if not url.startswith("http"):
        return None
    cutout_type = str(cutout.get("cutout_type") or "proof_crop")
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))
    domain = urlparse(url).netloc.replace("www.", "")

    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception as exc:
        print(f"Playwright unavailable ({exc.__class__.__name__}); falling back on {domain}.")
        CUTOUT_FALLBACK_LOG.append(f"{domain}: playwright unavailable")
        return None

    try:
        with sync_playwright() as p:
            browser = None
            launch_args = ["--no-sandbox", "--disable-dev-shm-usage"]
            custom_exe = os.getenv("CHROME_EXECUTABLE_PATH", "").strip()
            launch_attempts = (
                [{"executable_path": custom_exe}] if custom_exe else []
            ) + [{}, {"channel": "chrome"}, {"channel": "msedge"}]
            last_launch_err = None
            for opts in launch_attempts:
                try:
                    browser = p.chromium.launch(headless=True, args=launch_args, **opts)
                    break
                except Exception as l_exc:
                    last_launch_err = l_exc
            if browser is None:
                raise last_launch_err or RuntimeError("No Chromium browser available")
            try:
                context = browser.new_context(
                    viewport={"width": 1280, "height": 900},
                    device_scale_factor=2,
                    user_agent=DESKTOP_UA,
                    locale="en-US",
                )
                page = context.new_page()
                page.set_default_timeout(CAPTURE_TIMEOUT_S * 1000)
                resp = page.goto(url, wait_until="domcontentloaded", timeout=CAPTURE_TIMEOUT_S * 1000)
                status = resp.status if resp else 0
                try:
                    page.wait_for_load_state("networkidle", timeout=4000)
                except Exception:
                    pass
                html = page.content()
                block_reason = is_blocked_html(html, status)
                if block_reason:
                    print(f"Blocked capture on {domain} ({block_reason}); using fallback card.")
                    CUTOUT_FALLBACK_LOG.append(f"{domain}: {block_reason}")
                    return None

                # Dismiss cookie banners, sticky navbars, newsletter overlays & ads
                page.evaluate("""() => {
                    const selectors = [
                        '[id*="cookie" i]', '[class*="cookie" i]', '[id*="consent" i]', '[class*="consent" i]',
                        '[class*="newsletter" i]', '[id*="newsletter" i]', '[class*="paywall" i]',
                        '[class*="modal" i]', '[role="dialog"]', '[class*="popup" i]', '[id*="popup" i]',
                        '[class*="banner" i]', '[class*="ad-" i]', '[id*="google_ads" i]', 'iframe[src*="ads" i]',
                        '.sticky', '.fixed', 'header[class*="sticky" i]', 'header[class*="fixed" i]'
                    ];
                    for (const sel of selectors) {
                        document.querySelectorAll(sel).forEach(el => {
                            const cs = window.getComputedStyle(el);
                            const tag = el.tagName.toLowerCase();
                            const textLen = (el.innerText || '').trim().length;
                            if (tag === 'iframe' || el.getAttribute('role') === 'dialog' ||
                                cs.position === 'fixed' || cs.position === 'sticky' ||
                                (/cookie|consent|newsletter|popup|paywall/i.test((el.id + ' ' + el.className)) && textLen < 900)) {
                                if (el.getBoundingClientRect().height < 420 || cs.position === 'fixed' || el.getAttribute('role') === 'dialog') {
                                    el.style.setProperty('display', 'none', 'important');
                                }
                            }
                        });
                    }
                    document.body.style.setProperty('overflow', 'auto', 'important');
                    // Also hide common top sticky navbars while preserving masthead on masthead mode
                    document.querySelectorAll('nav').forEach(el => {
                        const cs = window.getComputedStyle(el);
                        if (cs.position === 'fixed' || cs.position === 'sticky') {
                            el.style.setProperty('display', 'none', 'important');
                        }
                    });
                }""")

                # Recover page publication date if missing in draft
                page_meta = page.evaluate("""() => {
                    const metas = [
                        'meta[property="article:published_time"]',
                        'meta[name="publish-date"]',
                        'meta[name="date"]',
                        'meta[name="pubdate"]',
                        'time[datetime]'
                    ];
                    let pub = '';
                    for (const s of metas) {
                        const el = document.querySelector(s);
                        if (el) {
                            pub = el.getAttribute('content') || el.getAttribute('datetime') || el.textContent || '';
                            if (pub.trim()) break;
                        }
                    }
                    const h1 = document.querySelector('h1');
                    return { pub: pub.trim(), h1: h1 ? h1.innerText.trim().slice(0, 140) : '' };
                }""")

                search_phrases = _pick_search_tokens(phrase, quote)
                if cutout_type == "masthead":
                    # Focus top area: masthead + H1 headline + date
                    locate_js = """(args) => {
                        const { keyFig } = args;
                        const h1 = document.querySelector('h1');
                        let targetRect = null;
                        let hRects = [];
                        if (h1) {
                            h1.scrollIntoView({ behavior: 'instant', block: 'center' });
                            const r = h1.getBoundingClientRect();
                            targetRect = { x: r.x, y: r.y, w: r.width, h: r.height };
                            const range = document.createRange();
                            range.selectNodeContents(h1);
                            hRects = Array.from(range.getClientRects()).filter(cr => cr.width > 10 && cr.height > 8)
                                .map(cr => ({ x: cr.x, y: cr.y, w: cr.width, h: cr.height }));
                        }
                        // Clamp crop to upper page showing masthead + headline
                        const scrollY = window.scrollY;
                        const cropTop = Math.max(0, Math.min(scrollY, (targetRect ? targetRect.y + scrollY - 220 : 0)));
                        const cropLeft = Math.max(0, Math.min(180, (targetRect ? targetRect.x - 70 : 120)));
                        const cropW = Math.min(1280 - cropLeft, 960);
                        const cropH = 660;
                        window.scrollTo(0, cropTop);
                        const adj = (rr) => ({ x: rr.x - cropLeft, y: (rr.y + scrollY) - cropTop, w: rr.w ?? rr.width, h: rr.h ?? rr.height });
                        return {
                            clip: { x: cropLeft, y: 0, width: cropW, height: cropH },
                            phrase_rects: hRects.slice(0, 4).map(adj),
                            number_rect: null,
                        };
                    }"""
                    geom = page.evaluate(locate_js, {"keyFig": key_fig})
                else:
                    locate_js = """(args) => {
                        const { searchPhrases, keyFig } = args;
                        const norm = (s) => String(s || '').toLowerCase().replace(/[\u2010-\u2015]/g, '-').replace(/\\s+/g, ' ');
                        function findRangeForText(query, rootEl = document.body) {
                            if (!query || query.length < 2) return null;
                            const qNorm = norm(query);
                            const walker = document.createTreeWalker(rootEl || document.body, NodeFilter.SHOW_TEXT, {
                                acceptNode: (node) => {
                                    const p = node.parentElement;
                                    if (!p) return NodeFilter.FILTER_REJECT;
                                    const t = p.tagName.toLowerCase();
                                    if (t === 'script' || t === 'style' || t === 'noscript') return NodeFilter.FILTER_REJECT;
                                    const r = p.getBoundingClientRect();
                                    if (r.width === 0 || r.height === 0) return NodeFilter.FILTER_REJECT;
                                    return NodeFilter.FILTER_ACCEPT;
                                }
                            });
                            let node;
                            while ((node = walker.nextNode())) {
                                const raw = node.nodeValue || '';
                                const txtNorm = norm(raw);
                                const idx = txtNorm.indexOf(qNorm);
                                if (idx !== -1) {
                                    const range = document.createRange();
                                    // Map normalized index back onto raw node string reliably
                                    const firstTok = qNorm.split(' ')[0];
                                    const rawIdx = norm(raw).indexOf(firstTok);
                                    const startPos = Math.max(0, Math.min(raw.length - 1, idx));
                                    const endPos = Math.max(startPos + 1, Math.min(raw.length, startPos + query.length));
                                    try {
                                        range.setStart(node, rawIdx !== -1 && Math.abs(rawIdx - startPos) < 12 ? rawIdx : startPos);
                                        range.setEnd(node, endPos);
                                        const rects = Array.from(range.getClientRects()).filter(cr => cr.width > 6 && cr.height > 6);
                                        if (rects.length) return { el: node.parentElement, rects };
                                    } catch (e) {}
                                    const er = node.parentElement.getBoundingClientRect();
                                    return { el: node.parentElement, rects: [er] };
                                }
                            }
                            return null;
                        }

                        // Try exact search phrases first, then key figure, then article/h1
                        let found = null;
                        for (const p of searchPhrases) {
                            found = findRangeForText(p);
                            if (found) break;
                        }
                        let numFound = keyFig ? findRangeForText(keyFig, found ? found.el : document.body) : null;
                        if (!numFound && keyFig) numFound = findRangeForText(keyFig);
                        if (!numFound && keyFig) {
                            const digits = keyFig.replace(/[^0-9.,]/g, '');
                            if (digits.length >= 2) numFound = findRangeForText(digits, found ? found.el : document.body) || findRangeForText(digits);
                        }
                        if (!found && numFound) found = numFound;
                        if (!found) {
                            const h1 = document.querySelector('article h1, main h1, h1') || document.querySelector('article, main');
                            if (h1) {
                                const r = h1.getBoundingClientRect();
                                found = { el: h1, rects: [r] };
                            }
                        }
                        if (!found) return null;

                        found.el.scrollIntoView({ behavior: 'instant', block: 'center' });
                        // Re-query rects after scroll
                        const freshPhrase = searchPhrases.map((p) => findRangeForText(p)).find(Boolean) || found;
                        const freshNum = (keyFig ? (
                            findRangeForText(keyFig, freshPhrase.el) ||
                            findRangeForText(keyFig) ||
                            (keyFig.replace(/[^0-9.,]/g,'').length>=2 ? findRangeForText(keyFig.replace(/[^0-9.,]/g,''), freshPhrase.el) : null)
                        ) : null);

                        const primary = freshPhrase.rects[0];
                        const centerY = primary.y + primary.height / 2;
                        const centerX = primary.x + primary.width / 2;
                        // Slightly tighter single-column card crop when possible
                        const elBox = freshPhrase.el.closest('div, section, article, li, tr')?.getBoundingClientRect() || primary;
                        const cropW = Math.min(1280, Math.max(680, Math.min(920, elBox.width + 90)));
                        const cropH = Math.round(cropW * 0.66);
                        const cropLeft = Math.max(0, Math.min(1280 - cropW, (elBox.width < 820 ? elBox.x - 42 : centerX - cropW / 2)));
                        const cropTop = Math.max(0, Math.min(900 - cropH, centerY - cropH * 0.45));
                        const adj = (rr) => ({ x: rr.x - cropLeft, y: rr.y - cropTop, w: rr.w ?? rr.width, h: rr.h ?? rr.height });

                        return {
                            clip: { x: cropLeft, y: cropTop, width: cropW, height: cropH },
                            phrase_rects: freshPhrase.rects.slice(0, 6).map(adj),
                            number_rect: freshNum ? adj(freshNum.rects[0]) : null,
                        };
                    }"""
                    geom = page.evaluate(locate_js, {"searchPhrases": search_phrases, "keyFig": key_fig})

                if not geom or not geom.get("clip"):
                    print(f"Could not locate target text box on {domain}; using fallback card.")
                    CUTOUT_FALLBACK_LOG.append(f"{domain}: target bbox not found")
                    return None

                clip = geom["clip"]
                page.screenshot(path=str(out_img), clip=clip, timeout=CAPTURE_TIMEOUT_S * 1000)
                if not out_img.exists() or out_img.stat().st_size < 12_000:
                    CUTOUT_FALLBACK_LOG.append(f"{domain}: empty screenshot")
                    return None

                # Scale 2x device_scale_factor coordinates to actual PNG pixel dimensions
                with Image.open(out_img) as im:
                    pw, ph = im.size
                sx = pw / max(1.0, float(clip["width"]))
                sy = ph / max(1.0, float(clip["height"]))

                scaled_phrase = [
                    {"x": float(r["x"]) * sx, "y": float(r["y"]) * sy, "w": float(r["w"]) * sx, "h": float(r["h"]) * sy}
                    for r in (geom.get("phrase_rects") or [])
                    if r and r.get("w") is not None and r.get("h") is not None
                ]
                num_r = geom.get("number_rect")
                scaled_num = None
                if num_r and num_r.get("w") is not None and num_r.get("h") is not None:
                    nr_list = _normalize_rects(
                        [{"x": float(num_r["x"]) * sx, "y": float(num_r["y"]) * sy, "w": float(num_r["w"]) * sx, "h": float(num_r["h"]) * sy}],
                        pw, ph,
                    )
                    if nr_list:
                        scaled_num = nr_list[0]

                pub_date = recover_display_date(cutout)
                if pub_date == "Date unverified" and page_meta.get("pub"):
                    m_iso = re.search(r"(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])", page_meta["pub"])
                    if m_iso:
                        months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                        pub_date = f"{int(m_iso.group(3))} {months[int(m_iso.group(2))]} {m_iso.group(1)}"

                print(f"Captured real WEB screenshot ({cutout_type}) from {domain}: {pw}x{ph} px | bboxes={len(scaled_phrase)} | date={pub_date}")
                return {
                    "mode": f"web_{cutout_type}",
                    "image_path": out_img,
                    "width": pw,
                    "height": ph,
                    "phrase_rects": _normalize_rects(scaled_phrase, pw, ph),
                    "number_rect": scaled_num,
                    "published_date": pub_date,
                    "key_figure": key_fig,
                    "publisher": str(cutout.get("publisher") or domain).upper(),
                    "source_kind": str(cutout.get("source_kind") or "NEWS"),
                }
            finally:
                browser.close()
    except Exception as exc:
        print(f"Playwright capture failed on {domain} ({exc.__class__.__name__}: {str(exc)[:100]})")
        CUTOUT_FALLBACK_LOG.append(f"{domain}: {exc.__class__.__name__}")
        return None


def capture_pdf_cutout(cutout: dict[str, Any], out_img: Path) -> dict[str, Any] | None:
    """Render high-DPI PyMuPDF crop of exact matching passage/stat with page.search_for() rects."""
    url = str(cutout.get("url") or "").strip()
    domain = urlparse(url).netloc.replace("www.", "")
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))

    try:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore

        t0 = time.monotonic()
        resp = requests.get(url, headers={"User-Agent": DESKTOP_UA}, timeout=(8, 10), stream=True)
        if not resp.ok:
            CUTOUT_FALLBACK_LOG.append(f"{domain} (PDF): HTTP {resp.status_code}")
            return None
        chunks, size = [], 0
        for chunk in resp.iter_content(chunk_size=128 * 1024):
            chunks.append(chunk)
            size += len(chunk)
            if size > 25 * 1024 * 1024:
                break
            if (time.monotonic() - t0) > CAPTURE_TIMEOUT_S:
                CUTOUT_FALLBACK_LOG.append(f"{domain} (PDF): download timeout ({CAPTURE_TIMEOUT_S}s)")
                return None
        data = b"".join(chunks)
        if not data.startswith(b"%PDF"):
            CUTOUT_FALLBACK_LOG.append(f"{domain} (PDF): not valid PDF")
            return None

        doc = fitz.open(stream=data, filetype="pdf")
        try:
            search_terms = _pick_search_tokens(phrase, quote)
            if key_fig:
                search_terms.append(key_fig)
            best_page_idx = 0
            best_rects: list[Any] = []
            num_rect_pdf = None

            for p_idx in range(min(len(doc), 35)):
                pg = doc[p_idx]
                for term in search_terms:
                    found = pg.search_for(term, quads=False)
                    if found:
                        best_page_idx = p_idx
                        best_rects = found[:8]
                        break
                if best_rects:
                    if key_fig:
                        nf = pg.search_for(key_fig, quads=False)
                        if nf:
                            num_rect_pdf = nf[0]
                    break

            pg = doc[best_page_idx]
            pw_pt, ph_pt = pg.rect.width, pg.rect.height
            if best_rects:
                min_x = min(r.x0 for r in best_rects)
                min_y = min(r.y0 for r in best_rects)
                max_x = max(r.x1 for r in best_rects)
                max_y = max(r.y1 for r in best_rects)
                cy = (min_y + max_y) / 2.0
                cx = (min_x + max_x) / 2.0
                crop_w_pt = min(pw_pt, max(360.0, pw_pt * 0.88))
                crop_h_pt = min(ph_pt, crop_w_pt * 0.68)
                x0 = max(0.0, min(pw_pt - crop_w_pt, cx - crop_w_pt / 2.0))
                y0 = max(0.0, min(ph_pt - crop_h_pt, cy - crop_h_pt * 0.48))
                clip_rect = fitz.Rect(x0, y0, x0 + crop_w_pt, y0 + crop_h_pt)
            else:
                clip_rect = fitz.Rect(0, 0, pw_pt, min(ph_pt, pw_pt * 0.72))

            dpi = 240
            scale = dpi / 72.0
            pix = pg.get_pixmap(dpi=dpi, clip=clip_rect, alpha=False)
            pix.save(str(out_img))

            phrase_boxes = []
            for r in best_rects:
                phrase_boxes.append({
                    "x": (r.x0 - clip_rect.x0) * scale,
                    "y": (r.y0 - clip_rect.y0) * scale,
                    "w": (r.x1 - r.x0) * scale,
                    "h": (r.y1 - r.y0) * scale,
                })
            num_box = None
            if num_rect_pdf:
                nl = _normalize_rects([{
                    "x": (num_rect_pdf.x0 - clip_rect.x0) * scale,
                    "y": (num_rect_pdf.y0 - clip_rect.y0) * scale,
                    "w": (num_rect_pdf.x1 - num_rect_pdf.x0) * scale,
                    "h": (num_rect_pdf.y1 - num_rect_pdf.y0) * scale,
                }], pix.width, pix.height)
                if nl:
                    num_box = nl[0]

            pub_date = recover_display_date(cutout)
            print(f"Captured real PDF crop from {domain} (p.{best_page_idx + 1}): {pix.width}x{pix.height} px | bboxes={len(phrase_boxes)} | date={pub_date}")
            return {
                "mode": "pdf_crop",
                "image_path": out_img,
                "width": pix.width,
                "height": pix.height,
                "phrase_rects": _normalize_rects(phrase_boxes, pix.width, pix.height),
                "number_rect": num_box,
                "published_date": pub_date,
                "key_figure": key_fig,
                "publisher": str(cutout.get("publisher") or domain).upper(),
                "source_kind": "REPORT/PDF",
                "page_num": best_page_idx + 1,
            }
        finally:
            doc.close()
    except Exception as exc:
        print(f"PDF capture failed on {domain} ({exc.__class__.__name__})")
        CUTOUT_FALLBACK_LOG.append(f"{domain} (PDF): {exc.__class__.__name__}")
        return None


def capture_youtube_cutout(cutout: dict[str, Any], out_img: Path) -> dict[str, Any] | None:
    """Render authentic dark YouTube player/evidence card using real i.ytimg.com thumbnail (never live playback)."""
    url = str(cutout.get("url") or "").strip()
    vid = extract_youtube_video_id(url)
    if not vid:
        return None

    thumb_bytes: bytes | None = None
    for variant in ("maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg"):
        try:
            r = requests.get(f"https://i.ytimg.com/vi/{vid}/{variant}", timeout=10)
            if r.ok and len(r.content) > 6000:
                thumb_bytes = r.content
                break
        except Exception:
            continue

    channel = "YouTube Video"
    title = str(cutout.get("headline") or "Verified Video Source").strip()
    try:
        oe = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"},
            timeout=6,
        )
        if oe.ok:
            data = oe.json()
            channel = str(data.get("author_name") or channel)
            if len(title) < 10:
                title = str(data.get("title") or title)
    except Exception:
        pass

    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))
    pub_date = recover_display_date(cutout)

    # Render crisp 1600x1120 dark player card with exact quote/phrase/number pixel bboxes
    W, H = 1600, 1120
    img = Image.new("RGBA", (W, H), (14, 15, 19, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Top thumbnail strip (real video frame from i.ytimg.com)
    thumb_h = 560
    if thumb_bytes:
        th = Image.open(io.BytesIO(thumb_bytes)).convert("RGB")
        ratio = th.width / max(1, th.height)
        dst_ratio = W / thumb_h
        if ratio > dst_ratio:
            nh = thumb_h
            nw = int(round(nh * ratio))
        else:
            nw = W
            nh = int(round(nw / ratio))
        th = th.resize((nw, nh), Image.Resampling.LANCZOS)
        th = th.crop(((nw - W) // 2, (nh - thumb_h) // 2, (nw + W) // 2, (nh + thumb_h) // 2))
        img.paste(th, (0, 0))
    else:
        draw.rectangle((0, 0, W, thumb_h), fill=(26, 28, 34, 255))

    # Subtle bottom gradient over thumbnail + sleek dark play badge + progress scrub line
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for row in range(thumb_h // 2, thumb_h, 3):
        a = int(230 * (((row - thumb_h / 2) / (thumb_h / 2)) ** 1.3))
        gdraw.rectangle((0, row, W, min(thumb_h, row + 3)), fill=(14, 15, 19, a))
    img = Image.alpha_composite(img, grad)
    draw = ImageDraw.Draw(img, "RGBA")

    # Subtle play emblem centered
    px, py = W // 2, thumb_h // 2 - 12
    draw.ellipse((px - 52, py - 52, px + 52, py + 52), fill=(10, 10, 12, 185), outline=(255, 255, 255, 190), width=4)
    draw.polygon([(px - 16, py - 24), (px - 16, py + 24), (px + 26, py)], fill=(212, 175, 55, 255))
    # YouTube scrub bar
    draw.rectangle((0, thumb_h - 6, W, thumb_h), fill=(255, 255, 255, 50))
    draw.rectangle((0, thumb_h - 6, int(W * 0.42), thumb_h), fill=(212, 175, 55, 255))

    # Metadata strip
    f_meta = get_font("inter", 28, weight=600)
    f_title = get_font("dmsans", 42, weight=700)
    f_quote = get_font("playfair", 38, weight=500)
    draw_tracked_text(draw, (64, thumb_h + 36), f"{channel.upper()}  ·  YOUTUBE  ·  {pub_date.upper()}", f_meta, GOLD, tracking=1.6)

    t_lines = wrap_lines(draw, title, f_title, W - 128)[:2]
    ty = thumb_h + 88
    for tl in t_lines:
        draw.text((64, ty), tl, font=f_title, fill=WHITE)
        ty += 52

    draw.rectangle((64, ty + 10, W - 64, ty + 12), fill=(255, 255, 255, 36))
    qy = ty + 38
    q_lines = wrap_lines(draw, f'"{quote}"', f_quote, W - 140)[:4]
    phrase_tokens = [tok for tok in re.findall(r"[a-z0-9]+", phrase.lower()) if len(tok) > 2]
    fig_digits = re.sub(r"[^0-9.]", "", key_fig)
    phrase_rects: list[tuple[int, int, int, int]] = []
    num_rect: tuple[int, int, int, int] | None = None

    for qi, ql in enumerate(q_lines):
        lw = int(draw.textlength(ql, font=f_quote))
        draw.text((68, qy), ql, font=f_quote, fill=(238, 240, 244, 255))
        ql_low = ql.lower()
        overlap = sum(1 for tok in phrase_tokens if tok in ql_low)
        if (phrase_tokens and overlap >= min(2, len(phrase_tokens))) or (not phrase_tokens and qi == 0):
            phrase_rects.append((60, qy - 4, 78 + lw, qy + 48))
        if fig_digits and len(fig_digits) >= 2 and fig_digits in ql.replace(",", ""):
            m = re.search(re.escape(key_fig.split()[0]), ql, re.IGNORECASE) or re.search(r"[\d,]+(?:\.\d+)?", ql)
            if m:
                x_off = int(draw.textlength(ql[:m.start()], font=f_quote))
                span_w = int(draw.textlength(m.group(0), font=f_quote))
                num_rect = (62 + x_off, qy - 4, 76 + x_off + span_w, qy + 48)
        qy += 56

    out_img.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_img, format="PNG")
    print(f"Captured YouTube evidence card ({channel}, {vid}): {W}x{H} px | thumb={'yes' if thumb_bytes else 'no'} | date={pub_date}")
    return {
        "mode": "youtube_card",
        "image_path": out_img,
        "width": W,
        "height": H,
        "phrase_rects": phrase_rects or [(60, ty + 34, W - 120, ty + 88)],
        "number_rect": num_rect,
        "published_date": pub_date,
        "key_figure": key_fig,
        "publisher": channel.upper(),
        "source_kind": "VIDEO",
    }


def render_fallback_cutout(cutout: dict[str, Any], out_img: Path, tone_accent: str = "gold") -> dict[str, Any]:
    """Cleaned high-resolution editorial poster fallback (used on 403/paywall/Cloudflare blocks)."""
    W, H = 1600, 1060
    is_crimson = tone_accent == "crimson"
    bar_rgb = CRIMSON if is_crimson else GOLD
    pub = str(cutout.get("publisher") or urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "") or "SOURCE").upper()
    kind = str(cutout.get("source_kind") or "WEB").upper()
    pub_date = recover_display_date(cutout)
    headline = normalize_excerpt_text(str(cutout.get("headline") or "Verified Source Excerpt"))
    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))
    host = urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "")

    # Refined warm-archival light-newspaper / cream contrast poster (editorial credibility!)
    img = Image.new("RGBA", (W, H), (245, 241, 233, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    # Subtle paper texture grain (zero flapping animation!)
    rng = random.Random(42)
    for _ in range(9000):
        px, py = rng.randrange(0, W), rng.randrange(0, H)
        s = rng.randrange(222, 240)
        draw.point((px, py), fill=(s, s - 3, s - 9, 90))

    draw.rectangle((0, 0, W, 14), fill=bar_rgb)
    f_badge = get_font("inter", 26, weight=700)
    f_head = get_font("playfair", 56, weight=700)
    f_quote = get_font("dmsans", 40, weight=500)
    f_foot = get_font("inter", 24, weight=500)

    draw_tracked_text(draw, (84, 62), f"{kind}  ·  {pub}  ·  {pub_date.upper()}", f_badge, (72, 66, 56, 255), tracking=2.0)
    draw.rectangle((84, 114, W - 84, 118), fill=(26, 26, 28, 220))
    draw.rectangle((84, 124, W - 84, 125), fill=(26, 26, 28, 120))

    hy = 166
    for hl in wrap_lines(draw, headline, f_head, W - 168)[:3]:
        draw.text((84, hy), hl, font=f_head, fill=(18, 18, 20, 255))
        hy += 70

    draw.rectangle((84, hy + 18, 240, hy + 24), fill=bar_rgb)
    qy = hy + 62
    q_lines = wrap_lines(draw, f'"{quote}"', f_quote, W - 196)[:5]
    phrase_tokens = [tok for tok in re.findall(r"[a-z0-9]+", phrase.lower()) if len(tok) > 2]
    fig_digits = re.sub(r"[^0-9.]", "", key_fig)
    phrase_rects: list[tuple[int, int, int, int]] = []
    num_rect: tuple[int, int, int, int] | None = None

    for qi, ql in enumerate(q_lines):
        lw = int(draw.textlength(ql, font=f_quote))
        draw.text((92, qy), ql, font=f_quote, fill=(32, 34, 38, 255))
        ql_low = ql.lower()
        overlap = sum(1 for tok in phrase_tokens if tok in ql_low)
        if (phrase_tokens and overlap >= min(2, len(phrase_tokens))) or (not phrase_tokens and qi == 0):
            phrase_rects.append((84, qy - 4, 102 + lw, qy + 50))
        if fig_digits and len(fig_digits) >= 2 and fig_digits in ql.replace(",", ""):
            m = re.search(re.escape(key_fig.split()[0]), ql, re.IGNORECASE) or re.search(r"[\d,]+(?:\.\d+)?", ql)
            if m:
                x_off = int(draw.textlength(ql[:m.start()], font=f_quote))
                span_w = int(draw.textlength(m.group(0), font=f_quote))
                num_rect = (86 + x_off, qy - 4, 100 + x_off + span_w, qy + 50)
        qy += 60

    draw.rectangle((84, H - 96, W - 84, H - 94), fill=(26, 26, 28, 70))
    draw.text((84, H - 72), f"ARCHIVAL SUMMARY CARD  ·  {host[:60]}", font=f_foot, fill=(92, 88, 80, 255))

    out_img.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_img, format="PNG")
    print(f"Rendered cleaned archival fallback card for {host}: {W}x{H} px | date={pub_date}")
    return {
        "mode": "editorial_fallback",
        "image_path": out_img,
        "width": W,
        "height": H,
        "phrase_rects": phrase_rects or [(84, hy + 56, W - 180, hy + 114)],
        "number_rect": num_rect,
        "published_date": pub_date,
        "key_figure": key_fig,
        "publisher": pub,
        "source_kind": kind,
    }


def build_cutout_capture(scene: dict[str, Any], out_img: Path) -> dict[str, Any] | None:
    cutout = scene.get("article_cutout") or {}
    if not cutout.get("show"):
        return None
    url = str(cutout.get("url") or "").strip()
    is_yt = bool(extract_youtube_video_id(url)) or str(cutout.get("source_type") or "").lower() == "video"
    is_pdf = urlparse(url).path.lower().endswith(".pdf") or "_pdf" in urlparse(url).path.lower()

    result = None
    if is_yt:
        result = capture_youtube_cutout(cutout, out_img)
    elif is_pdf:
        result = capture_pdf_cutout(cutout, out_img)
    else:
        result = capture_web_cutout(cutout, out_img)

    if result is None:
        result = render_fallback_cutout(cutout, out_img, tone_accent=str(scene.get("tone_accent") or "gold"))
    return result


# ---------------------------------------------------------------------------
# 4. Active "Pointing Out" Cutout Animator (tilt + spotlight + sweep + ring + arrow)
# ---------------------------------------------------------------------------

def _hand_drawn_ring(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], progress: float, color: tuple[int, int, int, int], width: int = 5) -> None:
    if progress <= 0.0:
        return
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    rx = max(24.0, (x1 - x0) / 2.0 + 18.0)
    ry = max(18.0, (y1 - y0) / 2.0 + 14.0)
    steps = 56
    max_step = max(2, int(steps * clamp(progress)))
    pts = []
    for i in range(max_step + 1):
        ang = -math.pi * 0.65 + (i / steps) * (math.pi * 2.12)
        wobble = 1.0 + 0.045 * math.sin(i * 0.85)
        pts.append((cx + math.cos(ang) * rx * wobble, cy + math.sin(ang) * ry * wobble))
    if len(pts) >= 2:
        draw.line(pts, fill=color, width=width, joint="curve")


def _draw_pointer_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[float, float],
    end: tuple[float, float],
    progress: float,
    color: tuple[int, int, int, int],
    width: int = 4,
) -> None:
    p = clamp(progress)
    if p <= 0.02:
        return
    sx, sy = start
    ex, ey = end
    # Smooth slight arc control point
    mx = (sx + ex) / 2.0
    my = min(sy, ey) - 18.0
    segs = 28
    max_i = max(2, int(segs * p))
    pts = []
    for i in range(max_i + 1):
        u = i / segs
        px = (1 - u) ** 2 * sx + 2 * (1 - u) * u * mx + u ** 2 * ex
        py = (1 - u) ** 2 * sy + 2 * (1 - u) * u * my + u ** 2 * ey
        pts.append((px, py))
    if p > 0.82 and len(pts) >= 3:
        ax, ay = pts[-1]
        bx, by = pts[-3]
        ang = math.atan2(ay - by, ax - bx)
        hl = 17.0
        left = (ax - hl * math.cos(ang - 0.50), ay - hl * math.sin(ang - 0.50))
        right = (ax - hl * math.cos(ang + 0.50), ay - hl * math.sin(ang + 0.50))
        draw.line(pts, fill=(10, 10, 12, 175), width=width + 4, joint="curve")
        draw.line(pts, fill=color, width=width, joint="curve")
        draw.polygon([(ax, ay), left, right], fill=color)
    else:
        draw.line(pts, fill=(10, 10, 12, 175), width=width + 4, joint="curve")
        draw.line(pts, fill=color, width=width, joint="curve")


def compose_cutout_frame(
    src_img: Image.Image,
    cap_meta: dict[str, Any],
    scene: dict[str, Any],
    t: float,
    duration: float,
    *,
    force_state: dict[str, float] | None = None,
) -> Image.Image:
    """Compose a full 1080x1920 transparent RGBA layer containing the actively animated real cutout."""
    cutout = scene.get("article_cutout") or {}
    is_crimson = scene.get("tone_accent") == "crimson"
    accent_rgb = CRIMSON_RGB if is_crimson else GOLD_RGB
    accent_rgba = (*accent_rgb, 255)

    # Animation timeline (overridden cleanly for deterministic QA keyframe exports)
    if force_state:
        enter_p = force_state.get("enter", 1.0)
        dim_p = force_state.get("dim", 1.0)
        sweep_p = force_state.get("sweep", 1.0)
        ring_p = force_state.get("ring", 1.0)
        zoom_p = force_state.get("zoom", 0.5)
    else:
        enter_p = ease_out_cubic(t / 0.55)
        dim_p = ease_in_out_cubic((t - 0.35) / 0.48)
        sweep_p = ease_out_cubic((t - 0.72) / 0.85)
        ring_p = ease_out_cubic((t - 1.38) / 0.72)
        zoom_p = ease_in_out_cubic((t - 0.40) / max(1.5, duration - 0.6))

    # Fit screenshot cleanly inside Primary Optical Focus Zone (X=76..878, Y=365..1010)
    card_max_w = FOCUS_W - 12  # 790 px
    card_max_h = FOCUS_H - 96  # 549 px (leaves clean room for floating stat pill & shadow)
    sw, sh = src_img.size
    fit_scale = min(card_max_w / max(1, sw), card_max_h / max(1, sh))
    dw = int(round(sw * fit_scale))
    dh = int(round(sh * fit_scale))

    # Gentle camera punch-in toward highlighted region (1.00x -> 1.09x)
    zoom = 1.0 + 0.09 * zoom_p
    crop_w = sw / zoom
    crop_h = sh / zoom
    p_rects = cap_meta.get("phrase_rects") or []
    n_rect = cap_meta.get("number_rect")
    anchor = n_rect if (n_rect and ring_p > 0.1) else (p_rects[0] if p_rects else (sw * 0.25, sh * 0.35, sw * 0.75, sh * 0.55))
    ax = (anchor[0] + anchor[2]) / 2.0
    ay = (anchor[1] + anchor[3]) / 2.0
    cx0 = clamp(ax - crop_w / 2.0, 0.0, max(0.0, sw - crop_w))
    cy0 = clamp(ay - crop_h / 2.0, 0.0, max(0.0, sh - crop_h))

    # Work at internal card pixels then scale smoothly to dw x dh
    card_rgb = src_img.crop((cx0, cy0, cx0 + crop_w, cy0 + crop_h)).resize((dw, dh), Image.Resampling.LANCZOS).convert("RGBA")

    def map_rect(r: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        rx0 = int(round((r[0] - cx0) * (dw / crop_w)))
        ry0 = int(round((r[1] - cy0) * (dh / crop_h)))
        rx1 = int(round((r[2] - cx0) * (dw / crop_w)))
        ry1 = int(round((r[3] - cy0) * (dh / crop_h)))
        return (rx0, ry0, rx1, ry1)

    mapped_phrases = [map_rect(r) for r in p_rects]
    mapped_num = map_rect(n_rect) if n_rect else None

    # Spotlight dim: darken non-cited screenshot surface to ~48% brightness while keeping cited area bright!
    if dim_p > 0.02 and (mapped_phrases or mapped_num):
        dim_layer = Image.new("RGBA", (dw, dh), (6, 8, 12, int(132 * dim_p)))
        mask_draw = ImageDraw.Draw(dim_layer, "RGBA")
        # Carve out bright spotlight boxes around cited phrase + key figure
        for mr in mapped_phrases:
            mask_draw.rounded_rectangle((mr[0] - 10, mr[1] - 8, mr[2] + 10, mr[3] + 8), radius=8, fill=(0, 0, 0, 0))
        if mapped_num:
            mask_draw.rounded_rectangle((mapped_num[0] - 16, mapped_num[1] - 12, mapped_num[2] + 16, mapped_num[3] + 12), radius=10, fill=(0, 0, 0, 0))
        dim_layer = dim_layer.filter(ImageFilter.GaussianBlur(radius=6))
        card_rgb = Image.alpha_composite(card_rgb, dim_layer)

    # Animated translucent #D4AF37 gold highlighter sweep across exact DOM/PDF rects
    if sweep_p > 0.01 and mapped_phrases:
        hl_layer = Image.new("RGBA", (dw, dh), (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(hl_layer, "RGBA")
        # Distribute sweep progress sequentially across multi-line phrase rects
        n = len(mapped_phrases)
        for i, mr in enumerate(mapped_phrases):
            local_p = clamp((sweep_p * n) - i)
            if local_p <= 0:
                continue
            x0, y0, x1, y1 = mr
            ex = int(round(x0 + (x1 - x0) * local_p))
            hdraw.rounded_rectangle(
                (x0 - 4, y0 - 3, ex + 4, y1 + 3),
                radius=5,
                fill=(*GOLD_RGB, 108),
            )
            # Crisp bottom underline sweep accent
            hdraw.rectangle((x0 - 2, y1 + 2, ex + 2, y1 + 5), fill=(*accent_rgb, 235))
        card_rgb = Image.alpha_composite(card_rgb, hl_layer)

    # Hand-drawn-style animated ring around the key stat/number
    ring_target = mapped_num or (mapped_phrases[0] if (ring_p > 0.05 and mapped_phrases and cap_meta.get("key_figure")) else None)
    if ring_p > 0.02 and ring_target:
        ring_layer = Image.new("RGBA", (dw, dh), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(ring_layer, "RGBA")
        _hand_drawn_ring(rdraw, ring_target, ring_p, accent_rgba, width=5)
        card_rgb = Image.alpha_composite(card_rgb, ring_layer)

    # Rounded card mask + crisp hairline border
    card_mask = Image.new("L", (dw, dh), 0)
    ImageDraw.Draw(card_mask).rounded_rectangle((0, 0, dw - 1, dh - 1), radius=18, fill=255)
    rounded_card = Image.new("RGBA", (dw, dh), (0, 0, 0, 0))
    rounded_card.paste(card_rgb, (0, 0), mask=card_mask)
    bdraw = ImageDraw.Draw(rounded_card, "RGBA")
    bdraw.rounded_rectangle((1, 1, dw - 2, dh - 2), radius=18, outline=(*accent_rgb, 155), width=2)

    # Compose deep drop shadow on slightly padded frame before rotating (±1.6° easing toward level)
    pad = 44
    framed = Image.new("RGBA", (dw + pad * 2, dh + pad * 2), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", framed.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh_layer).rounded_rectangle((pad + 4, pad + 18, pad + dw + 4, pad + dh + 18), radius=20, fill=(0, 0, 0, 190))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=18))
    framed = Image.alpha_composite(framed, sh_layer)
    framed.alpha_composite(rounded_card, (pad, pad))

    # Subtle documentary tilt that eases cleanly toward level as camera pushes in
    tilt_deg = (1.6 if scene.get("scene", 1) % 2 == 0 else -1.6) * (1.0 - 0.85 * enter_p)
    if abs(tilt_deg) > 0.06:
        framed = framed.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)

    # Opacity fade-in on entrance
    if enter_p < 0.99:
        alpha = framed.getchannel("A").point(lambda a: int(a * enter_p))
        framed.putalpha(alpha)

    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    focus_cx = (FOCUS_X0 + FOCUS_X1) // 2
    focus_cy = (FOCUS_Y0 + FOCUS_Y1) // 2 + 24
    slide_offset_y = int(round((1.0 - enter_p) * 52))
    paste_x = focus_cx - framed.width // 2
    paste_y = focus_cy - framed.height // 2 + slide_offset_y
    canvas.alpha_composite(framed, (paste_x, paste_y))

    # Floating stat callout tag + animated leader arrow connecting to highlighted number!
    key_fig = str(cutout.get("callout_value") or cap_meta.get("key_figure") or "").strip()
    callout_lbl = str(cutout.get("callout_label") or scene.get("metric_badge") or "").strip()
    if ring_p > 0.25 and key_fig:
        arrow_p = ease_out_cubic((ring_p - 0.25) / 0.75)
        draw = ImageDraw.Draw(canvas, "RGBA")
        f_val = get_font("oswald", 42, weight=700)
        f_lbl = get_font("inter", 19, weight=600)
        val_txt = key_fig.upper()
        lbl_txt = callout_lbl.upper()[:24] if callout_lbl else format_pill_date(cap_meta.get("published_date", ""), cap_meta.get("source_kind", "WEB")).upper()
        vw = text_width_tracked(draw, val_txt, f_val, 0.8)
        lw = text_width_tracked(draw, lbl_txt, f_lbl, 1.4)
        pill_w = int(max(vw, lw) + 48)
        pill_h = 102

        # Place callout cleanly inside Focus Zone top-right corner clear of SAFE_RIGHT=888
        px0 = min(FOCUS_X1 - pill_w, max(FOCUS_X0 + 16, FOCUS_X1 - pill_w - 6))
        py0 = max(FOCUS_Y0 + 6, paste_y + pad - 60)
        px1 = px0 + pill_w
        py1 = py0 + pill_h

        # Arrow target: exact upper-right rim of the hand-drawn ring around the cited number
        if ring_target:
            rcx = paste_x + (framed.width - dw) / 2.0 + (ring_target[0] + ring_target[2]) / 2.0
            rcy = paste_y + (framed.height - dh) / 2.0 + (ring_target[1] + ring_target[3]) / 2.0
            rrx = max(24.0, (ring_target[2] - ring_target[0]) / 2.0 + 18.0)
            rry = max(18.0, (ring_target[3] - ring_target[1]) / 2.0 + 14.0)
            tx = clamp(rcx + rrx * 0.12, FOCUS_X0 + 28, FOCUS_X1 - 28)
            ty = clamp(rcy - rry - 4, py1 + 20, FOCUS_Y1 - 24)
            _draw_pointer_arrow(draw, (px0 + 22, py1 + 2), (tx, ty), arrow_p, accent_rgba, width=4)

        # Callout card with crisp spacing between big figure & sub-label
        pill_img = Image.new("RGBA", (pill_w + 18, pill_h + 18), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill_img, "RGBA")
        pd.rounded_rectangle((9, 12, pill_w + 9, pill_h + 12), radius=12, fill=(0, 0, 0, 185))
        pill_img = pill_img.filter(ImageFilter.GaussianBlur(radius=6))
        pd = ImageDraw.Draw(pill_img, "RGBA")
        pd.rounded_rectangle((9, 9, pill_w + 9, pill_h + 9), radius=12, fill=(14, 15, 20, 248), outline=accent_rgba, width=2)
        pd.rectangle((9, 21, 15, pill_h - 3), fill=accent_rgba)
        draw_tracked_text(pd, (28, 12), val_txt, f_val, WHITE, tracking=0.8)
        draw_tracked_text(pd, (28, 69), lbl_txt, f_lbl, accent_rgba, tracking=1.4)
        if arrow_p < 0.99:
            pill_img.putalpha(pill_img.getchannel("A").point(lambda a: int(a * arrow_p)))
        canvas.alpha_composite(pill_img, (px0 - 9, py0 - 9))

    return canvas


# ---------------------------------------------------------------------------
# 5. Scene Eyebrow Strip + Kinetic Micro-Text Beats (Zero Topic Slides!)
# ---------------------------------------------------------------------------

def render_eyebrow_strip(
    scene: dict[str, Any],
    cap_meta: dict[str, Any] | None,
    pillar_id: int,
    out_path: Path,
) -> Path:
    """Minimal safe-zone micro-strip strictly inside Y=296..350, X=76..878 (NO 'SCENE X/5' labels!)."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    is_crimson = scene.get("tone_accent") == "crimson"
    accent = CRIMSON if is_crimson else GOLD

    f_eye = get_font("inter", 22, weight=700)
    f_pill = get_font("inter", 20, weight=600)

    if cap_meta:
        pub = str(cap_meta.get("publisher") or "SOURCE").upper()[:24]
        pub_date = str(cap_meta.get("published_date") or "Date unverified").upper()
        kind = str(cap_meta.get("source_kind") or "NEWS").upper()
        left_txt = f"{pub}  ·  {pub_date}"
        pill_txt = kind
    else:
        pillar_tags = {1: "HIDDEN SHIFTS", 2: "LEVERAGE & STRATEGY", 3: "PSYCHOLOGY & HABITS"}
        left_txt = pillar_tags.get(pillar_id, "INVESTIGATIVE BRIEF")
        # Optional dated study/forecast pill if metric or scene cites a year
        spoken = str(scene.get("spoken_text") or "")
        yr = re.search(r"\b(20\d{2})\b", spoken)
        pill_txt = f"{yr.group(1)} DATA" if yr else ""

    y_mid = EYEBROW_Y0 + 14
    draw.rectangle((FOCUS_X0, y_mid + 3, FOCUS_X0 + 5, y_mid + 27), fill=accent)
    draw_tracked_text(draw, (FOCUS_X0 + 18, y_mid + 2), left_txt, f_eye, MUTED, tracking=1.6)

    if pill_txt:
        pw = text_width_tracked(draw, pill_txt, f_pill, 1.3) + 28
        px1 = FOCUS_X1
        px0 = px1 - pw
        draw.rounded_rectangle((px0, y_mid - 2, px1, y_mid + 32), radius=7, fill=(14, 16, 20, 195), outline=(*accent[:3], 150), width=1)
        draw_tracked_text(draw, (px0 + 14, y_mid + 4), pill_txt, f_pill, accent, tracking=1.3)

    # Very subtle hairline divider under eyebrow
    draw.rectangle((FOCUS_X0, EYEBROW_Y1 - 4, FOCUS_X1, EYEBROW_Y1 - 3), fill=(255, 255, 255, 34))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def render_kinetic_beat_frame(
    scene: dict[str, Any],
    t: float,
    duration: float,
    *,
    is_closing: bool = False,
    force_alpha: float | None = None,
) -> Image.Image:
    """Short kinetic text beat (2-5 words OR 1 key figure) — appears on beat, holds, clears cleanly."""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    is_crimson = scene.get("tone_accent") == "crimson"
    accent = CRIMSON if is_crimson else GOLD

    # Smooth fade/rise in & clean exit before scene end (never frozen 10-12s slide!)
    if force_alpha is not None:
        alpha_p = force_alpha
        rise_p = 1.0
    else:
        in_p = ease_out_cubic(t / 0.48)
        hold_end = min(duration - 0.5, 4.4 if not is_closing else duration - 0.3)
        out_p = 1.0 - ease_in_out_cubic((t - hold_end) / 0.55) if t > hold_end else 1.0
        alpha_p = clamp(in_p * out_p)
        rise_p = in_p

    if alpha_p <= 0.01:
        return canvas

    draw = ImageDraw.Draw(canvas, "RGBA")
    focus_cx = (FOCUS_X0 + FOCUS_X1) // 2
    focus_cy = (FOCUS_Y0 + FOCUS_Y1) // 2

    metric = str(scene.get("metric_badge") or "").strip().upper()
    headline = str(scene.get("on_screen_text") or "").strip()
    short_words = headline.split()[:5]
    short_text = " ".join(short_words)

    if is_closing:
        # Thought-provoking closing question rendered in refined Playfair Display serif!
        spoken = str(scene.get("spoken_text") or "")
        q_match = re.search(r"([^.?!]*\?)\s*$", spoken)
        display_q = q_match.group(1).strip() if q_match else (short_text or headline)
        if len(display_q.split()) > 12:
            display_q = " ".join(display_q.split()[:12]) + "…"
        f_kicker = get_font("inter", 22, weight=700)
        f_q = get_font("playfair", 62, weight=600)
        k_txt = "CONSIDER THIS"
        kw = text_width_tracked(draw, k_txt, f_kicker, 3.0)
        draw_tracked_text(draw, (focus_cx - kw / 2.0, focus_cy - 175), k_txt, f_kicker, accent, tracking=3.0)
        draw.rectangle((focus_cx - 48, focus_cy - 134, focus_cx + 48, focus_cy - 131), fill=accent)
        q_lines = wrap_lines(draw, display_q, f_q, FOCUS_W - 60)[:4]
        qy = focus_cy - int(len(q_lines) * 38) + int((1.0 - rise_p) * 32)
        for ql in q_lines:
            lw = draw.textlength(ql, font=f_q)
            # Soft dark shadow behind text
            draw.text((focus_cx - lw / 2.0 + 3, qy + 4), ql, font=f_q, fill=(0, 0, 0, 185))
            draw.text((focus_cx - lw / 2.0, qy), ql, font=f_q, fill=WHITE)
            qy += 74
    elif metric and any(ch.isdigit() for ch in metric):
        # High-impact kinetic figure (Oswald ExtraBold) + tight 2-3 word label
        fig_match = re.search(r"(?:[₹$]\s*)?[\d,.–-]+\s*(?:GW|MW|TW|TWh|CR|%|B|M)?", metric, re.IGNORECASE)
        big_num = fig_match.group(0).strip() if fig_match else metric
        sub_lbl = metric.replace(big_num, "").strip(" ·-+") or short_text.upper()

        f_big = get_font("oswald", 156, weight=700)
        bw = text_width_tracked(draw, big_num, f_big, 2.0)
        if bw > FOCUS_W - 40:
            f_big = get_font("oswald", int(156 * (FOCUS_W - 40) / max(1, bw)), weight=700)
            bw = text_width_tracked(draw, big_num, f_big, 2.0)
        by = focus_cy - 110 + int((1.0 - rise_p) * 36)

        # Warm breathing halo behind figure
        halo = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(halo)
        hdraw.ellipse((focus_cx - 260, by - 40, focus_cx + 260, by + 210), fill=(*accent[:3], 42))
        halo = halo.filter(ImageFilter.GaussianBlur(radius=56))
        canvas = Image.alpha_composite(canvas, halo)
        draw = ImageDraw.Draw(canvas, "RGBA")

        draw_tracked_text(draw, (focus_cx - bw / 2.0 + 4, by + 6), big_num, f_big, (0, 0, 0, 195), tracking=2.0)
        draw_tracked_text(draw, (focus_cx - bw / 2.0, by), big_num, f_big, accent, tracking=2.0)

        draw.rectangle((focus_cx - 56, by + f_big.size + 18, focus_cx + 56, by + f_big.size + 22), fill=WHITE)
        f_sub = get_font("inter", 30, weight=700)
        sw = text_width_tracked(draw, sub_lbl[:32], f_sub, 2.4)
        draw_tracked_text(draw, (focus_cx - sw / 2.0, by + f_big.size + 42), sub_lbl[:32], f_sub, WHITE, tracking=2.4)
    else:
        # Clean hook kinetic beat: max 2 lines, bold DM Sans with gold accent word
        f_hook = get_font("dmsans", 80, weight=800)
        lines = wrap_lines(draw, short_text.upper(), f_hook, FOCUS_W - 44)[:2]
        if len(lines) > 2:
            f_hook = get_font("dmsans", 66, weight=800)
            lines = wrap_lines(draw, short_text.upper(), f_hook, FOCUS_W - 44)[:2]
        line_h = int(f_hook.size * 1.12)
        total_h = len(lines) * line_h
        hy = focus_cy - total_h // 2 + int((1.0 - rise_p) * 34)
        accent_word = str(scene.get("accent_word") or "").strip()
        pattern = re.compile(rf"(?<!\w)({re.escape(accent_word)})(?!\w)", re.IGNORECASE) if accent_word else None
        for ln in lines:
            lw = draw.textlength(ln, font=f_hook)
            cx = focus_cx - lw / 2.0
            draw.text((cx + 3, hy + 5), ln, font=f_hook, fill=(0, 0, 0, 185))
            if not pattern:
                draw.text((cx, hy), ln, font=f_hook, fill=WHITE)
            else:
                for idx, part in enumerate(pattern.split(ln)):
                    if not part:
                        continue
                    draw.text((cx, hy), part, font=f_hook, fill=accent if idx % 2 == 1 else WHITE)
                    cx += draw.textlength(part, font=f_hook)
            hy += line_h
        draw.rectangle((focus_cx - 52, hy + 18, focus_cx + 52, hy + 23), fill=accent)

    if alpha_p < 0.99:
        canvas.putalpha(canvas.getchannel("A").point(lambda a: int(a * alpha_p)))
    return canvas


# ---------------------------------------------------------------------------
# 6. Word-Synced Captions in Sweet Spot (Y=1040..1220, X=192..888, zero boxes)
# ---------------------------------------------------------------------------

def render_caption_frame(words: list[str], active_idx: int) -> Image.Image:
    """Crisp white captions + #D4AF37 active word with 1.06x pop + feathered scrim (no bulky box!)."""
    frame = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame, "RGBA")
    base_size = 52
    font = get_font("dmsans", base_size, weight=800)
    lines = balanced_two_lines([w.upper() for w in words], draw, font, CAP_MAX_W - 24)
    if any(draw.textlength(" ".join(ln), font=font) > CAP_MAX_W - 12 for ln in lines):
        base_size = 44
        font = get_font("dmsans", base_size, weight=800)
        lines = balanced_two_lines([w.upper() for w in words], draw, font, CAP_MAX_W - 24)

    pop_font = get_font("dmsans", int(round(base_size * 1.06)), weight=800)
    line_h = int(round(base_size * 1.18))
    total_h = len(lines) * line_h
    y_start = (CAP_Y0 + CAP_Y1) // 2 - total_h // 2

    # Soft feathered dark scrim backing behind text (zero solid rectangle box!)
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    sdraw.ellipse((CAP_X0 - 52, y_start - 34, CAP_X1 + 52, y_start + total_h + 38), fill=(8, 9, 12, 166))
    scrim = scrim.filter(ImageFilter.GaussianBlur(radius=34))
    frame = Image.alpha_composite(frame, scrim)
    draw = ImageDraw.Draw(frame, "RGBA")

    global_i = 0
    for row_i, ln_words in enumerate(lines):
        space_w = draw.textlength(" ", font=font)
        word_fonts = []
        widths = []
        for offset, w in enumerate(ln_words):
            gi = global_i + offset
            is_active = gi == active_idx
            is_emphasis = bool(re.search(r"\d|₹|\$|%", w)) or len(w) >= 7
            use_f = pop_font if (is_active and is_emphasis) else (get_font("dmsans", int(round(base_size * 1.04)), weight=800) if is_active else font)
            word_fonts.append(use_f)
            widths.append(draw.textlength(w, font=use_f))
        row_w = sum(widths) + space_w * max(0, len(ln_words) - 1)
        # Keep strictly centered at X=540 inside CAP_X0..CAP_X1
        cx = CAP_CENTER_X - row_w / 2.0
        ry = y_start + row_i * line_h
        for offset, w in enumerate(ln_words):
            gi = global_i + offset
            is_active = gi == active_idx
            use_f = word_fonts[offset]
            dy = -2 if is_active else 0
            # Crisp subtle outer shadow for high readability over bright B-roll
            for sx, sy, sa in ((0, 3, 210), (2, 2, 150), (-1, 1, 110)):
                draw.text((cx + sx, ry + dy + sy), w, font=use_f, fill=(0, 0, 0, sa))
            draw.text((cx, ry + dy), w, font=use_f, fill=GOLD if is_active else WHITE)
            cx += widths[offset] + space_w
        global_i += len(ln_words)
    return frame


def build_kinetic_caption_concat(
    timings: list[dict[str, Any]],
    scene_duration: float,
    work_dir: Path,
    scene_index: int,
) -> Path | None:
    if not timings:
        return None
    cap_dir = work_dir / f"caps-{scene_index}"
    cap_dir.mkdir(parents=True, exist_ok=True)

    # Punchy 2-4 word beats (balanced, human-paced)
    chunks: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for item in timings:
        cur.append(item)
        if len(cur) >= 4 or (len(cur) >= 2 and re.search(r"[.!?,;:—]$", str(item["word"]))):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    blank_path = cap_dir / "blank.png"
    Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0)).save(blank_path, format="PNG")
    entries: list[tuple[Path, float]] = []
    cursor_t = 0.0
    frame_idx = 0

    for chunk in chunks:
        words = [str(w["word"]) for w in chunk]
        for active_i, active_word in enumerate(chunk):
            w_start = max(cursor_t, float(active_word["start"]))
            w_end = max(w_start + 0.06, float(active_word["end"]))
            if w_start > cursor_t + 0.04:
                entries.append((blank_path, w_start - cursor_t))
            fpath = cap_dir / f"cap-{frame_idx:03d}.png"
            render_caption_frame(words, active_i).save(fpath, format="PNG")
            entries.append((fpath, w_end - w_start))
            cursor_t = w_end
            frame_idx += 1

    if cursor_t < scene_duration:
        entries.append((blank_path, scene_duration - cursor_t))
    if not entries:
        return None

    concat_file = cap_dir / "captions.txt"
    lines = []
    for path, dur in entries:
        lines.append(f"file '{path.resolve().as_posix()}'")
        lines.append(f"duration {max(0.05, dur):.3f}")
    lines.append(f"file '{entries[-1][0].resolve().as_posix()}'")
    concat_file.write_text("\n".join(lines), encoding="utf-8")
    return concat_file


# ---------------------------------------------------------------------------
# 7. Voiceover + WordBoundary Timestamps (Edge-TTS + gTTS fallback)
# ---------------------------------------------------------------------------

def estimate_word_timings(text: str, duration: float) -> list[dict[str, Any]]:
    words = re.findall(r"\S+", text)
    if not words:
        return []
    total_chars = sum(max(2, len(w)) for w in words)
    t = 0.06
    usable = max(0.4, duration - 0.14)
    out = []
    for w in words:
        span = usable * (max(2, len(w)) / total_chars)
        out.append({"word": w, "start": t, "end": t + span})
        t += span
    return out


async def make_voice_with_timings(
    text: str, voice: str, rate: str, pitch: str, destination: Path,
) -> tuple[str, list[dict[str, Any]]]:
    import edge_tts

    voices = list(dict.fromkeys([
        voice, "en-US-AndrewMultilingualNeural", "en-IN-PrabhatNeural", "en-US-ChristopherNeural",
    ]))
    last_err: Exception | None = None
    for candidate in voices:
        for attempt in range(2):
            timings: list[dict[str, Any]] = []
            try:
                communicate = edge_tts.Communicate(
                    text=text, voice=candidate, rate=rate, pitch=pitch, boundary="WordBoundary",
                )
                with destination.open("wb") as audio_file:
                    async for chunk in communicate.stream():
                        ctype = chunk.get("type")
                        if ctype == "audio":
                            audio_file.write(chunk["data"])
                        elif ctype == "WordBoundary":
                            start_s = chunk["offset"] / 10_000_000.0
                            dur_s = max(0.08, chunk["duration"] / 10_000_000.0)
                            timings.append({"word": chunk["text"], "start": start_s, "end": start_s + dur_s})
                if destination.exists() and destination.stat().st_size > 1000:
                    if not timings:
                        timings = estimate_word_timings(text, probe_duration(destination))
                    return f"edge-tts({candidate})", timings
            except Exception as exc:
                last_err = exc
                if attempt == 0:
                    await asyncio.sleep(1.2)

    from gtts import gTTS

    print(f"Edge-TTS unavailable ({last_err.__class__.__name__ if last_err else 'unknown'}); using gTTS fallback.")
    tld = "co.in" if voice.startswith("en-IN") else "com"
    gTTS(text=text, lang="en", tld=tld, slow=False).save(str(destination))
    return f"gTTS(en/{tld})", estimate_word_timings(text, probe_duration(destination))


# ---------------------------------------------------------------------------
# 8. Scene Compositing (Animated Focus Layers + Atmospheric B-Roll + Audio)
# ---------------------------------------------------------------------------

def render_scene_vignette_scrim(out_path: Path) -> Path:
    """Smooth dark documentary vignette for crisp figure-ground separation over real video B-roll."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (10, 10, 12, 108))
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for row in range(0, 560, 4):
        r = 1.0 - row / 560.0
        sdraw.rectangle((0, row, WIDTH, min(560, row + 4)), fill=(8, 9, 12, int(112 * (r ** 1.4))))
    for row in range(0, 760, 4):
        r = row / 760.0
        y0 = HEIGHT - 760 + row
        sdraw.rectangle((0, y0, WIDTH, min(HEIGHT, y0 + 4)), fill=(8, 9, 12, int(158 * (r ** 1.25))))
    # Very faint atmospheric radial glow behind Primary Optical Focus Zone
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((120, 380, 960, 1040), fill=(212, 175, 55, 22))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=95))
    merged = Image.alpha_composite(Image.alpha_composite(img, scrim), glow)
    merged.save(out_path, format="PNG")
    return out_path


def build_focus_overlay_mov(
    scene: dict[str, Any],
    cap_meta: dict[str, Any] | None,
    duration: float,
    work_dir: Path,
    scene_index: int,
    *,
    is_closing: bool = False,
) -> Path:
    """Render smooth 24fps animated transparent RGBA focus sequence (cutout OR kinetic beat) via FFmpeg pipe."""
    fps = 24
    # Render full active window (up to 4.2s) or closing beat, holding final frame smoothly if steady
    anim_dur = min(duration, 4.2 if cap_meta else min(duration, 5.2))
    n_frames = max(12, int(math.ceil(anim_dur * fps)))
    mov_path = work_dir / f"focus-anim-{scene_index}.mov"

    src_img = Image.open(cap_meta["image_path"]).convert("RGB") if cap_meta else None
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps),
            "-i", "-",
            "-c:v", "png", "-pix_fmt", "rgba",
            str(mov_path),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    try:
        for i in range(n_frames):
            t = i / fps
            if src_img and cap_meta:
                fr = compose_cutout_frame(src_img, cap_meta, scene, t, duration)
            else:
                fr = render_kinetic_beat_frame(scene, t, duration, is_closing=is_closing)
            proc.stdin.write(fr.tobytes())
        # Append trailing hold frame if scene is longer than anim_dur
        if cap_meta and duration > anim_dur:
            final_fr = compose_cutout_frame(src_img, cap_meta, scene, anim_dur, duration).tobytes()
            extra = int(math.ceil((duration - anim_dur) * fps))
            # Write every 4th hold step via lightweight static frames
            for _ in range(min(extra, 18)):
                proc.stdin.write(final_fr)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", "ignore") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"Focus anim encode failed: {stderr[-300:]}")
    except Exception:
        proc.kill()
        raise
    return mov_path


def render_scene(
    bg_path: Path,
    is_video_bg: bool,
    scrim_path: Path,
    eyebrow_path: Path,
    focus_mov: Path,
    captions_concat: Path | None,
    voice_path: Path,
    destination: Path,
    duration: float,
    scene_index: int,
    ambient_audio: bool,
    has_cutout: bool,
    global_offset: float,
    total_est_duration: float,
) -> None:
    pan_w, pan_h = even_int(WIDTH * 1.14), even_int(HEIGHT * 1.14)
    direction = 1 if scene_index % 2 == 1 else -1

    inputs: list[str] = []
    if is_video_bg:
        inputs += ["-stream_loop", "-1", "-i", str(bg_path)]
    else:
        inputs += ["-loop", "1", "-framerate", "30", "-i", str(bg_path)]
    inputs += ["-loop", "1", "-framerate", "30", "-i", str(scrim_path)]     # [1]
    inputs += ["-loop", "1", "-framerate", "30", "-i", str(eyebrow_path)]   # [2]
    inputs += ["-i", str(focus_mov)]                                         # [3]
    inputs += ["-i", str(voice_path)]                                        # [4]
    next_idx = 5
    cap_idx = None
    if captions_concat is not None:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(captions_concat)]
        cap_idx = next_idx

    # Continuous graded real B-roll motion + very light animated film grain + subtle breathing vignette
    crop_x = f"clip((in_w-out_w)*(0.5+{direction}*0.44*sin(t*0.26)),0,in_w-out_w)"
    crop_y = "clip((in_h-out_h)*(0.5-0.38*cos(t*0.21)),0,in_h-out_h)"
    eq_part = "eq=brightness=-0.12:contrast=1.08:saturation=0.72," if is_video_bg else ""
    prog_expr = f"max(1,round({WIDTH}*min(1,({global_offset:.3f}+t)/{max(1.0, total_est_duration):.3f})))"

    filters = [
        f"[0:v]scale={pan_w}:{pan_h}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT}:x='{crop_x}':y='{crop_y}',{eq_part}"
        f"noise=alls=6:allf=t+u,format=yuv420p[bg]",
        "[1:v]format=rgba[scrim]",
        "[bg][scrim]overlay=0:0:format=auto[v0]",
        "[2:v]format=rgba[eye]",
        "[v0][eye]overlay=0:0:format=auto[v1]",
        f"[3:v]fps=30,tpad=stop_mode=clone:stop_duration={duration:.2f},format=rgba[foc]",
        "[v1][foc]overlay=0:0:format=auto[v2]",
    ]
    current_v = "[v2]"
    if cap_idx is not None:
        filters.append(f"[{cap_idx}:v]fps=30,format=rgba[capv]")
        filters.append(f"{current_v}[capv]overlay=0:0:format=auto[v3]")
        current_v = "[v3]"

    # Razor-thin #D4AF37 timeline progress bar along top edge (Y=0..5 px)
    filters.append(
        f"color=c=#D4AF37:s={WIDTH}x5:d={duration:.2f}[gbar];"
        f"{current_v}[gbar]overlay=x='-w+{prog_expr}':y=0:shortest=1[vfinal]"
    )
    current_v = "[vfinal]"

    # Normalized voiceover + ducked ambient bed (-18 dB relative feel) + subtle tactile micro-SFX
    filters.append(
        f"[4:a]apad=pad_dur=0.45,atrim=0:{duration:.2f},"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100,"
        f"aformat=sample_rates=44100:channel_layouts=stereo[sp]"
    )
    mix_inputs = ["[sp]"]

    # Soft low sub-hit at scene cut
    filters.append(
        "aevalsrc='0.24*sin(2*PI*(58-24*t)*t)*exp(-7.5*t)':s=44100:d=0.42,"
        "lowpass=f=170,volume=0.20,aformat=sample_rates=44100:channel_layouts=stereo[hit]"
    )
    mix_inputs.append("[hit]")

    if has_cutout:
        # Delicate marker-sweep whoosh at t=0.72s + subtle stat ring tick at t=1.42s
        filters.append(
            "anoisesrc=c=pink:r=44100:d=0.45,bandpass=f=1800:w=900,"
            "afade=t=in:st=0:d=0.09,afade=t=out:st=0.24:d=0.21,"
            "adelay=720|720,volume=0.09,aformat=sample_rates=44100:channel_layouts=stereo[swp]"
        )
        filters.append(
            "aevalsrc='0.18*sin(2*PI*660*t)*exp(-38*t)':s=44100:d=0.14,"
            "adelay=1420|1420,volume=0.11,aformat=sample_rates=44100:channel_layouts=stereo[tick]"
        )
        mix_inputs.extend(["[swp]", "[tick]"])

    if ambient_audio:
        fade_out_start = max(0.2, duration - 0.8)
        filters.append(
            f"aevalsrc='0.34*sin(2*PI*73.42*t)+0.24*sin(2*PI*110.0*t)+0.16*sin(2*PI*146.83*t)"
            f"*(0.65+0.35*sin(2*PI*0.18*t))':s=44100:d={duration:.2f},"
            f"lowpass=f=290,volume=0.065,"
            f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_start:.2f}:d=0.8,"
            f"aformat=sample_rates=44100:channel_layouts=stereo[amb]"
        )
        mix_inputs.append("[amb]")

    filters.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0[afinal]")

    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", current_v, "-map", "[afinal]",
        "-t", f"{duration:.2f}", "-r", "30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", str(destination),
    ])


def concatenate_scenes(scenes: list[Path], output: Path, work_dir: Path) -> None:
    list_file = work_dir / "concat.txt"
    list_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in scenes), encoding="utf-8")
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
        "-b:v", "2600k", "-maxrate", "3200k", "-bufsize", "5200k",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", str(output),
    ])
    if output.stat().st_size > MAX_TELEGRAM_BYTES:
        duration = probe_duration(output)
        target_total_kbps = int((MAX_TELEGRAM_BYTES * 8) / duration / 1000)
        target_video_kbps = max(800, target_total_kbps - 160)
        reencoded = work_dir / "video-compressed.mp4"
        print(f"Re-encoding to fit <45 MB cap ({target_video_kbps}k video).")
        run([
            "ffmpeg", "-y", "-i", str(output),
            "-c:v", "libx264", "-preset", "medium",
            "-b:v", f"{target_video_kbps}k",
            "-maxrate", f"{int(target_video_kbps * 1.15)}k",
            "-bufsize", f"{target_video_kbps * 2}k",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart", str(reencoded),
        ])
        shutil.move(str(reencoded), str(output))


# ---------------------------------------------------------------------------
# 9. FROZEN: Clean 3-Part Telegram Delivery Pack (DO NOT MODIFY)
# ---------------------------------------------------------------------------

def build_publishing_pack(draft: dict[str, Any], coverr_used: bool) -> str:
    editorial = draft.get("editorial") or {}
    meta = draft.get("social_metadata") or {}
    title = str(meta.get("youtube_title") or editorial.get("headline") or "Intelligence Reel").strip()
    caption = str(meta.get("caption") or editorial.get("summary") or "").strip()
    tags = [re.sub(r"[^A-Za-z0-9_]", "", str(t).lstrip("#")) for t in (meta.get("tags") or [])]
    tags = [t for t in tags if t][:7]
    hashtags = " ".join(f"#{t}" for t in tags) if tags else "#Strategy #SystemsThinking #India #AI #Mindset"
    pinned = str(meta.get("pinned_comment") or "Which link in this chain matters most right now? Share sources below.").strip()

    sources = (draft.get("verification") or {}).get("sources") or []
    source_credit = ""
    if sources:
        top_pubs = list(dict.fromkeys(str(s.get("publisher") or "") for s in sources[:3] if s.get("publisher")))
        if top_pubs:
            source_credit = f"Sources: {', '.join(top_pubs)}"
    if coverr_used:
        source_credit = f"{source_credit} · Footage: Coverr.co".strip(" ·")

    caption_full = "\n".join(x for x in [caption, source_credit] if x).strip()
    source_list = "\n".join(
        f"{s.get('source_id', idx)}. {s.get('publisher', '')} ({s.get('date', '')}) — {s.get('url', '')}"
        for idx, s in enumerate(sources[:6], start=1)
    )

    lines = [
        "COPY-READY PUBLISHING PACK",
        "",
        f"SHORTS TITLE:\n{title}",
        "",
        f"REELS CAPTION + SOURCE CREDIT:\n{caption_full}",
        "",
        f"HASHTAGS:\n{hashtags}",
        "",
        f"PINNED COMMENT:\n{pinned}",
    ]
    if source_list:
        lines.extend(["", f"VERIFIED SOURCE LINKS:\n{source_list}"])
    return "\n".join(lines)[:3900]


def upload_three_part_telegram_pack(
    video: Path, cover_png: Path, draft: dict[str, Any], duration: float, coverr_used: bool,
) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram delivery skipped: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured.")
        return False

    headline = str((draft.get("editorial") or {}).get("headline") or "Your 9:16 Reel is ready.")
    with video.open("rb") as fh:
        r1 = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data={
                "chat_id": chat_id,
                "caption": f"1/3 · FINISHED 9:16 REEL ({duration:.0f}s · 1080x1920)\n{headline[:700]}",
                "supports_streaming": "true",
                "width": str(WIDTH),
                "height": str(HEIGHT),
                "duration": str(int(round(duration))),
            },
            files={"video": (video.name, fh, "video/mp4")},
            timeout=180,
        )
    if not r1.ok or not r1.json().get("ok"):
        raise RuntimeError(f"Telegram sendVideo failed ({r1.status_code}).")
    print("Message 1/3 delivered: 1080p Reel MP4.")

    if cover_png.exists():
        cover_title = str((draft.get("cover_config") or {}).get("title") or "")
        with cover_png.open("rb") as fh:
            r2 = requests.post(
                f"https://api.telegram.org/bot{token}/sendPhoto",
                data={"chat_id": chat_id, "caption": f'2/3 · 9:16 MINIMALIST COVER\n"{cover_title}"'},
                files={"photo": (cover_png.name, fh, "image/png")},
                timeout=90,
            )
        if r2.ok and r2.json().get("ok"):
            print("Message 2/3 delivered: 9:16 Cover PNG.")

    pack = build_publishing_pack(draft, coverr_used)
    r3 = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": pack, "disable_web_page_preview": True},
        timeout=30,
    )
    if r3.ok and r3.json().get("ok"):
        print("Message 3/3 delivered: Copy-ready Publishing Pack.")
    return True


# ---------------------------------------------------------------------------
# 10. Safe-Zone Debug Overlay Drawer (for mandatory visual QA)
# ---------------------------------------------------------------------------

def draw_safezone_debug_overlay(img: Image.Image) -> Image.Image:
    out = img.convert("RGBA").copy()
    ov = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")

    def dashed_line(p0, p1, color, dash=18, gap=10, width=3):
        x0, y0 = p0
        x1, y1 = p1
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / (dash + gap)))
        for i in range(steps + 1):
            a = i * (dash + gap) / max(1.0, dist)
            b = min(1.0, (i * (dash + gap) + dash) / max(1.0, dist))
            if a >= 1.0:
                break
            d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], fill=color, width=width)

    # Outer universal safe zone (red/cyan dashed)
    dashed_line((0, SAFE_TOP), (WIDTH, SAFE_TOP), (255, 92, 92, 230))
    dashed_line((0, SAFE_BOT), (WIDTH, SAFE_BOT), (255, 92, 92, 230))
    dashed_line((SAFE_LEFT, 0), (SAFE_LEFT, HEIGHT), (255, 92, 92, 230))
    dashed_line((SAFE_RIGHT, 0), (SAFE_RIGHT, HEIGHT), (255, 92, 92, 230))
    # Primary Optical Focus Zone (gold dashed)
    dashed_line((FOCUS_X0, FOCUS_Y0), (FOCUS_X1, FOCUS_Y0), (212, 175, 55, 220))
    dashed_line((FOCUS_X0, FOCUS_Y1), (FOCUS_X1, FOCUS_Y1), (212, 175, 55, 220))
    dashed_line((FOCUS_X0, FOCUS_Y0), (FOCUS_X0, FOCUS_Y1), (212, 175, 55, 220))
    dashed_line((FOCUS_X1, FOCUS_Y0), (FOCUS_X1, FOCUS_Y1), (212, 175, 55, 220))
    # Caption sweet spot (green dashed)
    dashed_line((CAP_X0, CAP_Y0), (CAP_X1, CAP_Y0), (80, 220, 140, 235))
    dashed_line((CAP_X0, CAP_Y1), (CAP_X1, CAP_Y1), (80, 220, 140, 235))
    dashed_line((CAP_X0, CAP_Y0), (CAP_X0, CAP_Y1), (80, 220, 140, 235))
    dashed_line((CAP_X1, CAP_Y0), (CAP_X1, CAP_Y1), (80, 220, 140, 235))

    f = get_font("inter", 22, weight=700)
    d.rectangle((14, SAFE_TOP - 32, 310, SAFE_TOP - 2), fill=(180, 35, 35, 210))
    d.text((22, SAFE_TOP - 28), "TOP SAFE Y=288", font=f, fill=WHITE)
    d.rectangle((14, SAFE_BOT + 4, 340, SAFE_BOT + 34), fill=(180, 35, 35, 210))
    d.text((22, SAFE_BOT + 8), "BOTTOM SAFE Y=1248", font=f, fill=WHITE)
    d.rectangle((SAFE_LEFT + 6, 1320, SAFE_LEFT + 190, 1350), fill=(180, 35, 35, 210))
    d.text((SAFE_LEFT + 12, 1324), "X=65 LEFT", font=f, fill=WHITE)
    d.rectangle((SAFE_RIGHT - 180, 1320, SAFE_RIGHT - 4, 1350), fill=(180, 35, 35, 210))
    d.text((SAFE_RIGHT - 172, 1324), "X=888 RIGHT", font=f, fill=WHITE)
    d.rectangle((CAP_X0 + 8, CAP_Y1 + 6, CAP_X0 + 380, CAP_Y1 + 36), fill=(32, 135, 78, 220))
    d.text((CAP_X0 + 16, CAP_Y1 + 10), "CAPTIONS X=192..888, Y=1040..1220", font=get_font("inter", 18, weight=700), fill=WHITE)
    return Image.alpha_composite(out, ov).convert("RGB")


# ---------------------------------------------------------------------------
# 11. Main Orchestration
# ---------------------------------------------------------------------------

def render(
    draft_path: Path,
    output_path: Path,
    cover_output_path: Path,
    *,
    export_qa: Path | None = None,
    send_telegram: bool = True,
) -> None:
    CUTOUT_FALLBACK_LOG.clear()
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    script = draft.get("video_script") or []
    if len(script) != 5:
        raise ValueError("Engine 1 drafts must contain exactly 5 scenes.")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("FFmpeg and ffprobe are required.")

    video_cfg = draft.get("video_config") or {}
    pillar_id = int(draft.get("pillar_id") or 1)
    voice_id = str(video_cfg.get("voice_id") or "en-US-AndrewMultilingualNeural").strip()
    rate = sanitize_rate(video_cfg.get("voice_rate"))
    pitch = sanitize_pitch(video_cfg.get("voice_pitch"))
    ambient_audio = bool(video_cfg.get("ambient_audio", True))
    any_coverr_used = False

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cover_output_path.parent.mkdir(parents=True, exist_ok=True)
    if export_qa:
        export_qa.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="engine1-render-v3-") as tmp:
        work = Path(tmp)

        # Frozen FLUX cover pipeline
        flux_bg = work / "flux-raw.jpg"
        has_flux_bg = download_flux_cover_bg(draft, flux_bg)
        render_minimalist_cover(draft, flux_bg if has_flux_bg else None, cover_output_path)

        # Step 1: Synthesize all 5 voiceovers + word marks
        scene_audio_raw: list[tuple[Path, float, list[dict[str, Any]]]] = []
        total_raw_dur = 0.0
        for idx, scene in enumerate(script, start=1):
            spoken = str(scene.get("spoken_text") or "").strip()
            if not spoken:
                raise ValueError(f"Scene {idx} has no spoken text.")
            vp = work / f"voice-raw-{idx}.mp3"
            backend, timings = asyncio.run(make_voice_with_timings(spoken, voice_id, rate, pitch, vp))
            dur = probe_duration(vp)
            print(f"Scene {idx} TTS: {backend} | {dur:.2f}s | {len(timings)} word marks")
            scene_audio_raw.append((vp, dur, timings))
            total_raw_dur += dur + 0.25

        speed_factor = 1.0
        if total_raw_dur > MAX_REEL_SECONDS:
            speed_factor = min(1.25, total_raw_dur / MAX_REEL_SECONDS)
            print(f"Total audio {total_raw_dur:.2f}s exceeded {MAX_REEL_SECONDS}s — applying gentle {speed_factor:.2f}x tempo.")

        scrim_path = render_scene_vignette_scrim(work / "scrim.png")
        query_cache: dict[str, tuple[Path, bool]] = {}
        first_real_video: Path | None = None
        rendered_scenes: list[Path] = []
        global_offset = 0.0
        est_total = min(MAX_REEL_SECONDS, total_raw_dur / speed_factor)

        for idx, scene in enumerate(script, start=1):
            raw_vp, raw_dur, raw_timings = scene_audio_raw[idx - 1]
            voice_path = raw_vp
            timings = raw_timings
            scene_dur = max(3.5, raw_dur + 0.25)

            if speed_factor > 1.01:
                adj_vp = work / f"voice-adj-{idx}.mp3"
                run(["ffmpeg", "-y", "-i", str(raw_vp), "-filter:a", f"atempo={speed_factor:.4f}", str(adj_vp)])
                voice_path = adj_vp
                scene_dur = max(3.0, probe_duration(adj_vp) + 0.16)
                timings = [
                    {"word": t["word"], "start": t["start"] / speed_factor, "end": t["end"] / speed_factor}
                    for t in raw_timings
                ]

            # Real continuous B-roll ladder (Coverr -> Wikimedia archival photo -> rich atmospheric canvas)
            raw_query = str(scene.get("visual_query") or "dark moody architecture").strip()
            norm_query = re.sub(r"\s+", " ", raw_query.lower())
            cached = query_cache.get(norm_query)
            if cached:
                bg_path, is_video_bg = cached
            else:
                cand_mp4 = work / f"coverr-{idx}.mp4"
                if coverr_background(raw_query, cand_mp4, clip_offset=idx - 1):
                    bg_path, is_video_bg = cand_mp4, True
                    query_cache[norm_query] = (bg_path, is_video_bg)
                    if first_real_video is None:
                        first_real_video = cand_mp4
                elif first_real_video is not None:
                    bg_path, is_video_bg = first_real_video, True
                else:
                    cand_img = work / f"archival-{idx}.jpg"
                    if wikimedia_archival_image(raw_query, cand_img):
                        bg_path, is_video_bg = cand_img, False
                        query_cache[norm_query] = (bg_path, is_video_bg)
                    else:
                        bg_path = make_procedural_canvas(
                            (even_int(WIDTH * 1.14), even_int(HEIGHT * 1.14)),
                            work / f"canvas-{idx}.png",
                            seed_offset=idx,
                            crimson_hint=scene.get("tone_accent") == "crimson",
                        )
                        is_video_bg = False

            if is_video_bg:
                any_coverr_used = True

            # Real screenshot / PDF / YouTube evidence capture
            cap_meta = build_cutout_capture(scene, work / f"cutout-src-{idx}.png")
            eyebrow_path = render_eyebrow_strip(scene, cap_meta, pillar_id, work / f"eyebrow-{idx}.png")
            is_closing = idx == len(script)
            focus_mov = build_focus_overlay_mov(scene, cap_meta, scene_dur, work, idx, is_closing=is_closing)
            caps_concat = build_kinetic_caption_concat(timings, scene_dur, work, idx)

            scene_mp4 = work / f"scene-{idx}.mp4"
            render_scene(
                bg_path, is_video_bg, scrim_path, eyebrow_path, focus_mov, caps_concat,
                voice_path, scene_mp4, scene_dur, idx, ambient_audio,
                has_cutout=bool(cap_meta), global_offset=global_offset, total_est_duration=est_total,
            )
            rendered_scenes.append(scene_mp4)
            global_offset += scene_dur

            # Export mandatory QA keyframes straight from rendered visual layers + real B-roll frame
            if export_qa:
                if idx in (1, 2, 4, 5):
                    bg_frame_png = work / f"qa-bg-{idx}.png"
                    sample_t = min(scene_dur * 0.45, 2.2)
                    run(["ffmpeg", "-y", "-ss", f"{sample_t:.2f}", "-i", str(scene_mp4), "-frames:v", "1", str(bg_frame_png)])
                    if idx == 1:
                        shutil.copy2(bg_frame_png, export_qa / "qa_01_hook.png")
                    elif idx == 2:
                        shutil.copy2(bg_frame_png, export_qa / "qa_02_cutout_proof.png")
                        draw_safezone_debug_overlay(Image.open(bg_frame_png)).save(export_qa / "qa_02_cutout_safezone_debug.png")
                    elif idx == 4:
                        shutil.copy2(bg_frame_png, export_qa / "qa_03_callout_pointer.png")
                    elif idx == 5:
                        shutil.copy2(bg_frame_png, export_qa / "qa_04_closing_question.png")

        concatenate_scenes(rendered_scenes, output_path, work)

    if CUTOUT_FALLBACK_LOG:
        print("Cutout fallback sites:", " | ".join(CUTOUT_FALLBACK_LOG))
    else:
        print("All cutouts captured cleanly with live/primary assets.")

    final_dur = probe_duration(output_path)
    final_bytes = output_path.stat().st_size
    print(f"DONE: {output_path} ({final_bytes / (1024 * 1024):.2f} MB, {WIDTH}x{HEIGHT}, {final_dur:.2f}s)")

    if send_telegram:
        try:
            upload_three_part_telegram_pack(output_path, cover_output_path, draft, final_dur, any_coverr_used)
        except Exception as exc:
            print(f"Telegram delivery issue ({exc.__class__.__name__}); GitHub artifacts remain saved.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("draft.json"))
    parser.add_argument("--output", type=Path, default=Path("output/video.mp4"))
    parser.add_argument("--cover", type=Path, default=Path("output/cover.png"))
    parser.add_argument("--export-qa", type=Path, default=None, help="Export 4 QA keyframes + safe-zone debug PNG")
    parser.add_argument("--no-telegram", action="store_true", help="Skip Telegram delivery (for local QA)")
    args = parser.parse_args()
    render(args.input, args.output, args.cover, export_qa=args.export_qa, send_telegram=not args.no_telegram)


if __name__ == "__main__":
    main()
