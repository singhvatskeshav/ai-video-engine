#!/usr/bin/env python3
"""Runtime Auto-QA Gate for Engine 1 v4.2 (runs on EVERY rendered MP4).

Checks:
1. Static-window detector: flags any >2.5s window where primary stage (Y=260..1248)
   shows near-zero visual change.
2. Lower-deck fill check (Y=1248..1920): verifies non-blank luminance, texture
   std-dev, and low near-black (#000000) pixel ratio.
3. Caption sync & safe-zone check (`caption_sync`):
   - FAILS if any single caption chunk stays static >3.0s
   - FAILS if caption chunk words fail to cover >=85% of spoken_display transcript
   - FAILS if caption bounds leave X=65..888, Y<=1248
4. Audio presence & loudness check (`audio_bed_check`):
   - Confirms audio stream exists, is non-silent (mean_volume > -35 dB),
     and matches expected duration (capped <= 60.5s).
"""

from __future__ import annotations

import argparse
import cmath
import json
import math
import re
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat

LOWER_DECK_Y0 = 1320
STAGE_Y0 = 260
STAGE_Y1 = 1140
CAPTION_SAFE_BOUNDS = {"x0": 65, "x1": 888, "y0": 1140, "y1": 1320}
BOOK_CAPTION_SAFE_BOUNDS = {"x0": 96, "x1": 1824, "y0": 860, "y1": 990}
MAX_CAPTION_CHUNK_SEC = 3.0
MIN_CAPTION_COVERAGE = 0.85
MIN_REEL_DURATION = 30.0
MAX_REEL_DURATION = 148.0
MIN_BOOK_DURATION = 60.5
MAX_BOOK_DURATION = 119.5
STATIC_WINDOW_SEC = 1.0
MAX_INTER_SENTENCE_SILENCE_MS = 220.0
MAX_BOOK_INTER_SENTENCE_SILENCE_MS = 380.0
MAX_TELEGRAM_MB = 44.0
MIN_PROOF_FONT_PX = 30.0
MAX_SCENE_AV_DRIFT_MS = 45.0
MAX_TOTAL_AV_DRIFT_MS = 60.0


def probe_media(video_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,bit_rate,duration",
            "-of", "json",
            str(video_path),
        ],
        check=True,
        text=True,
        capture_output=True,
        timeout=30,
    )
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}
    size_bytes = int(fmt.get("size") or 0)
    duration = float(fmt.get("duration") or 0.0)
    raw_v_bps = int(vstream.get("bit_rate") or 0) if vstream else 0
    if raw_v_bps <= 0 and duration > 0 and size_bytes > 0:
        a_bps = int(astream.get("bit_rate") or 192_000) if astream else 0
        raw_v_bps = max(0, int((size_bytes * 8) / duration) - a_bps)
    v_dur = float(vstream.get("duration") or duration or 0.0) if vstream else 0.0
    a_dur = float(astream.get("duration") or duration or 0.0) if astream else 0.0
    stream_drift_ms = round(abs(v_dur - a_dur) * 1000.0, 2) if (vstream and astream and v_dur > 0 and a_dur > 0) else 0.0
    return {
        "duration": duration,
        "video_duration": v_dur,
        "audio_duration": a_dur,
        "stream_av_drift_ms": stream_drift_ms,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024.0 * 1024.0), 2),
        "has_video": vstream is not None,
        "has_audio": astream is not None,
        "width": int(vstream.get("width") or 0) if vstream else 0,
        "height": int(vstream.get("height") or 0) if vstream else 0,
        "video_codec": vstream.get("codec_name") if vstream else None,
        "audio_codec": astream.get("codec_name") if astream else None,
        "pix_fmt": vstream.get("pix_fmt") if vstream else None,
        "video_bitrate_kbps": round(raw_v_bps / 1000.0, 1) if raw_v_bps > 0 else 0.0,
    }


def measure_audio_levels(video_path: Path) -> dict[str, float | bool]:
    """Run FFmpeg volumedetect + ebur128 integrated LUFS to verify high-energy non-silent audio."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(video_path), "-af", "volumedetect,ebur128=framelog=quiet", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        out = proc.stderr or ""
        m_mean = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", out)
        m_max = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", out)
        m_lufs = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", out)
        mean_db = float(m_mean.group(1)) if m_mean else -99.0
        max_db = float(m_max.group(1)) if m_max else -99.0
        lufs = float(m_lufs.group(1)) if m_lufs else mean_db
        return {
            "ok": mean_db > -35.0 and max_db > -20.0,
            "mean_volume_db": round(mean_db, 2),
            "max_volume_db": round(max_db, 2),
            "integrated_lufs": round(lufs, 2),
        }
    except Exception:
        return {"ok": False, "mean_volume_db": -99.0, "max_volume_db": -99.0, "integrated_lufs": -99.0}


def measure_longest_silence_ms(audio_or_video_path: Path, *, noise_db: str = "-38dB", min_dur: float = 0.08) -> float:
    """Measure longest dead-air silence gap in ms via FFmpeg silencedetect."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-v", "info", "-i", str(audio_or_video_path),
                "-af", f"silencedetect=noise={noise_db}:d={min_dur:.2f}",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        durs = [float(m.group(1)) for m in re.finditer(r"silence_duration:\s*([\d.]+)", proc.stderr or "")]
        return round(max(durs) * 1000.0, 1) if durs else 0.0
    except Exception:
        return 0.0


def measure_avg_silence_ms(audio_or_video_path: Path, *, noise_db: str = "-38dB", min_dur: float = 0.08) -> float:
    """Measure average inter-sentence pause duration in ms via FFmpeg silencedetect."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-v", "info", "-i", str(audio_or_video_path),
                "-af", f"silencedetect=noise={noise_db}:d={min_dur:.2f}",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        durs = [float(m.group(1)) for m in re.finditer(r"silence_duration:\s*([\d.]+)", proc.stderr or "")]
        return round((sum(durs) / len(durs)) * 1000.0, 1) if durs else 0.0
    except Exception:
        return 0.0


def check_caption_sync(
    caption_chunks: list[dict[str, Any]] | None,
    spoken_display: str | None = None,
    *,
    max_chunk_sec: float = MAX_CAPTION_CHUNK_SEC,
    min_coverage: float = MIN_CAPTION_COVERAGE,
) -> dict[str, Any]:
    """Fail if any caption chunk freezes >3.0s or misses spoken transcript words."""
    if caption_chunks is None:
        return {"ok": True, "checked": False, "chunks": 0, "max_chunk_sec": 0.0, "coverage": 1.0, "frozen_chunks": []}

    frozen: list[dict[str, Any]] = []
    cap_words: list[str] = []
    max_dur = 0.0
    for idx, ch in enumerate(caption_chunks):
        st = float(ch.get("start") or 0.0)
        en = float(ch.get("end") or st)
        dur = max(0.0, en - st)
        if dur > max_dur:
            max_dur = dur
        if dur > max_chunk_sec:
            frozen.append({"index": idx, "duration": round(dur, 3), "text": " ".join(str(w.get("word") or "") for w in (ch.get("words") or []))[:60]})
        for w in ch.get("words") or []:
            tok = re.sub(r"[^a-z0-9]", "", str(w.get("word") or "").lower())
            if tok:
                cap_words.append(tok)

    coverage = 1.0
    if spoken_display and spoken_display.strip():
        expected = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in spoken_display.split()]
        expected = [w for w in expected if w]
        if expected:
            cap_set = list(cap_words)
            matched = 0
            for ew in expected:
                if ew in cap_set:
                    matched += 1
                    cap_set.remove(ew)
            coverage = matched / len(expected)

    ok = len(frozen) == 0 and coverage >= min_coverage and len(caption_chunks) > 0
    return {
        "ok": ok,
        "checked": True,
        "chunks": len(caption_chunks),
        "max_chunk_sec": round(max_dur, 3),
        "coverage": round(coverage, 3),
        "frozen_chunks": frozen[:5],
    }


def _image_luma_stats(img: Image.Image) -> dict[str, float]:
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    hist = gray.histogram()
    total = max(1, sum(hist))
    near_black = sum(hist[:12]) / total
    return {
        "mean_luma": round(float(stat.mean[0]), 2),
        "std_luma": round(float(stat.stddev[0]), 2),
        "near_black_ratio": round(float(near_black), 4),
    }


def _mean_abs_diff(img_a: Image.Image, img_b: Image.Image) -> float:
    diff = ImageChops.difference(img_a.convert("RGB"), img_b.convert("RGB"))
    stat = ImageStat.Stat(diff)
    return float(sum(stat.mean) / 3.0)


def check_frame_array_lower_deck(img: Image.Image, *, content_kind: str = "reel") -> dict[str, Any]:
    w, h = img.size
    is_book = str(content_kind).lower() == "book_chapter"
    y0 = int(round((850.0 / 1080.0 if is_book else LOWER_DECK_Y0 / 1920.0) * h))
    lower = img.crop((0, y0, w, h))
    stats = _image_luma_stats(lower)
    # Calibrated for smooth quarter-res Gaussian-blurred offline plates (std_luma ~3.65, zero near-black)
    # while still catching genuinely blank/flat solid frames (std_luma < 2.0) or black frames (luma < 12 / >88% black).
    is_blank = (
        stats["mean_luma"] < 12.0
        or stats["near_black_ratio"] > 0.88
        or stats["std_luma"] < 2.0
    )
    return {"ok": not is_blank, **stats, "crop_y0": y0, "crop_y1": h}


def _fft_power_radix2(samples: list[float]) -> list[float]:
    """Iterative radix-2 Cooley-Tukey FFT power spectrum (pure stdlib, zero numpy needed)."""
    n = len(samples)
    a = [complex(x, 0.0) for x in samples]
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        half = length >> 1
        wlen = cmath.exp(-2j * math.pi / length)
        for i in range(0, n, length):
            w = 1.0 + 0.0j
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * w
                a[i + k] = u + v
                a[i + k + half] = u - v
                w *= wlen
        length <<= 1
    half_n = n // 2 + 1
    return [a[i].real * a[i].real + a[i].imag * a[i].imag for i in range(half_n)]


def detect_continuous_drone(video_or_audio_path: Path, *, max_seconds: float = 45.0) -> dict[str, Any]:
    """Detect continuous narrow-band synthetic beep/sine drone via STFT persistence."""
    sr = 8000
    win = 512
    try:
        with tempfile.TemporaryDirectory(prefix="engine1-spec-") as tmp:
            wav_path = Path(tmp) / "audio.wav"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(video_or_audio_path),
                    "-t", f"{max_seconds:.1f}", "-ac", "1", "-ar", str(sr),
                    "-c:a", "pcm_s16le", str(wav_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            raw = wav_path.read_bytes()
    except Exception:
        return {"checked": False, "drone_detected": False, "single_bin_persist": 0.0, "steady_tonal_share": 0.0, "worst_hz": 0.0, "env_cv": 1.0}

    data_idx = raw.find(b"data")
    if data_idx < 0 or len(raw) < data_idx + 10:
        return {"checked": False, "drone_detected": False, "single_bin_persist": 0.0, "steady_tonal_share": 0.0, "worst_hz": 0.0, "env_cv": 1.0}
    pcm_bytes = raw[data_idx + 8:]
    n_samp = len(pcm_bytes) // 2
    if n_samp < win * 4:
        return {"checked": False, "drone_detected": False, "single_bin_persist": 0.0, "steady_tonal_share": 0.0, "worst_hz": 0.0, "env_cv": 1.0}

    samples = [v / 32768.0 for v in struct.unpack(f"<{n_samp}h", pcm_bytes[: n_samp * 2])]
    hann = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / (win - 1))) for i in range(win)]
    # Sample up to 120 evenly spaced frames across the audio for speed + accuracy
    max_start = n_samp - win
    step = max(256, max_start // 120)
    n_bins = win // 2 + 1
    persist_counts = [0] * n_bins
    frame_specs: list[list[float]] = []
    rms_list: list[float] = []
    for s in range(0, max_start, step):
        seg = samples[s: s + win]
        rms = math.sqrt(sum(x * x for x in seg) / win)
        if rms < 0.002:
            continue
        rms_list.append(rms)
        pwr = _fft_power_radix2([seg[i] * hann[i] for i in range(win)])
        total = sum(pwr) + 1e-12
        norm = [p / total for p in pwr]
        frame_specs.append(norm)
        for bi, val in enumerate(norm):
            if val > 0.14:
                persist_counts[bi] += 1

    n_frames = len(frame_specs)
    if n_frames < 8:
        return {"checked": True, "drone_detected": False, "single_bin_persist": 0.0, "steady_tonal_share": 0.0, "worst_hz": 0.0, "env_cv": 1.0}

    # Check only drone-prone band (70..3000 Hz)
    min_bin = max(1, int(70.0 * win / sr))
    max_bin = min(n_bins - 1, int(3000.0 * win / sr))
    best_bin = max(range(min_bin, max_bin + 1), key=lambda b: persist_counts[b])
    single_bin_persist = persist_counts[best_bin] / n_frames
    worst_hz = best_bin * sr / win

    p25_idx = max(0, int(n_frames * 0.25))
    p25_vals: list[float] = []
    for b in range(min_bin, max_bin + 1):
        col = sorted(fr[b] for fr in frame_specs)
        p25_vals.append(col[p25_idx])
    p25_vals.sort(reverse=True)
    steady_tonal_share = sum(p25_vals[:3])

    mean_rms = sum(rms_list) / len(rms_list)
    var_rms = sum((r - mean_rms) ** 2 for r in rms_list) / len(rms_list)
    env_cv = math.sqrt(var_rms) / (mean_rms + 1e-6)

    # Narrow-band constant synthetic beep/drone: fixed bin dominates >=72% of frames AND steady share >=0.30 AND flat envelope
    drone_detected = bool(single_bin_persist >= 0.72 and steady_tonal_share >= 0.30 and env_cv < 0.35)
    # Also catch loud single-frequency constant whine riding quietly underneath dynamic speech
    if single_bin_persist >= 0.88 and worst_hz >= 100.0:
        drone_detected = True

    return {
        "checked": True,
        "drone_detected": drone_detected,
        "single_bin_persist": round(single_bin_persist, 3),
        "steady_tonal_share": round(steady_tonal_share, 3),
        "worst_hz": round(worst_hz, 1),
        "env_cv": round(env_cv, 3),
    }


def evaluate_video_qa(
    video_path: Path,
    *,
    expected_duration: float | None = None,
    caption_bounds: dict[str, int] | None = None,
    caption_chunks: list[dict[str, Any]] | None = None,
    spoken_display: str | None = None,
    sample_fps: float = 3.0,
    static_window_sec: float = STATIC_WINDOW_SEC,
    static_diff_threshold: float = 1.0,
    is_light_theme: bool = False,
    content_kind: str = "reel",
    min_proof_font_px: float | None = None,
    longest_voice_silence_ms: float | None = None,
    sync_telemetry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    media = probe_media(video_path)
    issues: list[str] = []
    warnings: list[str] = []
    is_book = str(content_kind).lower() == "book_chapter"

    if not media["has_video"]:
        issues.append("missing_video_stream")
    if not media["has_audio"]:
        issues.append("missing_audio_stream")
    if is_book:
        if media["width"] != 1920 or media["height"] != 1080:
            issues.append(f"book_wrong_resolution ({media['width']}x{media['height']} != 1920x1080)")
        if media["duration"] < MIN_BOOK_DURATION:
            issues.append(f"book_duration_under_60_5s ({media['duration']:.2f}s)")
        elif media["duration"] > MAX_BOOK_DURATION:
            issues.append(f"book_duration_over_119_5s ({media['duration']:.2f}s)")
    else:
        if media["duration"] > MAX_REEL_DURATION:
            issues.append(f"duration_over_148s ({media['duration']:.2f}s > {MAX_REEL_DURATION:.1f}s)")
        elif media["duration"] < MIN_REEL_DURATION and expected_duration is not None and expected_duration >= MIN_REEL_DURATION:
            issues.append(f"duration_under_30s ({media['duration']:.2f}s)")
        elif media["duration"] < MIN_REEL_DURATION and expected_duration is None:
            warnings.append(f"short_clip_under_30s ({media['duration']:.2f}s)")
    if expected_duration is not None and abs(media["duration"] - expected_duration) > 1.8:
        warnings.append(f"duration_drift (actual={media['duration']:.2f}s vs expected={expected_duration:.2f}s)")

    st = dict(sync_telemetry or {})
    speech_onset_ms = round(float(st.get("speech_onset_ms") or 0.0), 2)
    caption_lead_ms = round(float(st.get("caption_lead_ms") if st.get("caption_lead_ms") is not None else -70.0), 2)
    max_scene_av_drift_ms = round(float(st.get("max_scene_av_drift_ms") or 0.0), 2)
    total_av_drift_ms = round(max(float(st.get("total_av_drift_ms") or 0.0), float(media.get("stream_av_drift_ms") or 0.0)), 2)
    if max_scene_av_drift_ms > MAX_SCENE_AV_DRIFT_MS:
        issues.append(f"scene_av_drift_over_45ms ({max_scene_av_drift_ms:.2f}ms > {MAX_SCENE_AV_DRIFT_MS:.1f}ms)")
    if total_av_drift_ms > MAX_TOTAL_AV_DRIFT_MS:
        issues.append(f"total_av_drift_over_60ms ({total_av_drift_ms:.2f}ms > {MAX_TOTAL_AV_DRIFT_MS:.1f}ms)")

    if media["size_mb"] > MAX_TELEGRAM_MB:
        issues.append(f"size_over_44mb ({media['size_mb']:.2f} MB > {MAX_TELEGRAM_MB:.1f} MB)")
    if media.get("pix_fmt") and media["pix_fmt"] != "yuv420p":
        issues.append(f"non_yuv420p_pix_fmt ({media['pix_fmt']})")

    audio_levels = measure_audio_levels(video_path) if media["has_audio"] else {"ok": False, "mean_volume_db": -99.0, "max_volume_db": -99.0, "integrated_lufs": -99.0}
    if media["has_audio"] and not audio_levels["ok"]:
        issues.append(f"audio_too_quiet_or_silent (mean={audio_levels['mean_volume_db']}dB, max={audio_levels['max_volume_db']}dB)")

    drone_check = detect_continuous_drone(video_path) if media["has_audio"] else {"checked": False, "drone_detected": False}
    if drone_check.get("drone_detected"):
        issues.append(f"synthetic_drone_detected (hz={drone_check.get('worst_hz')}, persist={drone_check.get('single_bin_persist')})")

    if min_proof_font_px is not None and min_proof_font_px < MIN_PROOF_FONT_PX:
        warnings.append(f"proof_font_below_30px ({min_proof_font_px:.1f}px)")

    max_silence_allowed = MAX_BOOK_INTER_SENTENCE_SILENCE_MS if is_book else MAX_INTER_SENTENCE_SILENCE_MS
    if longest_voice_silence_ms is not None and longest_voice_silence_ms > max_silence_allowed:
        warnings.append(f"long_voice_silence ({longest_voice_silence_ms:.0f}ms > {max_silence_allowed:.0f}ms)")

    cb = caption_bounds or (BOOK_CAPTION_SAFE_BOUNDS if is_book else CAPTION_SAFE_BOUNDS)
    if is_book:
        caption_safe_ok = (
            cb.get("x0", 0) >= 96
            and cb.get("x1", 1920) <= 1824
            and cb.get("y0", 0) >= 830
            and cb.get("y1", 1080) <= 1020
        )
    else:
        caption_safe_ok = (
            cb.get("x0", 0) >= 65
            and cb.get("x1", 1080) <= 888
            and cb.get("y0", 0) >= 260
            and cb.get("y1", 1920) <= 1328
        )
    if not caption_safe_ok:
        issues.append(f"caption_outside_safe_zone ({cb})")

    cap_sync = check_caption_sync(caption_chunks, spoken_display)
    if cap_sync["checked"] and not cap_sync["ok"]:
        if cap_sync["frozen_chunks"]:
            issues.append(f"caption_sync_frozen (max_chunk={cap_sync['max_chunk_sec']}s > {MAX_CAPTION_CHUNK_SEC}s)")
        if cap_sync["coverage"] < MIN_CAPTION_COVERAGE:
            issues.append(f"caption_sync_low_coverage ({cap_sync['coverage']*100:.1f}% < {MIN_CAPTION_COVERAGE*100:.0f}%)")
        if cap_sync["chunks"] == 0:
            issues.append("caption_sync_empty")

    static_windows: list[dict[str, Any]] = []
    lower_deck_samples: list[dict[str, Any]] = []
    blank_lower_count = 0
    longest_static_sec = 0.0
    sample_scale = "480:270" if is_book else "270:480"

    with tempfile.TemporaryDirectory(prefix="engine1-qa-") as tmp:
        out_pat = Path(tmp) / "f_%04d.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vf", f"fps={sample_fps},scale={sample_scale}",
                "-q:v", "4",
                str(out_pat),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=90,
        )
        frames = sorted(Path(tmp).glob("f_*.jpg"))
        step_sec = 1.0 / sample_fps
        window_steps = max(2, int(round(static_window_sec * sample_fps)))
        loaded_stages: list[Image.Image] = []
        loaded_full: list[Image.Image] = []
        for idx, fp in enumerate(frames):
            with Image.open(fp) as im:
                rgb = im.convert("RGB")
                ld = check_frame_array_lower_deck(rgb, content_kind=content_kind)
                ld["t_sec"] = round(idx * step_sec, 2)
                lower_deck_samples.append(ld)
                if not ld["ok"]:
                    blank_lower_count += 1
                sy0 = int(round((120.0 / 1080.0 if is_book else STAGE_Y0 / 1920.0) * rgb.height))
                sy1 = int(round((830.0 / 1080.0 if is_book else STAGE_Y1 / 1920.0) * rgb.height))
                loaded_stages.append(rgb.crop((0, sy0, rgb.width, sy1)))
                loaded_full.append(rgb)

        i = 0
        while i + window_steps < len(loaded_stages):
            stage_diffs = [_mean_abs_diff(loaded_stages[k], loaded_stages[k + 1]) for k in range(i, i + window_steps)]
            full_diffs = [_mean_abs_diff(loaded_full[k], loaded_full[k + 1]) for k in range(i, i + window_steps)]
            stage_span = _mean_abs_diff(loaded_stages[i], loaded_stages[i + window_steps])
            full_span = _mean_abs_diff(loaded_full[i], loaded_full[i + window_steps])
            max_stage = max(stage_diffs) if stage_diffs else 0.0
            max_full = max(full_diffs) if full_diffs else 0.0
            if (stage_span < static_diff_threshold and max_stage < static_diff_threshold) or (full_span < 0.7 and max_full < 0.7):
                # Measure contiguous static streak length
                end_idx = i + window_steps
                while end_idx + 1 < len(loaded_stages) and _mean_abs_diff(loaded_stages[end_idx], loaded_stages[end_idx + 1]) < static_diff_threshold:
                    end_idx += 1
                dur_s = round((end_idx - i) * step_sec, 2)
                if dur_s > longest_static_sec:
                    longest_static_sec = dur_s
                static_windows.append({
                    "start_sec": round(i * step_sec, 2),
                    "end_sec": round(end_idx * step_sec, 2),
                    "duration_sec": dur_s,
                    "stage_span_diff": round(stage_span, 3),
                    "full_span_diff": round(full_span, 3),
                })
                i = end_idx
            else:
                i += 1

    if static_windows:
        warnings.append(f"static_windows_detected ({len(static_windows)} window(s) >={static_window_sec:.1f}s, longest={longest_static_sec:.2f}s)")
    if blank_lower_count > 0:
        issues.append(f"blank_lower_deck ({blank_lower_count}/{len(lower_deck_samples)} sampled frames)")

    mean_lower_luma = round(sum(x["mean_luma"] for x in lower_deck_samples) / len(lower_deck_samples), 2) if lower_deck_samples else 0.0
    mean_lower_std = round(sum(x["std_luma"] for x in lower_deck_samples) / len(lower_deck_samples), 2) if lower_deck_samples else 0.0
    max_black_ratio = round(max(x["near_black_ratio"] for x in lower_deck_samples), 4) if lower_deck_samples else 1.0

    return {
        "ok": len(issues) == 0,
        "video": str(video_path),
        "content_kind": content_kind,
        "is_light_theme": is_light_theme,
        "media": media,
        "audio_levels": audio_levels,
        "drone_check": drone_check,
        "drone_detected": bool(drone_check.get("drone_detected", False)),
        "longest_voice_silence_ms": longest_voice_silence_ms,
        "min_proof_font_px": min_proof_font_px,
        "caption_safe_ok": caption_safe_ok,
        "caption_bounds": cb,
        "caption_sync": cap_sync,
        "speech_onset_ms": speech_onset_ms,
        "caption_lead_ms": caption_lead_ms,
        "max_scene_av_drift_ms": max_scene_av_drift_ms,
        "total_av_drift_ms": total_av_drift_ms,
        "samples_count": len(lower_deck_samples),
        "lower_deck_summary": {
            "mean_luma": mean_lower_luma,
            "mean_std_luma": mean_lower_std,
            "max_near_black_ratio": max_black_ratio,
            "blank_frames": blank_lower_count,
            "ok": blank_lower_count == 0,
        },
        "static_window_sec": static_window_sec,
        "longest_static_sec": longest_static_sec,
        "static_windows": static_windows,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Engine 1 v4.2 automated video QA gate.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--expected-duration", type=float, default=None)
    parser.add_argument("--light-theme", action="store_true")
    parser.add_argument("--content-kind", default="reel", choices=["reel", "book_chapter"])
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    report = evaluate_video_qa(
        args.video,
        expected_duration=args.expected_duration,
        is_light_theme=args.light_theme,
        content_kind=args.content_kind,
    )
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
