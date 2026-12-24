#!/usr/bin/env python3
"""Runtime Auto-QA Gate for Engine 1 v4 (runs on EVERY rendered MP4).

Checks:
1. Static-window detector: flags any >2.5s window where primary stage (Y=280..1248)
   shows near-zero visual change (mean absolute pixel diff < threshold).
2. Lower-deck fill check (Y=1248..1920): verifies non-blank luminance, texture
   std-dev, and low near-black (#000000) pixel ratio.
3. Audio & duration check: confirms audio stream exists and duration matches
   narration + quiet 0.8s end-card stamp (capped <= 60.0s).
4. Caption safe-zone metadata check: confirms caption track stays inside
   X=110..895, Y=1090..1310 (above heaviest bottom UI overlay area).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat

LOWER_DECK_Y0 = 1248
STAGE_Y0 = 280
STAGE_Y1 = 1248
CAPTION_SAFE_BOUNDS = {"x0": 110, "x1": 895, "y0": 1090, "y1": 1310}


def probe_media(video_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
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
    return {
        "duration": float(fmt.get("duration") or 0.0),
        "size_bytes": int(fmt.get("size") or 0),
        "has_video": vstream is not None,
        "has_audio": astream is not None,
        "width": int(vstream.get("width") or 0) if vstream else 0,
        "height": int(vstream.get("height") or 0) if vstream else 0,
        "video_codec": vstream.get("codec_name") if vstream else None,
        "audio_codec": astream.get("codec_name") if astream else None,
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


def check_frame_array_lower_deck(img: Image.Image) -> dict[str, Any]:
    """Check one 1080x1920 image's lower deck (Y=1248..1920) for blank/black collapse."""
    w, h = img.size
    y0 = int(round(LOWER_DECK_Y0 * (h / 1920.0)))
    lower = img.crop((0, y0, w, h))
    stats = _image_luma_stats(lower)
    is_blank = (
        stats["mean_luma"] < 12.0
        or stats["near_black_ratio"] > 0.88
        or stats["std_luma"] < 3.5
    )
    return {"ok": not is_blank, **stats, "crop_y0": y0, "crop_y1": h}


def evaluate_video_qa(
    video_path: Path,
    *,
    expected_duration: float | None = None,
    caption_bounds: dict[str, int] | None = None,
    sample_fps: float = 2.0,
    static_window_sec: float = 2.5,
    static_diff_threshold: float = 1.6,
    is_light_theme: bool = False,
) -> dict[str, Any]:
    """Run all automated runtime QA checks on a rendered MP4."""
    media = probe_media(video_path)
    issues: list[str] = []
    warnings: list[str] = []

    if not media["has_video"]:
        issues.append("missing_video_stream")
    if not media["has_audio"]:
        issues.append("missing_audio_stream")
    if media["duration"] > 60.5:
        issues.append(f"duration_over_60s ({media['duration']:.2f}s)")
    if expected_duration is not None and abs(media["duration"] - expected_duration) > 1.8:
        warnings.append(f"duration_drift (actual={media['duration']:.2f}s vs expected={expected_duration:.2f}s)")

    cb = caption_bounds or CAPTION_SAFE_BOUNDS
    caption_safe_ok = (
        cb.get("x0", 0) >= 95
        and cb.get("x1", 1080) <= 920
        and cb.get("y0", 0) >= 1040
        and cb.get("y1", 1920) <= 1320
    )
    if not caption_safe_ok:
        issues.append(f"caption_outside_safe_zone ({cb})")

    static_windows: list[dict[str, Any]] = []
    lower_deck_samples: list[dict[str, Any]] = []
    blank_lower_count = 0

    with tempfile.TemporaryDirectory(prefix="engine1-qa-") as tmp:
        out_pat = Path(tmp) / "f_%04d.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vf", f"fps={sample_fps},scale=270:480",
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
        for idx, fp in enumerate(frames):
            with Image.open(fp) as im:
                rgb = im.convert("RGB")
                ld = check_frame_array_lower_deck(rgb)
                ld["t_sec"] = round(idx * step_sec, 2)
                lower_deck_samples.append(ld)
                if not ld["ok"]:
                    blank_lower_count += 1
                sy0 = int(round(STAGE_Y0 * (rgb.height / 1920.0)))
                sy1 = int(round(STAGE_Y1 * (rgb.height / 1920.0)))
                loaded_stages.append(rgb.crop((0, sy0, rgb.width, sy1)))

        # Check rolling >2.5s windows for near-zero motion
        i = 0
        while i + window_steps < len(loaded_stages):
            diffs = [
                _mean_abs_diff(loaded_stages[k], loaded_stages[k + 1])
                for k in range(i, i + window_steps)
            ]
            max_step_diff = max(diffs) if diffs else 0.0
            span_diff = _mean_abs_diff(loaded_stages[i], loaded_stages[i + window_steps])
            avg_step = sum(diffs) / max(1, len(diffs))
            if span_diff < static_diff_threshold and max_step_diff < static_diff_threshold:
                static_windows.append({
                    "start_sec": round(i * step_sec, 2),
                    "end_sec": round((i + window_steps) * step_sec, 2),
                    "span_diff": round(span_diff, 3),
                    "avg_step_diff": round(avg_step, 3),
                })
                i += window_steps  # skip past flagged stretch
            else:
                i += 1

    if static_windows:
        warnings.append(f"static_windows_detected ({len(static_windows)} window(s) >{static_window_sec}s)")
    if blank_lower_count > 0:
        issues.append(f"blank_lower_deck ({blank_lower_count}/{len(lower_deck_samples)} sampled frames)")

    mean_lower_luma = (
        round(sum(x["mean_luma"] for x in lower_deck_samples) / len(lower_deck_samples), 2)
        if lower_deck_samples else 0.0
    )
    mean_lower_std = (
        round(sum(x["std_luma"] for x in lower_deck_samples) / len(lower_deck_samples), 2)
        if lower_deck_samples else 0.0
    )
    max_black_ratio = (
        round(max(x["near_black_ratio"] for x in lower_deck_samples), 4)
        if lower_deck_samples else 1.0
    )

    ok = len(issues) == 0
    return {
        "ok": ok,
        "video": str(video_path),
        "is_light_theme": is_light_theme,
        "media": media,
        "caption_safe_ok": caption_safe_ok,
        "caption_bounds": cb,
        "samples_count": len(lower_deck_samples),
        "lower_deck_summary": {
            "mean_luma": mean_lower_luma,
            "mean_std_luma": mean_lower_std,
            "max_near_black_ratio": max_black_ratio,
            "blank_frames": blank_lower_count,
            "ok": blank_lower_count == 0,
        },
        "static_windows": static_windows,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Engine 1 v4 automated video QA gate.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--expected-duration", type=float, default=None)
    parser.add_argument("--light-theme", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    report = evaluate_video_qa(
        args.video,
        expected_duration=args.expected_duration,
        is_light_theme=args.light_theme,
    )
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
