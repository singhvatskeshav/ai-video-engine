#!/usr/bin/env python3
"""Enterprise Faceless HTML-to-MP4 Composition Engine (HyperFrames primary + fallback).

Engine 1 v7.0.1 adds:
- Hybrid 3-pose faceless SVG presence (`hook`, `proof`, `law` beats only; full-screen evidence between).
- Disjoint per-niche signature cues (`cyan_glitch_reveal` 0.18s, `red_cost_stamp` 0.22s,
  `folio_open_and_law_seal` 0.35s) strictly capped at <= 2 per video, each preceded by a 300ms dead-air music duck.
- Optional 1-in-4 (25%) `capital_code` brief 1.5s viewer-interruption beat (`VIEWER?` strip + bandpass EQ on same speaker).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import html_compositor as hc

REPO_ROOT = Path(__file__).resolve().parent
NICHE_PERSONAS_PATH = REPO_ROOT / "config" / "niche_personas.json"
DEFAULT_FPS = 30
TARGET_LUFS = -14.5
KEN_BURNS_RANGE = (1.00, 1.07)
MAX_SIGNATURE_CUES_PER_VIDEO = 2

SIGNATURE_CUE_SPECS: dict[str, dict[str, Any]] = {
    "cyan_glitch_reveal": {
        "duration_sec": 0.18,
        "dead_air_duck_ms": 300,
        "css_animation": "rgb-split-snap 0.18s steps(3,end) 1",
        "accent": "#00E5FF",
        "sfx_type": "static_snap_rgb",
    },
    "red_cost_stamp": {
        "duration_sec": 0.22,
        "dead_air_duck_ms": 300,
        "css_animation": "ink-stamp-slam 0.22s cubic-bezier(0.2,0.9,0.2,1) 1",
        "accent": "#991B1B",
        "sfx_type": "ink_stamp_thud",
    },
    "folio_open_and_law_seal": {
        "duration_sec": 0.35,
        "dead_air_duck_ms": 300,
        "css_animation": "folio-wax-seal 0.35s cubic-bezier(0.22,1,0.36,1) 1",
        "accent": "#C8A252",
        "sfx_type": "folio_and_wax_seal",
    },
}


def _load_niche_cfg(niche_id: str) -> dict[str, Any]:
    try:
        data = json.loads(NICHE_PERSONAS_PATH.read_text(encoding="utf-8"))
        niches = data.get("niches") or {}
        key = str(niche_id or "automation_edge").strip().lower()
        return dict(niches.get(key) or niches.get("automation_edge") or {})
    except Exception:
        return {}


def get_persona_pose_svg_path(niche_id: str, pose: str) -> Path | None:
    """Resolve verified 3-pose MVP faceless SVG path (`hook` | `proof` | `law`)."""
    persona = _load_niche_cfg(niche_id)
    assets = persona.get("pose_assets") or {}
    rel = str(assets.get(str(pose or "").strip().lower()) or "").strip()
    if not rel:
        return None
    full = REPO_ROOT / rel
    return full if full.exists() else None


def should_include_viewer_interruption(niche_id: str, seed: str, *, force: bool | None = None) -> bool:
    """Deterministic 25% (1-in-4) viewer-interruption beat gate for `capital_code` only."""
    if str(niche_id or "").strip().lower() != "capital_code":
        return False
    if force is not None:
        return bool(force)
    persona = _load_niche_cfg("capital_code")
    prob = float(persona.get("interruption_probability") or 0.25)
    bucket = int(hashlib.sha256(str(seed or "capital_code").encode("utf-8")).hexdigest()[:8], 16) % 100
    return bucket < int(round(prob * 100))


def is_hyperframes_cli_available() -> bool:
    """Return True if local or global HyperFrames CLI binary exists (never launches browser)."""
    local_bin = REPO_ROOT / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    if local_bin.exists():
        return True
    return shutil.which("hyperframes") is not None


def build_postfx_filter_chain(
    width: int,
    height: int,
    *,
    enable_grain: bool = True,
    enable_vignette: bool = True,
    enable_halation: bool = True,
) -> str:
    """Pure-FFmpeg Post-FX grading filter string (subtle grain, vignette, soft halation)."""
    filters: list[str] = [f"scale={int(width)}:{int(height)}:flags=lanczos"]
    if enable_halation:
        filters.append("eq=contrast=1.04:saturation=1.06:brightness=0.005")
    if enable_vignette:
        filters.append("vignette=angle=PI/5")
    if enable_grain:
        filters.append("noise=alls=4:allf=t+u")
    filters.append("format=yuv420p")
    return ",".join(filters)


def build_audio_mix_filter(*, target_lufs: float = TARGET_LUFS, sample_rate: int = 48000) -> str:
    """Pure-FFmpeg ducked music & broadcast loudness normalization (-14.5 LUFS, 0.0ms drift)."""
    return (
        f"[1:a]volume=0.22[bg];"
        f"[bg][0:a]sidechaincompress=threshold=0.025:ratio=6:attack=40:release=320[ducked];"
        f"[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=0,"
        f"loudnorm=I={float(target_lufs):.1f}:TP=-1.5:LRA=7,"
        f"aresample={int(sample_rate)}:async=1:first_pts=0[aout]"
    )


def build_hyperframes_render_cmd(
    composition_dir: Path,
    output_mp4: Path,
    *,
    width: int,
    height: int,
    fps: int = DEFAULT_FPS,
    crf: int = 20,
) -> list[str]:
    """Build deterministic CLI invocation for `npx hyperframes render`."""
    local_bin = REPO_ROOT / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    base = [str(local_bin)] if local_bin.exists() else ["npx", "--no-install", "hyperframes"]
    return [
        *base,
        "render",
        str(composition_dir),
        "--output",
        str(output_mp4),
        "--width",
        str(int(width)),
        "--height",
        str(int(height)),
        "--fps",
        str(int(fps)),
        "--crf",
        str(int(crf)),
    ]


def _resolve_hybrid_pose_for_scene(scene_index: int, total_scenes: int) -> str | None:
    """Hybrid presence: character SVG appears ONLY on `hook` (1), `proof` twist (mid), and `law` (last)."""
    if total_scenes <= 0:
        return None
    if scene_index == 1:
        return "hook"
    if scene_index == total_scenes:
        return "law"
    proof_idx = max(2, (total_scenes + 1) // 2)
    if total_scenes >= 3 and scene_index == proof_idx:
        return "proof"
    return None


def build_scene_motion_spec(
    scene: dict[str, Any],
    scene_index: int,
    *,
    duration_sec: float,
    niche_id: str,
    is_book: bool = False,
    total_scenes: int = 1,
    signature_cue_enabled: bool = False,
) -> dict[str, Any]:
    """Generate seekable CSS/SVG keyframe motion spec for one scene with hybrid pose & signature cue."""
    raw_badge = str(scene.get("metric_badge") or scene.get("on_screen_text") or "").strip()
    safe_hero = hc._strip_scene_index_hero(raw_badge, fallback=str(scene.get("on_screen_text") or "KEY SHIFT")[:28])
    explainer_type = str(((scene.get("explainer") or {}).get("type") if isinstance(scene.get("explainer"), dict) else "") or "").strip().lower()
    has_cutout = bool((scene.get("article_cutout") or {}).get("show")) if isinstance(scene.get("article_cutout"), dict) else False

    visual_module = "ken_burns_editorial"
    if has_cutout:
        visual_module = "ivory_press_clipping_sweep"
    elif explainer_type in ("svg_trend_chart", "comparison_bars"):
        visual_module = "animated_svg_trend_chart"
    elif explainer_type in ("then_vs_now", "what_they_say_vs_mean", "myth_flip"):
        visual_module = "split_tension_diptych"
    elif explainer_type in ("flowchart", "stakeholder_map", "money_trail", "playbook_steps"):
        visual_module = "glassmorphic_telemetry_card"

    persona = _load_niche_cfg(niche_id)
    pose = _resolve_hybrid_pose_for_scene(scene_index, total_scenes)
    pose_path = get_persona_pose_svg_path(niche_id, pose) if pose else None

    sig_move = str(persona.get("signature_move") or "").strip().lower()
    sig_obj = SIGNATURE_CUE_SPECS.get(sig_move) if (signature_cue_enabled and sig_move in SIGNATURE_CUE_SPECS) else None

    return {
        "scene": int(scene_index),
        "duration_sec": round(max(1.5, float(duration_sec)), 3),
        "visual_module": visual_module,
        "hero_text": safe_hero,
        "ken_burns": {"from": KEN_BURNS_RANGE[0], "to": KEN_BURNS_RANGE[1]},
        "parallax_px": 24 if not is_book else 32,
        "transition_out": "xfade_fade" if scene_index % 2 == 1 else "xfade_smoothleft",
        "voice_cue": str(scene.get("voice_cue") or ("dark_hook" if scene_index == 1 else "proof_cold")).strip().lower(),
        "is_historical": bool(scene.get("is_historical", False)),
        "persona_pose": pose,
        "persona_svg": str(pose_path.relative_to(REPO_ROOT)).replace("\\", "/") if pose_path else None,
        "signature_cue": (
            {
                "id": sig_move,
                **sig_obj,
            }
            if sig_obj
            else None
        ),
    }


def build_hyperframes_composition_spec(
    draft: dict[str, Any],
    *,
    scene_durations: list[float] | None = None,
    force_viewer_interruption: bool | None = None,
) -> dict[str, Any]:
    """Build complete HyperFrames composition spec across all 3 faceless niches (9:16 & 16:9)."""
    is_book = str(draft.get("content_kind") or "").lower() == "book_chapter"
    niche_id = "hidden_library" if is_book else str(draft.get("niche") or "automation_edge").strip().lower()
    persona = _load_niche_cfg(niche_id)
    palette = ((persona.get("visual_world") or {}).get("palette") or {
        "bg": "#070B10",
        "accent": "#38BDF8",
        "accent_secondary": "#00E5FF",
        "risk": "#EF4444",
    })
    aspect = str(draft.get("aspect") or ("16:9" if is_book else "9:16")).strip()
    is_landscape = aspect == "16:9"
    width, height = (1920, 1080) if is_landscape else (1080, 1920)
    scenes = [s for s in (draft.get("video_script") or []) if isinstance(s, dict)]
    n_scenes = len(scenes)

    # Strictly cap signature cues at <= 2 per video!
    sig_move = str(persona.get("signature_move") or "").strip().lower()
    sig_max = min(MAX_SIGNATURE_CUES_PER_VIDEO, int(((persona.get("signature_cue") or {}).get("max_per_video")) or 2))
    cue_indices: set[int] = set()
    if n_scenes >= 1 and sig_max >= 1:
        if sig_move == "folio_open_and_law_seal":
            cue_indices.add(1)  # Folio open at 0:00
            if n_scenes >= 2 and sig_max >= 2:
                cue_indices.add(n_scenes)  # Brass/wax law seal on final Law
        else:
            proof_idx = max(2, (n_scenes + 1) // 2) if n_scenes >= 3 else 1
            cue_indices.add(proof_idx)
            if n_scenes >= 4 and sig_max >= 2:
                cue_indices.add(n_scenes)

    durs = list(scene_durations or [])
    motion_scenes = [
        build_scene_motion_spec(
            sc,
            idx,
            duration_sec=durs[idx - 1] if idx - 1 < len(durs) else (22.0 if is_book else 8.0),
            niche_id=niche_id,
            is_book=is_book,
            total_scenes=n_scenes,
            signature_cue_enabled=(idx in cue_indices),
        )
        for idx, sc in enumerate(scenes, start=1)
    ]

    ending_cfg = persona.get("ending_protocol")
    ending_mode = (
        ending_cfg.get("book_chapter" if is_book else "reel")
        if isinstance(ending_cfg, dict)
        else str(ending_cfg or "law_plus_either_or_loop")
    )

    interruption_active = should_include_viewer_interruption(
        niche_id,
        str(draft.get("news_id") or (draft.get("editorial") or {}).get("headline") or ""),
        force=force_viewer_interruption,
    )
    interruption_spec = (
        {
            "active": True,
            "label": "VIEWER?",
            "duration_sec": 1.5,
            "audio_filter": "highpass=f=380,lowpass=f=2800,volume=0.92",
            "same_speaker": True,
        }
        if interruption_active
        else {"active": False}
    )

    chrome = (
        {
            "top_left": str(draft.get("book_author") or "ARCHIVE").strip().upper()[:40],
            "top_right": f"{str(draft.get('book_title') or 'HIDDEN LIBRARY').strip().upper()[:38]} · CH. {int(draft.get('chapter_number') or 1):02d}",
            "bottom_center": "@INTEGRATE.AIS",
            "duration_badge_clearance_px": {"width": 330, "height": 165},
        }
        if is_book
        else {
            "top_left": str(((persona.get("visual_world") or {}).get("header_tag")) or "CASE FILE").upper(),
            "top_right": "@INTEGRATE.AIS",
            "safe_box_px": {"x0": 65, "x1": 888, "y0": 260, "y1": 1248},
        }
    )

    return {
        "engine": "hyperframes_v7.0.1",
        "fallback_engine": "html_compositor_playwright_gsap",
        "cli_available": is_hyperframes_cli_available(),
        "faceless": True,
        "presence_mode": "hybrid",
        "niche": niche_id,
        "persona_name": str(persona.get("persona_name") or ""),
        "narrative_mode": str(persona.get("narrative_mode") or ""),
        "signature_move": sig_move,
        "signature_cues_count": sum(1 for sc in motion_scenes if sc.get("signature_cue")),
        "max_signature_cues": MAX_SIGNATURE_CUES_PER_VIDEO,
        "ending_protocol": ending_mode,
        "viewer_interruption": interruption_spec,
        "avatar_style": str(((persona.get("character_profile") or {}).get("avatar_style")) or "faceless_silhouette"),
        "aspect": "16:9" if is_landscape else "9:16",
        "width": width,
        "height": height,
        "fps": DEFAULT_FPS,
        "palette": palette,
        "chrome": chrome,
        "cover_spec": dict(draft.get("cover_spec") or {}),
        "postfx_vf": build_postfx_filter_chain(width, height),
        "audio_mix_filter": build_audio_mix_filter(target_lufs=TARGET_LUFS),
        "ken_burns_range": list(KEN_BURNS_RANGE),
        "scenes": motion_scenes,
    }


def render_with_hyperframes(
    composition_dir: Path,
    output_mp4: Path,
    spec: dict[str, Any],
    *,
    timeout: int = 420,
) -> dict[str, Any]:
    """Invoke HyperFrames CLI inside GitHub Actions; gracefully reports fallback when unavailable."""
    if not is_hyperframes_cli_available():
        return {"ok": False, "engine": "html_compositor_fallback", "reason": "hyperframes_cli_unavailable"}
    manifest_path = composition_dir / "hyperframes.spec.json"
    composition_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    cmd = build_hyperframes_render_cmd(
        composition_dir,
        output_mp4,
        width=int(spec.get("width") or 1080),
        height=int(spec.get("height") or 1920),
        fps=int(spec.get("fps") or DEFAULT_FPS),
    )
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
    try:
        proc = subprocess.run(cmd, env=env, text=True, capture_output=True, timeout=timeout, check=False)
        if proc.returncode == 0 and output_mp4.exists() and output_mp4.stat().st_size > 0:
            return {"ok": True, "engine": "hyperframes", "output": str(output_mp4)}
        return {
            "ok": False,
            "engine": "html_compositor_fallback",
            "reason": f"exit_{proc.returncode}: {(proc.stderr or proc.stdout or '')[:220]}",
        }
    except Exception as exc:
        return {"ok": False, "engine": "html_compositor_fallback", "reason": str(exc)[:220]}
