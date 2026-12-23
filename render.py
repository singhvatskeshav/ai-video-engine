#!/usr/bin/env python3
"""Engine 1 Renderer — Strictly 9:16 (1080x1920), <=60s dark-editorial Reels & Shorts.

Features:
- Minimalist FLUX + razor-sharp typography 9:16 Cover PNG (zero AI-garbled text)
- Poster-style Nitish Rajput editorial cutouts with animated #D4AF37 gold highlighter sweep
  (STRICTLY zero paper animations)
- Exact word-by-word synced kinetic captions (Edge-TTS WordBoundary + gTTS fallback)
- Moody slow-panning Coverr B-roll + bespoke matte-black canvas fallback
- Subtle dark ambient brand bed + procedural documentary SFX (sub-hits & cutout ticks)
- Hard <=59.5s duration & <45 MB Telegram size cap
- Clean 3-part Telegram delivery: (1) MP4 Reel, (2) 9:16 Cover PNG, (3) Publishing Pack
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH = 1080
HEIGHT = 1920
MATTE_BLACK = (10, 10, 10)  # #0A0A0A
WHITE = (255, 255, 255, 255)  # #FFFFFF
GOLD = (212, 175, 55, 255)  # #D4AF37
GOLD_SOFT = (248, 229, 162, 255)
CRIMSON = (178, 58, 58, 255)  # #B23A3A (strictly for risk/danger markers)
MUTED = (198, 202, 208, 255)
DIM_MUTED = (152, 158, 166, 255)
MAX_REEL_SECONDS = 58.8
MAX_TELEGRAM_BYTES = int(44.5 * 1024 * 1024)


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=check, text=True, capture_output=True)


def resized_font(size: int, bold: bool = False, extra_bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if bold or extra_bold:
        candidates = [
            "assets/fonts/Montserrat-Bold.ttf",
            "assets/fonts/Inter-Bold.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf",
            "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
            "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
    else:
        candidates = [
            "assets/fonts/Inter-Regular.ttf",
            "assets/fonts/Montserrat-Regular.ttf",
            "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Regular.ttf",
            "/usr/share/fonts/truetype/lato/Lato-Regular.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    for candidate in candidates:
        if Path(candidate).exists():
            font = ImageFont.truetype(candidate, size)
            # Ensure variable Google Fonts render real Bold / ExtraBold / Regular weight
            try:
                if extra_bold:
                    font.set_variation_by_axes([800] if "Montserrat" in candidate else [14, 800])
                elif bold:
                    font.set_variation_by_axes([700] if "Montserrat" in candidate else [14, 700])
                else:
                    font.set_variation_by_axes([400] if "Montserrat" in candidate else [14, 400])
            except Exception:
                try:
                    font.set_variation_by_name("ExtraBold" if extra_bold else ("Bold" if bold else "Regular"))
                except Exception:
                    pass
            return font
    return ImageFont.load_default()


def even_int(value: float) -> int:
    n = int(round(value))
    return n if n % 2 == 0 else n + 1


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


# ---------------------------------------------------------------------------
# 1. Media fetching (FLUX Cover Art + Coverr B-roll + Matte Canvas Fallback)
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
        alpha = max(1, int(4 * (1.0 - step / 30.0)))
        gdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*tint, alpha))

    # Very restrained editorial hairline grid
    step = max(120, width // 9)
    for x in range(0, width, step):
        gdraw.line([(x, 0), (x, height)], fill=(255, 255, 255, 6), width=1)
    for y in range(0, height, step):
        gdraw.line([(0, y), (width, y)], fill=(255, 255, 255, 6), width=1)

    for _ in range(2000):
        px = rng.randrange(0, width)
        py = rng.randrange(0, height)
        s = rng.randrange(20, 48)
        gdraw.point((px, py), fill=(s, s, s, 45))

    composited = Image.alpha_composite(base.convert("RGBA"), glow).convert("RGB")
    destination.parent.mkdir(parents=True, exist_ok=True)
    composited.save(destination, format="PNG")
    return destination


def render_minimalist_cover(draft: dict[str, Any], cover_bg_path: Path | None, output_png: Path) -> Path:
    """Create a razor-sharp, minimalist 1080x1920 Reel/Shorts Cover PNG (zero AI-rendered text)."""
    cover_cfg = draft.get("cover_config") or {}
    is_crimson = cover_cfg.get("tone_badge") == "crimson"
    accent_color = CRIMSON if is_crimson else GOLD

    if cover_bg_path and cover_bg_path.exists():
        raw = Image.open(cover_bg_path).convert("RGB")
        # Scale & center-crop to exact 1080x1920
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

    # Smooth matte-black editorial vignette scrim (separate layer -> zero banding)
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
    # Enforce ultra-clean minimalist 2-4 words max on cover
    title_words = raw_title.split()[:4]
    title_text = " ".join(title_words)

    lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)
    if len(lines) > 3:
        title_font = resized_font(98, extra_bold=True)
        lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)[:3]

    # Top minimalist gold/crimson bar + eyebrow
    bar_w = 120
    draw.rectangle(((WIDTH - bar_w) // 2, 230, (WIDTH + bar_w) // 2, 237), fill=accent_color)
    ew = draw.textlength(eyebrow_text, font=eyebrow_font)
    draw.text(((WIDTH - ew) / 2.0, 262), eyebrow_text, font=eyebrow_font, fill=accent_color)

    # Subtle bottom-third butter-clean title stack (classic high-CTR Reels safe center-zone)
    line_h = title_font.size + 14
    block_h = len(lines) * line_h
    title_y = max(380, int(HEIGHT * 0.56) - block_h // 2)
    end_y = draw_accented_lines(
        draw,
        lines,
        str(cover_cfg.get("accent_word") or ""),
        accent_color,
        (70, title_y),
        title_font,
        line_gap=14,
        center=True,
        canvas_w=WIDTH,
    )

    # Minimal underline accent below title
    draw.rectangle(((WIDTH - 140) // 2, end_y + 24, (WIDTH + 140) // 2, end_y + 32), fill=accent_color)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(output_png, format="PNG", optimize=True)
    print(f"Generated minimalist 9:16 cover: {output_png}")
    return output_png


def coverr_background(query: str, destination: Path) -> bool:
    api_key = os.getenv("COVERR_API_KEY", "").strip()
    if not api_key:
        print("Coverr key not configured; using bespoke matte-black canvas.")
        return False

    params = {"query": query[:140], "page_size": 5, "urls": "true", "filter": "is_premium:false,is_vertical:true"}
    try:
        resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=25)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        if not hits:
            params["filter"] = "is_premium:false"
            resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=25)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])
        for video in hits:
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
        print(f"Coverr lookup skipped ({exc.__class__.__name__}); using fallback.")
    return False


# ---------------------------------------------------------------------------
# 2. Voiceover + exact WordBoundary timestamps (Edge-TTS + gTTS fallback)
# ---------------------------------------------------------------------------

def estimate_word_timings(text: str, duration: float) -> list[dict[str, Any]]:
    words = re.findall(r"\S+", text)
    if not words:
        return []
    total_chars = sum(max(2, len(w)) for w in words)
    t = 0.05
    usable = max(0.4, duration - 0.12)
    out = []
    for w in words:
        span = usable * (max(2, len(w)) / total_chars)
        out.append({"word": w, "start": t, "end": t + span})
        t += span
    return out


async def make_voice_with_timings(
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    destination: Path,
) -> tuple[str, list[dict[str, Any]]]:
    import edge_tts

    voices = list(dict.fromkeys([
        voice,
        "en-US-AndrewMultilingualNeural",
        "en-IN-PrabhatNeural",
        "en-US-ChristopherNeural",
    ]))
    last_err: Exception | None = None
    for candidate in voices:
        for attempt in range(2):
            timings: list[dict[str, Any]] = []
            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=candidate,
                    rate=rate,
                    pitch=pitch,
                    boundary="WordBoundary",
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
                    await asyncio.sleep(1.5)

    # Resilient gTTS fallback so GitHub Actions never crashes on TTS
    from gtts import gTTS

    print(f"Edge-TTS unavailable ({last_err.__class__.__name__ if last_err else 'unknown'}); using gTTS fallback.")
    tld = "co.in" if voice.startswith("en-IN") else "com"
    gTTS(text=text, lang="en", tld=tld, slow=False).save(str(destination))
    return f"gTTS(en/{tld})", estimate_word_timings(text, probe_duration(destination))


# ---------------------------------------------------------------------------
# 3. Poster-style Nitish Rajput cutouts (ZERO paper animations) + gold sweep
# ---------------------------------------------------------------------------

def render_scene_base_overlay(
    scene: dict[str, Any],
    scene_index: int,
    brand_handle: str,
    coverr_used: bool,
    out_path: Path,
) -> Path:
    """Header eyebrow, scene headline with gold accent word, subtle divider & clean footer."""
    tint = Image.new("RGBA", (WIDTH, HEIGHT), (10, 10, 10, 126))
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for row in range(0, 500, 3):
        ratio = 1.0 - row / 500.0
        sdraw.rectangle((0, row, WIDTH, min(500, row + 3)), fill=(10, 10, 10, int(115 * (ratio ** 1.5))))
    for row in range(0, 540, 3):
        ratio = row / 540.0
        y0 = HEIGHT - 540 + row
        sdraw.rectangle((0, y0, WIDTH, min(HEIGHT, y0 + 3)), fill=(10, 10, 10, int(145 * (ratio ** 1.4))))
    img = Image.alpha_composite(tint, scrim)
    draw = ImageDraw.Draw(img, "RGBA")

    margin = 76
    is_crimson = scene.get("tone_accent") == "crimson"
    accent = CRIMSON if is_crimson else GOLD

    eyebrow_font = resized_font(26, bold=True)
    time_font = resized_font(22, bold=True)
    title_font = resized_font(64, extra_bold=True)
    badge_font = resized_font(23, bold=True)
    footer_font = resized_font(19, bold=False)

    # Top eyebrow bar
    ey = 152
    draw.rectangle((margin, ey + 2, margin + 7, ey + 30), fill=accent)
    prefix = f"{brand_handle.upper()}  ·  " if brand_handle else ""
    draw.text((margin + 20, ey), f"{prefix}0{scene_index} / 05", font=eyebrow_font, fill=GOLD)
    tr = str(scene.get("time_range") or "")
    if tr:
        tw = draw.textlength(tr, font=time_font)
        draw.text((WIDTH - margin - tw, ey + 3), tr, font=time_font, fill=MUTED)

    # Optional crimson/gold metric stat badge pill
    metric = str(scene.get("metric_badge") or "").strip().upper()
    headline_y = 248
    if metric:
        mw = draw.textlength(metric, font=badge_font) + 34
        draw.rounded_rectangle((margin, 214, margin + mw, 260), radius=8, fill=(178, 58, 58, 225) if is_crimson else (212, 175, 55, 42), outline=accent, width=2)
        draw.text((margin + 17, 223), metric, font=badge_font, fill=WHITE if is_crimson else GOLD)
        headline_y = 290

    # Punchy scene headline with exact gold/crimson accent word
    headline = str(scene.get("on_screen_text") or "")
    hlines = wrap_lines(draw, headline, title_font, WIDTH - 2 * margin)[:3]
    end_y = draw_accented_lines(draw, hlines, str(scene.get("accent_word") or ""), accent, (margin, headline_y), title_font, line_gap=10)
    draw.rectangle((margin, end_y + 18, margin + 120, end_y + 24), fill=accent)

    # Subtle bottom attribution (kept clear of Shorts/Reels UI)
    attr = "COVERR.CO" if coverr_used else "MATTE EDITORIAL CANVAS"
    draw.text((margin, HEIGHT - 150), f"{attr}  ·  AI-ASSISTED VERIFIED BRIEF", font=footer_font, fill=DIM_MUTED)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def render_poster_cutout_pair(
    scene: dict[str, Any],
    base_path: Path,
    lit_path: Path,
) -> tuple[bool, int, int, int, int]:
    """Build 2x-supersampled poster-style Nitish Rajput cutout pair:
    (1) base card, (2) identical card with #D4AF37 gold highlighter swept over key phrase.
    Returns (has_card, card_x, card_y, sweep_w, sweep_h).
    """
    cutout = scene.get("article_cutout") or {}
    if not cutout.get("show"):
        return False, 0, 0, 0, 0

    is_crimson = scene.get("tone_accent") == "crimson"
    bar_color = CRIMSON if is_crimson else GOLD
    badge_kind = "YOUTUBE CAPTION" if cutout.get("source_type") == "video" else "VERIFIED SOURCE"
    publisher = str(cutout.get("publisher") or urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "") or "SOURCE").upper()
    date_str = str(cutout.get("date") or "Recent")
    headline = str(cutout.get("headline") or "").strip()
    quote = str(cutout.get("highlight_quote") or "").strip()
    phrase = str(cutout.get("highlight_phrase") or "").strip()
    url_host = urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "") or str(cutout.get("url") or "")

    # 2x supersampling for ultra-sharp editorial typography
    S = 2
    card_w = 928
    pad_x = 42
    pad_top = 34
    pad_bot = 30
    inner_w = (card_w - 2 * pad_x) * S

    f_badge = resized_font(20 * S, bold=True)
    f_pub = resized_font(22 * S, bold=True)
    f_head = resized_font(31 * S, extra_bold=True)
    f_quote = resized_font(25 * S, bold=False)
    f_url = resized_font(19 * S, bold=False)

    tmp = Image.new("RGBA", (card_w * S, 1000 * S), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(tmp, "RGBA")

    h_lines = wrap_lines(tdraw, headline, f_head, inner_w)[:2]
    q_lines = wrap_lines(tdraw, f'"{quote}"', f_quote, inner_w - 24 * S)[:4]

    h_lh = f_head.size + 8 * S
    q_lh = f_quote.size + 10 * S

    content_h = (
        34 * S  # badge row
        + 18 * S
        + len(h_lines) * h_lh
        + 22 * S
        + len(q_lines) * q_lh + 22 * S
        + 18 * S
        + f_url.size
    )
    card_h_px = pad_top * S + content_h + pad_bot * S
    shadow_pad = 36 * S
    full_w = card_w * S + shadow_pad * 2
    full_h = card_h_px + shadow_pad * 2

    def build_layer(highlighted: bool) -> Image.Image:
        layer = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
        # Soft deep shadow (no cheesy paper flap!)
        sh = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(sh)
        sh_draw.rounded_rectangle(
            (shadow_pad, shadow_pad + 14 * S, shadow_pad + card_w * S, shadow_pad + card_h_px + 14 * S),
            radius=20 * S,
            fill=(0, 0, 0, 175),
        )
        sh = sh.filter(ImageFilter.GaussianBlur(radius=18 * S))
        layer = Image.alpha_composite(layer, sh)

        draw = ImageDraw.Draw(layer, "RGBA")
        x0, y0 = shadow_pad, shadow_pad
        x1, y1 = x0 + card_w * S, y0 + card_h_px
        # Matte dark-glass poster body + hairline border
        draw.rounded_rectangle((x0, y0, x1, y1), radius=18 * S, fill=(14, 16, 20, 246), outline=(212, 175, 55, 130) if not is_crimson else (178, 58, 58, 165), width=3)
        # Signature left accent spine
        draw.rectangle((x0, y0 + 20 * S, x0 + 9 * S, y1 - 20 * S), fill=bar_color)

        cx = x0 + pad_x * S
        cy = y0 + pad_top * S

        # Source masthead pill + publisher & date
        bw = draw.textlength(badge_kind, font=f_badge) + 24 * S
        draw.rounded_rectangle((cx, cy, cx + bw, cy + 32 * S), radius=6 * S, fill=(212, 175, 55, 42) if not is_crimson else (178, 58, 58, 60))
        draw.text((cx + 12 * S, cy + 6 * S), badge_kind, font=f_badge, fill=bar_color)
        draw.text((cx + bw + 16 * S, cy + 5 * S), f"{publisher}  ·  {date_str}"[:36], font=f_pub, fill=MUTED)
        cy += 34 * S + 18 * S

        for hl in h_lines:
            draw.text((cx, cy), hl, font=f_head, fill=WHITE)
            cy += h_lh
        cy += 20 * S

        # Quote block backing
        qbox_top = cy - 8 * S
        qbox_bot = cy + len(q_lines) * q_lh + 14 * S
        draw.rounded_rectangle((cx - 8 * S, qbox_top, cx + inner_w + 8 * S, qbox_bot), radius=10 * S, fill=(255, 255, 255, 12))

        phrase_tokens = [tok for tok in re.findall(r"[a-z0-9]+", phrase.lower()) if len(tok) > 2]
        for q_idx, ql in enumerate(q_lines):
            ql_low = ql.lower()
            overlap = sum(1 for tok in phrase_tokens if tok in ql_low)
            should_sweep = highlighted and (
                (phrase_tokens and overlap >= min(2, len(phrase_tokens)))
                or (not phrase_tokens and q_idx == 0)
            )
            if should_sweep:
                qw = draw.textlength(ql, font=f_quote)
                draw.rounded_rectangle((cx + 4 * S, cy - 3 * S, cx + 18 * S + qw, cy + f_quote.size + 7 * S), radius=5 * S, fill=(212, 175, 55, 215))
                draw.text((cx + 12 * S, cy), ql, font=f_quote, fill=(10, 10, 10, 255))
            else:
                draw.text((cx + 12 * S, cy), ql, font=f_quote, fill=GOLD_SOFT if highlighted else (228, 230, 235, 255))
            cy += q_lh

        cy = qbox_bot + 16 * S
        draw.text((cx, cy), f"SOURCE  {url_host[:48]}", font=f_url, fill=DIM_MUTED)
        return layer.resize((full_w // S, full_h // S), Image.Resampling.LANCZOS)

    base_img = build_layer(False)
    lit_img = build_layer(True)
    base_img.save(base_path, format="PNG")
    lit_img.save(lit_path, format="PNG")

    cw, ch = base_img.size
    card_x = (WIDTH - cw) // 2
    card_y = 660  # Clean center hero position leaving clear space for kinetic captions below
    return True, card_x, card_y, cw, ch


# ---------------------------------------------------------------------------
# 4. Word-by-word kinetic caption stream (rolling 3-4 word chunks, active gold)
# ---------------------------------------------------------------------------

def build_kinetic_caption_concat(
    timings: list[dict[str, Any]],
    scene_duration: float,
    work_dir: Path,
    scene_index: int,
    has_cutout: bool,
) -> Path | None:
    """Create a lightweight PNG concat stream of transparent 1080x1920 word-highlight frames."""
    if not timings:
        return None

    cap_dir = work_dir / f"caps-{scene_index}"
    cap_dir.mkdir(parents=True, exist_ok=True)
    font = resized_font(54, extra_bold=True)
    y_center = 1435 if has_cutout else 1310

    # Group into punchy 3-4 word chunks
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
        chunk_text = " ".join(str(w["word"]).upper() for w in chunk)
        dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        line_w = dummy.textlength(chunk_text, font=font)
        # Keep font fitting comfortably inside 920px safe zone
        use_font = font if line_w <= 880 else resized_font(max(36, int(54 * 880 / max(1, line_w))), extra_bold=True)

        for active_i, active_word in enumerate(chunk):
            w_start = max(cursor_t, float(active_word["start"]))
            w_end = max(w_start + 0.06, float(active_word["end"]))
            if w_start > cursor_t + 0.04:
                entries.append((blank_path, w_start - cursor_t))

            frame_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
            draw = ImageDraw.Draw(frame_img, "RGBA")
            words_up = [str(w["word"]).upper() for w in chunk]
            full_line = " ".join(words_up)
            total_w = draw.textlength(full_line, font=use_font)
            pad_x, pad_y = 32, 18
            bx0 = (WIDTH - total_w) / 2.0 - pad_x
            bx1 = (WIDTH + total_w) / 2.0 + pad_x
            by0 = y_center - use_font.size // 2 - pad_y
            by1 = y_center + use_font.size // 2 + pad_y
            draw.rounded_rectangle((bx0, by0, bx1, by1), radius=16, fill=(10, 10, 12, 212), outline=(212, 175, 55, 65), width=2)

            cx = (WIDTH - total_w) / 2.0
            space_w = draw.textlength(" ", font=use_font)
            for idx, wtxt in enumerate(words_up):
                color = GOLD if idx == active_i else WHITE
                draw.text((cx, y_center - use_font.size // 2), wtxt, font=use_font, fill=color)
                cx += draw.textlength(wtxt, font=use_font) + space_w

            fpath = cap_dir / f"cap-{frame_idx:03d}.png"
            frame_img.save(fpath, format="PNG")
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
    # Repeat last file per FFmpeg concat demuxer requirement
    lines.append(f"file '{entries[-1][0].resolve().as_posix()}'")
    concat_file.write_text("\n".join(lines), encoding="utf-8")
    return concat_file


# ---------------------------------------------------------------------------
# 5. Scene compositing, sound design & <45 MB concat
# ---------------------------------------------------------------------------

def render_scene(
    bg_path: Path,
    is_video_bg: bool,
    base_overlay: Path,
    cutout_info: tuple[bool, int, int, int, int],
    cutout_base: Path,
    cutout_lit: Path,
    captions_concat: Path | None,
    voice_path: Path,
    destination: Path,
    duration: float,
    scene_index: int,
    ambient_audio: bool,
) -> None:
    pan_w, pan_h = even_int(WIDTH * 1.12), even_int(HEIGHT * 1.12)
    direction = 1 if scene_index % 2 == 1 else -1

    inputs: list[str] = []
    if is_video_bg:
        inputs += ["-stream_loop", "-1", "-i", str(bg_path)]
    else:
        inputs += ["-loop", "1", "-framerate", "30", "-i", str(bg_path)]

    inputs += ["-loop", "1", "-framerate", "30", "-i", str(base_overlay)]  # [1]
    inputs += ["-i", str(voice_path)]  # [2]
    next_idx = 3

    has_card, cx, cy, cw, ch = cutout_info
    card_base_idx = card_lit_idx = cap_idx = None
    if has_card:
        inputs += ["-loop", "1", "-framerate", "30", "-i", str(cutout_base)]
        card_base_idx = next_idx
        next_idx += 1
        inputs += ["-loop", "1", "-framerate", "30", "-i", str(cutout_lit)]
        card_lit_idx = next_idx
        next_idx += 1

    if captions_concat is not None:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(captions_concat)]
        cap_idx = next_idx
        next_idx += 1

    # Smooth cinematic slow-panning over oversized background frame
    crop_x = f"clip((in_w-out_w)*(0.5+{direction}*0.42*sin(t*0.24)),0,in_w-out_w)"
    crop_y = "clip((in_h-out_h)*(0.5-0.36*cos(t*0.19)),0,in_h-out_h)"
    eq_part = "eq=brightness=-0.16:saturation=0.70," if is_video_bg else ""
    filters = [
        f"[0:v]scale={pan_w}:{pan_h}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT}:x='{crop_x}':y='{crop_y}',{eq_part}format=yuv420p[bg]",
        "[1:v]format=rgba[baseov]",
        "[bg][baseov]overlay=0:0:format=auto[v0]",
    ]
    current_v = "[v0]"

    if has_card and card_base_idx is not None and card_lit_idx is not None:
        # Smooth upward settle (zero flapping paper!) + native FFmpeg left-to-right #D4AF37 highlighter wipe
        slide_expr = f"{cy}+max(0,38*(1-min(t/0.45,1)))"
        filters.append(f"[{card_base_idx}:v]format=rgba,fps=30,settb=AVTB,trim=duration={duration:.2f}[cbase]")
        filters.append(f"[{card_lit_idx}:v]format=rgba,fps=30,settb=AVTB,trim=duration={duration:.2f}[clit]")
        filters.append(f"[cbase][clit]xfade=transition=wiperight:duration=0.85:offset=0.65[cardanim]")
        filters.append(f"{current_v}[cardanim]overlay={cx}:'{slide_expr}':enable='gte(t,0.10)':format=auto[vc1]")
        current_v = "[vc1]"

    if cap_idx is not None:
        filters.append(f"[{cap_idx}:v]fps=30,format=rgba[capv]")
        filters.append(f"{current_v}[capv]overlay=0:0:format=auto[vfinal]")
        current_v = "[vfinal]"

    # Normalized speech + subtle procedural dark ambient bed + light documentary SFX
    filters.append(
        f"[2:a]apad=pad_dur=0.45,atrim=0:{duration:.2f},"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100,"
        f"aformat=sample_rates=44100:channel_layouts=stereo[sp]"
    )
    mix_inputs = ["[sp]"]

    # Subtle sub-bass transition hit at scene start
    filters.append(
        f"aevalsrc='0.28*sin(2*PI*(62-28*t)*t)*exp(-7*t)':s=44100:d=0.45,"
        f"lowpass=f=180,volume=0.22,aformat=sample_rates=44100:channel_layouts=stereo[hit]"
    )
    mix_inputs.append("[hit]")

    if has_card:
        # Soft tactile cutout entrance tick at t=0.14s (delayed cleanly)
        filters.append(
            f"aevalsrc='0.22*sin(2*PI*540*t)*exp(-48*t)':s=44100:d=0.12,"
            f"adelay=140|140,volume=0.14,aformat=sample_rates=44100:channel_layouts=stereo[tick]"
        )
        mix_inputs.append("[tick]")

    if ambient_audio:
        fade_out_start = max(0.2, duration - 0.8)
        filters.append(
            f"aevalsrc='0.34*sin(2*PI*73.42*t)+0.24*sin(2*PI*110.0*t)+0.16*sin(2*PI*146.83*t)"
            f"*(0.65+0.35*sin(2*PI*0.18*t))':s=44100:d={duration:.2f},"
            f"lowpass=f=310,volume=0.08,"
            f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_start:.2f}:d=0.8,"
            f"aformat=sample_rates=44100:channel_layouts=stereo[amb]"
        )
        mix_inputs.append("[amb]")

    filters.append(
        f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0[afinal]"
    )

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

    # Guarantee <45 MB for instant Telegram sendVideo playback/download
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
# 6. Clean 3-Part Telegram Delivery Pack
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
    video: Path,
    cover_png: Path,
    draft: dict[str, Any],
    duration: float,
    coverr_used: bool,
) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram delivery skipped: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured.")
        return False

    headline = str((draft.get("editorial") or {}).get("headline") or "Your 9:16 Reel is ready.")
    # Message 1: Finished 1080p MP4 Reel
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

    # Message 2: Finished 9:16 Minimalist Cover PNG
    if cover_png.exists():
        cover_title = str((draft.get("cover_config") or {}).get("title") or "")
        with cover_png.open("rb") as fh:
            r2 = requests.post(
                f"https://api.telegram.org/bot{token}/sendPhoto",
                data={
                    "chat_id": chat_id,
                    "caption": f'2/3 · 9:16 MINIMALIST COVER\n"{cover_title}"',
                },
                files={"photo": (cover_png.name, fh, "image/png")},
                timeout=90,
            )
        if not r2.ok or not r2.json().get("ok"):
            print(f"Cover sendPhoto warning ({r2.status_code}).")
        else:
            print("Message 2/3 delivered: 9:16 Cover PNG.")

    # Message 3: Copy-ready Publishing Pack
    pack = build_publishing_pack(draft, coverr_used)
    r3 = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": pack, "disable_web_page_preview": True},
        timeout=30,
    )
    if not r3.ok or not r3.json().get("ok"):
        print(f"Publishing pack sendMessage warning ({r3.status_code}).")
    else:
        print("Message 3/3 delivered: Copy-ready Publishing Pack.")
    return True


# ---------------------------------------------------------------------------
# 7. Main orchestration
# ---------------------------------------------------------------------------

def render(draft_path: Path, output_path: Path, cover_output_path: Path) -> None:
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    script = draft.get("video_script") or []
    if len(script) != 5:
        raise ValueError("Engine 1 drafts must contain exactly 5 scenes.")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("FFmpeg and ffprobe are required.")

    video_cfg = draft.get("video_config") or {}
    voice_id = str(video_cfg.get("voice_id") or "en-US-AndrewMultilingualNeural").strip()
    rate = sanitize_rate(video_cfg.get("voice_rate"))
    pitch = sanitize_pitch(video_cfg.get("voice_pitch"))
    ambient_audio = bool(video_cfg.get("ambient_audio", True))
    brand_handle = str(video_cfg.get("brand_handle") or os.getenv("BRAND_HANDLE", "")).strip()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cover_output_path.parent.mkdir(parents=True, exist_ok=True)
    any_coverr_used = False

    with tempfile.TemporaryDirectory(prefix="engine1-render-") as tmp:
        work = Path(tmp)

        # Build 9:16 minimalist FLUX + sharp typography Cover PNG
        flux_bg = work / "flux-raw.jpg"
        has_flux_bg = download_flux_cover_bg(draft, flux_bg)
        render_minimalist_cover(draft, flux_bg if has_flux_bg else None, cover_output_path)

        # Step 1: Synthesize all 5 scene voiceovers + word-level timings first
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
            total_raw_dur += dur + 0.30

        # Step 2: Guarantee strict <=60s Reel duration via gentle atempo if ever slightly over
        speed_factor = 1.0
        if total_raw_dur > MAX_REEL_SECONDS:
            speed_factor = min(1.25, total_raw_dur / MAX_REEL_SECONDS)
            print(f"Total audio {total_raw_dur:.2f}s exceeded {MAX_REEL_SECONDS}s — applying gentle {speed_factor:.2f}x tempo.")

        query_cache: dict[str, Path] = {}
        first_coverr: Path | None = None
        rendered_scenes: list[Path] = []

        for idx, scene in enumerate(script, start=1):
            raw_vp, raw_dur, raw_timings = scene_audio_raw[idx - 1]
            voice_path = raw_vp
            timings = raw_timings
            scene_dur = max(3.5, raw_dur + 0.30)

            if speed_factor > 1.01:
                adj_vp = work / f"voice-adj-{idx}.mp3"
                run(["ffmpeg", "-y", "-i", str(raw_vp), "-filter:a", f"atempo={speed_factor:.4f}", str(adj_vp)])
                voice_path = adj_vp
                scene_dur = max(3.0, probe_duration(adj_vp) + 0.18)
                timings = [
                    {"word": t["word"], "start": t["start"] / speed_factor, "end": t["end"] / speed_factor}
                    for t in raw_timings
                ]

            raw_query = str(scene.get("visual_query") or "dark moody architecture").strip()
            norm_query = re.sub(r"\s+", " ", raw_query.lower())
            bg_path = query_cache.get(norm_query)
            if bg_path is None:
                cand = work / f"coverr-{idx}.mp4"
                if coverr_background(raw_query, cand):
                    query_cache[norm_query] = cand
                    bg_path = cand
                    if first_coverr is None:
                        first_coverr = cand
                elif first_coverr is not None:
                    bg_path = first_coverr

            is_video_bg = bg_path is not None
            if is_video_bg:
                any_coverr_used = True
            else:
                bg_path = make_procedural_canvas(
                    (even_int(WIDTH * 1.12), even_int(HEIGHT * 1.12)),
                    work / f"canvas-{idx}.png",
                    seed_offset=idx,
                    crimson_hint=scene.get("tone_accent") == "crimson",
                )

            base_ov = render_scene_base_overlay(scene, idx, brand_handle, is_video_bg, work / f"ov-{idx}.png")
            c_base = work / f"cutout-base-{idx}.png"
            c_lit = work / f"cutout-lit-{idx}.png"
            cutout_info = render_poster_cutout_pair(scene, c_base, c_lit)
            caps_concat = build_kinetic_caption_concat(timings, scene_dur, work, idx, has_cutout=cutout_info[0])

            scene_mp4 = work / f"scene-{idx}.mp4"
            render_scene(
                bg_path, is_video_bg, base_ov, cutout_info, c_base, c_lit,
                caps_concat, voice_path, scene_mp4, scene_dur, idx, ambient_audio,
            )
            rendered_scenes.append(scene_mp4)

        concatenate_scenes(rendered_scenes, output_path, work)

    final_dur = probe_duration(output_path)
    final_bytes = output_path.stat().st_size
    print(f"DONE: {output_path} ({final_bytes / (1024 * 1024):.2f} MB, {WIDTH}x{HEIGHT}, {final_dur:.2f}s)")

    try:
        upload_three_part_telegram_pack(output_path, cover_output_path, draft, final_dur, any_coverr_used)
    except Exception as exc:
        print(f"Telegram delivery issue ({exc.__class__.__name__}); GitHub artifacts remain saved.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("draft.json"))
    parser.add_argument("--output", type=Path, default=Path("output/video.mp4"))
    parser.add_argument("--cover", type=Path, default=Path("output/cover.png"))
    args = parser.parse_args()
    render(args.input, args.output, args.cover)


if __name__ == "__main__":
    main()
