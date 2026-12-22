#!/usr/bin/env python3
"""Render an approved five-scene draft into a 1080p editorial video."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from PIL import Image, ImageDraw, ImageFont


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=check, text=True, capture_output=True)


def find_font(bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "assets/fonts/Inter-Bold.ttf" if bold else "assets/fonts/Inter-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, 24)
    return ImageFont.load_default()


def resized_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "assets/fonts/Inter-Bold.ttf" if bold else "assets/fonts/Inter-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return find_font(bold)


def dimensions(fmt: str) -> tuple[int, int]:
    return (1920, 1080) if fmt == "landscape_1080p" else (1080, 1920)


def coverr_background(query: str, destination: Path, vertical: bool) -> bool:
    api_key = os.getenv("COVERR_API_KEY", "").strip()
    if not api_key:
        print("Coverr is not configured; using the dark background fallback.")
        return False

    params = {"query": query[:160], "page_size": 5, "urls": "true", "filter": "is_premium:false"}
    if vertical:
        params["filter"] += ",is_vertical:true"
    try:
        response = requests.get(
            "https://api.coverr.co/videos",
            params=params,
            headers={"x-api-key": api_key},
            timeout=30,
        )
        response.raise_for_status()
        hits = response.json().get("hits", [])
        if not hits and vertical:
            params["filter"] = "is_premium:false"
            response = requests.get(
                "https://api.coverr.co/videos",
                params=params,
                headers={"x-api-key": api_key},
                timeout=30,
            )
            response.raise_for_status()
            hits = response.json().get("hits", [])
        for video in hits:
            url = (video.get("urls") or {}).get("mp4_download") or (video.get("urls") or {}).get("mp4")
            if not url:
                continue
            with requests.get(url, stream=True, timeout=90) as download:
                download.raise_for_status()
                with destination.open("wb") as output:
                    for chunk in download.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            output.write(chunk)
            if destination.stat().st_size > 100_000:
                print(f"Using Coverr clip: {video.get('title', 'stock video')}")
                return True
    except requests.RequestException as exc:
        print(f"Coverr lookup failed; using the dark background fallback ({exc.__class__.__name__}).")
    return False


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


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[int, int],
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    max_width: int,
    line_gap: int,
    max_lines: int,
) -> int:
    x, y = xy
    lines = wrap_lines(draw, text, font, max_width)[:max_lines]
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap if hasattr(font, "size") else 30 + line_gap
    return y


def source_card(scene: dict[str, Any]) -> dict[str, str] | None:
    card = scene.get("article_cutout") or {}
    if not card.get("show"):
        return None
    url = str(card.get("url") or "")
    host = urlparse(url).netloc.replace("www.", "") if url else ""
    return {
        "publisher": str(card.get("publisher") or host or "Source"),
        "headline": str(card.get("headline") or ""),
        "date": str(card.get("date") or "Date not provided"),
        "excerpt": str(card.get("highlight_quote") or "Source excerpt not provided"),
        "url": host or url,
    }


def make_overlay(scene: dict[str, Any], size: tuple[int, int], path: Path, coverr_used: bool) -> None:
    width, height = size
    image = Image.new("RGBA", size, (0, 0, 0, 115))
    draw = ImageDraw.Draw(image, "RGBA")
    margin = int(width * 0.075)
    gold = (212, 175, 55, 255)
    white = (250, 250, 250, 255)
    muted = (205, 205, 205, 255)

    label_font = resized_font(max(25, int(width * 0.019)), True)
    title_font = resized_font(max(47, int(width * 0.047)), True)
    body_font = resized_font(max(29, int(width * 0.026)), False)
    small_font = resized_font(max(19, int(width * 0.016)), False)

    draw.text((margin, int(height * 0.075)), "FIELD NOTES  /  VIDEO INTELLIGENCE", font=label_font, fill=gold)
    headline = str(scene.get("on_screen_text") or "")
    y = draw_wrapped(draw, headline, (margin, int(height * 0.19)), title_font, white, width - 2 * margin, 8, 3)

    spoken = str(scene.get("spoken_text") or "")
    y = max(y + int(height * 0.025), int(height * 0.42))
    y = draw_wrapped(draw, spoken, (margin, y), body_font, white, width - 2 * margin, 8, 5)

    card = source_card(scene)
    if card:
        card_top = min(max(y + int(height * 0.035), int(height * 0.64)), int(height * 0.71))
        card_height = int(height * (0.19 if width > height else 0.18))
        card_left = margin
        card_right = width - margin
        draw.rounded_rectangle(
            (card_left, card_top, card_right, min(height - int(height * 0.12), card_top + card_height)),
            radius=max(18, int(width * 0.018)),
            fill=(9, 10, 12, 225),
            outline=(212, 175, 55, 220),
            width=max(2, int(width * 0.002)),
        )
        card_x = card_left + int(width * 0.025)
        card_y = card_top + int(height * 0.022)
        draw_wrapped(draw, f"SOURCE  /  {card['publisher']}  /  {card['date']}", (card_x, card_y), label_font, gold, card_right - card_x - int(width * 0.025), 5, 1)
        card_y += int(height * 0.045)
        card_y = draw_wrapped(draw, card["headline"], (card_x, card_y), small_font, white, card_right - card_x - int(width * 0.025), 5, 2)
        card_y += int(height * 0.008)
        draw_wrapped(draw, card["excerpt"], (card_x, card_y), small_font, muted, card_right - card_x - int(width * 0.025), 4, 2)
        if card["url"]:
            draw.text((card_x, min(height - int(height * 0.12), card_top + card_height - int(height * 0.035))), card["url"][:100], font=small_font, fill=muted)

    draw.text(
        (margin, height - int(height * 0.075)),
        ("FOOTAGE VIA COVERR.CO" if coverr_used else "DARK BACKGROUND FALLBACK") + "  |  HUMAN REVIEW REQUIRED",
        font=small_font,
        fill=muted,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


async def make_voice(text: str, voice: str, destination: Path) -> None:
    import edge_tts

    voices = list(dict.fromkeys([
        voice,
        "en-IN-PrabhatNeural",
        "en-US-AndrewMultilingualNeural",
        "en-US-ChristopherNeural",
    ]))
    for candidate in voices:
        for attempt in range(2):
            try:
                communicate = edge_tts.Communicate(text=text, voice=candidate, rate="+2%", pitch="-1Hz")
                await communicate.save(str(destination))
                return
            except Exception as exc:  # the speech endpoint can close transiently
                if attempt == 0:
                    await asyncio.sleep(1.5)
    raise RuntimeError("Speech generation failed for the configured voices. Check runner network access and retry.")


def audio_duration(path: Path) -> float:
    result = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return max(4.0, float(result.stdout.strip()))


def render_scene(background: Path | None, overlay: Path, voice: Path, destination: Path, size: tuple[int, int], duration: float) -> None:
    width, height = size
    if background:
        inputs = ["-stream_loop", "-1", "-i", str(background)]
        background_input = "[0:v]"
        overlay_index = 1
        audio_index = 2
    else:
        inputs = ["-f", "lavfi", "-i", f"color=c=#080909:s={width}x{height}:r=30"]
        background_input = "[0:v]"
        overlay_index = 1
        audio_index = 2
    inputs.extend(["-loop", "1", "-i", str(overlay), "-i", str(voice)])
    filter_complex = (
        f"{background_input}scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},eq=brightness=-0.16:saturation=0.78[bg];"
        f"[{overlay_index}:v]format=rgba[ov];[bg][ov]overlay=0:0:format=auto[v]"
    )
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", f"{audio_index}:a:0",
        "-t", f"{duration:.2f}", "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(destination),
    ])


def concatenate_scenes(scenes: list[Path], output: Path) -> None:
    list_file = output.with_suffix(".concat.txt")
    list_file.write_text("\n".join(f"file '{path.resolve().as_posix()}'" for path in scenes), encoding="utf-8")
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-b:v", "2200k", "-maxrate", "2600k", "-bufsize", "4400k",
        "-movflags", "+faststart", str(output),
    ])


def upload_telegram(video: Path, draft: dict[str, Any], coverr_used: bool) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram delivery skipped. Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as GitHub repository secrets.")
        return False
    caption = str((draft.get("editorial") or {}).get("headline") or "Your reviewed video is ready.")
    if coverr_used:
        caption = f"{caption[:650]}\nFootage via Coverr.co: https://coverr.co/?utm_source=ai-video-engine"
    with video.open("rb") as handle:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data={"chat_id": chat_id, "caption": caption, "supports_streaming": "true"},
            files={"video": (video.name, handle, "video/mp4")},
            timeout=180,
        )
    if not response.ok or not response.json().get("ok"):
        raise RuntimeError(f"Telegram delivery failed ({response.status_code}). Check the configured bot and chat secret names.")
    print("Video delivered to Telegram.")
    return True


def upload_youtube(video: Path, draft: dict[str, Any], coverr_used: bool) -> str | None:
    enabled = os.getenv("YOUTUBE_UPLOAD", "false").strip().lower() == "true"
    if not enabled:
        print("YouTube upload is off. Set the YOUTUBE_UPLOAD repository variable to true after adding OAuth secrets.")
        return None
    client_id = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not all([client_id, client_secret, refresh_token]):
        print("YouTube upload skipped: one or more OAuth repository secrets are not configured.")
        return None

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    editorial = draft.get("editorial") or {}
    metadata = draft.get("social_metadata") or {}
    title = str(metadata.get("youtube_title") or editorial.get("headline") or "Video brief")[:100]
    description = str(metadata.get("caption") or editorial.get("summary") or "")
    if coverr_used:
        description = f"{description}\n\nFootage via Coverr.co (https://coverr.co/?utm_source=ai-video-engine)"
    description = description[:4800]
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": [str(tag)[:30] for tag in metadata.get("tags", [])[:20]],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": os.getenv("YOUTUBE_PRIVACY_STATUS", "unlisted").strip() or "unlisted",
            "selfDeclaredMadeForKids": False,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True),
        notifySubscribers=False,
    )
    result = request.execute()
    url = f"https://youtu.be/{result['id']}"
    print(f"YouTube upload complete: {url}")
    return url


def render(draft_path: Path, output_path: Path) -> None:
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    script = draft.get("video_script") or []
    if len(script) != 5:
        raise ValueError("The draft must contain exactly five scenes.")
    fmt = (draft.get("video_config") or {}).get("format", "reel_1080p")
    size = dimensions(fmt)
    voice = str((draft.get("video_config") or {}).get("voice_id") or "en-US-AndrewMultilingualNeural")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("FFmpeg and ffprobe are required on the runner.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="video-render-") as tmp:
        work = Path(tmp)
        background_path = work / "coverr.mp4"
        query = " ".join(str(scene.get("visual_query", "")) for scene in script[:2]).strip()
        has_background = coverr_background(query or draft.get("domain", "cinematic technology"), background_path, size[1] > size[0])
        rendered_scenes: list[Path] = []
        for index, scene in enumerate(script, start=1):
            voice_path = work / f"scene-{index}.mp3"
            overlay_path = work / f"scene-{index}.png"
            scene_path = work / f"scene-{index}.mp4"
            spoken = str(scene.get("spoken_text") or "").strip()
            if not spoken:
                raise ValueError(f"Scene {index} has no spoken text.")
            asyncio.run(make_voice(spoken, voice, voice_path))
            make_overlay(scene, size, overlay_path, coverr_used=has_background)
            duration = audio_duration(voice_path) + 0.35
            render_scene(background_path if has_background else None, overlay_path, voice_path, scene_path, size, duration)
            rendered_scenes.append(scene_path)
        concatenate_scenes(rendered_scenes, output_path)

    print(f"Rendered {output_path} ({output_path.stat().st_size:,} bytes, {size[0]}x{size[1]}).")
    try:
        youtube_url = upload_youtube(output_path, draft, has_background)
    except Exception as exc:
        print(f"YouTube upload failed ({exc.__class__.__name__}). The Telegram delivery will still be attempted.")
        youtube_url = None
    try:
        upload_telegram(output_path, draft, has_background)
    except Exception as exc:
        print(f"Telegram delivery failed ({exc.__class__.__name__}). The GitHub artifact remains available.")
    if youtube_url:
        print(f"YouTube upload complete: {youtube_url}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("draft.json"))
    parser.add_argument("--output", type=Path, default=Path("output/video.mp4"))
    args = parser.parse_args()
    render(args.input, args.output)


if __name__ == "__main__":
    main()
