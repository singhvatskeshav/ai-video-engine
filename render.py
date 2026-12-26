#!/usr/bin/env python3
"""Engine 1 Renderer v4 — Theme-Adaptive HTML/CSS/GSAP 9:16 Documentary Engine.

Hard Freeze (preserved verbatim from v3):
- Minimalist FLUX + razor-sharp typography 9:16 Cover PNG (render_minimalist_cover)
- Copy-ready 3rd Telegram output: Publishing Pack (build_publishing_pack)
  (only appends one plain-text 'Videos by Coverr (coverr.co)' footer line when Coverr clips were used)

NO auto-upload code (zero publish_youtube.py, publish_instagram.py, AUTO_PUBLISH, or publish buttons).

Upgrades in v4:
- 5 rich topic-matched editorial themes (editorial_news, infra_tech, markets_capital,
  policy_power, mindset_agency) loaded from config/themes.json — zero flat default black
- Full-bleed 1080x1920 layout eliminating blank lower deck Y=1248..1920
- Deterministic HTML/CSS/GSAP compositor (html_compositor.py): HyperFrames CLI primary
  with automatic Playwright Chromium + GSAP seek fallback
- Dual-script Hinglish pipeline: Roman Hinglish captions/display + Devanagari tts_script
- Hinglish Voice Adapter: Sarvam AI Bulbul v4 Flash (when SARVAM_API_KEY set) ->
  zero-cost edge-tts hi-IN-MadhurNeural / en-IN-PrabhatNeural -> gTTS fallback
- Progressive left-to-right line highlighting via Range.getClientRects() / page.get_text("words")
- 5 animated HTML/SVG/GSAP visual explainers: flowchart, comparison_bars, analogy_card,
  stakeholder_map, case_timeline
- Runtime auto-QA gate (qa_gate.py) on every render
- Partial re-render --patch mode with full single-scene TTS + word_timings splice
- Optional env-gated secondary B-roll (Pexels / Pixabay) + Wikimedia fallback
- Tasteful branding constants (INTEGRATED / @integrate.ais)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import time
import wave
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests
from PIL import Image, ImageDraw, ImageFont

from html_compositor import (
    build_caption_chunks,
    get_brand_config,
    mux_scene_audio,
    prepare_scene_composition_dir,
    render_scene_visual_mp4,
    resolve_theme,
)
from qa_gate import evaluate_video_qa, measure_avg_silence_ms, measure_longest_silence_ms, probe_media

# ---------------------------------------------------------------------------
# Canvas, Palette (kept for FROZEN cover renderer) & Branding Constants
# ---------------------------------------------------------------------------
WIDTH = 1080
HEIGHT = 1920
BOOK_WIDTH = 1920
BOOK_HEIGHT = 1080
SAFE_LEFT = 56
SAFE_RIGHT = 960
SAFE_TOP = 190
SAFE_BOT = 1310

BRAND_NAME = "INTEGRATED"
BRAND_HANDLE = "@integrate.ais"
_LEGACY_BRAND_RE = re.compile(r"keshav(?:ats\.in|vats|\s+vats)", re.IGNORECASE)


def normalize_brand_handle(raw_handle: str | None) -> str:
    clean = str(raw_handle or "").strip()
    if not clean or _LEGACY_BRAND_RE.search(clean):
        return BRAND_HANDLE
    return clean

MATTE_BLACK = (10, 10, 10)
WHITE = (255, 255, 255, 255)
GOLD = (212, 175, 55, 255)
GOLD_RGB = (212, 175, 55)
CRIMSON = (178, 58, 58, 255)
CRIMSON_RGB = (178, 58, 58)

SPEC_VERSION = "2026-12-26-engine1-v7.0.1"
CAPTION_SYNC_LEAD_MS = int(float(os.getenv("CAPTION_SYNC_LEAD_MS", "-70")))
MUSIC_DIR = Path(__file__).resolve().parent / "assets" / "music"
MUSIC_LIBRARY: dict[str, dict[str, list[str]]] = {
    "automation_edge": {
        "clean": ["tech_pulse_clean"],
        "urgent": ["tech_pulse_clean"],
        "investigative": ["tech_investigative"],
        "reflective": ["tech_pulse_clean"],
    },
    "capital_code": {
        "investigative": ["doc_cello_tension"],
        "urgent": ["doc_cello_tension"],
        "reflective": ["boardroom_minimal"],
        "clean": ["boardroom_minimal"],
    },
    "hidden_library": {
        "reflective": ["warm_cinema_ambient"],
        "clean": ["warm_cinema_ambient"],
        "investigative": ["philosophical_minimal"],
        "urgent": ["philosophical_minimal"],
    },
}


def select_music_track(niche: str, text_blob: str = "", explicit_track: str = "") -> dict[str, Any]:
    """Auto-select a real CC0/PD niche music track based on niche + topic emotional mood."""
    valid_tracks = {
        "tech_pulse_clean", "tech_investigative",
        "doc_cello_tension", "boardroom_minimal",
        "warm_cinema_ambient", "philosophical_minimal",
    }
    n_key = str(niche or "automation_edge").strip().lower()
    if n_key not in MUSIC_LIBRARY:
        n_key = "hidden_library" if "book" in n_key or "library" in n_key else ("capital_code" if "capital" in n_key or "market" in n_key else "automation_edge")

    low = str(text_blob or "").lower()
    if any(k in low for k in ("crash", "scam", "fraud", "layoff", "crisis", "risk", "trap", "shock", "warning", "debt", "loss", "ban", "fine", "investigation", "audit", "leak", "tariff", "rbi", "sebi", "power", "machiavelli", "kautilya", "war")):
        mood = "investigative"
    elif any(k in low for k in ("breaking", "urgent", "now", "fast", "deadline", "replace", "today", "24h", "drop")):
        mood = "urgent"
    else:
        mood = "reflective" if n_key in ("hidden_library", "capital_code") else "clean"

    exp = str(explicit_track or "").strip().lower().replace(".mp3", "")
    track_id = exp if exp in valid_tracks else MUSIC_LIBRARY[n_key][mood][0]
    track_path = MUSIC_DIR / f"{track_id}.mp3"
    return {
        "music_track": track_id,
        "music_mood": mood,
        "music_path": track_path if track_path.exists() else None,
    }


def apply_ducked_music_bed(
    input_mp4: Path,
    output_mp4: Path,
    music_path: Path | None,
    *,
    is_book: bool = False,
    target_lufs: float = -14.5,
) -> dict[str, Any]:
    """Mix one continuous real CC0/PD music loop with FFmpeg sidechaincompress ducking.

    Music sits ~ -15 dB during pauses and ducks cleanly to ~ -20 dB under speech,
    normalized to -14.5 LUFS broadcast target with video copied bit-exact (`-c:v copy`).
    """
    if not music_path or not music_path.exists():
        shutil.copy2(input_mp4, output_mp4)
        return {"music_applied": False, "music_track": "", "music_ducking": False}
    media_info = probe_media(input_mp4) if "probe_media" in globals() else {}
    v_dur = max(1.0, float(media_info.get("video_duration") or probe_duration(input_mp4)))
    sr = 48000 if is_book else 44100
    fade_out_st = max(0.3, v_dur - 1.1)
    fc = (
        f"[0:a]aresample={sr}:async=1:first_pts=0,apad=whole_dur={v_dur:.4f},atrim=0:{v_dur:.4f},"
        f"aformat=sample_rates={sr}:channel_layouts=stereo,asplit=2[vo_main][vo_sc];"
        f"[1:a]atrim=0:{v_dur:.4f},aresample={sr}:async=1:first_pts=0,aformat=sample_rates={sr}:channel_layouts=stereo,"
        f"volume=-15dB,afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_st:.2f}:d=1.05[mus_raw];"
        f"[mus_raw][vo_sc]sidechaincompress=threshold=0.025:ratio=6:attack=60:release=420:makeup=1[mus_duck];"
        f"[vo_main][mus_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=7,aresample={sr}:async=1:first_pts=0,"
        f"apad=whole_dur={v_dur:.4f},atrim=0:{v_dur:.4f}[afinal]"
    )
    a_flags = (
        ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "192k", "-ar", str(sr), "-ac", "2"]
        if is_book
        else ["-c:a", "aac", "-b:a", "192k", "-ar", str(sr), "-ac", "2"]
    )
    run([
        "ffmpeg", "-y",
        "-i", str(input_mp4),
        "-stream_loop", "-1", "-i", str(music_path),
        "-filter_complex", fc,
        "-map", "0:v", "-map", "[afinal]",
        "-c:v", "copy",
        *a_flags,
        "-movflags", "+faststart",
        str(output_mp4),
    ], timeout=180)
    return {"music_applied": True, "music_track": music_path.stem, "music_ducking": True}
TARGET_ENCODE_MB = 41.5
TARGET_ENCODE_BYTES = int(TARGET_ENCODE_MB * 1024 * 1024)
MAX_REEL_SECONDS = 146.0
MAX_BOOK_SECONDS = 285.0
NICHE_PERSONAS_PATH = Path(__file__).resolve().parent / "config" / "niche_personas.json"
_NICHE_PERSONAS_CACHE: dict[str, Any] | None = None


def load_niche_personas_config() -> dict[str, Any]:
    global _NICHE_PERSONAS_CACHE
    if _NICHE_PERSONAS_CACHE is None:
        try:
            _NICHE_PERSONAS_CACHE = json.loads(NICHE_PERSONAS_PATH.read_text(encoding="utf-8"))
        except Exception:
            _NICHE_PERSONAS_CACHE = {"niches": {}, "voice_cues": {}, "voice_clamp": {}}
    return _NICHE_PERSONAS_CACHE


def get_niche_persona(niche_id: str) -> dict[str, Any]:
    cfg = load_niche_personas_config()
    niches = cfg.get("niches") or {}
    key = str(niche_id or "").strip().lower()
    return dict(niches.get(key) or niches.get("automation_edge") or {})


def resolve_scene_sarvam_prosody(
    niche_id: str = "automation_edge",
    voice_cue: str = "",
    *,
    is_book: bool = False,
) -> dict[str, Any]:
    """Compute scene-level Sarvam bulbul:v4-flash prosody from niche baseline + voice_cue delta, strictly clamped."""
    cfg = load_niche_personas_config()
    eff_niche = "hidden_library" if is_book else (niche_id or "automation_edge")
    persona = get_niche_persona(eff_niche)
    base = persona.get("baseline_voice") or {}
    clamp_cfg = cfg.get("voice_clamp") or {}
    cues = cfg.get("voice_cues") or {}
    cue_key = str(voice_cue or "").strip().lower()
    cue = cues.get(cue_key) or {}

    def _clamp(val: float, bounds: list[float] | tuple[float, float], fb: tuple[float, float]) -> float:
        lo = float(bounds[0]) if isinstance(bounds, (list, tuple)) and len(bounds) == 2 else fb[0]
        hi = float(bounds[1]) if isinstance(bounds, (list, tuple)) and len(bounds) == 2 else fb[1]
        return round(max(lo, min(hi, float(val))), 2)

    base_pitch = float(base.get("pitch", -0.04))
    base_pace = float(base.get("pace", 1.00))
    base_loud = float(base.get("loudness", 1.00))
    base_temp = float(base.get("temperature", 0.52))

    raw_pitch = base_pitch + float(cue.get("pitch_delta", 0.0))
    raw_pace = base_pace + float(cue.get("pace_delta", 0.0))
    raw_loud = float(cue.get("loudness", base_loud))
    raw_temp = float(cue.get("temperature", base_temp))

    return {
        "niche": eff_niche,
        "voice_cue": cue_key if cue_key in cues else "baseline",
        "pitch": _clamp(raw_pitch, clamp_cfg.get("pitch"), (-0.25, 0.15)),
        "pace": _clamp(raw_pace, clamp_cfg.get("pace"), (0.85, 1.15)),
        "loudness": _clamp(raw_loud, clamp_cfg.get("loudness"), (0.85, 1.20)),
        "temperature": _clamp(raw_temp, clamp_cfg.get("temperature"), (0.40, 0.85)),
        "baseline_pitch": _clamp(base_pitch, clamp_cfg.get("pitch"), (-0.25, 0.15)),
        "baseline_pace": _clamp(base_pace, clamp_cfg.get("pace"), (0.85, 1.15)),
        "baseline_loudness": _clamp(base_loud, clamp_cfg.get("loudness"), (0.85, 1.20)),
        "baseline_temperature": _clamp(base_temp, clamp_cfg.get("temperature"), (0.40, 0.85)),
    }
END_STAMP_TAIL_SEC = 0.8
MAX_TELEGRAM_BYTES = int(44.0 * 1024 * 1024)
CAPTURE_TIMEOUT_S = 14
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

def get_niche_baseline_pace(niche_id: str = "automation_edge", *, is_book: bool = False) -> float:
    """Single-source-of-truth Sarvam baseline pace loaded strictly from config/niche_personas.json."""
    eff = "hidden_library" if is_book else (niche_id or "automation_edge")
    persona = get_niche_persona(eff)
    base = persona.get("baseline_voice") or persona.get("voice_baseline") or {}
    return round(max(0.85, min(1.15, float(base.get("pace", 1.00)))), 2)


def build_signature_sfx_filter(cue_id: str, *, dead_air_duck_ms: int = 300) -> dict[str, Any]:
    """Subtle synthesized FFmpeg micro-SFX spec + 300ms dead-air music-duck window."""
    cid = str(cue_id or "").strip().lower()
    if cid == "cyan_glitch_reveal":
        return {"cue_id": cid, "duration_sec": 0.18, "dead_air_duck_ms": int(dead_air_duck_ms), "ffmpeg_af": "anoisesrc=d=0.18:c=pink:a=0.09,highpass=f=1800,lowpass=f=5600,afade=t=out:st=0.05:d=0.13"}
    if cid == "red_cost_stamp":
        return {"cue_id": cid, "duration_sec": 0.22, "dead_air_duck_ms": int(dead_air_duck_ms), "ffmpeg_af": "sine=f=88:d=0.22,volume=0.22,lowpass=f=320,afade=t=out:st=0.04:d=0.18"}
    if cid == "folio_open_and_law_seal":
        return {"cue_id": cid, "duration_sec": 0.35, "dead_air_duck_ms": int(dead_air_duck_ms), "ffmpeg_af": "anoisesrc=d=0.35:c=brown:a=0.07,bandpass=f=900:w=500,afade=t=in:d=0.08,afade=t=out:st=0.18:d=0.17"}
    return {"cue_id": "", "duration_sec": 0.0, "dead_air_duck_ms": 0, "ffmpeg_af": ""}


def build_viewer_interruption_audio_filter() -> str:
    """Light bandpass EQ applied to the SAME Sarvam speaker for the 1.5s capital_code viewer-objection beat."""
    return "highpass=f=380,lowpass=f=2800,volume=0.92"


SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_DEFAULT_MODEL = "bulbul:v4-flash"
SARVAM_DEFAULT_SPEAKER = "shubh_enhi_banking"
SARVAM_MAX_CHUNK_CHARS = 2400
SARVAM_TEMPERATURE = 0.55
DEFAULT_EDGE_TTS_RATE_REEL = "+4%"
DEFAULT_EDGE_TTS_RATE_BOOK = "-4%"
DEFAULT_EDGE_TTS_RATE = DEFAULT_EDGE_TTS_RATE_REEL
DEFAULT_EDGE_TTS_PITCH = "+0Hz"

FONT_CACHE: dict[tuple[str, int, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def run(command: list[str], *, check: bool = True, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=check, text=True, capture_output=True, timeout=timeout)


# ---------------------------------------------------------------------------
# Font Helpers (used by FROZEN render_minimalist_cover & safe-zone debug)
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
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
        ],
        "dmsans": [
            script_dir / "DMSans.ttf",
            local_dir / "DMSans.ttf",
            script_dir / "Inter-Regular.ttf",
            Path("C:/Windows/Fonts/bahnschrift.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf" if weight >= 600 else "C:/Windows/Fonts/arial.ttf"),
        ],
        "oswald": [script_dir / "Oswald.ttf", local_dir / "Oswald.ttf", Path("C:/Windows/Fonts/arialbd.ttf")],
        "playfair": [script_dir / "PlayfairDisplay.ttf", local_dir / "PlayfairDisplay.ttf", Path("C:/Windows/Fonts/georgiab.ttf")],
    }
    for cand in family_map.get(family, family_map["dmsans"]):
        if not cand.exists():
            continue
        try:
            font = ImageFont.truetype(str(cand), size)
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
                    pass
            FONT_CACHE[key] = font
            return font
        except Exception:
            continue
    fallback = ImageFont.load_default()
    FONT_CACHE[key] = fallback
    return fallback


def resized_font(size: int, bold: bool = False, extra_bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    weight = 800 if extra_bold else (700 if bold else 400)
    fam = "dmsans" if (bold or extra_bold) else "inter"
    return get_font(fam, size, weight=weight)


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
    default_fill: tuple[int, int, int, int] = WHITE,
) -> int:
    x_base, y = xy
    line_h = (font.size if hasattr(font, "size") else 48) + line_gap
    accent = re.sub(r"\s+", " ", str(accent_word or "").strip())
    pattern = re.compile(rf"(?<!\w)({re.escape(accent)})(?!\w)", re.IGNORECASE) if accent else None

    for line in lines:
        total_w = draw.textlength(line, font=font)
        cursor_x = (canvas_w - total_w) / 2.0 if center else float(x_base)
        if not pattern:
            draw.text((cursor_x, y), line, font=font, fill=default_fill)
        else:
            for idx, part in enumerate(pattern.split(line)):
                if not part:
                    continue
                draw.text((cursor_x, y), part, font=font, fill=accent_color if idx % 2 == 1 else default_fill)
                cursor_x += draw.textlength(part, font=font)
        y += line_h
    return y


def normalize_excerpt_text(text: str) -> str:
    s = str(text or "").replace("\u00a0", " ")
    s = re.sub(r"(\d\s?(?:GW|MW|TW|TWh|GWh|MWh|kW|cr|bn|tn|%|Rs))([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([a-z])([A-Z][a-z]{2,})", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Z][a-z]{2,})", r"\1 \2", s)
    return re.sub(r"\s+", " ", s).strip()


def sanitize_rate(value: Any) -> str:
    raw = str(value or DEFAULT_EDGE_TTS_RATE).strip()
    if raw in ("+2%", "+0%", "0%"):
        return os.getenv("EDGE_TTS_RATE", DEFAULT_EDGE_TTS_RATE).strip() or DEFAULT_EDGE_TTS_RATE
    return raw if re.fullmatch(r"[+-]?\d{1,2}%", raw) else DEFAULT_EDGE_TTS_RATE


def sanitize_pitch(value: Any) -> str:
    raw = str(value or DEFAULT_EDGE_TTS_PITCH).strip()
    if raw == "-2Hz":
        return os.getenv("EDGE_TTS_PITCH", DEFAULT_EDGE_TTS_PITCH).strip() or DEFAULT_EDGE_TTS_PITCH
    return raw if re.fullmatch(r"[+-]?\d{1,2}Hz", raw, flags=re.IGNORECASE) else DEFAULT_EDGE_TTS_PITCH


def probe_duration(path: Path) -> float:
    result = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], timeout=30)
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
    for k in ("published_date", "date"):
        val = str(cutout.get(k) or "").strip()
        if val and val.lower() not in {"date not provided", "date unverified", "recent", "none", "null"}:
            return val
    url = str(cutout.get("url") or "")
    months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m = re.search(r"\b(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])\b", url)
    if m:
        return f"{int(m.group(3))} {months[int(m.group(2))]} {m.group(1)}"
    m = re.search(r"\b(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])\b", url)
    if m:
        return f"{months[int(m.group(2))]} {m.group(1)}"
    return "Date unverified"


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


COVER_NICHE_STYLES: dict[str, dict[str, Any]] = {
    "automation_edge": {
        "eyebrow": "AUTOMATION EDGE",
        "base_rgb": (11, 19, 32),        # matte graphite / midnight-slate
        "spot_rgb": (24, 52, 86),        # cool cobalt studio spotlight
        "rim_rgb": (56, 189, 248),       # #38BDF8 electric ice-blue
        "secondary_rgb": (203, 213, 225), # #CBD5E1 icy silver
        "accent_rgba": (56, 189, 248, 255),
        "accent_hex": "#38BDF8",
        "scrim_rgb": (9, 15, 26),
    },
    "capital_code": {
        "eyebrow": "CAPITAL CODE",
        "base_rgb": (10, 23, 19),        # matte deep emerald / obsidian
        "spot_rgb": (22, 56, 45),        # emerald directional spotlight
        "rim_rgb": (212, 175, 55),       # #D4AF37 restrained gold
        "secondary_rgb": (226, 232, 240), # platinum
        "accent_rgba": (212, 175, 55, 255),
        "accent_hex": "#D4AF37",
        "scrim_rgb": (8, 18, 15),
    },
    "hidden_library": {
        "eyebrow": "HIDDEN LIBRARY",
        "base_rgb": (21, 16, 12),        # matte obsidian / dark walnut
        "spot_rgb": (48, 34, 24),        # warm walnut directional spotlight
        "rim_rgb": (201, 164, 92),       # #C9A45C antique gold / bronze
        "secondary_rgb": (235, 222, 198), # warm parchment cream
        "accent_rgba": (201, 164, 92, 255),
        "accent_hex": "#C9A45C",
        "scrim_rgb": (16, 12, 9),
    },
}


def resolve_cover_niche(draft: dict[str, Any]) -> str:
    if str(draft.get("content_kind") or "").strip().lower() == "book_chapter":
        return "hidden_library"
    raw = str(draft.get("niche") or "").strip().lower().replace("-", "_").replace(" ", "_")
    if raw in COVER_NICHE_STYLES:
        return raw
    if "automation" in raw or "edge" in raw:
        return "automation_edge"
    if "capital" in raw or "code" in raw:
        return "capital_code"
    if "hidden" in raw or "library" in raw or "book" in raw:
        return "hidden_library"
    pid = int(draft.get("pillar_id") or 1)
    if pid == 2:
        return "capital_code"
    if pid == 3:
        return "hidden_library"
    return "automation_edge"


def make_procedural_canvas(
    size: tuple[int, int],
    destination: Path,
    seed_offset: int,
    crimson_hint: bool = False,
    *,
    niche: str = "",
) -> Path:
    """Studio-grade offline cover backdrop: directional radial spotlight + fine editorial film grain (ZERO flat black, ZERO grids)."""
    from PIL import ImageFilter

    width, height = size
    style = COVER_NICHE_STYLES.get(niche) or COVER_NICHE_STYLES["capital_code"]
    base_rgb = style["base_rgb"]
    spot_rgb = style["spot_rgb"]
    rim_rgb = (178, 58, 58) if (crimson_hint and niche != "automation_edge") else style["rim_rgb"]
    sec_rgb = style["secondary_rgb"]

    rng = random.Random(2026 + seed_offset * 37)
    # 1. Quarter-res silky base gradient + directional off-center studio spotlight (0 banding, 0 grids!)
    sw, sh = max(1, width // 4), max(1, height // 4)
    base_s = Image.new("RGBA", (sw, sh), (*base_rgb, 255))
    bdraw = ImageDraw.Draw(base_s, "RGBA")
    for y in range(sh):
        u = y / float(max(1, sh - 1))
        col = (
            int(base_rgb[0] + (spot_rgb[0] - base_rgb[0]) * (u * 0.45)),
            int(base_rgb[1] + (spot_rgb[1] - base_rgb[1]) * (u * 0.45)),
            int(base_rgb[2] + (spot_rgb[2] - base_rgb[2]) * (u * 0.45)),
            255,
        )
        bdraw.line([(0, y), (sw, y)], fill=col)

    # Off-center directional studio key light (upper-right / lower-edge rim falloff)
    spot_s = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(spot_s, "RGBA")
    key_x = int(sw * (0.72 if seed_offset % 2 == 0 else 0.28))
    key_y = int(sh * 0.34)
    kr = int(max(sw, sh) * 0.62)
    sdraw.ellipse((key_x - kr, key_y - kr, key_x + kr, key_y + kr), fill=(*spot_rgb, 155))
    # Focused rim accent bloom along side/lower edge
    rim_x = int(sw * (0.82 if seed_offset % 2 == 0 else 0.18))
    rim_y = int(sh * 0.78)
    rr = int(max(sw, sh) * 0.40)
    sdraw.ellipse((rim_x - rr, rim_y - rr, rim_x + rr, rim_y + rr), fill=(*rim_rgb, 56))
    # Subtle soft secondary atmospheric kiss
    sec_r = int(max(sw, sh) * 0.28)
    sdraw.ellipse((key_x - sec_r, key_y - sec_r, key_x + sec_r, key_y + sec_r), fill=(*sec_rgb, 20))

    spot_blur = spot_s.filter(ImageFilter.GaussianBlur(radius=42))
    composited_s = Image.alpha_composite(base_s, spot_blur)
    composited = composited_s.resize((width, height), Image.Resampling.BICUBIC)

    # 2. Fine tactile editorial film grain (monochrome organic micro-texture)
    grain = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grain, "RGBA")
    pixel_count = min(22000, int((width * height) * 0.011))
    for _ in range(pixel_count):
        px = rng.randrange(0, width)
        py = rng.randrange(0, height)
        if rng.random() > 0.5:
            gdraw.point((px, py), fill=(255, 255, 255, rng.randrange(8, 22)))
        else:
            gdraw.point((px, py), fill=(0, 0, 0, rng.randrange(10, 26)))

    final_img = Image.alpha_composite(composited, grain).convert("RGB")
    destination.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(destination, format="PNG")
    return destination


def render_book_landscape_cover(draft: dict[str, Any], cover_bg_path: Path | None, output_png: Path) -> Path:
    """Create crisp 1920x1080 (16:9) YouTube widescreen Book Chapter Cover PNG (Pillar 9:16 untouched)."""
    w, h = BOOK_WIDTH, BOOK_HEIGHT
    cover_cfg = draft.get("cover_config") or {}
    theme = resolve_theme(draft.get("visual_look_override") or draft.get("visual_theme"), pillar_id=2)

    def _hex_rgb(hx: str) -> tuple[int, int, int]:
        s = str(hx or "#122922").lstrip("#")
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    is_light = bool(theme.get("is_light"))
    hl_style = COVER_NICHE_STYLES["hidden_library"]
    has_override_theme = bool(str(draft.get("visual_look_override") or "").strip())
    accent_rgb = _hex_rgb(theme.get("accent", "#C9A45C")) if has_override_theme else hl_style["rim_rgb"]
    accent2_rgb = _hex_rgb(theme.get("accent_secondary", "#5EA884")) if has_override_theme else hl_style["secondary_rgb"]
    bg_rgb = _hex_rgb(theme.get("bg_start", "#15100C")) if has_override_theme else hl_style["base_rgb"]
    ink_rgb = _hex_rgb(theme.get("ink", "#F5F1E6"))
    muted_rgb = _hex_rgb(theme.get("ink_muted", "#D4C4A8"))
    accent_rgba = (*accent_rgb, 255)

    if cover_bg_path and cover_bg_path.exists():
        raw = Image.open(cover_bg_path).convert("RGB")
        src_ratio = raw.width / max(1, raw.height)
        dst_ratio = w / h
        if src_ratio > dst_ratio:
            new_h = h
            new_w = int(round(new_h * src_ratio))
        else:
            new_w = w
            new_h = int(round(new_w / src_ratio))
        raw = raw.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - w) // 2
        top = (new_h - h) // 2
        canvas = raw.crop((left, top, left + w, top + h)).convert("RGBA")
    else:
        fb_cfg = build_cover_fallback_config(draft, reason="flux_missing_or_timeout")
        print(f"Cover fallback [16:9]: {fb_cfg['mode']} layout={fb_cfg['layout_archetype']} niche={fb_cfg['niche']}")
        fallback = output_png.with_name("book-cover-fallback-bg.png")
        make_procedural_canvas((w, h), fallback, seed_offset=int(draft.get("chapter_number") or 1) + 77, niche="hidden_library")
        canvas = Image.open(fallback).convert("RGBA")
        fallback.unlink(missing_ok=True)

    # Strong directional readability scrim on left 68% for clean widescreen title lockup
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    base_scrim = bg_rgb if is_light else (bg_rgb[0] // 2, bg_rgb[1] // 2, bg_rgb[2] // 2)
    for col in range(0, w, 6):
        x_norm = col / float(w)
        a = int(225 * max(0.0, 1.0 - x_norm / 0.85) ** 1.15 + 32)
        sdraw.rectangle((col, 0, min(w, col + 6), h), fill=(*base_scrim, min(232, a)))
    img = Image.alpha_composite(canvas, scrim)
    draw = ImageDraw.Draw(img, "RGBA")

    book_title = str(draft.get("book_title") or (draft.get("book_master_map") or {}).get("title") or "BOOK STUDIO").strip().upper()
    book_author = str(draft.get("book_author") or (draft.get("book_master_map") or {}).get("author") or "").strip().upper()
    ch_num = int(draft.get("chapter_number") or 1)
    ch_title = str(draft.get("chapter_title") or "").strip().upper()
    brand_h = normalize_brand_handle((draft.get("video_config") or {}).get("brand_handle"))

    # Accent vertical spine + top-left BOOK · CH NN eyebrow + top-right @integrate.ais
    draw.rectangle((96, 84, 108, h - 84), fill=accent_rgba)
    eyebrow_font = resized_font(30, bold=True)
    sub_font = resized_font(34, bold=True)
    title_font = resized_font(128, extra_bold=True)
    meta_font = resized_font(28, bold=False)

    eyebrow = f"HIDDEN LIBRARY  ·  BOOK  ·  CH {ch_num:02d}" + (f"  ·  {ch_title[:24]}" if ch_title else "")
    draw.text((140, 118), eyebrow, font=eyebrow_font, fill=accent_rgba)
    bw = draw.textlength(brand_h, font=eyebrow_font)
    draw.text((w - 96 - bw, 118), brand_h, font=eyebrow_font, fill=(*accent_rgb, 225))

    book_line = f"{book_title} — {book_author}" if book_author else book_title
    draw.text((140, 210), book_line[:54], font=sub_font, fill=(*muted_rgb, 255))

    raw_title = str(cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or book_title).upper()
    title_text = " ".join(raw_title.split()[:5])
    lines = wrap_lines(draw, title_text, title_font, int(w * 0.66))
    if len(lines) > 3:
        title_font = resized_font(98, extra_bold=True)
        lines = wrap_lines(draw, title_text, title_font, int(w * 0.68))[:3]

    end_y = draw_accented_lines(
        draw, lines, str(cover_cfg.get("accent_word") or ""), accent_rgba,
        (140, 320), title_font, line_gap=18, center=False, canvas_w=w,
        default_fill=(*ink_rgb, 255) if is_light else WHITE,
    )
    draw.rectangle((140, min(h - 140, end_y + 34), 340, min(h - 130, end_y + 44)), fill=(*accent2_rgb, 255))
    domain_lbl = str(draft.get("domain") or "KNOWLEDGE BOOK STUDIO").upper()[:56]
    draw.text((140, h - 136), domain_lbl, font=meta_font, fill=(*muted_rgb, 235))

    output_png.parent.mkdir(parents=True, exist_ok=True)
    if output_png.suffix.lower() in (".jpg", ".jpeg"):
        img.convert("RGB").save(output_png, format="JPEG", quality=92, optimize=True)
    else:
        img.convert("RGB").save(output_png, format="PNG", optimize=True)
    print(f"Generated widescreen 16:9 book cover: {output_png}")
    return output_png


def render_minimalist_cover(draft: dict[str, Any], cover_bg_path: Path | None, output_png: Path) -> Path:
    """Create razor-sharp niche-locked minimalist 1080x1920 Reel/Shorts Cover PNG (zero AI-rendered text)."""
    if str(draft.get("content_kind") or "").lower() == "book_chapter":
        return render_book_landscape_cover(draft, cover_bg_path, output_png)
    cover_cfg = draft.get("cover_config") or {}
    niche_key = resolve_cover_niche(draft)
    style = COVER_NICHE_STYLES[niche_key]
    accent_color = style["accent_rgba"]
    secondary_rgba = (*style["secondary_rgb"], 215)
    scrim_rgb = style["scrim_rgb"]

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
        fb_cfg = build_cover_fallback_config(draft, reason="flux_missing_or_timeout")
        print(f"Cover fallback [9:16]: {fb_cfg['mode']} layout={fb_cfg['layout_archetype']} niche={fb_cfg['niche']}")
        fallback = output_png.with_name("cover-fallback-bg.png")
        make_procedural_canvas(
            (WIDTH, HEIGHT),
            fallback,
            seed_offset=int(draft.get("pillar_id") or 1) + 10,
            crimson_hint=(cover_cfg.get("tone_badge") == "crimson" and niche_key != "automation_edge"),
            niche=niche_key,
        )
        canvas = Image.open(fallback).convert("RGBA")
        fallback.unlink(missing_ok=True)

    # Smooth parabolic directional readability scrim (zero horizontal banding lines!)
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for row in range(0, HEIGHT, 4):
        y_norm = row / float(HEIGHT)
        dist = abs(y_norm - 0.50) * 2.0
        a = int(20 + 145 * (dist ** 2.2))
        sdraw.rectangle((0, row, WIDTH, min(HEIGHT, row + 4)), fill=(*scrim_rgb, min(185, a)))

    img = Image.alpha_composite(canvas, scrim)
    draw = ImageDraw.Draw(img, "RGBA")

    eyebrow = style["eyebrow"]
    brand = normalize_brand_handle((draft.get("video_config") or {}).get("brand_handle")).upper()
    eyebrow_text = f"{brand}  ·  {eyebrow}" if brand else eyebrow

    eyebrow_font = resized_font(30, bold=True)
    title_font = resized_font(124, extra_bold=True)
    raw_title = str(cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or "WATCH CLOSER").upper()
    title_text = " ".join(raw_title.split()[:4]).rstrip(":,;—–-|")

    lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)
    if len(lines) > 3:
        title_font = resized_font(98, extra_bold=True)
        lines = wrap_lines(draw, title_text, title_font, WIDTH - 140)[:3]

    bar_w = 128
    draw.rectangle(((WIDTH - bar_w) // 2, 230, (WIDTH + bar_w) // 2, 236), fill=accent_color)
    ew = draw.textlength(eyebrow_text, font=eyebrow_font)
    draw.text(((WIDTH - ew) / 2.0, 262), eyebrow_text, font=eyebrow_font, fill=accent_color)

    line_h = title_font.size + 14
    block_h = len(lines) * line_h
    title_y = max(380, int(HEIGHT * 0.54) - block_h // 2)
    end_y = draw_accented_lines(
        draw, lines, str(cover_cfg.get("accent_word") or ""), accent_color,
        (70, title_y), title_font, line_gap=14, center=True, canvas_w=WIDTH,
    )
    # Crisp bottom dual-tone underline (niche accent + subtle silver/platinum hairline)
    draw.rectangle(((WIDTH - 148) // 2, end_y + 24, (WIDTH + 148) // 2, end_y + 31), fill=accent_color)
    draw.rectangle(((WIDTH - 80) // 2, end_y + 40, (WIDTH + 80) // 2, end_y + 42), fill=secondary_rgba)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    if output_png.suffix.lower() in (".jpg", ".jpeg"):
        img.convert("RGB").save(output_png, format="JPEG", quality=92, optimize=True)
    else:
        img.convert("RGB").save(output_png, format="PNG", optimize=True)
    print(f"Generated minimalist 9:16 cover: {output_png}")
    return output_png


# ---------------------------------------------------------------------------
# 2. B-Roll Ladder: Coverr -> Pexels (opt) -> Pixabay (opt) -> Wikimedia -> Rich Theme Plate
# ---------------------------------------------------------------------------

BROLL_STOP_WORDS = {
    "emerald", "dark", "glow", "glowing", "moody", "dramatic", "cinematic", "neon",
    "luxury", "shadow", "shadows", "deep", "warm", "cold", "abstract", "editorial",
    "minimalist", "aesthetic", "bokeh", "vignette", "charts", "chart", "terminal",
    "automated", "automation", "dashboard", "analytics", "backdrop", "background",
    "subtle", "soft", "rich", "style", "theme", "gold", "brass", "crimson", "slate",
    "parchment", "espresso", "ochre", "blueprint", "light", "bright", "ultra", "4k", "hd",
    # v5.4: strictly ban CTA/poll/abstract words from ever driving stock B-roll queries!
    "hype", "hygiene", "safe", "build", "comment", "comments", "choose", "choice", "vote",
    "poll", "side", "word", "below", "reply", "debate", "follow", "share", "like", "subscribe",
    "cta", "hook", "trigger", "question", "answer", "mindset", "outcome", "takeaway", "lesson",
    "real", "honest", "truth", "myth", "secret", "win", "lose", "shift", "edge", "move",
    "rule", "law", "aap", "kya", "kyun", "kaise", "paisa", "kaam", "dimag", "neeche", "likho",
    "today", "tomorrow", "now", "next", "future", "versus", "vs", "ya", "or",
}
BROLL_GENERIC_FALLBACKS = ("architecture", "office", "business", "city", "technology")

NICHE_BROLL_DEFAULTS: dict[str, list[str]] = {
    "automation_edge": [
        "dark server room",
        "terminal code",
        "abstract blueprint",
        "robotics",
    ],
    "capital_code": [
        "financial district skyline",
        "dark trading glass",
        "city architecture",
        "corporate boardroom",
    ],
    "hidden_library": [
        "candlelit library",
        "antique books",
        "chess pieces",
        "architectural shadows",
        "parchment",
    ],
}

BROLL_NEGATIVE_KEYWORDS: set[str] = {
    "fruit", "fruits", "apple", "apples", "kiwi", "orange", "banana", "mango", "berry",
    "berries", "strawberry", "pineapple", "lemon", "grape", "melon", "food", "cooking",
    "kitchen", "recipe", "chef", "salad", "pizza", "burger", "cake", "dessert", "vegetable",
    "beach", "vacation", "resort", "party", "club", "dance", "dancing", "pet", "pets",
    "dog", "dogs", "cat", "cats", "puppy", "kitten", "wedding", "makeup", "fashion",
    "toddler", "cartoon", "meme", "funny", "prank", "icecream", "smoothie",
    "selfie", "portrait", "headshot", "author", "smiling", "smile", "signing", "award",
    "ceremony", "poster", "flyer", "screenshot", "frog", "scorpion",
}
_BROLL_NEG_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in sorted(BROLL_NEGATIVE_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)


def is_broll_hit_allowed(title: str = "", tags: Any = None, description: str = "", url: str = "") -> bool:
    """Reject off-topic or novelty stock clips (fruit/apple/kiwi/food/beach/pets/party)."""
    tag_str = " ".join(str(t) for t in tags) if isinstance(tags, (list, tuple, set)) else str(tags or "")
    blob = f"{title} {tag_str} {description} {url}"
    return _BROLL_NEG_RE.search(blob) is None


def build_broll_queries(query: str, niche: str = "") -> list[str]:
    """Combine cleaned scene query with niche-matched editorial atmospheric fallbacks."""
    base = _simplify_query(query)
    niche_key = str(niche or "").strip().lower()
    if niche_key in NICHE_BROLL_DEFAULTS:
        # Filter out any query term that trips the negative-keyword filter
        cleaned = [q for q in base if is_broll_hit_allowed(q)]
        merged = cleaned[:3] + NICHE_BROLL_DEFAULTS[niche_key]
        return list(dict.fromkeys(q.strip() for q in merged if q.strip()))
    return [q for q in base if is_broll_hit_allowed(q)] or ["city architecture"]


def enhance_broll_layer(src_path: Path, dst_path: Path, *, is_video: bool) -> Path:
    """Apply subtle unsharp + cinematic film grain + yuv420p strictly on background B-roll layers ONLY."""
    try:
        vf = "unsharp=3:3:0.28:3:3:0.0,noise=alls=4:allf=t+u,format=yuv420p"
        if is_video:
            run([
                "ffmpeg", "-y", "-i", str(src_path),
                "-vf", vf,
                "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(dst_path),
            ], timeout=90)
        else:
            run([
                "ffmpeg", "-y", "-i", str(src_path),
                "-vf", "unsharp=3:3:0.28:3:3:0.0,noise=alls=4:allf=t+u",
                str(dst_path),
            ], timeout=45)
        if dst_path.exists() and dst_path.stat().st_size > 10_000:
            return dst_path
    except Exception as exc:
        print(f"B-roll enhance skipped ({exc.__class__.__name__}) — using raw layer.")
    return src_path


def _simplify_query(query: str) -> list[str]:
    clean = re.sub(r"[^A-Za-z0-9\s]", " ", query or "").strip()
    raw_words = [w for w in clean.split() if len(w) > 2]
    filtered = [w for w in raw_words if w.lower() not in BROLL_STOP_WORDS and is_broll_hit_allowed(w)]
    candidates: list[str] = []
    if filtered:
        candidates.append(" ".join(filtered[:4]))
        if len(filtered) >= 2:
            candidates.append(" ".join(filtered[:2]))
        candidates.append(filtered[0])
    # Never fall back to raw CTA/abstract words! Only append concrete domain visuals.
    low_all = " ".join(filtered).lower()
    if any(k in low_all for k in ("bank", "finance", "capital", "market", "money", "stock", "salary", "equity", "debt", "audit", "trading", "boardroom")):
        candidates.extend(["financial district skyline", "corporate boardroom", "office"])
    elif any(k in low_all for k in ("grid", "power", "energy", "chip", "data", "server", "code", "robot", "cloud")):
        candidates.extend(["dark server room", "engineering office", "city"])
    elif any(k in low_all for k in ("law", "court", "policy", "gov", "tax", "sebi", "rbi", "sec")):
        candidates.extend(["architecture", "corporate office", "city"])
    else:
        candidates.extend(BROLL_GENERIC_FALLBACKS[:3])
    return list(dict.fromkeys(c.strip() for c in candidates if c.strip()))


def coverr_background(
    query: str,
    destination: Path,
    clip_offset: int = 0,
    used_ids: set[str] | None = None,
    *,
    niche: str = "",
    is_landscape: bool = False,
) -> bool:
    api_key = os.getenv("COVERR_API_KEY", "").strip()
    if not api_key:
        print("B-roll [Coverr]: skipped (COVERR_API_KEY unset)")
        return False

    orient_filter = "is_vertical:false" if is_landscape else "is_vertical:true"
    for q in build_broll_queries(query, niche=niche):
        params = {"query": q[:140], "page_size": 10, "urls": "true", "filter": f"is_premium:false,{orient_filter}"}
        try:
            resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=18)
            if not resp.ok:
                print(f"B-roll [Coverr]: query='{q}' HTTP {resp.status_code}")
                continue
            hits = resp.json().get("hits", [])
            if not hits:
                params["filter"] = "is_premium:false"
                resp = requests.get("https://api.coverr.co/videos", params=params, headers={"x-api-key": api_key}, timeout=18)
                hits = resp.json().get("hits", []) if resp.ok else []
            print(f"B-roll [Coverr]: query='{q}' status={resp.status_code} hits={len(hits)}")
            if not hits:
                continue
            ordered = hits[clip_offset % len(hits):] + hits[:clip_offset % len(hits)]
            for video in ordered:
                vid_title = str(video.get("title") or "")
                vid_desc = str(video.get("description") or "")
                vid_tags = video.get("tags") or []
                vid_id = str(video.get("id") or vid_title or "")
                url = (video.get("urls") or {}).get("mp4_download") or (video.get("urls") or {}).get("mp4")
                if not url:
                    continue
                if not is_broll_hit_allowed(vid_title, vid_tags, vid_desc, str(url)):
                    print(f"B-roll [Coverr]: rejected off-topic clip '{vid_title}' (negative-keyword guard)")
                    continue
                if used_ids is not None and vid_id and vid_id in used_ids and len(hits) > 1:
                    continue
                with requests.get(url, stream=True, timeout=45) as dl:
                    dl.raise_for_status()
                    with destination.open("wb") as fh:
                        for chunk in dl.iter_content(chunk_size=512 * 1024):
                            if chunk:
                                fh.write(chunk)
                if destination.exists() and destination.stat().st_size > 80_000:
                    if used_ids is not None and vid_id:
                        used_ids.add(vid_id)
                    print(f"B-roll [Coverr]: selected '{vid_title or 'stock'}'")
                    return True
        except requests.RequestException as exc:
            print(f"B-roll [Coverr]: query='{q}' failed ({exc.__class__.__name__})")
    return False


def is_explicitly_historical_scene(scene: dict[str, Any], draft: dict[str, Any]) -> bool:
    """Strictly restrict Wikimedia/LOC archival photos to explicitly historical beats (year <= 1995 or historical book)."""
    niche_id = str(draft.get("niche") or ("hidden_library" if str(draft.get("content_kind") or "").lower() == "book_chapter" else "")).strip().lower()
    if niche_id == "hidden_library" and scene.get("is_historical", True):
        return True
    blob = " ".join([
        str(scene.get("visual_query") or ""),
        str(scene.get("spoken_display") or scene.get("spoken_text") or ""),
        str(scene.get("on_screen_text") or ""),
    ]).lower()
    years = [int(y) for y in re.findall(r"\b(1[5-9]\d{2})\b", blob)]
    if scene.get("is_historical") is True and (not years or any(y <= 1995 for y in years)):
        return True
    if any(y <= 1995 for y in years):
        return True
    return False


def build_cover_fallback_config(draft: dict[str, Any], *, reason: str = "flux_unavailable") -> dict[str, Any]:
    """Return a clean, non-blank topic-matched editorial cover config when FLUX fails or times out."""
    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    niche_id = "hidden_library" if is_book else resolve_cover_niche(draft)
    cfg_path = Path(__file__).resolve().parent / "config" / "niche_personas.json"
    pal = {"bg": "#070B10", "accent": "#38BDF8", "accent_secondary": "#00E5FF", "risk": "#EF4444"}
    try:
        niches = json.loads(cfg_path.read_text(encoding="utf-8")).get("niches") or {}
        pal = ((niches.get(niche_id) or {}).get("visual_world") or {}).get("palette") or pal
    except Exception:
        pass
    spec = draft.get("cover_spec") if isinstance(draft.get("cover_spec"), dict) else {}
    cover_cfg = draft.get("cover_config") if isinstance(draft.get("cover_config"), dict) else {}
    hook = str(spec.get("hook_headline") or cover_cfg.get("title") or draft.get("editorial", {}).get("headline") or "KEY SHIFT")
    hook = re.sub(r"^\s*0?\d{1,2}\s+(?:SYS|ARCH|LEVER|DOSSIER|BEAT|SCENE)\s*(?://|/|:)?\s*", "", hook, flags=re.IGNORECASE).strip()
    hook = " ".join(hook.split()[:4]).rstrip(".,:;!?—–-").upper() or "KEY SHIFT"
    return {
        "mode": "editorial_svg_poster_fallback",
        "fallback_reason": str(reason or "flux_unavailable")[:120],
        "niche": niche_id,
        "aspect": "16:9" if is_book else "9:16",
        "width": 1920 if is_book else 1080,
        "height": 1080 if is_book else 1920,
        "layout_archetype": str(spec.get("layout_archetype") or "macro_focal_object"),
        "camera_angle": str(spec.get("camera_angle") or "macro_closeup"),
        "lighting_mood": str(spec.get("lighting_mood") or "rim_lit_noir"),
        "hook_headline": hook,
        "focal_subject": str(spec.get("focal_subject") or "editorial geometric artifact"),
        "palette": pal,
        "safe_zone": "yt_badge_clear_330x165" if is_book else "centered_1080x1440_margin_68",
        "max_bytes": 2 * 1024 * 1024 if is_book else 8 * 1024 * 1024,
        "blank_canvas": False,
    }


def pexels_background(
    query: str,
    destination: Path,
    clip_offset: int = 0,
    *,
    niche: str = "",
    is_landscape: bool = False,
    used_ids: set[str] | None = None,
) -> bool:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key:
        return False
    want_orient = "landscape" if is_landscape else "portrait"
    target_w, target_h = (1920, 1080) if is_landscape else (1080, 1920)
    seen_ids = used_ids if used_ids is not None else set()
    q_tokens = {w for w in re.findall(r"[a-z]{4,}", str(query or "").lower()) if w not in {"dark", "moody", "cinematic", "scene", "background", "shot", "editorial", "modern"}}
    for q in build_broll_queries(query, niche=niche)[:3]:
        try:
            resp = requests.get(
                "https://api.pexels.com/videos/search",
                params={"query": q[:80], "orientation": want_orient, "size": "large", "per_page": 10},
                headers={"Authorization": api_key},
                timeout=15,
            )
            if not resp.ok:
                print(f"B-roll [Pexels]: query='{q}' HTTP {resp.status_code}")
                continue
            videos = []
            for v in (resp.json().get("videos") or []):
                vid_id = str(v.get("id") or "")
                if vid_id and vid_id in seen_ids:
                    continue
                if not is_broll_hit_allowed(str(v.get("url") or ""), tags=v.get("tags") or []):
                    continue
                if min(int(v.get("width") or 0), int(v.get("height") or 0)) < 720:
                    continue
                if not ((int(v.get("width") or 0) >= int(v.get("height") or 1)) if is_landscape else (int(v.get("height") or 0) >= int(v.get("width") or 1))):
                    continue
                # Relevance guard: require >=1 topic token match against URL/tags when topic tokens exist
                if q_tokens:
                    meta_blob = f"{v.get('url', '')} {' '.join(str(t) for t in (v.get('tags') or []))}".lower()
                    if not any(tok in meta_blob for tok in q_tokens):
                        continue
                videos.append(v)
            if not videos:
                continue
            vid = videos[clip_offset % len(videos)]
            files = sorted(
                [
                    f for f in (vid.get("video_files") or [])
                    if f.get("file_type") == "video/mp4"
                    and min(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720
                ],
                key=lambda x: abs(int(x.get("width") or target_w) - target_w) + abs(int(x.get("height") or target_h) - target_h),
            )
            if not files:
                continue
            dl = requests.get(files[0]["link"], timeout=45)
            if dl.ok and len(dl.content) > 100_000:
                destination.write_bytes(dl.content)
                if vid.get("id") is not None:
                    seen_ids.add(str(vid.get("id")))
                print(f"B-roll [Pexels]: selected {want_orient} clip id={vid.get('id')} ({files[0].get('width')}x{files[0].get('height')}) for '{q}'")
                return True
        except Exception as exc:
            print(f"B-roll [Pexels]: skipped ({exc.__class__.__name__})")
    return False


def pixabay_background(query: str, destination: Path, clip_offset: int = 0, *, niche: str = "") -> tuple[bool, bool]:
    """Optional Pixabay video/photo fallback. Returns (ok, is_video)."""
    api_key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return False, False
    try:
        q = build_broll_queries(query, niche=niche)[0]
        resp = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": api_key, "q": q[:80], "per_page": 8, "safesearch": "true"},
            timeout=15,
        )
        if resp.ok:
            hits = [h for h in (resp.json().get("hits") or []) if is_broll_hit_allowed(tags=h.get("tags"), url=str(h.get("pageURL") or ""))]
            if hits:
                v = hits[clip_offset % len(hits)]
                link = ((v.get("videos") or {}).get("medium") or {}).get("url") or ((v.get("videos") or {}).get("large") or {}).get("url")
                if link:
                    dl = requests.get(link, timeout=45)
                    if dl.ok and len(dl.content) > 80_000:
                        destination.write_bytes(dl.content)
                        print(f"B-roll [Pixabay]: selected video id={v.get('id')}")
                        return True, True
    except Exception as exc:
        print(f"B-roll [Pixabay]: skipped ({exc.__class__.__name__})")
    return False, False


def wikimedia_archival_image(query: str, destination: Path, *, niche: str = "") -> bool:
    for q in build_broll_queries(query, niche=niche):
        try:
            resp = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    "gsrsearch": f"{q} filetype:bitmap",
                    "gsrnamespace": 6,
                    "gsrlimit": 6,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "iiurlwidth": 1600,
                },
                headers={"User-Agent": "AIVideoEngine1/6.0 (editorial documentary fallback)"},
                timeout=6,
            )
            if not resp.ok:
                print(f"B-roll [Wikimedia]: query='{q}' HTTP {resp.status_code}")
                continue
            pages = (resp.json().get("query") or {}).get("pages") or {}
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                mime = str(info.get("mime") or "")
                w, h = int(info.get("width") or 0), int(info.get("height") or 0)
                img_url = str(info.get("thumburl") or info.get("url") or "")
                if not is_broll_hit_allowed(str(page.get("title") or ""), url=img_url):
                    continue
                if not img_url or ("jpeg" not in mime and "png" not in mime) or w < 900 or h < 600:
                    continue
                r = requests.get(img_url, headers={"User-Agent": DESKTOP_UA}, timeout=15)
                if r.ok and len(r.content) > 40_000:
                    destination.write_bytes(r.content)
                    print(f"B-roll [Wikimedia]: selected ({w}x{h}) for '{q}'")
                    return True
            print(f"B-roll [Wikimedia]: query='{q}' returned no usable >=900px photos")
        except Exception as exc:
            print(f"B-roll [Wikimedia]: query='{q}' skipped ({exc.__class__.__name__})")
    return False


def make_themed_backdrop_plate(
    theme: dict[str, Any],
    destination: Path,
    seed_offset: int,
    *,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> Path:
    """Smooth atmospheric blurred gradient + soft bokeh + subtle paper/film grain (ZERO blocky rectangles!)."""
    from PIL import ImageFilter

    def _hex_rgb(hx: str) -> tuple[int, int, int]:
        s = hx.lstrip("#")
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    c0 = _hex_rgb(theme["bg_start"])
    c1 = _hex_rgb(theme["bg_end"])
    ca = _hex_rgb(theme["accent"])
    ca2 = _hex_rgb(theme["accent_secondary"])
    is_light = bool(theme.get("is_light"))

    # 1. Smooth full-frame base gradient
    img = Image.new("RGBA", (width, height), (*c0, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    for y in range(0, height, 4):
        u = y / float(height)
        col = (
            int(c0[0] + (c1[0] - c0[0]) * u),
            int(c0[1] + (c1[1] - c0[1]) * u),
            int(c0[2] + (c1[2] - c0[2]) * u),
            255,
        )
        draw.rectangle((0, y, width, y + 4), fill=col)

    # 2. Smooth blurred volumetric light orbs & soft bokeh depth (quarter-res blur -> silky upscale, 0 blocky edges!)
    rng = random.Random(510 + seed_offset * 113)
    sw, sh = max(1, width // 4), max(1, height // 4)
    glow_s = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_s, "RGBA")
    orbs = [
        (int(sw * (0.18 + 0.55 * rng.random())), int(sh * 0.22), rng.randrange(70, 110), ca, 42 if not is_light else 26),
        (int(sw * (0.25 + 0.60 * rng.random())), int(sh * 0.56), rng.randrange(80, 125), ca2, 50 if not is_light else 30),
        (int(sw * (0.15 + 0.65 * rng.random())), int(sh * 0.84), rng.randrange(75, 120), ca, 38 if not is_light else 24),
        (int(sw * rng.random()), int(sh * (0.35 + 0.45 * rng.random())), rng.randrange(45, 70), ca2, 34 if not is_light else 20),
    ]
    for cx, cy, rad, rgb, alpha in orbs:
        gdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*rgb, alpha))
    glow = glow_s.filter(ImageFilter.GaussianBlur(radius=30)).resize((width, height), Image.Resampling.BILINEAR)
    img = Image.alpha_composite(img, glow)

    # 3. Delicate out-of-focus bokeh circles
    bokeh_s = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bokeh_s, "RGBA")
    for _ in range(14):
        bx = rng.randrange(10, sw - 10)
        by = rng.randrange(20, sh - 20)
        br = rng.randrange(6, 23)
        tint = ca if rng.random() > 0.45 else ca2
        bdraw.ellipse((bx - br, by - br, bx + br, by + br), fill=(*tint, rng.randrange(14, 28)))
    bokeh = bokeh_s.filter(ImageFilter.GaussianBlur(radius=7)).resize((width, height), Image.Resampling.BILINEAR)
    img = Image.alpha_composite(img, bokeh)

    # 4. Ultra-subtle tactile paper/film micro-grain
    grain = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    grdraw = ImageDraw.Draw(grain, "RGBA")
    for _ in range(8500):
        px = rng.randrange(0, width)
        py = rng.randrange(0, height)
        tint = (20, 18, 15, 20) if is_light else (255, 255, 255, 16)
        grdraw.point((px, py), fill=tint)
    img = Image.alpha_composite(img, grain)

    destination.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(destination, format="PNG")
    return destination


# ---------------------------------------------------------------------------
# 3. Real Screenshot / PDF / YouTube Cutout Capture + Progressive Line Highlight Rects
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
    out.sort(key=lambda t: (t[1] // 16, t[0]))
    merged: list[tuple[int, int, int, int]] = []
    for box in out:
        if merged and abs(box[1] - merged[-1][1]) < 16 and box[0] <= merged[-1][2] + 22:
            prev = merged[-1]
            merged[-1] = (min(prev[0], box[0]), min(prev[1], box[1]), max(prev[2], box[2]), max(prev[3], box[3]))
        else:
            merged.append(box)
    return merged[:8]


def _rects_to_highlight_lines(rects: list[tuple[int, int, int, int]]) -> list[dict[str, Any]]:
    return [
        {"x": r[0], "y": r[1], "w": max(8, r[2] - r[0]), "h": max(8, r[3] - r[1]), "line_idx": i}
        for i, r in enumerate(rects[:8])
    ]


def _pick_search_tokens(phrase: str, quote: str) -> list[str]:
    for cand in (phrase, quote):
        clean = normalize_excerpt_text(cand)
        if len(clean) >= 12:
            words = clean.split()
            if len(words) > 7:
                return [" ".join(words[:6]), " ".join(words[:4]), clean[:45]]
            return [clean]
    return []


def capture_web_cutout(cutout: dict[str, Any], out_img: Path, fallback_log: list[str]) -> dict[str, Any] | None:
    """Capture real webpage screenshot via Playwright with exact normalized->raw char map Range bboxes."""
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
        fallback_log.append(f"{domain}: playwright unavailable ({exc.__class__.__name__})")
        return None

    try:
        with sync_playwright() as p:
            browser = None
            launch_args = ["--no-sandbox", "--disable-dev-shm-usage"]
            custom_exe = os.getenv("CHROME_EXECUTABLE_PATH", "").strip()
            for opts in ([{"executable_path": custom_exe}] if custom_exe else []) + [{}, {"channel": "chrome"}, {"channel": "msedge"}]:
                try:
                    browser = p.chromium.launch(headless=True, args=launch_args, **opts)
                    break
                except Exception:
                    continue
            if browser is None:
                fallback_log.append(f"{domain}: no Chromium binary")
                return None
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2, user_agent=DESKTOP_UA, locale="en-US")
                page = context.new_page()
                page.set_default_timeout(CAPTURE_TIMEOUT_S * 1000)
                resp = page.goto(url, wait_until="domcontentloaded", timeout=CAPTURE_TIMEOUT_S * 1000)
                status = resp.status if resp else 0
                try:
                    page.wait_for_load_state("networkidle", timeout=4000)
                except Exception:
                    pass
                block_reason = is_blocked_html(page.content(), status)
                if block_reason:
                    fallback_log.append(f"{domain}: {block_reason}")
                    return None

                page.evaluate("""() => {
                    // Dismiss cookie/consent buttons cleanly first
                    const btnRe = /^(accept|accept all|i accept|agree|allow all|reject all|got it|ok|close|dismiss|continue)$/i;
                    document.querySelectorAll('button, a[role="button"]').forEach(b => {
                        const txt = (b.innerText || b.getAttribute('aria-label') || '').trim();
                        if (txt && btnRe.test(txt) && b.offsetParent !== null) {
                            try { b.click(); } catch (e) {}
                        }
                    });
                    const selectors = [
                        '[id*="cookie" i]', '[class*="cookie" i]', '[id*="consent" i]', '[class*="consent" i]',
                        '[class*="newsletter" i]', '[class*="paywall" i]', '[role="dialog"]', '[class*="popup" i]',
                        '[class*="onetrust" i]', '[id*="onetrust" i]', '[class*="gdpr" i]',
                        '[class*="modal-backdrop" i]', '[class*="overlay" i]', '[class*="lightbox" i]',
                        'iframe[src*="ads" i]', 'header[class*="sticky" i]', 'header[class*="fixed" i]'
                    ];
                    selectors.forEach(sel => document.querySelectorAll(sel).forEach(el => {
                        const cs = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        const isFullBackdrop = (cs.position === 'fixed' || cs.position === 'absolute') &&
                            rect.width >= window.innerWidth * 0.8 && rect.height >= window.innerHeight * 0.8 &&
                            /(rgba\\([^)]*,\\s*0?\\.[2-9]|opacity)/i.test(cs.backgroundColor + cs.opacity);
                        if (el.tagName.toLowerCase() === 'iframe' || el.getAttribute('role') === 'dialog' ||
                            isFullBackdrop || cs.position === 'fixed' || cs.position === 'sticky' || rect.height < 420) {
                            el.style.setProperty('display', 'none', 'important');
                        }
                    }));
                }""")

                search_phrases = _pick_search_tokens(phrase, quote)
                locate_js = """(args) => {
                    const { searchPhrases, keyFig, masthead } = args;
                    function buildNormMap(raw) {
                        let norm = '';
                        const map = [];
                        let prevSpace = false;
                        for (let i = 0; i < raw.length; i++) {
                            let ch = raw[i];
                            if (/[\\u2010-\\u2015]/.test(ch)) ch = '-';
                            if (/\\s/.test(ch)) {
                                if (!prevSpace && norm.length > 0) { norm += ' '; map.push(i); }
                                prevSpace = true;
                            } else {
                                const low = ch.toLowerCase();
                                for (let k = 0; k < low.length; k++) {
                                    norm += low[k];
                                    map.push(i);
                                }
                                prevSpace = false;
                            }
                        }
                        return { norm, map };
                    }
                    function findRangeForText(query, rootEl) {
                        if (!query || query.length < 2) return null;
                        const qNorm = query.toLowerCase().replace(/[\\u2010-\\u2015]/g, '-').replace(/\\s+/g, ' ').trim();
                        const walker = document.createTreeWalker(rootEl || document.body, NodeFilter.SHOW_TEXT);
                        let node;
                        while ((node = walker.nextNode())) {
                            const p = node.parentElement;
                            if (!p || ['script','style','noscript'].includes(p.tagName.toLowerCase())) continue;
                            const pr = p.getBoundingClientRect();
                            if (pr.width === 0 || pr.height === 0) continue;
                            const raw = node.nodeValue || '';
                            const { norm, map } = buildNormMap(raw);
                            const idx = norm.indexOf(qNorm);
                            if (idx !== -1) {
                                const rawStart = map[idx] ?? 0;
                                const rawEnd = (map[idx + qNorm.length - 1] ?? (raw.length - 1)) + 1;
                                const range = document.createRange();
                                try {
                                    range.setStart(node, Math.max(0, Math.min(raw.length - 1, rawStart)));
                                    range.setEnd(node, Math.max(rawStart + 1, Math.min(raw.length, rawEnd)));
                                    const rects = Array.from(range.getClientRects()).filter(cr => cr.width > 6 && cr.height > 6);
                                    if (rects.length) return { el: p, rects };
                                } catch (e) {}
                            }
                        }
                        return null;
                    }
                    if (masthead) {
                        const h1 = document.querySelector('h1');
                        let rects = [];
                        let targetY = 0;
                        if (h1) {
                            h1.scrollIntoView({ behavior: 'instant', block: 'center' });
                            const rr = h1.getBoundingClientRect();
                            targetY = rr.y;
                            const range = document.createRange();
                            range.selectNodeContents(h1);
                            rects = Array.from(range.getClientRects()).filter(cr => cr.width > 8 && cr.height > 8);
                        }
                        const sy = window.scrollY;
                        const cropTop = Math.max(0, targetY + sy - 200);
                        window.scrollTo(0, cropTop);
                        const adj = (r) => ({ x: r.x - 100, y: (r.y + sy) - cropTop, w: r.width, h: r.height });
                        return { clip: { x: 100, y: 0, width: 1000, height: 650 }, phrase_rects: rects.slice(0, 5).map(adj), number_rect: null };
                    }
                    let found = null;
                    for (const sp of searchPhrases) { found = findRangeForText(sp); if (found) break; }
                    let nf = keyFig ? findRangeForText(keyFig, found ? found.el : document.body) : null;
                    if (!found && nf) found = nf;
                    if (!found) {
                        const h1 = document.querySelector('article h1, main h1, h1') || document.querySelector('article, main');
                        if (h1) found = { el: h1, rects: [h1.getBoundingClientRect()] };
                    }
                    if (!found) return null;
                    found.el.scrollIntoView({ behavior: 'instant', block: 'center' });
                    const fresh = searchPhrases.map(sp => findRangeForText(sp)).find(Boolean) || found;
                    const freshNum = keyFig ? (findRangeForText(keyFig, fresh.el) || findRangeForText(keyFig)) : null;
                    const prim = fresh.rects[0];
                    const cropW = 900, cropH = 590;
                    const cropLeft = Math.max(0, Math.min(1280 - cropW, (prim.x + prim.width/2) - cropW/2));
                    const cropTop = Math.max(0, Math.min(900 - cropH, (prim.y + prim.height/2) - cropH*0.44));
                    const adj = (r) => ({ x: r.x - cropLeft, y: r.y - cropTop, w: r.width, h: r.height });
                    const fontSizePx = parseFloat(window.getComputedStyle(fresh.el).fontSize || '16');
                    const eqOn1080Px = fontSizePx * (790 / cropW);
                    return {
                        clip: { x: cropLeft, y: cropTop, width: cropW, height: cropH },
                        phrase_rects: fresh.rects.slice(0, 6).map(adj),
                        number_rect: freshNum ? adj(freshNum.rects[0]) : null,
                        rendered_font_px: fontSizePx,
                        eq_1080_font_px: eqOn1080Px
                    };
                }"""
                geom = page.evaluate(locate_js, {"searchPhrases": search_phrases, "keyFig": key_fig, "masthead": cutout_type == "masthead"})
                if not geom or not geom.get("clip"):
                    fallback_log.append(f"{domain}: target bbox not found")
                    return None
                eq_font = float(geom.get("eq_1080_font_px") or 24.0)
                if eq_font < 18.0:
                    fallback_log.append(f"{domain}: font_too_small ({eq_font:.1f}px < 18px) -> ivory press cutout")
                    return None
                clip = geom["clip"]
                page.screenshot(path=str(out_img), clip=clip, timeout=CAPTURE_TIMEOUT_S * 1000)
                if not out_img.exists() or out_img.stat().st_size < 12_000:
                    fallback_log.append(f"{domain}: empty screenshot")
                    return None
                with Image.open(out_img) as im:
                    pw, ph = im.size
                sx, sy = pw / max(1.0, float(clip["width"])), ph / max(1.0, float(clip["height"]))
                scaled_phrase = _normalize_rects(
                    [{"x": float(r["x"]) * sx, "y": float(r["y"]) * sy, "w": float(r["w"]) * sx, "h": float(r["h"]) * sy} for r in (geom.get("phrase_rects") or [])],
                    pw, ph,
                )
                num_r = geom.get("number_rect")
                scaled_num = None
                if num_r:
                    nl = _normalize_rects([{"x": float(num_r["x"]) * sx, "y": float(num_r["y"]) * sy, "w": float(num_r["w"]) * sx, "h": float(num_r["h"]) * sy}], pw, ph)
                    if nl:
                        scaled_num = nl[0]
                if cutout_type == "proof_crop" and not scaled_phrase:
                    fallback_log.append(f"{domain}: zero exact phrase highlight boxes -> ivory press cutout")
                    return None
                pub_date = recover_display_date(cutout)
                print(f"Captured real WEB cutout ({cutout_type}) from {domain}: {pw}x{ph} px | lines={len(scaled_phrase)} | date={pub_date}")
                return {
                    "mode": f"web_{cutout_type}",
                    "image_path": str(out_img),
                    "width": pw,
                    "height": ph,
                    "phrase_rects": scaled_phrase,
                    "highlight_lines": _rects_to_highlight_lines(scaled_phrase),
                    "number_rect": scaled_num,
                    "published_date": pub_date,
                    "key_figure": key_fig,
                    "publisher": str(cutout.get("publisher") or domain).upper(),
                    "source_kind": str(cutout.get("source_kind") or "NEWS"),
                }
            finally:
                browser.close()
    except Exception as exc:
        fallback_log.append(f"{domain}: {exc.__class__.__name__}")
        return None


def capture_pdf_cutout(cutout: dict[str, Any], out_img: Path, fallback_log: list[str]) -> dict[str, Any] | None:
    """Render high-DPI PyMuPDF passage crop using page.get_text('words') progressive line boxes."""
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
            fallback_log.append(f"{domain} (PDF): HTTP {resp.status_code}")
            return None
        chunks, size = [], 0
        for chunk in resp.iter_content(chunk_size=128 * 1024):
            chunks.append(chunk)
            size += len(chunk)
            if size > 25 * 1024 * 1024 or (time.monotonic() - t0) > CAPTURE_TIMEOUT_S:
                break
        data = b"".join(chunks)
        if not data.startswith(b"%PDF"):
            fallback_log.append(f"{domain} (PDF): invalid PDF")
            return None

        doc = fitz.open(stream=data, filetype="pdf")
        try:
            target_tokens = [tok.lower() for tok in re.findall(r"[A-Za-z0-9.]+", phrase or quote) if len(tok) >= 3][:8]
            best_page_idx, best_word_boxes, num_rect_pdf = 0, [], None
            for p_idx in range(min(len(doc), 30)):
                pg = doc[p_idx]
                words = pg.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
                if not words:
                    continue
                if target_tokens:
                    matches = [w for w in words if any(tok in str(w[4]).lower() for tok in target_tokens[:4])]
                    if len(matches) >= min(2, len(target_tokens)):
                        # Pick cluster with highest hit density on one block/line window
                        best_page_idx = p_idx
                        best_word_boxes = matches[:18]
                        break
                if key_fig and not num_rect_pdf:
                    nf = pg.search_for(key_fig, quads=False)
                    if nf:
                        num_rect_pdf = nf[0]
            pg = doc[best_page_idx]
            if not num_rect_pdf and key_fig:
                nf = pg.search_for(key_fig, quads=False)
                if nf:
                    num_rect_pdf = nf[0]
            pw_pt, ph_pt = pg.rect.width, pg.rect.height
            if best_word_boxes:
                cy = sum((w[1] + w[3]) / 2.0 for w in best_word_boxes) / len(best_word_boxes)
                cx = sum((w[0] + w[2]) / 2.0 for w in best_word_boxes) / len(best_word_boxes)
                crop_w = min(pw_pt, max(360.0, pw_pt * 0.88))
                crop_h = min(ph_pt, crop_w * 0.65)
                x0 = max(0.0, min(pw_pt - crop_w, cx - crop_w / 2.0))
                y0 = max(0.0, min(ph_pt - crop_h, cy - crop_h * 0.45))
                clip_rect = fitz.Rect(x0, y0, x0 + crop_w, y0 + crop_h)
            else:
                clip_rect = fitz.Rect(0, 0, pw_pt, min(ph_pt, pw_pt * 0.68))

            dpi = 200
            scale = dpi / 72.0
            pix = pg.get_pixmap(dpi=dpi, clip=clip_rect, alpha=False, annots=False)
            pix.save(str(out_img))

            # Group word bboxes by visual line for smooth progressive left-to-right sweep
            raw_rects = [
                {"x": (w[0] - clip_rect.x0) * scale, "y": (w[1] - clip_rect.y0) * scale, "w": (w[2] - w[0]) * scale, "h": (w[3] - w[1]) * scale}
                for w in best_word_boxes
            ]
            merged = _normalize_rects(raw_rects, pix.width, pix.height)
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
            print(f"Captured real PDF cutout from {domain} (p.{best_page_idx + 1}): {pix.width}x{pix.height} px | lines={len(merged)} | date={pub_date}")
            return {
                "mode": "pdf_crop",
                "image_path": str(out_img),
                "width": pix.width,
                "height": pix.height,
                "phrase_rects": merged,
                "highlight_lines": _rects_to_highlight_lines(merged),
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
        fallback_log.append(f"{domain} (PDF): {exc.__class__.__name__}")
        return None


def capture_youtube_cutout(cutout: dict[str, Any], out_img: Path, theme: dict[str, Any]) -> dict[str, Any] | None:
    url = str(cutout.get("url") or "").strip()
    vid = extract_youtube_video_id(url)
    if not vid:
        return None
    thumb_bytes = None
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
        oe = requests.get("https://www.youtube.com/oembed", params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"}, timeout=6)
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

    W, H = 1600, 1080
    img = Image.new("RGBA", (W, H), (18, 22, 28, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    thumb_h = 540
    if thumb_bytes:
        th = Image.open(io.BytesIO(thumb_bytes)).convert("RGB")
        ratio, dst_ratio = th.width / max(1, th.height), W / thumb_h
        nw, nh = (int(round(thumb_h * ratio)), thumb_h) if ratio > dst_ratio else (W, int(round(W / ratio)))
        th = th.resize((nw, nh), Image.Resampling.LANCZOS)
        th = th.crop(((nw - W) // 2, (nh - thumb_h) // 2, (nw + W) // 2, (nh + thumb_h) // 2))
        img.paste(th, (0, 0))
    else:
        draw.rectangle((0, 0, W, thumb_h), fill=(32, 38, 48, 255))

    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for row in range(thumb_h // 2, thumb_h, 3):
        gdraw.rectangle((0, row, W, row + 3), fill=(18, 22, 28, int(230 * (((row - thumb_h / 2) / (thumb_h / 2)) ** 1.3))))
    img = Image.alpha_composite(img, grad)
    draw = ImageDraw.Draw(img, "RGBA")

    px, py = W // 2, thumb_h // 2 - 12
    draw.ellipse((px - 50, py - 50, px + 50, py + 50), fill=(12, 16, 22, 185), outline=(255, 255, 255, 200), width=4)
    draw.polygon([(px - 15, py - 22), (px - 15, py + 22), (px + 25, py)], fill=GOLD)
    draw.rectangle((0, thumb_h - 6, W, thumb_h), fill=(255, 255, 255, 50))
    draw.rectangle((0, thumb_h - 6, int(W * 0.44), thumb_h), fill=GOLD)

    f_meta, f_title, f_quote = get_font("inter", 28, 600), get_font("dmsans", 42, 700), get_font("playfair", 38, 500)
    draw.text((64, thumb_h + 34), f"{channel.upper()}  ·  YOUTUBE  ·  {pub_date.upper()}", font=f_meta, fill=GOLD)
    ty = thumb_h + 84
    for tl in wrap_lines(draw, title, f_title, W - 128)[:2]:
        draw.text((64, ty), tl, font=f_title, fill=WHITE)
        ty += 52

    qy = ty + 32
    q_lines = wrap_lines(draw, f'"{quote}"', f_quote, W - 140)[:4]
    phrase_tokens = [tok for tok in re.findall(r"[a-z0-9]+", phrase.lower()) if len(tok) > 2]
    fig_digits = re.sub(r"[^0-9.]", "", key_fig)
    phrase_rects, num_rect = [], None
    for qi, ql in enumerate(q_lines):
        lw = int(draw.textlength(ql, font=f_quote))
        draw.text((68, qy), ql, font=f_quote, fill=(240, 242, 245, 255))
        if (phrase_tokens and sum(1 for tok in phrase_tokens if tok in ql.lower()) >= min(2, len(phrase_tokens))) or (not phrase_tokens and qi == 0):
            phrase_rects.append((60, qy - 4, 78 + lw, qy + 48))
        if fig_digits and len(fig_digits) >= 2 and fig_digits in ql.replace(",", ""):
            m = re.search(r"[\d,]+(?:\.\d+)?", ql)
            if m:
                xo = int(draw.textlength(ql[:m.start()], font=f_quote))
                sw_ = int(draw.textlength(m.group(0), font=f_quote))
                num_rect = (62 + xo, qy - 4, 76 + xo + sw_, qy + 48)
        qy += 56

    out_img.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_img, format="PNG")
    merged = phrase_rects or [(60, ty + 28, W - 120, ty + 82)]
    print(f"Captured YouTube evidence card ({channel}, {vid}) | date={pub_date}")
    return {
        "mode": "youtube_card",
        "image_path": str(out_img),
        "width": W,
        "height": H,
        "phrase_rects": merged,
        "highlight_lines": _rects_to_highlight_lines(merged),
        "number_rect": num_rect,
        "published_date": pub_date,
        "key_figure": key_fig,
        "publisher": channel.upper(),
        "source_kind": "VIDEO",
    }


def render_fallback_cutout(cutout: dict[str, Any], out_img: Path, theme: dict[str, Any]) -> dict[str, Any]:
    """Theme-matched archival broadsheet clipping fallback (used on 403/paywall blocks)."""
    W, H = 1600, 1040
    pub = str(cutout.get("publisher") or urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "") or "SOURCE").upper()
    kind = str(cutout.get("source_kind") or "WEB").upper()
    pub_date = recover_display_date(cutout)
    headline = normalize_excerpt_text(str(cutout.get("headline") or "Verified Source Excerpt"))
    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))
    host = urlparse(str(cutout.get("url") or "")).netloc.replace("www.", "")

    def _hex_rgba(hx: str, a: int = 255) -> tuple[int, int, int, int]:
        s = hx.lstrip("#")
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)

    accent_c = _hex_rgba(theme["accent"])
    img = Image.new("RGBA", (W, H), (249, 246, 239, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(77)
    for _ in range(7000):
        px, py = rng.randrange(0, W), rng.randrange(0, H)
        s = rng.randrange(226, 244)
        draw.point((px, py), fill=(s, s - 3, s - 8, 88))
    draw.rectangle((0, 0, W, 16), fill=accent_c)
    f_badge, f_head, f_quote, f_foot = get_font("inter", 26, 700), get_font("playfair", 56, 700), get_font("dmsans", 40, 500), get_font("inter", 24, 500)
    draw.text((84, 56), f"{kind}  ·  {pub}  ·  {pub_date.upper()}", font=f_badge, fill=(72, 64, 54, 255))
    draw.rectangle((84, 110, W - 84, 114), fill=(26, 24, 22, 220))
    draw.rectangle((84, 120, W - 84, 122), fill=(26, 24, 22, 115))
    hy = 160
    for hl in wrap_lines(draw, headline, f_head, W - 168)[:3]:
        draw.text((84, hy), hl, font=f_head, fill=(18, 17, 16, 255))
        hy += 70
    draw.rectangle((84, hy + 16, 240, hy + 22), fill=accent_c)
    qy = hy + 60
    q_lines = wrap_lines(draw, f'"{quote}"', f_quote, W - 196)[:5]
    phrase_tokens = [tok for tok in re.findall(r"[a-z0-9]+", phrase.lower()) if len(tok) > 2]
    fig_digits = re.sub(r"[^0-9.]", "", key_fig)
    phrase_rects, num_rect = [], None
    for qi, ql in enumerate(q_lines):
        lw = int(draw.textlength(ql, font=f_quote))
        draw.text((92, qy), ql, font=f_quote, fill=(28, 28, 30, 255))
        if (phrase_tokens and sum(1 for tok in phrase_tokens if tok in ql.lower()) >= min(2, len(phrase_tokens))) or (not phrase_tokens and qi == 0):
            phrase_rects.append((84, qy - 4, 102 + lw, qy + 50))
        if fig_digits and len(fig_digits) >= 2 and fig_digits in ql.replace(",", ""):
            m = re.search(r"[\d,]+(?:\.\d+)?", ql)
            if m:
                xo = int(draw.textlength(ql[:m.start()], font=f_quote))
                sw_ = int(draw.textlength(m.group(0), font=f_quote))
                num_rect = (86 + xo, qy - 4, 100 + xo + sw_, qy + 50)
        qy += 60
    draw.rectangle((84, H - 108, W - 84, H - 106), fill=(26, 24, 22, 65))
    draw.text((84, H - 92), f"ARCHIVAL CLIPPING  ·  {host[:60]}", font=f_foot, fill=(92, 86, 78, 255))
    out_img.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_img, format="PNG")
    merged = phrase_rects or [(84, hy + 54, W - 180, hy + 112)]
    return {
        "mode": "editorial_fallback",
        "image_path": str(out_img),
        "width": W,
        "height": H,
        "phrase_rects": merged,
        "highlight_lines": _rects_to_highlight_lines(merged),
        "number_rect": num_rect,
        "published_date": pub_date,
        "key_figure": key_fig,
        "publisher": pub,
        "source_kind": kind,
    }


def render_zoomed_quote_card_meta(cutout: dict[str, Any]) -> dict[str, Any]:
    """High-contrast mobile-readable (>=38-40px) zoomed proof quote card metadata (zero 6px desktop tables)."""
    url = str(cutout.get("url") or "").strip()
    domain = urlparse(url).netloc.replace("www.", "") if url else ""
    pub = str(cutout.get("publisher") or domain or "VERIFIED SOURCE").upper()
    kind = str(cutout.get("source_kind") or "REPORT").upper()
    pub_date = recover_display_date(cutout)
    quote = normalize_excerpt_text(str(cutout.get("highlight_quote") or cutout.get("headline") or ""))
    phrase = normalize_excerpt_text(str(cutout.get("highlight_phrase") or ""))
    if len(quote) > 210:
        sents = re.split(r"(?<=[.!?])\s+", quote)
        quote = " ".join(sents[:2])[:210].rstrip()
        if not quote.endswith("."):
            quote += "…"
    key_fig = extract_key_figure(quote or phrase, str(cutout.get("callout_value") or ""))
    return {
        "mode": "editorial_quote_card",
        "image_path": "",
        "width": 812,
        "height": 540,
        "phrase_rects": [],
        "highlight_lines": [],
        "number_rect": None,
        "published_date": pub_date,
        "key_figure": key_fig,
        "publisher": pub,
        "source_kind": kind,
        "highlight_quote": quote,
        "highlight_phrase": phrase,
    }


def build_cutout_capture(scene: dict[str, Any], out_img: Path, theme: dict[str, Any], fallback_log: list[str], *, offline_fallback: bool = False) -> dict[str, Any] | None:
    cutout = scene.get("article_cutout") or {}
    if not cutout.get("show"):
        return None
    if offline_fallback:
        return render_zoomed_quote_card_meta(cutout) if cutout.get("highlight_quote") else render_fallback_cutout(cutout, out_img, theme)
    url = str(cutout.get("url") or "").strip()
    is_yt = bool(extract_youtube_video_id(url)) or str(cutout.get("source_type") or "").lower() == "video"
    is_pdf = urlparse(url).path.lower().endswith(".pdf") or "_pdf" in urlparse(url).path.lower()
    if is_yt:
        result = capture_youtube_cutout(cutout, out_img, theme)
        return result if result is not None else render_zoomed_quote_card_meta(cutout)
    if is_pdf:
        result = capture_pdf_cutout(cutout, out_img, fallback_log)
        return result if result is not None else render_zoomed_quote_card_meta(cutout)
    # v5.4: Attempt real Playwright article/proof capture FIRST (cookie-dismissed + crisp crop);
    # fall back cleanly to high-contrast off-white/ivory tactile press clipping when blocked!
    if url.startswith("http"):
        result = capture_web_cutout(cutout, out_img, fallback_log)
        if result is not None:
            result["highlight_quote"] = normalize_excerpt_text(str(cutout.get("highlight_quote") or ""))
            result["url"] = url
            return result
    print(f"Cutout [ivory_press_fallback] from {str(cutout.get('publisher') or 'WEB').upper()} | date={recover_display_date(cutout)}")
    meta = render_zoomed_quote_card_meta(cutout)
    meta["url"] = url
    return meta


# ---------------------------------------------------------------------------
# 4. Hinglish/Finance Voice Adapter (Preprocessor + Silence Trim + Sarvam -> edge-tts -> gTTS)
# ---------------------------------------------------------------------------

_TTS_ACRONYM_MAP = [
    ("SEBI", "S.E.B.I."),
    ("NBFC", "N.B.F.C."),
    ("BESS", "B.E.S.S."),
    ("SEC", "S.E.C."),
    ("RBI", "R.B.I."),
    ("GDP", "G.D.P."),
    ("IPO", "I.P.O."),
    ("CEO", "C.E.O."),
    ("CFO", "C.F.O."),
    ("CPI", "C.P.I."),
    ("EMI", "E.M.I."),
    ("UPI", "U.P.I."),
    ("GST", "G.S.T."),
    ("IMF", "I.M.F."),
    ("OECD", "O.E.C.D."),
    ("GW", "G.W."),
    ("MW", "M.W."),
    ("TW", "T.W."),
    ("FY", "F.Y."),
    ("AI", "A.I."),
]


def preprocess_tts_script(text: str) -> str:
    """Strictly applied to tts_script (leaves spoken_display clean!)."""
    s = str(text or "").strip()
    if not s:
        return s
    # Currency & Indian unit expansions
    s = re.sub(r"₹\s*([\d,]+(?:\.\d+)?)\s*cr(?:ore)?\b", r"\1 crore rupees", s, flags=re.IGNORECASE)
    s = re.sub(r"₹\s*([\d,]+(?:\.\d+)?)\s*(?:lk|lakh)\b", r"\1 lakh rupees", s, flags=re.IGNORECASE)
    s = re.sub(r"₹\s*([\d,]+(?:\.\d+)?)", r"\1 rupees", s)
    s = re.sub(r"\$\s*([\d,]+(?:\.\d+)?)\s*[Bb]\b", r"\1 billion dollars", s)
    s = re.sub(r"\$\s*([\d,]+(?:\.\d+)?)\s*[Mm]\b", r"\1 million dollars", s)
    # Hyphenated compound terms
    s = re.sub(r"\bAI-augmented\b", "A.I. augmented", s, flags=re.IGNORECASE)
    s = re.sub(r"\bAI-powered\b", "A.I. powered", s, flags=re.IGNORECASE)
    s = re.sub(r"\bAI-driven\b", "A.I. driven", s, flags=re.IGNORECASE)
    s = re.sub(r"\b([A-Za-z]+)-([A-Za-z]+)\b", lambda m: f"{m.group(1)} {m.group(2)}" if m.group(1).lower() in {"ai", "sign", "self", "long", "short", "high", "low", "off", "full", "co", "non", "mid", "post", "pre", "sub"} else m.group(0), s)
    # Case-sensitive acronyms (so 'ai' inside Hindi words like 'hai'/'nahi' is untouched!)
    for abbr, spoken in _TTS_ACRONYM_MAP:
        s = re.sub(rf"(?<![A-Za-z.]){re.escape(abbr)}(?=(?:'s|s)?(?![A-Za-z.]))", spoken, s)
    # Expand compact "cr" / "lk" after numbers
    s = re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s*cr\b", r"\1 crore", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s*lk\b", r"\1 lakh", s, flags=re.IGNORECASE)
    # Strip any accidental SSML/XML tags (Sarvam bulbul:v4-flash forbids SSML)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def detect_silence_intervals(src_mp3: Path, *, noise_db: str = "-38dB", min_dur: float = 0.10) -> list[tuple[float, float]]:
    """Return list of (start_s, end_s) silence spans detected by FFmpeg silencedetect."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(src_mp3), "-af", f"silencedetect=noise={noise_db}:d={min_dur:.2f}", "-f", "null", "-"],
            capture_output=True, text=True, timeout=30,
        )
        starts: list[float] = []
        spans: list[tuple[float, float]] = []
        for line in (proc.stderr or "").splitlines():
            ms = re.search(r"silence_start:\s*([\d.]+)", line)
            me = re.search(r"silence_end:\s*([\d.]+)", line)
            if ms:
                starts.append(float(ms.group(1)))
            elif me and starts:
                st = starts.pop(0)
                en = float(me.group(1))
                if en > st:
                    spans.append((st, en))
        return spans
    except Exception:
        return []


def trim_internal_silences(
    src_mp3: Path,
    dst_mp3: Path,
    *,
    max_silence_sec: float = 0.14,
    keep_breath_sec: float = 0.12,
) -> tuple[Path, list[tuple[float, float]]]:
    """Mode-specific natural breathing trim with 8ms fades (Reels: 0.10-0.14s · Books: 0.22-0.32s, never <180ms)."""
    spans = detect_silence_intervals(src_mp3, noise_db="-38dB", min_dur=max(0.10, keep_breath_sec))
    try:
        raw_d = probe_duration(src_mp3)
        af = (
            f"silenceremove=start_periods=1:start_duration=0.02:start_threshold=-40dB:"
            f"stop_periods=-1:stop_duration={max_silence_sec:.2f}:stop_threshold=-38dB:stop_silence={keep_breath_sec:.2f},"
            f"afade=t=in:st=0:d=0.008"
        )
        run([
            "ffmpeg", "-y", "-i", str(src_mp3), "-af", af,
            "-codec:a", "libmp3lame", "-qscale:a", "3", str(dst_mp3),
        ], timeout=45)
        if dst_mp3.exists() and dst_mp3.stat().st_size > 1000:
            trim_d = probe_duration(dst_mp3)
            if trim_d >= max(0.55, raw_d * 0.40):
                # Add gentle 8ms end micro-fade safely on trimmed clip
                tmp_fade = dst_mp3.with_suffix(".fade.mp3")
                f_st = max(0.05, trim_d - 0.008)
                run([
                    "ffmpeg", "-y", "-i", str(dst_mp3),
                    "-af", f"afade=t=out:st={f_st:.3f}:d=0.008",
                    "-codec:a", "libmp3lame", "-qscale:a", "3", str(tmp_fade),
                ], timeout=30)
                if tmp_fade.exists() and tmp_fade.stat().st_size > 1000:
                    shutil.move(str(tmp_fade), str(dst_mp3))
                return dst_mp3, spans
    except Exception as exc:
        print(f"Silence trim skipped ({exc.__class__.__name__}) — keeping original clip.")
    if src_mp3.resolve() != dst_mp3.resolve():
        shutil.copy2(src_mp3, dst_mp3)
    return dst_mp3, []


def decode_audio_to_pcm16k(audio_path: Path, wav_out: Path | None = None) -> tuple[list[float], int]:
    """Decode any audio file (or read 16kHz PCM WAV directly) into mono float samples [-1, 1] at 16 kHz."""
    sr = 16000
    target_wav = wav_out
    temp_ctx = None
    try:
        if audio_path.suffix.lower() == ".wav":
            try:
                with wave.open(str(audio_path), "rb") as wf:
                    if wf.getnchannels() == 1 and wf.getframerate() == sr and wf.getsampwidth() == 2:
                        raw_pcm = wf.readframes(wf.getnframes())
                        n = len(raw_pcm) // 2
                        if n > 0:
                            return [v / 32768.0 for v in struct.unpack(f"<{n}h", raw_pcm[: n * 2])], sr
            except Exception:
                pass
        if target_wav is None:
            temp_ctx = tempfile.TemporaryDirectory(prefix="engine1-pcm-")
            target_wav = Path(temp_ctx.name) / "mono16k.wav"
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path),
            "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(target_wav),
        ], timeout=45)
        with wave.open(str(target_wav), "rb") as wf:
            raw_pcm = wf.readframes(wf.getnframes())
            n = len(raw_pcm) // 2
            if n <= 0:
                return [], sr
            return [v / 32768.0 for v in struct.unpack(f"<{n}h", raw_pcm[: n * 2])], sr
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def analyze_speech_waveform(
    samples: list[float],
    sample_rate: int = 16000,
    *,
    hop_ms: float = 10.0,
    win_ms: float = 20.0,
    min_pause_ms: float = 120.0,
) -> dict[str, Any]:
    """Pure-Python RMS envelope onset/end/pause-valley detector (10ms hop, zero heavy models)."""
    n = len(samples)
    if n == 0 or sample_rate <= 0:
        return {"duration_s": 0.0, "speech_onset_ms": 0.0, "speech_end_ms": 0.0, "pause_valleys": [], "threshold": 0.0}
    hop = max(1, int(round(sample_rate * hop_ms / 1000.0)))
    win = max(hop, int(round(sample_rate * win_ms / 1000.0)))
    rms_frames: list[float] = []
    for start in range(0, max(1, n - win + 1), hop):
        seg = samples[start: start + win]
        rms_frames.append(math.sqrt(sum(x * x for x in seg) / max(1, len(seg))))
    if not rms_frames:
        return {"duration_s": n / float(sample_rate), "speech_onset_ms": 0.0, "speech_end_ms": 0.0, "pause_valleys": [], "threshold": 0.0}
    sorted_r = sorted(rms_frames)
    noise_floor = sorted_r[int(0.10 * (len(sorted_r) - 1))]
    peak_speech = sorted_r[int(0.92 * (len(sorted_r) - 1))]
    # Adaptive threshold bounded cleanly above quantization noise
    threshold = max(0.010, noise_floor + max(0.008, (peak_speech - noise_floor) * 0.14))
    active_idx = [i for i, r in enumerate(rms_frames) if r >= threshold]
    if not active_idx:
        dur_s = n / float(sample_rate)
        return {"duration_s": round(dur_s, 4), "speech_onset_ms": 0.0, "speech_end_ms": round(dur_s * 1000.0, 1), "pause_valleys": [], "threshold": round(threshold, 5)}

    onset_f = active_idx[0]
    end_f = active_idx[-1]
    speech_onset_ms = onset_f * hop_ms
    speech_end_ms = min((n / float(sample_rate)) * 1000.0, (end_f + 1) * hop_ms + (win_ms - hop_ms) * 0.5)

    # Detect inter-phrase silence valleys (>= min_pause_ms) strictly inside active speech
    min_valley_frames = max(2, int(round(min_pause_ms / hop_ms)))
    valleys: list[tuple[float, float, float]] = []
    run_start: int | None = None
    for i in range(onset_f, end_f + 1):
        if rms_frames[i] < threshold:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None and (i - run_start) >= min_valley_frames:
                st_s = (run_start * hop_ms) / 1000.0
                en_s = (i * hop_ms) / 1000.0
                valleys.append((round(st_s, 4), round(en_s, 4), round((st_s + en_s) / 2.0, 4)))
            run_start = None

    return {
        "duration_s": round(n / float(sample_rate), 4),
        "speech_onset_ms": round(speech_onset_ms, 1),
        "speech_end_ms": round(speech_end_ms, 1),
        "pause_valleys": valleys,
        "threshold": round(threshold, 5),
        "num_samples": n,
        "sample_rate": sample_rate,
    }


def trim_leading_trailing_silence_wav(
    src_audio: Path,
    dst_wav: Path,
    *,
    max_lead_pad_ms: float = 25.0,
    max_tail_pad_ms: float = 110.0,
    sample_rate: int = 44100,
) -> tuple[Path, dict[str, Any]]:
    """Sample-accurate PCM trim keeping <=25ms leading breath pad (zero MP3 priming lag)."""
    samples_16k, sr16 = decode_audio_to_pcm16k(src_audio)
    wf_info = analyze_speech_waveform(samples_16k, sample_rate=sr16)
    if not samples_16k or wf_info["duration_s"] <= 0.15:
        if src_audio.resolve() != dst_wav.resolve():
            shutil.copy2(src_audio, dst_wav)
        return dst_wav, wf_info

    lead_trim_s = max(0.0, (wf_info["speech_onset_ms"] - max_lead_pad_ms) / 1000.0)
    tail_end_s = min(wf_info["duration_s"], (wf_info["speech_end_ms"] + max_tail_pad_ms) / 1000.0)
    if tail_end_s - lead_trim_s < 0.25:
        lead_trim_s = 0.0
        tail_end_s = wf_info["duration_s"]

    fade_out_st = max(0.02, (tail_end_s - lead_trim_s) - 0.008)
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_audio),
        "-af", f"atrim=start={lead_trim_s:.4f}:end={tail_end_s:.4f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.006,afade=t=out:st={fade_out_st:.4f}:d=0.008",
        "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(dst_wav),
    ], timeout=45)
    # Re-measure trimmed waveform cleanly for exact post-trim onset, valleys & sample duration
    trim_samples, _ = decode_audio_to_pcm16k(dst_wav)
    post_info = analyze_speech_waveform(trim_samples, sample_rate=16000)
    post_info["lead_trimmed_ms"] = round(lead_trim_s * 1000.0, 1)
    try:
        with wave.open(str(dst_wav), "rb") as wf:
            post_info["duration_s"] = round(wf.getnframes() / float(wf.getframerate()), 5)
            post_info["num_samples"] = wf.getnframes()
            post_info["sample_rate"] = wf.getframerate()
    except Exception:
        pass
    return dst_wav, post_info


def count_syllables_hinglish_devanagari(word: str) -> float:
    """Estimate syllable/phoneme weight for Roman Hinglish, English, acronyms, digits & Devanagari."""
    w = str(word or "").strip()
    if not w:
        return 1.0
    deva_chars = re.findall(r"[\u0900-\u097F]", w)
    if deva_chars:
        indep = len(re.findall(r"[\u0904-\u0914]", w))
        cons = len(re.findall(r"[\u0915-\u0939]", w))
        halants = len(re.findall(r"\u094D", w))
        return max(1.0, float(indep + max(0, cons - halants)))
    alpha = re.sub(r"[^A-Za-z]", "", w)
    digits = re.findall(r"\d", w)
    syl = 0.0
    if alpha:
        if alpha.isupper() and 2 <= len(alpha) <= 5:
            syl += float(len(alpha))  # Acronym e.g. AI=2, RBI=3, SEBI=4
        else:
            low = alpha.lower()
            groups = re.findall(r"[aeiouy]+", low)
            c = len(groups)
            if low.endswith("e") and c > 1 and not low.endswith(("le", "ye", "ee")):
                c -= 1
            syl += max(1.0, float(c))
    if digits:
        syl += min(5.0, float(len(digits)) * 0.85)
    return max(1.0, syl)


def apply_caption_lead_offset(
    timings: list[dict[str, Any]],
    *,
    caption_lead_ms: float = CAPTION_SYNC_LEAD_MS,
    duration: float | None = None,
) -> list[dict[str, Any]]:
    """Shift word start/end earlier by perceptual lead (`-70ms` default), clamped >=0ms and monotonic."""
    if not timings:
        return []
    lead_s = float(caption_lead_ms) / 1000.0
    out: list[dict[str, Any]] = []
    prev_end = 0.0
    for item in timings:
        st = max(0.0, float(item["start"]) + lead_s)
        en = max(st + 0.055, float(item["end"]) + lead_s)
        if out and st < prev_end:
            st = prev_end
            en = max(st + 0.055, en)
        if duration is not None:
            st = min(max(0.0, duration - 0.06), st)
            en = min(max(st + 0.05, duration - 0.008), en)
        out.append({"word": item["word"], "start": round(st, 3), "end": round(en, 3)})
        prev_end = en
    return out


def align_words_with_mms_or_fallback(
    audio_path: Path,
    display_text: str,
    wf_info: dict[str, Any],
    *,
    caption_lead_ms: float = 70.0,
) -> tuple[str, list[dict[str, Any]]]:
    """Invoke `scripts/align_captions.mjs` (`mms-forced-align`, fp32) on mono 16kHz PCM WAV;
    gracefully falls back to waveform pause-valley alignment when offline/unavailable.
    """
    script_path = Path(__file__).resolve().parent / "scripts" / "align_captions.mjs"
    mms_pkg = Path(__file__).resolve().parent / "node_modules" / "mms-forced-align"
    if os.getenv("DISABLE_MMS_ALIGN", "").strip() == "1" or not script_path.exists() or not mms_pkg.exists():
        return "waveform_pause_valley", align_words_to_waveform_pauses(display_text, wf_info, caption_lead_ms=caption_lead_ms)

    wav16k = audio_path.with_suffix(".mms16k.wav")
    out_json = audio_path.with_suffix(".mms.json")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(audio_path), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav16k)],
            check=True,
            capture_output=True,
            timeout=30,
        )
        proc = subprocess.run(
            ["node", str(script_path), "--wav", str(wav16k), "--transcript", display_text, "--out", str(out_json), "--lead-ms", str(int(caption_lead_ms))],
            check=False,
            text=True,
            capture_output=True,
            timeout=90,
        )
        if proc.returncode == 0 and out_json.exists():
            data = json.loads(out_json.read_text(encoding="utf-8"))
            timings = data.get("timings") or []
            if data.get("ok") and timings:
                return "mms-forced-align", timings
    except Exception:
        pass
    finally:
        for tmp in (wav16k, out_json):
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
    return "waveform_pause_valley", align_words_to_waveform_pauses(display_text, wf_info, caption_lead_ms=caption_lead_ms)


def align_words_to_waveform_pauses(
    display_text: str,
    waveform_info: dict[str, Any],
    *,
    caption_lead_ms: float = CAPTION_SYNC_LEAD_MS,
) -> list[dict[str, Any]]:
    """Anchor punctuation phrase boundaries to real acoustic silence valleys + syllable-weighted words."""
    words = re.findall(r"\S+", str(display_text or "").strip())
    if not words:
        return []
    dur_s = max(0.35, float(waveform_info.get("duration_s") or 1.0))
    onset_s = max(0.0, min(dur_s - 0.25, float(waveform_info.get("speech_onset_ms") or 0.0) / 1000.0))
    end_s = max(onset_s + 0.25, min(dur_s, float(waveform_info.get("speech_end_ms") or (dur_s * 1000.0)) / 1000.0))
    valleys: list[tuple[float, float, float]] = [
        (float(v[0]), float(v[1]), float(v[2]))
        for v in (waveform_info.get("pause_valleys") or [])
        if onset_s + 0.12 < float(v[2]) < end_s - 0.12
    ]

    # Split words into punctuation-bounded phrase chunks
    phrases: list[list[str]] = []
    cur: list[str] = []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?,;:—]$", w) and len(cur) >= 2:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)

    phrase_syls = [sum(count_syllables_hinglish_devanagari(w) for w in ph) for ph in phrases]
    total_syls = max(1.0, sum(phrase_syls))
    total_span = max(0.25, end_s - onset_s)

    # Monotonically snap internal phrase boundaries to closest unused acoustic silence valley
    n_bounds = len(phrases) - 1
    bound_times: list[tuple[float, float]] = []  # (phrase_end_s, next_phrase_start_s)
    used_v = -1
    cum_syl = 0.0
    for bi in range(n_bounds):
        cum_syl += phrase_syls[bi]
        est_t = onset_s + total_span * (cum_syl / total_syls)
        best_idx = -1
        best_dist = 999.0
        max_snap = max(0.55, total_span * 0.18)
        for vi in range(used_v + 1, len(valleys)):
            mid_t = valleys[vi][2]
            if bound_times and mid_t <= bound_times[-1][1] + 0.10:
                continue
            dist = abs(mid_t - est_t)
            if dist < best_dist and dist <= max_snap:
                best_dist = dist
                best_idx = vi
        if best_idx >= 0:
            used_v = best_idx
            bound_times.append((valleys[best_idx][0], valleys[best_idx][1]))
        else:
            min_prev = (bound_times[-1][1] + 0.12) if bound_times else (onset_s + 0.12)
            clamped = max(min_prev, min(end_s - 0.12 * (n_bounds - bi), est_t))
            bound_times.append((clamped, clamped))

    # Build syllable-weighted word timings inside each aligned phrase span
    raw_timings: list[dict[str, Any]] = []
    for pi, ph in enumerate(phrases):
        p_start = onset_s if pi == 0 else bound_times[pi - 1][1]
        p_end = end_s if pi == len(phrases) - 1 else bound_times[pi][0]
        p_dur = max(0.08 * len(ph), p_end - p_start)
        syl_wts = [count_syllables_hinglish_devanagari(w) for w in ph]
        wt_sum = max(1.0, sum(syl_wts))
        t = p_start
        for w, wt in zip(ph, syl_wts):
            wd = p_dur * (wt / wt_sum)
            raw_timings.append({"word": w, "start": round(t, 4), "end": round(t + wd, 4)})
            t += wd

    return apply_caption_lead_offset(raw_timings, caption_lead_ms=caption_lead_ms, duration=dur_s)


def estimate_word_timings(text: str, duration: float, *, caption_lead_ms: float = CAPTION_SYNC_LEAD_MS) -> list[dict[str, Any]]:
    words = re.findall(r"\S+", text)
    if not words:
        return []
    weights = [
        count_syllables_hinglish_devanagari(w)
        + (1.2 if re.search(r"[.?!]$", w) else (0.7 if re.search(r"[,;:—]$", w) else 0.0))
        for w in words
    ]
    total_weight = max(1.0, sum(weights))
    t = 0.02
    usable = max(0.35, duration - 0.08)
    out = []
    for w, wt in zip(words, weights):
        span = usable * (wt / total_weight)
        out.append({"word": w, "start": round(t, 3), "end": round(t + span, 3)})
        t += span
    return apply_caption_lead_offset(out, caption_lead_ms=caption_lead_ms, duration=duration)


def align_display_words_to_speech(spoken_display: str, raw_timings: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    """Map TTS WordBoundary timings onto Roman-Hinglish display words.

    Fixes frozen-caption bug: edge-tts hi-IN-MadhurNeural often emits only 4-5 marks
    across 20s sentences! When marks are sparser than 60% of display words, fall back
    to punctuation/breath-weighted timings spanning the full audio duration.
    """
    disp_words = re.findall(r"\S+", spoken_display or "")
    if not disp_words:
        return raw_timings
    min_required = max(3, int(len(disp_words) * 0.6))
    if not raw_timings or len(raw_timings) < min_required:
        return estimate_word_timings(spoken_display, duration)
    if len(disp_words) == len(raw_timings):
        return [
            {"word": dw, "start": round(float(rt["start"]), 3), "end": round(float(rt["end"]), 3)}
            for dw, rt in zip(disp_words, raw_timings)
        ]
    speech_start = max(0.02, float(raw_timings[0]["start"]))
    speech_end = max(speech_start + 0.4, min(duration - 0.04, float(raw_timings[-1]["end"])))
    span_total = speech_end - speech_start
    total_chars = max(1, sum(max(2, len(w)) for w in disp_words))
    t = speech_start
    aligned: list[dict[str, Any]] = []
    for w in disp_words:
        d = span_total * (max(2, len(w)) / total_chars)
        aligned.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return aligned


def chunk_text_sentence_safe(text: str, max_chars: int = SARVAM_MAX_CHUNK_CHARS) -> list[str]:
    """Split long narration (e.g. 75-120s book scripts) on sentence boundaries <=max_chars."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    sents = re.split(r"(?<=[।.!?])\s+", clean)
    chunks: list[str] = []
    cur = ""
    for s in sents:
        if len(s) > max_chars:
            if cur:
                chunks.append(cur)
                cur = ""
            words = s.split()
            for w in words:
                cand = f"{cur} {w}".strip()
                if cur and len(cand) > max_chars:
                    chunks.append(cur)
                    cur = w
                else:
                    cur = cand
        else:
            cand = f"{cur} {s}".strip()
            if cur and len(cand) > max_chars:
                chunks.append(cur)
                cur = s
            else:
                cur = cand
    if cur:
        chunks.append(cur)
    return chunks


def build_sarvam_payload(
    text: str,
    language: str,
    *,
    is_book: bool = False,
    niche_id: str = "",
    voice_cue: str = "",
    use_baseline_only: bool = False,
) -> dict[str, Any]:
    """Exact Sarvam AI bulbul:v4-flash REST payload with clamped story-adaptive prosody."""
    lang_code = "en-IN" if language == "english" else "hi-IN"
    speaker = os.getenv("SARVAM_SPEAKER", SARVAM_DEFAULT_SPEAKER).strip() or SARVAM_DEFAULT_SPEAKER
    # Reject legacy v3 short speaker names that trigger HTTP 400 on bulbul:v4-flash
    if "_enhi_" not in speaker and "_hi_" not in speaker and "_en_" not in speaker and speaker.count("_") < 2:
        speaker = SARVAM_DEFAULT_SPEAKER
    prosody = resolve_scene_sarvam_prosody(niche_id or ("hidden_library" if is_book else "automation_edge"), "" if use_baseline_only else voice_cue, is_book=is_book)
    if use_baseline_only:
        pace = prosody["baseline_pace"]
        pitch = prosody["baseline_pitch"]
        loudness = prosody["baseline_loudness"]
        temperature = prosody["baseline_temperature"]
    else:
        env_pace = os.getenv("SARVAM_PACE", "").strip()
        env_pitch = os.getenv("SARVAM_PITCH", "").strip()
        try:
            pace = max(0.85, min(1.15, float(env_pace))) if env_pace else prosody["pace"]
        except ValueError:
            pace = prosody["pace"]
        try:
            pitch = max(-0.25, min(0.15, float(env_pitch))) if env_pitch else prosody["pitch"]
        except ValueError:
            pitch = prosody["pitch"]
        loudness = prosody["loudness"]
        temperature = prosody["temperature"]
    payload: dict[str, Any] = {
        "text": text,
        "language_code": lang_code,
        "model": SARVAM_DEFAULT_MODEL,
        "speaker": speaker,
        "speech_sample_rate": 44100,
        "enable_preprocessing": True,
        "pace": round(pace, 2),
        "pitch": round(pitch, 2),
        "loudness": round(loudness, 2),
        "temperature": round(temperature, 2),
    }
    dict_id = os.getenv("SARVAM_DICT_ID", "").strip()
    if re.fullmatch(r"p_[0-9a-fA-F]{8}", dict_id):
        payload["dict_id"] = dict_id
    return payload


def synthesize_sarvam_tts(
    text: str,
    language: str,
    destination: Path,
    *,
    is_book: bool = False,
    niche_id: str = "",
    voice_cue: str = "",
    prosody_out: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Primary Hinglish TTS (Bulbul v4 Flash) with per-scene prosody + graceful HTTP 400 baseline retry."""
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        return False, "unset"
    clean_text = preprocess_tts_script(text)
    chunks = chunk_text_sentence_safe(clean_text, max_chars=SARVAM_MAX_CHUNK_CHARS)
    if not chunks:
        return False, "empty"

    prosody = resolve_scene_sarvam_prosody(niche_id or ("hidden_library" if is_book else "automation_edge"), voice_cue, is_book=is_book)
    if prosody_out is not None:
        prosody_out.update({
            "voice_cue": prosody["voice_cue"],
            "pitch": prosody["pitch"],
            "pace": prosody["pace"],
            "loudness": prosody["loudness"],
            "temperature": prosody["temperature"],
            "prosody_fallback": False,
        })

    speaker = build_sarvam_payload("x", language, is_book=is_book, niche_id=niche_id, voice_cue=voice_cue)["speaker"]
    wav_parts: list[Path] = []
    used_baseline_retry = False
    try:
        for ci, chunk in enumerate(chunks):
            payload = build_sarvam_payload(chunk, language, is_book=is_book, niche_id=niche_id, voice_cue=voice_cue, use_baseline_only=used_baseline_retry)
            resp = None
            for attempt in range(2):
                resp = requests.post(
                    SARVAM_TTS_URL,
                    json=payload,
                    headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                    timeout=45,
                )
                if resp.ok:
                    break
                # Graceful HTTP 400 retry using safe niche baseline defaults (drop optional loudness/temperature overrides!)
                if resp.status_code == 400 and not used_baseline_retry:
                    used_baseline_retry = True
                    base_payload = build_sarvam_payload(chunk, language, is_book=is_book, niche_id=niche_id, voice_cue="", use_baseline_only=True)
                    base_payload.pop("loudness", None)
                    base_payload.pop("temperature", None)
                    print(f"Sarvam HTTP 400 on prosody params (cue={prosody['voice_cue']}) — retrying chunk {ci+1} with safe niche baseline defaults.")
                    resp = requests.post(
                        SARVAM_TTS_URL,
                        json=base_payload,
                        headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                        timeout=45,
                    )
                    if prosody_out is not None:
                        prosody_out.update({
                            "pitch": prosody["baseline_pitch"],
                            "pace": prosody["baseline_pace"],
                            "loudness": prosody["baseline_loudness"],
                            "temperature": prosody["baseline_temperature"],
                            "prosody_fallback": True,
                        })
                    break
                if resp.status_code not in (429, 500, 502, 503, 504) or attempt == 1:
                    break
                time.sleep(0.9)
            if resp is None or not resp.ok:
                code = resp.status_code if resp is not None else 0
                print(f"Sarvam TTS HTTP {code} (speaker={speaker}, chunk={ci+1}/{len(chunks)}) — falling back to edge-tts.")
                return False, f"http_{code}"
            audios = (resp.json() or {}).get("audios") or []
            if not audios:
                return False, "empty_audios"
            wav_tmp = destination.with_suffix(f".sarvam_{ci}.wav")
            wav_tmp.write_bytes(b"".join(base64.b64decode(a) for a in audios if a))
            wav_parts.append(wav_tmp)

        out_is_wav = destination.suffix.lower() == ".wav"
        if len(wav_parts) == 1:
            if out_is_wav:
                shutil.copy2(wav_parts[0], destination)
            else:
                run(["ffmpeg", "-y", "-i", str(wav_parts[0]), "-codec:a", "libmp3lame", "-ar", "44100", "-qscale:a", "2", str(destination)], timeout=45)
        else:
            concat_txt = destination.with_suffix(".sarvam.txt")
            concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in wav_parts), encoding="utf-8")
            if out_is_wav:
                run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", "-ar", "44100", str(destination)], timeout=60)
            else:
                run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-codec:a", "libmp3lame", "-ar", "44100", "-qscale:a", "2", str(destination)], timeout=60)
            concat_txt.unlink(missing_ok=True)
        if destination.exists() and destination.stat().st_size > 1000:
            return True, f"sarvam({SARVAM_DEFAULT_MODEL}:{speaker},chunks:{len(chunks)})"
    except Exception as exc:
        print(f"Sarvam TTS skipped ({exc.__class__.__name__}) — falling back to edge-tts.")
    finally:
        for p in wav_parts:
            p.unlink(missing_ok=True)
    return False, "error"


async def make_voice_with_timings(
    tts_text: str,
    display_text: str,
    voice: str,
    rate: str,
    pitch: str,
    language: str,
    destination: Path,
    *,
    is_book: bool = False,
    niche_id: str = "",
    voice_cue: str = "",
    prosody_out: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Synthesize speech using Sarvam (if key set) -> edge-tts (₹0 default) -> gTTS."""
    prepared_tts = preprocess_tts_script(tts_text)
    ok, sarvam_label = synthesize_sarvam_tts(
        prepared_tts, language, destination, is_book=is_book,
        niche_id=niche_id, voice_cue=voice_cue, prosody_out=prosody_out,
    )
    if ok:
        samples, sr16 = decode_audio_to_pcm16k(destination)
        wf_info = analyze_speech_waveform(samples, sample_rate=sr16)
        return sarvam_label, align_words_to_waveform_pauses(display_text or tts_text, wf_info, caption_lead_ms=CAPTION_SYNC_LEAD_MS)

    try:
        import edge_tts  # type: ignore

        has_devanagari = bool(re.search(r"[\u0900-\u097F]", prepared_tts))
        default_order = (
            [voice, "hi-IN-MadhurNeural", "en-US-AndrewMultilingualNeural"]
            if (language == "hinglish" and has_devanagari)
            else (
                [voice, "hi-IN-MadhurNeural", "en-IN-PrabhatNeural", "en-US-AndrewMultilingualNeural"]
                if language == "hinglish"
                else [voice, "en-IN-PrabhatNeural", "en-US-AndrewMultilingualNeural", "en-US-ChristopherNeural"]
            )
        )
        voices = list(dict.fromkeys(v for v in default_order if v and not (has_devanagari and v == "en-IN-PrabhatNeural")))
        min_expected_words = max(2, int(len(re.findall(r"\S+", display_text or "")) * 0.4))
        last_err: Exception | None = None
        for candidate in voices:
            for attempt in range(2):
                raw_timings: list[dict[str, Any]] = []
                try:
                    communicate = edge_tts.Communicate(
                        text=prepared_tts, voice=candidate, rate=rate, pitch=pitch, boundary="WordBoundary",
                    )
                    with destination.open("wb") as audio_file:
                        async for chunk in communicate.stream():
                            ctype = chunk.get("type")
                            if ctype == "audio":
                                audio_file.write(chunk["data"])
                            elif ctype == "WordBoundary":
                                start_s = chunk["offset"] / 10_000_000.0
                                dur_s = max(0.07, chunk["duration"] / 10_000_000.0)
                                raw_timings.append({"word": chunk["text"], "start": start_s, "end": start_s + dur_s})
                    if destination.exists() and destination.stat().st_size > 1000:
                        if has_devanagari and len(raw_timings) < min_expected_words and candidate != voices[-1]:
                            print(f"TTS retry: {candidate} dropped Devanagari words ({len(raw_timings)} < {min_expected_words}), trying next voice.")
                            continue
                        dur = probe_duration(destination)
                        aligned = align_display_words_to_speech(display_text, raw_timings, dur)
                        aligned = apply_caption_lead_offset(aligned, caption_lead_ms=CAPTION_SYNC_LEAD_MS, duration=dur)
                        mark_mode = "marks" if len(raw_timings) >= max(3, int(len(re.findall(r"\S+", display_text or "")) * 0.6)) else "weighted"
                        return f"edge-tts({candidate},{mark_mode}:{len(raw_timings)})", aligned
                except Exception as exc:
                    last_err = exc
                    if attempt == 0:
                        await asyncio.sleep(1.0)
        edge_err_name = last_err.__class__.__name__ if last_err else "unknown"
    except Exception as exc:
        edge_err_name = exc.__class__.__name__

    from gtts import gTTS  # type: ignore

    print(f"Edge-TTS unavailable ({edge_err_name}); using gTTS fallback.")
    lang = "hi" if language == "hinglish" else "en"
    tld = "co.in" if (language == "hinglish" or voice.startswith("en-IN")) else "com"
    gTTS(text=prepared_tts, lang=lang, tld=tld, slow=False).save(str(destination))
    return f"gTTS({lang}/{tld})", estimate_word_timings(display_text or tts_text, probe_duration(destination))


# ---------------------------------------------------------------------------
# 5. Concat, Compression & Patch Bundle Cache (retention-days: 3 GitHub Artifact)
# ---------------------------------------------------------------------------

def compute_safe_video_bitrate_kbps(
    duration: float,
    *,
    target_bytes: int = TARGET_ENCODE_BYTES,
    audio_kbps: int = 192,
    is_book: bool = False,
) -> int:
    """v6.0 duration-aware video maxrate targeting <=41.5 MB (safety buffer under 44.0 MB Telegram cap).

    Formula: budget_video_kbps = min(7000, max(1600, int((41.5 * 8192) / max(duration_sec, 1.0)) - audio_kbps))
    """
    safe_dur = max(1.0, float(duration))
    target_mb = float(target_bytes) / (1024.0 * 1024.0)
    raw_max = int((target_mb * 8192.0) / safe_dur) - int(audio_kbps)
    if is_book:
        return min(4800, max(750, raw_max))
    return min(7000, max(1600, raw_max))


def concatenate_scenes(scenes: list[Path], output: Path, work_dir: Path, *, is_book: bool = False) -> int:
    # v6.0: Decode-level concat filtergraph eliminates cumulative per-scene AAC priming/padding drift (~21ms/scene)!
    ar_num = 48000 if is_book else 44100
    scene_v_durs: list[float] = []
    for p in scenes:
        info = probe_media(p)
        scene_v_durs.append(float(info.get("video_duration") or probe_duration(p)))
    est_dur = sum(scene_v_durs)
    max_v_kbps = compute_safe_video_bitrate_kbps(est_dur, target_bytes=TARGET_ENCODE_BYTES, audio_kbps=192, is_book=is_book)

    in_args: list[str] = []
    fc_parts: list[str] = []
    concat_inputs: list[str] = []
    for idx, (p, sv_dur) in enumerate(zip(scenes, scene_v_durs)):
        in_args.extend(["-i", str(p)])
        fc_parts.append(f"[{idx}:v]fps=30,scale=in_range=auto:out_range=tv,format=yuv420p,setpts=PTS-STARTPTS[v{idx}]")
        fc_parts.append(
            f"[{idx}:a]aresample={ar_num}:async=1:first_pts=0,apad=whole_dur={sv_dur:.6f},"
            f"atrim=0:{sv_dur:.6f},aformat=sample_rates={ar_num}:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{idx}]"
        )
        concat_inputs.append(f"[v{idx}][a{idx}]")
    fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(scenes)}:v=1:a=1[vcat][acat]")
    fc_parts.append(f"[acat]aresample={ar_num}:async=1:first_pts=0,apad=whole_dur={est_dur:.6f},atrim=0:{est_dur:.6f}[aout]")
    filter_complex = ";".join(fc_parts)

    if is_book:
        v_flags = [
            "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2",
            "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-r", "30",
            "-maxrate", f"{max_v_kbps}k", "-bufsize", f"{max_v_kbps * 2}k",
        ]
        a_flags = ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    else:
        v_flags = [
            "-color_range", "tv",
            "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2",
            "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-r", "30",
            "-maxrate", f"{max_v_kbps}k", "-bufsize", f"{max_v_kbps * 2}k",
        ]
        a_flags = ["-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"]
    run([
        "ffmpeg", "-y", *in_args,
        "-filter_complex", filter_complex,
        "-map", "[vcat]", "-map", "[aout]",
        *v_flags, *a_flags, "-movflags", "+faststart", str(output),
    ], timeout=420)
    if output.stat().st_size > MAX_TELEGRAM_BYTES:
        duration = probe_duration(output)
        tight_mb = 42.0
        tight_kbps = max(1400, int((tight_mb * 8192.0) / max(1.0, duration)) - 128)
        reencoded = work_dir / "video-compressed.mp4"
        ar = "48000" if is_book else "44100"
        prof_flags = (
            ["-profile:v", "high", "-level", "4.2", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
            if is_book else ["-profile:v", "high", "-level", "4.2"]
        )
        run([
            "ffmpeg", "-y", "-i", str(output),
            "-c:v", "libx264", "-preset", "medium", *prof_flags,
            "-b:v", f"{tight_kbps}k",
            "-maxrate", f"{int(tight_kbps * 1.08)}k",
            "-bufsize", f"{tight_kbps * 2}k",
            "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-r", "30",
            "-af", f"aresample={ar}:async=1:first_pts=0",
            "-c:a", "aac", "-b:a", "128k", "-ar", ar, "-ac", "2",
            "-movflags", "+faststart", str(reencoded),
        ], timeout=420)
        shutil.move(str(reencoded), str(output))
        return tight_kbps
    return max_v_kbps


def parse_patch_scene_indices(patch_scenes: str | None, patch_range: str | None, scene_durations: list[float]) -> set[int]:
    """Resolve 1-indexed scene numbers to re-render from --patch-scenes or --patch-range '0:12-0:14'."""
    out: set[int] = set()
    if patch_scenes:
        for tok in re.split(r"[,\s]+", patch_scenes.strip()):
            if tok.isdigit() and 1 <= int(tok) <= len(scene_durations):
                out.add(int(tok))
    if patch_range:
        m = re.search(r"(?:(\d+):)?(\d+(?:\.\d+)?)\s*[-to]+\s*(?:(\d+):)?(\d+(?:\.\d+)?)", patch_range.strip(), re.IGNORECASE)
        if m:
            s_min, s_sec = int(m.group(1) or 0), float(m.group(2))
            e_min, e_sec = int(m.group(3) or 0), float(m.group(4))
            t0, t1 = s_min * 60 + s_sec, e_min * 60 + e_sec
            cur = 0.0
            for idx, d in enumerate(scene_durations, start=1):
                if cur + d > t0 and cur < t1:
                    out.add(idx)
                cur += d
    return out


# ---------------------------------------------------------------------------
# 6. FROZEN: Clean 3-Part Telegram Delivery Pack (DO NOT MODIFY structure)
# ---------------------------------------------------------------------------

def _strip_banned_cta_text(text: str) -> str:
    s = str(text or "")
    for pat in (
        r"\bfollow\s+me\b", r"\bfollow\s+for\s+more\b", r"\blike\s+and\s+subscribe\b",
        r"\bsubscribe\s+karo\b", r"\blike\s+karo\b", r"\bshare\s+karo\b",
    ):
        s = re.sub(pat, "", s, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", s).strip()


def ensure_full_pinned_comment(raw_pinned: str, cta_pair: list[str], *, headline: str = "", is_book: bool = False) -> str:
    """Fix v5.3.1 single-word truncation bug (e.g. 'HYGIENE'). Always emit a full 1-sentence debate question."""
    cleaned = _strip_banned_cta_text(raw_pinned).strip(" \t\r\n\"'")
    words = re.findall(r"[A-Za-z0-9']+", cleaned)
    has_question = "?" in cleaned
    # Reject 1-word / < 6-word fragments or missing question mark
    is_truncated = len(words) < 6 or (len(words) <= 2) or (not has_question)
    if not is_truncated:
        if len(cta_pair) >= 2:
            a, b = cta_pair[0].upper(), cta_pair[1].upper()
            if a not in cleaned.upper() or b not in cleaned.upper():
                return f"{cleaned} Reply with 1 word: '{a}' or '{b}'?"
        return cleaned
    if len(cta_pair) >= 2:
        a, b = cta_pair[0].upper(), cta_pair[1].upper()
        subj = "this chapter" if is_book else "this shift"
        return f"Honest call on {subj}: are you picking '{a}' or '{b}' — and why in 1 line?"
    topic_bit = re.sub(r"\s+", " ", str(headline or "").strip())[:52].rstrip(".,:;!?")
    if topic_bit:
        return f"Where do you stand on '{topic_bit}' — drop 1 word and your biggest reason below?"
    return "Which side of this trade-off actually holds up in real life — drop 1 word and why below?"


def build_book_publishing_pack(draft: dict[str, Any], coverr_used: bool) -> str:
    """Minimal Slot-3 Pillar 3 output: Title + Chapter Name ONLY (no captions, hashtags, CTAs, or pinned comments)."""
    book_title = str(draft.get("book_title") or (draft.get("book_master_map") or {}).get("title") or "Book Chapter").strip()
    ch_num = int(draft.get("chapter_number") or 1)
    ch_title = str(draft.get("chapter_title") or (draft.get("editorial") or {}).get("headline") or "").strip()
    return f"{book_title} — Ch. {ch_num:02d}{f': {ch_title}' if ch_title else ''}"


def build_publishing_pack(draft: dict[str, Any], coverr_used: bool) -> str:
    if str(draft.get("content_kind") or "").lower() == "book_chapter":
        return build_book_publishing_pack(draft, coverr_used)
    editorial = draft.get("editorial") or {}
    meta = draft.get("social_metadata") or {}
    niche_label = str(draft.get("niche_label") or draft.get("niche") or "INTELLIGENCE REEL").upper()
    title = str(meta.get("youtube_title") or editorial.get("headline") or "Intelligence Reel").strip()
    caption = _strip_banned_cta_text(str(meta.get("caption") or editorial.get("summary") or ""))
    tags = [re.sub(r"[^A-Za-z0-9_]", "", str(t).lstrip("#")) for t in (meta.get("tags") or [])]
    tags = [t for t in tags if t][:7]
    hashtags = " ".join(f"#{t}" for t in tags) if tags else "#AutomationEdge #CapitalCode #SystemsThinking #India #AI"
    last_spoken = str((draft.get("video_script") or [{}])[-1].get("spoken_display") or "")
    cta_pair = re.findall(r"['\"]([A-Z]{2,12})['\"]", last_spoken)
    pinned = ensure_full_pinned_comment(str(meta.get("pinned_comment") or ""), cta_pair, headline=title, is_book=False)

    sources = (draft.get("verification") or {}).get("sources") or []
    source_credit = ""
    if sources:
        top_pubs = list(dict.fromkeys(str(s.get("publisher") or "") for s in sources[:3] if s.get("publisher")))
        if top_pubs:
            source_credit = f"Sources: {', '.join(top_pubs)}"

    caption_parts = [caption, source_credit]
    if coverr_used:
        caption_parts.append("Videos by Coverr (coverr.co)")
    caption_full = "\n".join(x for x in caption_parts if x).strip()

    source_list = "\n".join(
        f"{s.get('source_id', idx)}. {s.get('publisher', '')} ({s.get('date', '')}) — {s.get('url', '')}"
        for idx, s in enumerate(sources[:6], start=1)
    )

    lines = [
        f"COPY-READY PUBLISHING PACK ({niche_label})",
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


def _build_minimal_book_telegram_payload(draft: dict[str, Any], duration: float) -> dict[str, Any]:
    """Minimal Slot-3 Pillar 3 payload: Title (Book Title + Chapter Name), 16:9 Cover, 16:9 Video ONLY."""
    book_title = str(draft.get("book_title") or (draft.get("book_master_map") or {}).get("title") or "Hidden Library").strip()
    ch_num = int(draft.get("chapter_number") or 1)
    ch_title = str(draft.get("chapter_title") or (draft.get("editorial") or {}).get("headline") or "").strip()
    clean_title = f"{book_title} — Ch. {ch_num:02d}{f': {ch_title}' if ch_title else ''}"
    return {
        "title": clean_title,
        "cover_caption": clean_title,
        "video_caption": f"{clean_title} ({duration:.0f}s · 16:9)",
        "send_publishing_pack": False,
    }


def upload_three_part_telegram_pack(
    video: Path,
    cover_png: Path,
    draft: dict[str, Any],
    duration: float,
    coverr_used: bool,
    *,
    is_patch: bool = False,
) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram delivery skipped: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured.")
        return False

    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    if is_book:
        # Minimal Slot-3 delivery: ONLY Title, 16:9 Cover Image, 16:9 Landscape Video (NO captions/hashtags/CTAs/pinned comments!).
        bp = _build_minimal_book_telegram_payload(draft, duration)
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": bp["title"], "disable_web_page_preview": True},
            timeout=30,
        )
        if cover_png.exists() and not is_patch:
            with cover_png.open("rb") as fh:
                requests.post(
                    f"https://api.telegram.org/bot{token}/sendPhoto",
                    data={"chat_id": chat_id, "caption": bp["cover_caption"][:1000]},
                    files={"photo": (cover_png.name, fh, "image/png")},
                    timeout=90,
                )
        if video.stat().st_size > MAX_TELEGRAM_BYTES:
            r2_url = os.getenv("R2_PUBLIC_VIDEO_URL", "").strip()
            msg = f"{bp['video_caption']}\nVideo exceeds 44 MB Telegram cap ({video.stat().st_size / (1024*1024):.1f} MB)." + (f"\nR2: {r2_url}" if r2_url else "")
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": msg}, timeout=30)
            return True
        with video.open("rb") as fh:
            r1 = requests.post(
                f"https://api.telegram.org/bot{token}/sendVideo",
                data={
                    "chat_id": chat_id,
                    "caption": bp["video_caption"][:700],
                    "supports_streaming": "true",
                    "width": str(BOOK_WIDTH),
                    "height": str(BOOK_HEIGHT),
                    "duration": str(int(round(duration))),
                },
                files={"video": (video.name, fh, "video/mp4")},
                timeout=180,
            )
        if not r1.ok or not r1.json().get("ok"):
            raise RuntimeError(f"Telegram sendVideo failed ({r1.status_code}).")
        print("Minimal Slot-3 Pillar 3 delivery sent (Title + 16:9 Cover + 16:9 Video).")
        return True

    headline = str((draft.get("editorial") or {}).get("headline") or "Your 9:16 Reel is ready.")
    ver_num = int(((draft.get("lifecycle") or {}).get("version") or 1))
    news_id = str(draft.get("news_id") or "")
    prefix = f"PATCH v{ver_num}" if is_patch else "1/3"
    out_w, out_h = (BOOK_WIDTH, BOOK_HEIGHT) if is_book else (WIDTH, HEIGHT)
    vid_label = f"FINISHED 16:9 BOOK CHAPTER ({duration:.0f}s · 1920x1080)" if is_book else f"FINISHED 9:16 REEL ({duration:.0f}s · 1080x1920)"
    cov_label = "16:9 BOOK COVER" if is_book else "9:16 MINIMALIST COVER"

    # Inline action buttons ONLY on Message 1 (Approve / Tweak 2s / Switch Theme — NO publish buttons!)
    reply_markup = json.dumps({
        "inline_keyboard": [[
            {"text": "Approve", "callback_data": f"approve:{news_id}:v{ver_num}"},
            {"text": "Tweak 2s", "callback_data": f"tweak:{news_id}"},
            {"text": "Switch Theme", "callback_data": f"theme:{news_id}"},
        ]]
    })

    with video.open("rb") as fh:
        r1 = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data={
                "chat_id": chat_id,
                "caption": f"{prefix} · {vid_label}\n{headline[:700]}",
                "supports_streaming": "true",
                "width": str(out_w),
                "height": str(out_h),
                "duration": str(int(round(duration))),
                "reply_markup": reply_markup,
            },
            files={"video": (video.name, fh, "video/mp4")},
            timeout=180,
        )
    if not r1.ok or not r1.json().get("ok"):
        raise RuntimeError(f"Telegram sendVideo failed ({r1.status_code}).")
    print(f"Message {prefix} delivered: {out_w}x{out_h} MP4.")

    if is_patch:
        return True

    if cover_png.exists():
        cover_title = str((draft.get("cover_config") or {}).get("title") or "")
        with cover_png.open("rb") as fh:
            r2 = requests.post(
                f"https://api.telegram.org/bot{token}/sendPhoto",
                data={"chat_id": chat_id, "caption": f'2/3 · {cov_label}\n"{cover_title}"'},
                files={"photo": (cover_png.name, fh, "image/png")},
                timeout=90,
            )
        if r2.ok and r2.json().get("ok"):
            print(f"Message 2/3 delivered: {cov_label} PNG.")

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
# 7. Main Orchestration (Full Render + Partial --patch Render + Auto-QA Gate)
# ---------------------------------------------------------------------------

def render(
    draft_path: Path,
    output_path: Path,
    cover_output_path: Path,
    *,
    export_qa: Path | None = None,
    send_telegram: bool = True,
    save_bundle: Path | None = None,
    patch_mode: bool = False,
    patch_bundle: Path | None = None,
    patch_scenes_arg: str | None = None,
    patch_range_arg: str | None = None,
    override_theme: str | None = None,
    override_lang: str | None = None,
    offline_mode: bool = False,
    fps: int = 30,
) -> dict[str, Any]:
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    script = draft.get("video_script") or []
    explicit_kind = str(draft.get("content_kind") or "").strip().lower()
    is_book = explicit_kind == "book_chapter" or bool(draft.get("book_id") or draft.get("book_title"))
    content_kind = "book_chapter" if is_book else "reel"
    n_scenes = len(script)
    if is_book and not (5 <= n_scenes <= 12):
        raise ValueError(f"Engine 1 v6.0 Book Chapter drafts must contain 8-12 scenes (or 5-6 legacy), got {n_scenes}.")
    if not is_book and not (5 <= n_scenes <= 12):
        raise ValueError(f"Engine 1 v6.0 Reel drafts must contain 6-12 scenes (or 5 legacy), got {n_scenes}.")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("FFmpeg and ffprobe are required.")

    video_cfg = draft.get("video_config") or {}
    pillar_id = int(draft.get("pillar_id") or 1)
    language = (override_lang or video_cfg.get("language") or (draft.get("metadata") or {}).get("language") or "hinglish").strip().lower()
    if language not in ("hinglish", "english"):
        language = "hinglish"

    theme = resolve_theme(override_theme or draft.get("visual_look_override") or draft.get("visual_theme") or video_cfg.get("visual_theme"), pillar_id=pillar_id)
    draft["visual_theme"] = theme["id"]
    canvas_w, canvas_h = (BOOK_WIDTH, BOOK_HEIGHT) if is_book else (WIDTH, HEIGHT)
    book_meta = {
        "title": draft.get("book_title") or (draft.get("book_master_map") or {}).get("title") or "",
        "author": draft.get("book_author") or (draft.get("book_master_map") or {}).get("author") or "",
        "chapter_number": int(draft.get("chapter_number") or 1),
        "chapter_title": draft.get("chapter_title") or "",
        "domain": draft.get("domain") or "",
        "execution_move_24h": draft.get("execution_move_24h") or "",
        "next_chapter_teaser": draft.get("next_chapter_teaser") or (draft.get("book_master_map") or {}).get("next_chapter_teaser") or "",
    } if is_book else {}

    brand = get_brand_config()
    brand["handle"] = normalize_brand_handle(video_cfg.get("brand_handle") or brand.get("handle"))
    brand["name"] = BRAND_NAME if _LEGACY_BRAND_RE.search(str(brand.get("name") or "")) or not str(brand.get("name") or "").strip() else str(brand["name"]).strip()

    default_voice = "hi-IN-MadhurNeural" if language == "hinglish" else "en-IN-PrabhatNeural"
    voice_id = str(video_cfg.get("voice_id") or default_voice).strip()
    if language == "hinglish" and voice_id == "en-US-AndrewMultilingualNeural":
        voice_id = "hi-IN-MadhurNeural"
    niche_id = str(draft.get("niche") or ("hidden_library" if is_book else ("capital_code" if pillar_id == 2 else "automation_edge"))).strip().lower()
    raw_rate = str(video_cfg.get("voice_rate") or "").strip()
    if not raw_rate or (is_book and raw_rate == "+10%") or (not is_book and raw_rate == "+2%"):
        rate = DEFAULT_EDGE_TTS_RATE_BOOK if is_book else DEFAULT_EDGE_TTS_RATE_REEL
    else:
        rate = sanitize_rate(raw_rate)
    pitch = sanitize_pitch(video_cfg.get("voice_pitch") or DEFAULT_EDGE_TTS_PITCH)
    ambient_audio = bool(video_cfg.get("ambient_audio", True))
    music_info = select_music_track(
        niche_id,
        f"{(draft.get('editorial') or {}).get('headline', '')} {(draft.get('editorial') or {}).get('summary', '')} {draft.get('music_mood', '')}",
        explicit_track=str(video_cfg.get("music_track") or draft.get("music_track") or ""),
    )
    print(f"Music selection [v5.4]: niche={niche_id} mood={music_info['music_mood']} track={music_info['music_track']} file={'OK' if music_info['music_path'] else 'MISSING'}")

    fallback_log: list[str] = []
    cutouts_captured: list[dict[str, Any]] = []
    compositor_backends: set[str] = set()
    any_coverr_used = False
    used_coverr_ids: set[str] = set()

    # Load existing patch bundle when --patch is active
    cached_spec: dict[str, Any] = {}
    cached_timings: dict[str, list[dict[str, Any]]] = {}
    cached_durations: list[float] = []
    if patch_mode and patch_bundle and (patch_bundle / "video_spec.json").exists():
        cached_spec = json.loads((patch_bundle / "video_spec.json").read_text(encoding="utf-8"))
        any_coverr_used = bool(cached_spec.get("coverr_used", False))
        if (patch_bundle / "word_timings.json").exists():
            cached_timings = json.loads((patch_bundle / "word_timings.json").read_text(encoding="utf-8"))
        cached_durations = [float(x) for x in (cached_spec.get("scene_durations") or [])]

    # Decide which scenes must re-render & which need fresh TTS
    scenes_to_render: set[int] = set(range(1, n_scenes + 1))
    scenes_needing_tts: set[int] = set(range(1, n_scenes + 1))
    if patch_mode and cached_spec:
        old_theme = cached_spec.get("visual_theme")
        old_lang = cached_spec.get("language")
        old_script = (cached_spec.get("draft") or {}).get("video_script") or []
        explicit_set = parse_patch_scene_indices(patch_scenes_arg, patch_range_arg, cached_durations or [10.0] * n_scenes)
        if override_theme and old_theme != theme["id"]:
            scenes_to_render = set(range(1, n_scenes + 1))
            scenes_needing_tts = set()
        elif explicit_set:
            scenes_to_render = set(explicit_set)
            scenes_needing_tts = set()
            for idx in explicit_set:
                old_s = old_script[idx - 1] if idx - 1 < len(old_script) else {}
                new_s = script[idx - 1]
                if (
                    str(new_s.get("tts_script") or new_s.get("spoken_text") or "").strip()
                    != str(old_s.get("tts_script") or old_s.get("spoken_text") or "").strip()
                    or old_lang != language
                ):
                    scenes_needing_tts.add(idx)
        else:
            # Auto-diff against cached spec
            scenes_to_render = set()
            scenes_needing_tts = set()
            for idx, new_s in enumerate(script, start=1):
                old_s = old_script[idx - 1] if idx - 1 < len(old_script) else {}
                if new_s != old_s or old_theme != theme["id"] or old_lang != language:
                    scenes_to_render.add(idx)
                if (
                    str(new_s.get("tts_script") or new_s.get("spoken_text") or "").strip()
                    != str(old_s.get("tts_script") or old_s.get("spoken_text") or "").strip()
                    or old_lang != language
                ):
                    scenes_needing_tts.add(idx)
            if not scenes_to_render:
                scenes_to_render = {1}
        print(f"PATCH mode: re-rendering scenes={sorted(scenes_to_render)} | fresh TTS={sorted(scenes_needing_tts)}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cover_output_path.parent.mkdir(parents=True, exist_ok=True)
    if export_qa:
        export_qa.mkdir(parents=True, exist_ok=True)
    if save_bundle:
        for sub in ("audio", "cutouts", "scenes"):
            (save_bundle / sub).mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="engine1-v4-") as tmp:
        work = Path(tmp)

        # Keep FLUX cover FROZEN during --patch unless missing
        if not patch_mode or not cover_output_path.exists():
            cached_cover = patch_bundle / "cover.png" if patch_bundle else None
            if patch_mode and cached_cover and cached_cover.exists():
                shutil.copy2(cached_cover, cover_output_path)
            else:
                flux_bg = work / "flux-raw.jpg"
                has_flux_bg = (not offline_mode) and download_flux_cover_bg(draft, flux_bg)
                render_minimalist_cover(draft, flux_bg if has_flux_bg else None, cover_output_path)

        # Step 1: Voiceover, dead-air trim (>0.18s) & word_timings (reuse cached audio for untouched scenes in --patch!)
        tts_engines_used: list[str] = []
        scene_voice_prosody: list[dict[str, Any]] = []
        scene_audio_raw: list[tuple[Path, float, list[dict[str, Any]], float]] = []
        total_raw_dur = 0.0
        for idx, scene in enumerate(script, start=1):
            display_txt = str(scene.get("spoken_display") or scene.get("spoken_text") or "").strip()
            tts_txt = str(scene.get("tts_script") or display_txt).strip()
            if not tts_txt:
                raise ValueError(f"Scene {idx} has no spoken text.")
            sc_voice_cue = str(scene.get("voice_cue") or "").strip().lower()
            sc_prosody: dict[str, Any] = dict(resolve_scene_sarvam_prosody(niche_id, sc_voice_cue, is_book=is_book))
            sc_prosody["scene"] = idx
            sc_prosody["prosody_fallback"] = False
            vp_untrimmed = work / f"voice-untrimmed-{idx}.wav"
            vp_mid = work / f"voice-mid-{idx}.mp3"
            vp = work / f"voice-raw-{idx}.wav"
            cached_vp_wav = patch_bundle / "audio" / f"scene-{idx}.wav" if patch_bundle else None
            cached_vp_mp3 = patch_bundle / "audio" / f"scene-{idx}.mp3" if patch_bundle else None
            cached_vp = cached_vp_wav if (cached_vp_wav and cached_vp_wav.exists()) else cached_vp_mp3

            if patch_mode and idx not in scenes_needing_tts and cached_vp and cached_vp.exists():
                vp_use_cached = work / f"voice-raw-{idx}.mp3"
                shutil.copy2(cached_vp, vp_use_cached)
                s_pcm, s_sr = decode_audio_to_pcm16k(vp_use_cached)
                wf_i = analyze_speech_waveform(s_pcm, sample_rate=s_sr)
                dur = wf_i["duration_s"] or probe_duration(vp_use_cached)
                timings = cached_timings.get(f"scene_{idx}") or align_words_to_waveform_pauses(display_txt, wf_i, caption_lead_ms=CAPTION_SYNC_LEAD_MS)
                vp = vp_use_cached
                onset_ms = float(wf_i.get("speech_onset_ms") or 0.0)
                tts_engines_used.append(f"s{idx}:cached")
                print(f"Scene {idx} TTS [cached]: {dur:.2f}s | onset={onset_ms:.1f}ms | {len(timings)} marks")
            else:
                backend, _ = asyncio.run(make_voice_with_timings(
                    tts_txt, display_txt, voice_id, rate, pitch, language, vp_untrimmed,
                    is_book=is_book, niche_id=niche_id, voice_cue=sc_voice_cue, prosody_out=sc_prosody,
                ))
                scene_voice_prosody.append({
                    "scene": idx,
                    "voice_cue": sc_prosody.get("voice_cue", "baseline"),
                    "baseline_pace": sc_prosody.get("baseline_pace"),
                    "final_pace": sc_prosody.get("pace"),
                    "pitch": sc_prosody.get("pitch"),
                    "pace": sc_prosody.get("pace"),
                    "loudness": sc_prosody.get("loudness"),
                    "temperature": sc_prosody.get("temperature"),
                    "prosody_fallback": bool(sc_prosody.get("prosody_fallback", False)),
                })
                raw_untrim_dur = probe_duration(vp_untrimmed)
                # Mode-specific natural human breathing pauses (Reels: 0.10-0.14s · Books: 0.22-0.32s)
                max_sil = 0.32 if is_book else 0.14
                keep_br = 0.24 if is_book else 0.12
                _, removed_spans = trim_internal_silences(vp_untrimmed, vp_mid, max_silence_sec=max_sil, keep_breath_sec=keep_br)
                # v6.0 sample-accurate PCM lead/tail trim (<=25ms breath pad, zero MP3 priming lag!)
                vp, post_wf = trim_leading_trailing_silence_wav(vp_mid, vp, max_lead_pad_ms=25.0, max_tail_pad_ms=110.0, sample_rate=(48000 if is_book else 44100))
                dur = float(post_wf.get("duration_s") or probe_duration(vp))
                onset_ms = float(post_wf.get("speech_onset_ms") or 0.0)
                # Always align words directly via mms-forced-align (fp32 in Actions) with seamless waveform pause-valley fallback!
                align_engine, timings = align_words_with_mms_or_fallback(vp, display_txt, post_wf, caption_lead_ms=CAPTION_SYNC_LEAD_MS)
                tts_engines_used.append(f"s{idx}:{backend}+{align_engine}")
                print(f"Scene {idx} TTS [{backend} | {align_engine}]: {raw_untrim_dur:.3f}s -> {dur:.3f}s trimmed (onset={onset_ms:.1f}ms, lead_cut={post_wf.get('lead_trimmed_ms', 0):.0f}ms, valleys={len(post_wf.get('pause_valleys') or [])}, {len(removed_spans)} gaps) | {len(timings)} synced words")
            scene_audio_raw.append((vp, dur, timings, onset_ms))
            tail = END_STAMP_TAIL_SEC if idx == n_scenes else 0.12
            total_raw_dur += dur + tail

        max_body = MAX_BOOK_SECONDS if is_book else MAX_REEL_SECONDS
        speed_factor = 1.0
        if total_raw_dur > max_body:
            speed_factor = min(1.08, total_raw_dur / max_body)
            print(f"Total audio {total_raw_dur:.2f}s > {max_body}s — gentle capped {speed_factor:.2f}x tempo (max 1.08x).")

        scene_durations: list[float] = []
        scene_frame_counts: list[int] = []
        scene_onsets_ms: list[float] = []
        per_scene_timings: dict[str, list[dict[str, Any]]] = {}
        final_voice_paths: list[Path] = []
        longest_voice_silence_ms = 0.0
        avg_pause_samples: list[float] = []
        for idx in range(1, n_scenes + 1):
            raw_vp, raw_dur, raw_t, onset_ms = scene_audio_raw[idx - 1]
            tail = END_STAMP_TAIL_SEC if idx == n_scenes else 0.10
            if speed_factor > 1.01 and (not patch_mode or idx in scenes_needing_tts):
                adj_vp = work / f"voice-adj-{idx}.wav"
                sr_out = 48000 if is_book else 44100
                run(["ffmpeg", "-y", "-i", str(raw_vp), "-filter:a", f"atempo={speed_factor:.4f}", "-ac", "1", "-ar", str(sr_out), "-c:a", "pcm_s16le", str(adj_vp)], timeout=60)
                vp_use = adj_vp
                exact_audio_dur = max(2.5, probe_duration(adj_vp) + (END_STAMP_TAIL_SEC if idx == n_scenes else 0.08))
                t_adj = [{"word": w["word"], "start": round(max(0.0, w["start"] / speed_factor), 3), "end": round(max(0.05, w["end"] / speed_factor), 3)} for w in raw_t]
            else:
                vp_use = raw_vp
                exact_audio_dur = max(2.5, raw_dur + tail)
                t_adj = raw_t
            # Quantize scene length to exact integer frame count @ CFR fps so audio & video match to <17ms!
            exact_frames = max(1, int(round(exact_audio_dur * fps)))
            locked_dur = exact_frames / float(fps)
            gap_ms = measure_longest_silence_ms(vp_use, noise_db="-38dB", min_dur=0.08)
            avg_ms = measure_avg_silence_ms(vp_use, noise_db="-38dB", min_dur=0.08)
            if avg_ms > 0:
                avg_pause_samples.append(avg_ms)
            if gap_ms > longest_voice_silence_ms:
                longest_voice_silence_ms = gap_ms
            scene_durations.append(round(locked_dur, 5))
            scene_frame_counts.append(exact_frames)
            scene_onsets_ms.append(round(onset_ms, 1))
            per_scene_timings[f"scene_{idx}"] = t_adj
            final_voice_paths.append(vp_use)
        avg_sentence_pause_ms = round(sum(avg_pause_samples) / len(avg_pause_samples), 1) if avg_pause_samples else 0.0

        # Compute cumulative shifted offsets (crucial for single-scene --patch audio splice!)
        cumulative_offsets: list[float] = []
        acc_t = 0.0
        for d in scene_durations:
            cumulative_offsets.append(round(acc_t, 3))
            acc_t += d
        total_est_dur = round(acc_t, 3)

        # Step 2: Render (or splice cached) each scene using HTML/CSS/GSAP compositor
        rendered_scenes: list[Path] = []
        scene_audio_telemetry: list[dict[str, Any]] = []
        all_caption_chunks: list[dict[str, Any]] = []
        all_spoken_display_parts: list[str] = []
        for idx, scene in enumerate(script, start=1):
            all_spoken_display_parts.append(str(scene.get("spoken_display") or scene.get("spoken_text") or "").strip())
            sc_chunks = build_caption_chunks(per_scene_timings[f"scene_{idx}"], max_words=5 if is_book else 4)
            g_off = cumulative_offsets[idx - 1]
            for ch in sc_chunks:
                all_caption_chunks.append({
                    "start": round(float(ch["start"]) + g_off, 3),
                    "end": round(float(ch["end"]) + g_off, 3),
                    "words": ch["words"],
                })

            scene_mp4 = work / f"scene-{idx}.mp4"
            cached_mp4 = patch_bundle / "scenes" / f"scene-{idx}.mp4" if patch_bundle else None
            if patch_mode and idx not in scenes_to_render and cached_mp4 and cached_mp4.exists():
                shutil.copy2(cached_mp4, scene_mp4)
                rendered_scenes.append(scene_mp4)
                print(f"Scene {idx} [reused cached chunk]")
                continue

            dur = scene_durations[idx - 1]
            global_off = cumulative_offsets[idx - 1]
            raw_query = str(scene.get("visual_query") or "city architecture documentary").strip()
            bg_path: Path | None = None
            is_video_bg = False

            # v6.0.1: Strictly restrict Wikimedia/LOC archival photos to explicitly historical beats (year <= 1995 or hidden_library historical)!
            used_pexels_ids = {str(x) for x in ((draft.get("visual_history") or {}).get("recent_pexels_ids") or [])}
            hist_ok = is_explicitly_historical_scene(scene, draft)
            if not offline_mode:
                cand_mp4 = work / f"bg-{idx}.mp4"
                if niche_id == "hidden_library":
                    cand_img = work / f"archival-{idx}.jpg"
                    archival_url = str(scene.get("archival_image_url") or (scene.get("article_cutout") or {}).get("image_url") or "").strip()
                    if hist_ok and archival_url.startswith("http"):
                        try:
                            ar_resp = requests.get(archival_url, headers={"User-Agent": DESKTOP_UA}, timeout=12)
                            if ar_resp.ok and len(ar_resp.content) > 25_000:
                                cand_img.write_bytes(ar_resp.content)
                                bg_path, is_video_bg = enhance_broll_layer(cand_img, work / f"archival-enh-{idx}.jpg", is_video=False), False
                        except Exception:
                            pass
                    if bg_path is None and hist_ok and wikimedia_archival_image(f"{raw_query} engraving archival vintage noir", cand_img, niche=niche_id):
                        bg_path, is_video_bg = enhance_broll_layer(cand_img, work / f"archival-enh-{idx}.jpg", is_video=False), False
                else:
                    if coverr_background(raw_query, cand_mp4, clip_offset=idx - 1, used_ids=used_coverr_ids, niche=niche_id, is_landscape=is_book):
                        bg_path, is_video_bg = enhance_broll_layer(cand_mp4, work / f"bg-enh-{idx}.mp4", is_video=True), True
                        any_coverr_used = True
                    elif pexels_background(raw_query, cand_mp4, clip_offset=idx - 1, niche=niche_id, is_landscape=is_book, used_ids=used_pexels_ids):
                        bg_path, is_video_bg = enhance_broll_layer(cand_mp4, work / f"bg-enh-{idx}.mp4", is_video=True), True
                    else:
                        ok_pb, pb_vid = pixabay_background(raw_query, cand_mp4, clip_offset=idx - 1, niche=niche_id)
                        if ok_pb:
                            bg_path, is_video_bg = enhance_broll_layer(cand_mp4, work / f"bg-enh-{idx}.mp4", is_video=pb_vid), pb_vid
                        elif hist_ok:
                            cand_img = work / f"archival-{idx}.jpg"
                            if wikimedia_archival_image(raw_query, cand_img, niche=niche_id):
                                bg_path, is_video_bg = enhance_broll_layer(cand_img, work / f"archival-enh-{idx}.jpg", is_video=False), False
            if bg_path is None:
                bg_path = make_themed_backdrop_plate(theme, work / f"backdrop-{idx}.png", seed_offset=idx, width=canvas_w, height=canvas_h)
                is_video_bg = False

            # Real / zoomed quote card / cached cutout capture
            cached_cut_meta = patch_bundle / "cutouts" / f"cutout-{idx}.json" if patch_bundle else None
            cached_cut_png = patch_bundle / "cutouts" / f"cutout-{idx}.png" if patch_bundle else None
            if patch_mode and cached_cut_meta and cached_cut_meta.exists():
                cap_meta = json.loads(cached_cut_meta.read_text(encoding="utf-8"))
                if cached_cut_png and cached_cut_png.exists():
                    cap_meta["image_path"] = str(cached_cut_png)
            else:
                cap_meta = build_cutout_capture(scene, work / f"cutout-{idx}.png", theme, fallback_log, offline_fallback=offline_mode)

            if save_bundle and cap_meta:
                meta_copy = dict(cap_meta)
                if cap_meta.get("image_path") and Path(cap_meta["image_path"]).exists():
                    dst_cut_png = save_bundle / "cutouts" / f"cutout-{idx}.png"
                    if Path(cap_meta["image_path"]).resolve() != dst_cut_png.resolve():
                        shutil.copy2(cap_meta["image_path"], dst_cut_png)
                    meta_copy["image_path"] = f"cutouts/cutout-{idx}.png"
                (save_bundle / "cutouts" / f"cutout-{idx}.json").write_text(json.dumps(meta_copy, ensure_ascii=False), encoding="utf-8")

            if cap_meta:
                cmode = str(cap_meta.get("mode") or "")
                cutouts_captured.append({
                    "scene": idx,
                    "mode": cmode,
                    "publisher": str(cap_meta.get("publisher") or ""),
                    "real_capture": cmode in ("web_proof_crop", "web_masthead", "pdf_crop", "youtube_card"),
                })

            # Auto-attach Tactical Teaching Law Card in Beat 5 (Book Studio 16:9) or penultimate Reel scene (9:16)
            format_archetype = str(draft.get("format_archetype") or "").strip().lower()
            scene_for_comp = {**scene, "pillar_id": pillar_id, "niche": niche_id, "format_archetype": format_archetype}
            law_attach_idx = (n_scenes - 1 if n_scenes >= 6 else n_scenes) if is_book else max(4, n_scenes - 1)
            if idx == law_attach_idx and not scene_for_comp.get("explainer") and isinstance(draft.get("tactical_teaching"), dict):
                tt = draft["tactical_teaching"]
                scene_for_comp["explainer"] = {
                    "type": "law_card",
                    "badge": "TACTICAL LAW",
                    "name": tt.get("name") or "OPERATING RULE",
                    "rule": tt.get("rule") or "",
                    "execution_move_24h": draft.get("execution_move_24h") or "",
                }

            scene_comp_dir = prepare_scene_composition_dir(
                work / f"hf_scene_{idx}",
                scene=scene_for_comp,
                scene_index=idx,
                total_scenes=n_scenes,
                duration=dur,
                global_offset=global_off,
                total_duration=total_est_dur,
                theme=theme,
                brand=brand,
                timings=per_scene_timings[f"scene_{idx}"],
                bg_path=bg_path,
                is_video_bg=is_video_bg,
                cap_meta=cap_meta,
                voice_path=final_voice_paths[idx - 1],
                is_closing=(idx == n_scenes),
                content_kind=content_kind,
                book_meta=book_meta,
            )

            expl_obj = scene_for_comp.get("explainer") if isinstance(scene_for_comp.get("explainer"), dict) else {}
            expl_type = str(expl_obj.get("type") or "").strip().lower()
            fc_steps = len((expl_obj.get("steps") or [])[:4]) if expl_type == "flowchart" else 0

            snap_map: dict[float, Path] | None = None
            if export_qa:
                if is_book:
                    if idx == 1:
                        snap_map = {min(dur * 0.45, 1.8): export_qa / "qa_book_01_hook.png"}
                    elif idx == 2:
                        snap_map = {min(dur * 0.50, 3.2): export_qa / "qa_book_02_setup.png"}
                    elif idx == 3:
                        snap_map = {min(dur * 0.52, 5.2): export_qa / "qa_book_03_concept_diagram.png"}
                    elif idx == law_attach_idx:
                        snap_map = {min(dur * 0.62, 5.8): export_qa / "qa_book_05_law_24h.png"}
                    elif idx == n_scenes:
                        snap_map = {max(0.8, dur - 0.45): export_qa / "qa_book_06_next_ch_cta.png"}
                else:
                    if idx == 1:
                        snap_map = {min(dur * 0.45, 1.4): export_qa / "qa_v60_01_hook.png"}
                    elif cap_meta and not (export_qa / "qa_v60_02_cutout.png").exists():
                        snap_map = {min(dur * 0.56, 3.8): export_qa / "qa_v60_02_cutout.png"}
                    elif expl_type in ("money_trail", "then_vs_now", "what_they_say_vs_mean", "myth_flip", "playbook_steps") and not (export_qa / "qa_v60_03_format_card.png").exists():
                        snap_map = {min(dur * 0.60, 4.4): export_qa / "qa_v60_03_format_card.png"}
                    elif expl_type == "flowchart" and not (export_qa / "qa_v60_04_flowchart.png").exists():
                        snap_map = {min(dur * 0.58, 4.6): export_qa / "qa_v60_04_flowchart.png"}
                    elif expl_type == "law_card" and not (export_qa / "qa_v60_05_law_card.png").exists():
                        snap_map = {min(dur * 0.65, 4.8): export_qa / "qa_v60_05_law_card.png"}
                    elif idx == n_scenes:
                        snap_map = {max(0.5, dur - 0.35): export_qa / "qa_v60_06_comment_cta.png"}

            raw_vis_mp4 = work / f"vis-{idx}.mp4"
            exact_frames = scene_frame_counts[idx - 1]
            backend_used = render_scene_visual_mp4(
                scene_comp_dir, raw_vis_mp4, duration=dur, comp_id=f"scene-{idx}", fps=fps,
                exact_frames=exact_frames, snapshot_times=snap_map, canvas_w=canvas_w, canvas_h=canvas_h,
            )
            compositor_backends.add(backend_used)

            audio_info = mux_scene_audio(
                raw_vis_mp4, final_voice_paths[idx - 1], scene_mp4,
                duration=dur, theme=theme, scene_index=idx, ambient_audio=False,
                has_cutout=bool(cap_meta), has_explainer=bool(expl_type),
                explainer_type=expl_type, flowchart_steps=fc_steps,
                is_closing=(idx == n_scenes),
                audio_sample_rate=(48000 if is_book else 44100),
                target_lufs=-14.5,
            )
            # Measure exact per-scene A/V drift post-mux
            sc_actual_dur = probe_duration(scene_mp4)
            sc_drift_ms = round(abs(sc_actual_dur - dur) * 1000.0, 2)
            scene_audio_telemetry.append({"scene": idx, "onset_ms": scene_onsets_ms[idx - 1], "av_drift_ms": sc_drift_ms, **audio_info})
            rendered_scenes.append(scene_mp4)

        concat_no_music = work / "concat-nomusic.mp4"
        bitrate_cap_kbps = concatenate_scenes(rendered_scenes, concat_no_music, work, is_book=is_book)
        music_telemetry = {"music_applied": False, "music_track": "", "music_ducking": False}
        if ambient_audio and music_info.get("music_path"):
            music_telemetry = apply_ducked_music_bed(
                concat_no_music, output_path, music_info["music_path"], is_book=is_book, target_lufs=-14.5,
            )
        else:
            shutil.copy2(concat_no_music, output_path)

        # Save compact card-free patch bundle (GitHub Actions Artifact, retention-days: 3)
        if save_bundle:
            for idx in range(1, n_scenes + 1):
                src_aud = final_voice_paths[idx - 1]
                dst_aud = save_bundle / "audio" / f"scene-{idx}{src_aud.suffix.lower() or '.wav'}"
                dst_vid = save_bundle / "scenes" / f"scene-{idx}.mp4"
                if src_aud.resolve() != dst_aud.resolve():
                    shutil.copy2(src_aud, dst_aud)
                if rendered_scenes[idx - 1].resolve() != dst_vid.resolve():
                    shutil.copy2(rendered_scenes[idx - 1], dst_vid)
            if cover_output_path.exists():
                dst_cov = save_bundle / "cover.png"
                if cover_output_path.resolve() != dst_cov.resolve():
                    shutil.copy2(cover_output_path, dst_cov)
            (save_bundle / "word_timings.json").write_text(
                json.dumps(
                    {
                        **per_scene_timings,
                        "cumulative_offsets": cumulative_offsets,
                        "scene_durations": scene_durations,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (save_bundle / "video_spec.json").write_text(
                json.dumps(
                    {
                        "spec_version": SPEC_VERSION,
                        "niche": niche_id,
                        "content_kind": content_kind,
                        "canvas": [canvas_w, canvas_h],
                        "news_id": draft.get("news_id"),
                        "visual_theme": theme["id"],
                        "language": language,
                        "voice_id": voice_id,
                        "tts_provider": tts_engines_used[0].split(":", 1)[1] if tts_engines_used else "unknown",
                        "tts_rate": rate,
                        "avg_sentence_pause_ms": avg_sentence_pause_ms,
                        "tts_engines": tts_engines_used,
                        "bitrate_cap_kbps": bitrate_cap_kbps,
                        "coverr_used": any_coverr_used,
                        "broll_negative_filter_active": True,
                        "compositor_backends": sorted(compositor_backends),
                        "scene_durations": scene_durations,
                        "cumulative_offsets": cumulative_offsets,
                        "draft": draft,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

    # Step 3: Mandatory Runtime Auto-QA Gate (1.0s rolling static windows + LUFS + v6.0 sync drift!)
    spoken_joined = " ".join(all_spoken_display_parts).strip()
    max_sc_drift = max((float(x.get("av_drift_ms") or 0.0) for x in scene_audio_telemetry), default=0.0)
    final_mp4_dur = probe_duration(output_path)
    total_drift_ms = round(abs(final_mp4_dur - total_est_dur) * 1000.0, 2)
    avg_onset_ms = round(sum(scene_onsets_ms) / max(1, len(scene_onsets_ms)), 1)
    sync_telemetry = {
        "speech_onset_ms": avg_onset_ms,
        "caption_lead_ms": CAPTION_SYNC_LEAD_MS,
        "max_scene_av_drift_ms": round(max_sc_drift, 2),
        "total_av_drift_ms": total_drift_ms,
    }
    qa_report = evaluate_video_qa(
        output_path,
        expected_duration=total_est_dur,
        caption_chunks=all_caption_chunks,
        spoken_display=spoken_joined,
        is_light_theme=bool(theme.get("is_light")),
        content_kind=content_kind,
        min_proof_font_px=40.0,
        longest_voice_silence_ms=longest_voice_silence_ms,
        sync_telemetry=sync_telemetry,
    )
    qa_report["spec_version"] = SPEC_VERSION
    qa_report["niche"] = niche_id
    qa_report["theme"] = theme["id"]
    qa_report["language"] = language
    qa_report["crf"] = 18
    qa_report["preset"] = "medium"
    qa_report["size_mb"] = qa_report["media"].get("size_mb", 0.0)
    qa_report["video_bitrate_kbps"] = qa_report["media"].get("video_bitrate_kbps", 0.0)
    qa_report["bitrate_cap_kbps"] = bitrate_cap_kbps
    qa_report["spoken_words"] = len(re.findall(r"\S+", spoken_joined))
    primary_tts = tts_engines_used[0].split(":", 1)[1] if tts_engines_used else "unknown"
    resolved_baseline_pace = get_niche_baseline_pace(niche_id, is_book=is_book)
    qa_report["tts_provider"] = primary_tts
    qa_report["baseline_pace"] = resolved_baseline_pace
    qa_report["tts_rate"] = f"baseline_pace={resolved_baseline_pace:.2f}" if primary_tts.startswith("sarvam(") else rate
    qa_report["avg_sentence_pause_ms"] = avg_sentence_pause_ms
    qa_report["tts_engines"] = tts_engines_used
    qa_report["scene_voice_prosody"] = scene_voice_prosody
    qa_report["scene_audio_telemetry"] = scene_audio_telemetry
    qa_report["compositor_backends"] = sorted(compositor_backends)
    qa_report["coverr_used"] = any_coverr_used
    qa_report["broll_negative_filter_active"] = True
    qa_report["music_track"] = music_telemetry.get("music_track") or music_info["music_track"]
    qa_report["music_mood"] = music_info["music_mood"]
    qa_report["music_ducking"] = bool(music_telemetry.get("music_ducking", False))
    qa_report["synthetic_drone_removed"] = True
    qa_report["cutouts_captured"] = cutouts_captured
    qa_report["cutout_scenes_count"] = len(cutouts_captured)
    qa_report["real_cutouts_count"] = sum(1 for c in cutouts_captured if c.get("real_capture"))
    qa_report["tavily_credits_used"] = int(draft.get("tavily_credits_used", draft.get("tavily_credits_est", 0)) or 0)
    qa_report["plain_hinglish_audit"] = draft.get("plain_hinglish_audit")
    qa_report["cutout_fallbacks"] = fallback_log

    if export_qa:
        (export_qa / "qa_report.json").write_text(json.dumps(qa_report, indent=2), encoding="utf-8")
    if save_bundle:
        (save_bundle / "qa_report.json").write_text(json.dumps(qa_report, indent=2), encoding="utf-8")

    print("AUTO-QA REPORT:", json.dumps({
        "ok": qa_report["ok"],
        "theme": qa_report["theme"],
        "backends": qa_report["compositor_backends"],
        "duration": qa_report["media"]["duration"],
        "spoken_words": qa_report["spoken_words"],
        "caption_sync": qa_report["caption_sync"],
        "speech_onset_ms": qa_report.get("speech_onset_ms"),
        "caption_lead_ms": qa_report.get("caption_lead_ms"),
        "max_scene_av_drift_ms": qa_report.get("max_scene_av_drift_ms"),
        "total_av_drift_ms": qa_report.get("total_av_drift_ms"),
        "size_mb": qa_report["size_mb"],
        "audio_levels": qa_report["audio_levels"],
        "lower_deck": qa_report["lower_deck_summary"],
        "static_windows": len(qa_report["static_windows"]),
        "issues": qa_report["issues"],
        "warnings": qa_report["warnings"],
    }))

    if send_telegram:
        try:
            upload_three_part_telegram_pack(
                output_path, cover_output_path, draft, qa_report["media"]["duration"], any_coverr_used, is_patch=patch_mode,
            )
        except Exception as exc:
            print(f"Telegram delivery issue ({exc.__class__.__name__}); GitHub artifacts remain saved.")

    return qa_report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("draft.json"))
    parser.add_argument("--output", type=Path, default=Path("output/video.mp4"))
    parser.add_argument("--cover", type=Path, default=Path("output/cover.png"))
    parser.add_argument("--export-qa", type=Path, default=None)
    parser.add_argument("--no-telegram", action="store_true")
    parser.add_argument("--save-bundle", type=Path, default=None, help="Save compact patch cache bundle")
    parser.add_argument("--patch", action="store_true", help="Run partial re-render using cached bundle")
    parser.add_argument("--patch-bundle", type=Path, default=None, help="Directory of cached patch bundle")
    parser.add_argument("--patch-scenes", type=str, default=None, help="Comma-separated 1-indexed scene numbers")
    parser.add_argument("--patch-range", type=str, default=None, help="Timestamp range e.g. 0:12-0:14")
    parser.add_argument("--theme", type=str, default=None, help="Override visual_theme")
    parser.add_argument("--lang", type=str, default=None, help="Override language (hinglish|english)")
    parser.add_argument("--offline", action="store_true", help="Skip external stock/cover downloads (for deterministic smoke tests)")
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    render(
        args.input,
        args.output,
        args.cover,
        export_qa=args.export_qa,
        send_telegram=not args.no_telegram,
        save_bundle=args.save_bundle,
        patch_mode=args.patch,
        patch_bundle=args.patch_bundle,
        patch_scenes_arg=args.patch_scenes,
        patch_range_arg=args.patch_range,
        override_theme=args.theme,
        override_lang=args.lang,
        offline_mode=args.offline,
        fps=args.fps,
    )


if __name__ == "__main__":
    main()
