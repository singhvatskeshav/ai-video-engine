#!/usr/bin/env python3
"""
AI VIDEO INTELLIGENCE ENGINE — 1080P LUXURY EDITORIAL VIDEO FACTORY (render.py)
-------------------------------------------------------------------------------
Features:
- Dual 1080p Formats: Landscape 1920x1080 (16:9) & Vertical Reel 1080x1920 (9:16)
- Consistent Matte-Black (#0A0A0A) Luxury Editorial Palette (@wealth aesthetic)
- Crisp White (#FFFFFF) + Muted Gold (#D4AF37) Highlighted Typography
- Real Verified Article Cutout Cards rendered cleanly at 1080p (ZERO paper animations)
- Smooth Cinematic Slow-Panning B-Roll via Coverr API (+ matte-black ambient fallback)
- Crisp Indian-US Neural Voiceover via Edge-TTS with Retry & Multi-Voice + gTTS Fallback
- Subtle Consistent Dark Ambient Brand Audio Pad (procedurally generated, 0% copyright risk)
- Automatic Telegram 1080p MP4 Delivery (<46 MB cap) + Copy-Ready Metadata Message
- Optional YouTube Data API v3 Auto-Upload (Unlisted/Public) + Phase-2 R2/Instagram Ready
"""

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageDraw, ImageFont

# =============================================================================
# DESIGN TOKENS (@wealth Minimalist Dark Luxury Palette)
# =============================================================================
COLOR_BG_HEX = "0x0A0A0A"
COLOR_WHITE = (248, 248, 250, 255)
COLOR_SILVER = (176, 180, 192, 255)
COLOR_MUTED = (128, 132, 145, 255)
COLOR_GOLD = (212, 175, 55, 255)       # #D4AF37
COLOR_GOLD_SOFT = (212, 175, 55, 42)
COLOR_CARD_BG = (16, 17, 22, 238)
COLOR_CARD_BORDER = (52, 55, 68, 255)

FPS = 30
WORK_DIR = Path("build_tmp")
OUT_DIR = Path("output")
FONTS_DIR = Path("fonts")

VOICE_FALLBACK_CHAIN = [
    "en-US-AndrewMultilingualNeural",
    "en-IN-PrabhatNeural",
    "en-US-ChristopherNeural",
    "en-GB-RyanNeural",
]


def run_cmd(cmd: List[str], desc: str) -> None:
    """Execute a shell command cleanly and raise readable errors on failure."""
    print(f"[CMD] {desc}: {' '.join(cmd[:8])} ...")
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{desc} failed (code {result.returncode}):\n{result.stderr[-1200:]}")


def get_audio_duration(path: Path) -> float:
    """Measure exact media duration in seconds using ffprobe."""
    res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        dur = float(res.stdout.strip())
        return max(dur, 2.5)
    except Exception:
        return 8.0


def load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    """Load Montserrat/Inter fonts downloaded by workflow, with safe Linux fallbacks."""
    candidates = (
        [
            FONTS_DIR / "Montserrat-Bold.ttf",
            FONTS_DIR / "Inter-Bold.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
        if bold
        else [
            FONTS_DIR / "Inter-Regular.ttf",
            FONTS_DIR / "Montserrat-Regular.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    )
    for fp in candidates:
        if fp.exists():
            try:
                return ImageFont.truetype(str(fp), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


# =============================================================================
# 1. RESILIENT HUMAN-GRADE VOICEOVER SYNTHESIS (EDGE-TTS + RETRIES + gTTS)
# =============================================================================
async def _edge_tts_once(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await communicate.save(str(out_mp3))
    if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
        raise RuntimeError("Edge-TTS produced an empty audio file")


def synthesize_scene_audio(
    text: str,
    preferred_voice: str,
    rate: str,
    pitch: str,
    out_wav: Path,
) -> float:
    """Generate crisp normalized speech WAV with multi-voice retries and gTTS fallback."""
    clean_text = re.sub(r"\s+", " ", text or "").strip()
    if not clean_text:
        clean_text = "Observe the structural shift carefully."

    raw_mp3 = out_wav.with_suffix(".raw.mp3")
    voices_to_try = []
    for v in [preferred_voice] + VOICE_FALLBACK_CHAIN:
        if v and v not in voices_to_try:
            voices_to_try.append(v)

    synthesized = False
    for voice in voices_to_try:
        for attempt in range(1, 3):
            try:
                print(f"[TTS] Trying {voice} (attempt {attempt})...")
                asyncio.run(_edge_tts_once(clean_text, voice, rate, pitch, raw_mp3))
                synthesized = True
                break
            except Exception as exc:
                print(f"[TTS WARN] {voice} attempt {attempt} failed: {exc}")
                time.sleep(1.5 * attempt)
        if synthesized:
            break

    if not synthesized:
        print("[TTS FALLBACK] Switching to gTTS fallback...")
        from gtts import gTTS

        tts = gTTS(text=clean_text, lang="en", tld="co.in", slow=False)
        tts.save(str(raw_mp3))

    # Normalize loudness + add clean 0.25s tail pause so scene cuts feel calm & human
    run_cmd(
        [
            "ffmpeg", "-y", "-i", str(raw_mp3),
            "-af", "loudnorm=I=-15:TP=-1.5:LRA=9,apad=pad_dur=0.35",
            "-ar", "48000", "-ac", "2",
            str(out_wav),
        ],
        f"Normalize scene audio {out_wav.name}",
    )
    return get_audio_duration(out_wav)


# =============================================================================
# 2. COVERR API DARK B-ROLL FETCHER (+ MATTE-BLACK CINEMATIC FALLBACK)
# =============================================================================
def fetch_coverr_broll(
    query: str,
    target_w: int,
    target_h: int,
    used_ids: set,
    out_mp4: Path,
) -> Optional[Path]:
    """Fetch a moody HD stock clip from Coverr API without repeating clips."""
    api_key = (os.getenv("COVERR_API_KEY") or "").strip()
    if not api_key:
        print("[COVERR] No COVERR_API_KEY set; using luxury matte-black canvas.")
        return None

    search_terms = [
        query,
        "dark technology city night",
        "minimalist dark abstract",
    ]

    for term in search_terms:
        try:
            resp = requests.get(
                "https://api.coverr.co/videos",
                params={"api_key": api_key, "query": term, "page_size": 10},
                timeout=15,
            )
            if resp.status_code != 200:
                print(f"[COVERR WARN] HTTP {resp.status_code} for '{term}'")
                continue
            hits = resp.json().get("hits") or []
            for item in hits:
                vid_id = str(item.get("id") or "")
                if vid_id in used_ids:
                    continue
                urls = item.get("urls") or {}
                mp4_url = urls.get("mp4") or urls.get("mp4_download") or urls.get("mp4_preview")
                if not mp4_url:
                    continue
                print(f"[COVERR] Downloading clip {vid_id} for '{term}'...")
                dl = requests.get(mp4_url, stream=True, timeout=30)
                if dl.status_code == 200:
                    with open(out_mp4, "wb") as f:
                        for chunk in dl.iter_content(chunk_size=131072):
                            if chunk:
                                f.write(chunk)
                    if out_mp4.exists() and out_mp4.stat().st_size > 100_000:
                        used_ids.add(vid_id)
                        return out_mp4
        except Exception as exc:
            print(f"[COVERR WARN] Error searching '{term}': {exc}")

    return None


def create_fallback_dark_canvas(width: int, height: int, duration: float, scene_idx: int, out_mp4: Path) -> Path:
    """Create a sleek matte-black #0A0A0A editorial canvas with subtle gold radial light."""
    img = Image.new("RGB", (width, height), (10, 10, 12))
    draw = ImageDraw.Draw(img)
    cx = int(width * (0.35 + 0.1 * (scene_idx % 3)))
    cy = int(height * 0.25)
    max_r = int(max(width, height) * 0.75)

    for step in range(40, 0, -1):
        r = int(max_r * (step / 40))
        glow = int(16 * (1 - step / 40))
        col = (10 + glow, 10 + int(glow * 0.85), 12 + int(glow * 0.45))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)

    bg_png = out_mp4.with_suffix(".bg.png")
    img.save(bg_png)
    run_cmd(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(bg_png),
            "-t", f"{duration:.3f}",
            "-vf", f"scale={int(width*1.08)}:{int(height*1.08)},crop={width}:{height}:'t*4':'t*2',fps={FPS}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium",
            str(out_mp4),
        ],
        f"Render matte-black fallback canvas (scene {scene_idx})",
    )
    return out_mp4


# =============================================================================
# 3. 1080P EDITORIAL OVERLAY & VERIFIED ARTICLE CUTOUT RENDERER (ZERO PAPER FX)
# =============================================================================
def draw_rounded_rect(draw: ImageDraw.ImageDraw, box: Tuple[int, int, int, int], radius: int, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def render_scene_overlay_png(
    draft: Dict,
    scene: Dict,
    width: int,
    height: int,
    scene_idx: int,
    total_scenes: int,
    out_png: Path,
) -> Path:
    """Render crisp 1080p transparent PNG containing typography + real article cutout card."""
    is_landscape = width > height
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Dark moody editorial overlay (48% tint + deeper top/bottom vignette for instant legibility)
    draw.rectangle((0, 0, width, height), fill=(8, 8, 11, 132))
    vignette_h = int(height * 0.28)
    for i in range(vignette_h):
        alpha = int(115 * (1 - i / vignette_h))
        draw.line((0, i, width, i), fill=(5, 5, 7, alpha))
        draw.line((0, height - 1 - i, width, height - 1 - i), fill=(5, 5, 7, alpha))

    margin_x = int(width * (0.075 if is_landscape else 0.08))
    safe_w = width - 2 * margin_x

    # Top Eyebrow Tag: Domain + Mode
    font_tag = load_font(bold=True, size=24 if is_landscape else 26)
    eyebrow = f"{draft.get('domain', 'INTELLIGENCE').upper()}   •   {draft.get('mode', 'ANALYSIS').upper()}"
    top_y = int(height * (0.085 if is_landscape else 0.075))
    draw.text((margin_x, top_y), eyebrow, font=font_tag, fill=COLOR_GOLD)
    draw.rectangle((margin_x, top_y + 38, margin_x + 110, top_y + 41), fill=COLOR_GOLD)

    # Headline with Gold Accent Word (@wealth style)
    headline_text = (scene.get("on_screen_text") or "").upper().strip()
    accent_word = (scene.get("accent_word") or "").upper().strip()
    cutout = scene.get("article_cutout") or {}
    has_cutout = bool(cutout.get("show") and cutout.get("headline"))

    font_h1 = load_font(bold=True, size=68 if is_landscape else 72)
    wrap_chars = 24 if is_landscape else 17
    headline_lines = textwrap.wrap(headline_text, width=wrap_chars)[:3]

    # Position headline cleanly above cutout card or centered when no cutout
    if has_cutout:
        hl_start_y = int(height * (0.18 if is_landscape else 0.17))
    else:
        hl_start_y = int(height * (0.36 if is_landscape else 0.37))

    line_h = 84 if is_landscape else 88
    for idx_ln, line in enumerate(headline_lines):
        y_pos = hl_start_y + idx_ln * line_h
        words = line.split(" ")
        # Measure full line width for clean centering
        total_w = sum(draw.textlength(w + " ", font=font_h1) for w in words) - draw.textlength(" ", font=font_h1)
        cur_x = (width - total_w) / 2
        for w in words:
            clean_w = re.sub(r"[^A-Z0-9]", "", w)
            clean_acc = re.sub(r"[^A-Z0-9]", "", accent_word)
            is_gold = bool(clean_acc and (clean_w == clean_acc or clean_acc in clean_w))
            draw.text((cur_x, y_pos), w, font=font_h1, fill=COLOR_GOLD if is_gold else COLOR_WHITE)
            cur_x += draw.textlength(w + " ", font=font_h1)

    # Sleek Dark-Mode Verified Article Cutout Card (NO paper animation)
    if has_cutout:
        card_w = int(width * (0.76 if is_landscape else 0.86))
        card_x = (width - card_w) // 2
        card_y = int(height * (0.44 if is_landscape else 0.42))
        card_h = int(height * (0.39 if is_landscape else 0.34))

        draw_rounded_rect(
            draw,
            (card_x, card_y, card_x + card_w, card_y + card_h),
            radius=22,
            fill=COLOR_CARD_BG,
            outline=COLOR_CARD_BORDER,
            width=2,
        )
        # Left luxury gold vertical editorial bar
        draw_rounded_rect(
            draw,
            (card_x + 2, card_y + 20, card_x + 9, card_y + card_h - 20),
            radius=4,
            fill=COLOR_GOLD,
        )

        pad_x = card_x + 36
        inner_w = card_w - 68
        font_pub = load_font(bold=True, size=24 if is_landscape else 26)
        font_ch = load_font(bold=True, size=34 if is_landscape else 36)
        font_q = load_font(bold=False, size=26 if is_landscape else 28)
        font_foot = load_font(bold=False, size=20 if is_landscape else 22)

        pub_line = f"VERIFIED SOURCE  •  {str(cutout.get('publisher', '')).upper()}  •  {cutout.get('date', 'RECENT')}"
        draw.text((pad_x, card_y + 28), pub_line[:74], font=font_pub, fill=COLOR_GOLD)

        # Real article headline
        ch_lines = textwrap.wrap(str(cutout.get("headline", "")), width=52 if is_landscape else 34)[:2]
        cy = card_y + 72
        for cl in ch_lines:
            draw.text((pad_x, cy), cl, font=font_ch, fill=COLOR_WHITE)
            cy += 44

        # Gold-tinted verified excerpt block
        quote_raw = str(cutout.get("highlight_quote") or "").strip()
        if quote_raw:
            q_lines = textwrap.wrap(f'"{quote_raw}"', width=62 if is_landscape else 40)[:4]
            q_box_y = cy + 16
            q_box_h = len(q_lines) * 35 + 24
            draw_rounded_rect(
                draw,
                (pad_x, q_box_y, card_x + card_w - 32, min(q_box_y + q_box_h, card_y + card_h - 48)),
                radius=12,
                fill=COLOR_GOLD_SOFT,
            )
            qy = q_box_y + 12
            for ql in q_lines:
                if qy + 30 < card_y + card_h - 46:
                    draw.text((pad_x + 16, qy), ql, font=font_q, fill=COLOR_WHITE)
                    qy += 35

        # Subtle source footer
        draw.text(
            (pad_x, card_y + card_h - 40),
            f"Source Reference: {cutout.get('publisher', 'Verified Publication')}",
            font=font_foot,
            fill=COLOR_MUTED,
        )

    # Bottom clean editorial subtitle / spoken summary bar (subtle & readable)
    if not has_cutout:
        font_sub = load_font(bold=False, size=32 if is_landscape else 34)
        sub_lines = textwrap.wrap(scene.get("spoken_text", ""), width=58 if is_landscape else 36)[:3]
        sub_y = int(height * (0.68 if is_landscape else 0.66))
        for sl in sub_lines:
            tw = draw.textlength(sl, font=font_sub)
            draw.text(((width - tw) / 2, sub_y), sl, font=font_sub, fill=COLOR_SILVER)
            sub_y += 44

    # Optional Brand Handle (100% clean screen if left blank)
    brand_handle = (draft.get("video_config") or {}).get("brand_handle", "").strip()
    if brand_handle:
        font_brand = load_font(bold=True, size=24)
        bw = draw.textlength(brand_handle, font=font_brand)
        draw.text((width - margin_x - bw, top_y), brand_handle, font=font_brand, fill=COLOR_MUTED)

    # Subtle Gold Editorial Progress Bar at bottom edge
    bar_y = height - 22
    bar_w = safe_w
    progress = (scene_idx + 1) / max(total_scenes, 1)
    draw.rectangle((margin_x, bar_y, margin_x + bar_w, bar_y + 5), fill=(45, 45, 55, 190))
    draw.rectangle((margin_x, bar_y, margin_x + int(bar_w * progress), bar_y + 5), fill=COLOR_GOLD)

    img.save(out_png)
    return out_png


# =============================================================================
# 4. COMPOSITE SCENE & FULL 1080P MASTER VIDEO WITH DARK AMBIENT BRAND SOUND
# =============================================================================
def build_scene_clip(
    broll_mp4: Optional[Path],
    overlay_png: Path,
    audio_wav: Path,
    duration: float,
    width: int,
    height: int,
    scene_idx: int,
    out_mp4: Path,
) -> Path:
    """Combine smooth slow-panning B-roll + 1080p editorial overlay + synced voiceover."""
    if broll_mp4 is None or not broll_mp4.exists():
        broll_mp4 = create_fallback_dark_canvas(width, height, duration, scene_idx, out_mp4.with_suffix(".fallback.mp4"))

    # Smooth gentle slow-panning motion over darkened B-roll + clean fade-in overlay
    pan_w = int(width * 1.08)
    pan_h = int(height * 1.08)
    filter_complex = (
        f"[0:v]scale={pan_w}:{pan_h}:force_original_aspect_ratio=increase,"
        f"crop={pan_w}:{pan_h},"
        f"crop={width}:{height}:'min(max(0,t*5),{pan_w-width})':'min(max(0,t*2.5),{pan_h-height})',"
        f"eq=contrast=1.08:saturation=0.72:brightness=-0.06,fps={FPS},format=rgba[bg];"
        f"[1:v]format=rgba,fade=t=in:st=0:d=0.45:alpha=1,fade=t=out:st={max(duration-0.4, 0.5):.2f}:d=0.35:alpha=1[ov];"
        f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[vout]"
    )

    run_cmd(
        [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(broll_mp4),
            "-loop", "1", "-i", str(overlay_png),
            "-i", str(audio_wav),
            "-t", f"{duration:.3f}",
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "2:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest",
            str(out_mp4),
        ],
        f"Composite 1080p scene {scene_idx + 1}",
    )
    return out_mp4


def stitch_and_master_video(scene_clips: List[Path], ambient_audio: bool, final_mp4: Path) -> Path:
    """Concatenate scenes, layer signature dark ambient pad, and enforce <46MB Telegram cap."""
    concat_file = WORK_DIR / "concat.txt"
    with open(concat_file, "w", encoding="utf-8") as f:
        for clip in scene_clips:
            f.write(f"file '{clip.resolve()}'\n")

    raw_master = WORK_DIR / "master_raw.mp4"
    run_cmd(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c", "copy", str(raw_master),
        ],
        "Concatenate 5 scenes",
    )

    total_dur = get_audio_duration(raw_master)

    if ambient_audio:
        # Procedural deep dark editorial ambient pad (warm 55Hz + 110Hz + filtered pink warmth at -27 dB)
        ambient_wav = WORK_DIR / "dark_ambient.wav"
        run_cmd(
            [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"sine=frequency=55:duration={total_dur:.2f}",
                "-f", "lavfi", "-i", f"sine=frequency=110:duration={total_dur:.2f}",
                "-f", "lavfi", "-i", f"anoisesrc=color=pink:duration={total_dur:.2f}",
                "-filter_complex",
                "[0:a]volume=0.05[s1];[1:a]volume=0.025[s2];[2:a]lowpass=f=180,volume=0.04[n1];"
                "[s1][s2][n1]amix=inputs=3:duration=longest,afade=t=in:st=0:d=1.2,afade=t=out:st="
                f"{max(total_dur-1.5, 0.5):.2f}:d=1.5[amb]",
                "-map", "[amb]", "-ar", "48000", "-ac", "2", str(ambient_wav),
            ],
            "Generate signature dark ambient brand audio",
        )
        run_cmd(
            [
                "ffmpeg", "-y", "-i", str(raw_master), "-i", str(ambient_wav),
                "-filter_complex", "[0:a]volume=1.0[vox];[1:a]volume=0.45[pad];[vox][pad]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                str(final_mp4),
            ],
            "Master final 1080p video with dark ambient pad",
        )
    else:
        run_cmd(
            [
                "ffmpeg", "-y", "-i", str(raw_master),
                "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                str(final_mp4),
            ],
            "Master final 1080p video (voice only)",
        )

    # Guarantee file stays safely below Telegram's 50 MB Bot API upload cap
    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[MASTER] Final 1080p MP4 size: {size_mb:.2f} MB")
    if size_mb > 46.0:
        compressed = WORK_DIR / "final_compressed.mp4"
        run_cmd(
            [
                "ffmpeg", "-y", "-i", str(final_mp4),
                "-c:v", "libx264", "-preset", "medium", "-b:v", "4200k", "-maxrate", "4600k", "-bufsize", "8000k",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                str(compressed),
            ],
            "Optimize 1080p bitrate for Telegram 50MB cap",
        )
        shutil.move(str(compressed), str(final_mp4))

    return final_mp4


# =============================================================================
# 5. TELEGRAM DELIVERY + OPTIONAL YOUTUBE DATA API V3 UPLOAD
# =============================================================================
def deliver_to_telegram(final_mp4: Path, draft: Dict, width: int, height: int, yt_url: Optional[str]) -> None:
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        print("[TELEGRAM] Skipping upload: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing.")
        return

    headline = (draft.get("editorial") or {}).get("headline", "AI Video Intelligence Brief")
    fmt = (draft.get("video_config") or {}).get("format", "reel_1080p")
    duration = int(round(get_audio_duration(final_mp4)))

    caption = f"1080p Video Ready: {headline}\nFormat: {fmt} ({width}x{height}) | Duration: {duration}s"
    if yt_url:
        caption += f"\nYouTube: {yt_url}"

    with open(final_mp4, "rb") as vf:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data={
                "chat_id": chat_id,
                "caption": caption[:1000],
                "width": width,
                "height": height,
                "duration": duration,
                "supports_streaming": "true",
            },
            files={"video": (final_mp4.name, vf, "video/mp4")},
            timeout=180,
        )
    if not resp.ok or not resp.json().get("ok"):
        raise RuntimeError(f"Telegram sendVideo failed: {resp.text[:300]}")

    # Send copy-ready publishing pack immediately below the video
    social = draft.get("social_metadata") or {}
    sources = (draft.get("verification") or {}).get("sources") or []
    src_lines = "\n".join(f"- {s.get('publisher')}: {s.get('url')}" for s in sources[:4])
    meta_msg = (
        f"TITLE:\n{social.get('youtube_title', headline)}\n\n"
        f"CAPTION:\n{social.get('caption', '')}\n\n"
        f"PINNED COMMENT:\n{social.get('pinned_comment', '')}\n\n"
        f"VERIFIED SOURCES:\n{src_lines}"
    )
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": meta_msg[:3900], "disable_web_page_preview": True},
        timeout=30,
    )
    print("[TELEGRAM] Video + Publishing Pack delivered successfully.")


def upload_to_youtube_if_configured(final_mp4: Path, draft: Dict) -> Optional[str]:
    """Optional YouTube Data API v3 auto-upload (defaults to unlisted safety net)."""
    client_id = (os.getenv("YOUTUBE_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("YOUTUBE_CLIENT_SECRET") or "").strip()
    refresh_token = (os.getenv("YOUTUBE_REFRESH_TOKEN") or "").strip()
    if not (client_id and client_secret and refresh_token):
        print("[YOUTUBE] Credentials not configured; skipping YouTube auto-upload.")
        return None

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        youtube = build("youtube", "v3", credentials=creds)
        social = draft.get("social_metadata") or {}
        privacy = (os.getenv("YOUTUBE_PRIVACY_STATUS") or "unlisted").strip().lower()

        body = {
            "snippet": {
                "title": str(social.get("youtube_title") or draft.get("editorial", {}).get("headline", "Intelligence Brief"))[:95],
                "description": str(social.get("caption") or "")[:4500],
                "tags": (social.get("tags") or ["Analysis", "Intelligence"])[:15],
                "categoryId": "27",  # Education
            },
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        }
        media = MediaFileUpload(str(final_mp4), mimetype="video/mp4", resumable=True)
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = request.execute()
        vid_id = response.get("id")
        if vid_id:
            url = f"https://youtu.be/{vid_id}"
            print(f"[YOUTUBE] Uploaded ({privacy}): {url}")
            return url
    except Exception as exc:
        print(f"[YOUTUBE WARN] Upload failed (continuing to Telegram delivery): {exc}")
    return None


# =============================================================================
# MAIN ENTRYPOINT
# =============================================================================
def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1080p AI Video Intelligence Brief")
    parser.add_argument("--draft", required=True, help="Path to draft JSON payload")
    args = parser.parse_args()

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(args.draft, "r", encoding="utf-8") as f:
        draft = json.load(f)

    vcfg = draft.get("video_config") or {}
    fmt = vcfg.get("format", "reel_1080p")
    width, height = (1920, 1080) if fmt == "landscape_1080p" else (1080, 1920)
    preferred_voice = vcfg.get("voice_id") or VOICE_FALLBACK_CHAIN[0]
    voice_rate = vcfg.get("voice_rate") or "+2%"
    voice_pitch = vcfg.get("voice_pitch") or "-2Hz"
    ambient_audio = vcfg.get("ambient_audio", True)

    scenes = draft.get("video_script") or []
    if not scenes:
        raise ValueError("Draft JSON contains no video_script scenes.")

    print(f"[START] Rendering {len(scenes)} scenes at {width}x{height} ({fmt}) | Voice: {preferred_voice}")

    used_coverr_ids = set()
    scene_clips: List[Path] = []

    for idx, scene in enumerate(scenes):
        s_wav = WORK_DIR / f"scene_{idx+1}.wav"
        s_broll = WORK_DIR / f"scene_{idx+1}_broll.mp4"
        s_overlay = WORK_DIR / f"scene_{idx+1}_overlay.png"
        s_clip = WORK_DIR / f"scene_{idx+1}_final.mp4"

        dur = synthesize_scene_audio(
            scene.get("spoken_text", ""),
            preferred_voice,
            voice_rate,
            voice_pitch,
            s_wav,
        )
        broll_path = fetch_coverr_broll(
            scene.get("visual_query", "dark minimalist city night"),
            width,
            height,
            used_coverr_ids,
            s_broll,
        )
        render_scene_overlay_png(draft, scene, width, height, idx, len(scenes), s_overlay)
        build_scene_clip(broll_path, s_overlay, s_wav, dur, width, height, idx, s_clip)
        scene_clips.append(s_clip)

    slug = re.sub(r"[^a-zA-Z0-9_-]", "", str(draft.get("news_id") or "video"))[:40]
    final_mp4 = OUT_DIR / f"{slug}_{fmt}.mp4"
    stitch_and_master_video(scene_clips, ambient_audio, final_mp4)

    yt_url = upload_to_youtube_if_configured(final_mp4, draft)
    deliver_to_telegram(final_mp4, draft, width, height, yt_url)
    print(f"[DONE] Complete: {final_mp4}")


if __name__ == "__main__":
    main()
  
