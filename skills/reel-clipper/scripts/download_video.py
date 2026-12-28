#!/usr/bin/env python3
"""Download a source video (or register a local file) and extract metadata for reel clipping."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def _is_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _ffprobe_info(video_path: Path) -> dict[str, Any]:
    if not shutil.which("ffprobe"):
        return {}
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {}


def _extract_stream_summary(probe: dict[str, Any]) -> dict[str, Any]:
    streams = probe.get("streams", [])
    fmt = probe.get("format", {})
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fps = None
    r_frame_rate = video.get("r_frame_rate")
    if isinstance(r_frame_rate, str) and "/" in r_frame_rate:
        num, den = r_frame_rate.split("/", 1)
        try:
            fps = round(float(num) / float(den), 3) if float(den) else None
        except ValueError:
            fps = None
    return {
        "duration": float(fmt.get("duration") or video.get("duration") or 0.0),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": fps,
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "has_audio": bool(audio),
    }


def _yt_dlp_cmd() -> list[str]:
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    return [sys.executable, "-m", "yt_dlp"]


def _fetch_metadata_url(url: str, cookies_browser: str | None) -> dict[str, Any]:
    cmd = _yt_dlp_cmd() + ["--dump-single-json", "--no-playlist", "--no-warnings"]
    if cookies_browser:
        cmd += ["--cookies-from-browser", cookies_browser]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp metadata fetch failed:\n{proc.stderr.strip() or proc.stdout.strip()}")
    return json.loads(proc.stdout)


def _download_url(
    url: str,
    out_dir: Path,
    max_height: int,
    sub_langs: str,
    cookies_browser: str | None,
) -> tuple[Path, dict[str, Any]]:
    # Prefer <=30fps H.264 MP4 to avoid bloated 60fps/AV1 downloads that slow down decoding & rendering.
    fmt = (
        f"bestvideo[height<={max_height}][fps<=30][vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={max_height}][vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
        f"best[height<={max_height}][ext=mp4]/best[height<={max_height}]/best"
    )
    output_template = str(out_dir / "source.%(ext)s")
    cmd = _yt_dlp_cmd() + [
        "--no-playlist",
        "--no-warnings",
        "--write-info-json",
        "--merge-output-format",
        "mp4",
        "-f",
        fmt,
        "--write-subs",
        "--write-auto-subs",
        "--sub-format",
        "vtt",
        "--sub-langs",
        sub_langs,
        "-o",
        output_template,
    ]
    if cookies_browser:
        cmd += ["--cookies-from-browser", cookies_browser]
    cmd.append(url)

    proc = subprocess.run(cmd, text=True, check=False)
    if proc.returncode != 0:
        # Subtitle endpoints (e.g., YouTube auto-subs) can occasionally return HTTP 429;
        # retry video-only so the clipping pipeline can still transcribe locally with Whisper.
        retry_cmd = _yt_dlp_cmd() + [
            "--no-playlist",
            "--no-warnings",
            "--write-info-json",
            "--merge-output-format",
            "mp4",
            "-f",
            fmt,
            "-o",
            output_template,
        ]
        if cookies_browser:
            retry_cmd += ["--cookies-from-browser", cookies_browser]
        retry_cmd.append(url)
        retry_proc = subprocess.run(retry_cmd, text=True, check=False)
        if retry_proc.returncode != 0:
            raise RuntimeError(f"yt-dlp download failed with exit code {retry_proc.returncode}")

    raw_meta: dict[str, Any] = {}
    info_json = out_dir / "source.info.json"
    if info_json.is_file():
        try:
            raw_meta = json.loads(info_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw_meta = {}

    preferred = out_dir / "source.mp4"
    if preferred.exists():
        return preferred, raw_meta
    candidates = sorted(
        p for p in out_dir.glob("source.*") if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")
    )
    if not candidates:
        raise FileNotFoundError(f"No downloaded video file found in {out_dir}")
    return candidates[0], raw_meta


def _top_heatmap_peaks(raw_heatmap: Any, top_n: int = 8) -> list[dict[str, float]]:
    if not isinstance(raw_heatmap, list) or not raw_heatmap:
        return []
    cleaned: list[dict[str, float]] = []
    for item in raw_heatmap:
        if not isinstance(item, dict):
            continue
        try:
            cleaned.append(
                {
                    "start_time": round(float(item["start_time"]), 2),
                    "end_time": round(float(item["end_time"]), 2),
                    "value": round(float(item["value"]), 4),
                }
            )
        except (KeyError, TypeError, ValueError):
            continue
    cleaned.sort(key=lambda x: x["value"], reverse=True)
    return cleaned[:top_n]


def main() -> int:
    parser = argparse.ArgumentParser(description="Download a video or prepare a local file for clipping.")
    parser.add_argument("--url", required=True, help="Video URL (YouTube, Vimeo, X, etc.) or local file path.")
    parser.add_argument("--out", required=True, help="Working directory for downloaded media & metadata.")
    parser.add_argument("--max-height", type=int, default=1080, help="Max download height (default: 1080).")
    parser.add_argument(
        "--sub-langs",
        default="en.*,hi.*",
        help="Comma-separated subtitle languages to grab as fallback (default: en.*,hi.*).",
    )
    parser.add_argument(
        "--cookies-from-browser",
        default=None,
        help="Optional browser name for yt-dlp cookies (e.g., chrome, edge, firefox).",
    )
    parser.add_argument("--skip-download", action="store_true", help="Only fetch metadata (URLs).")
    args = parser.parse_args()

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    target = args.url.strip()

    if _is_url(target):
        video_path: Path | None = None
        if args.skip_download:
            raw_meta = _fetch_metadata_url(target, args.cookies_from_browser)
        else:
            # Single yt-dlp pass fetches video + subtitles + info.json (cuts startup time ~2x).
            video_path, raw_meta = _download_url(
                target, out_dir, args.max_height, args.sub_langs, args.cookies_from_browser
            )
        subtitle_files = sorted(str(p) for p in out_dir.glob("source*.vtt"))
        stream_info = _extract_stream_summary(_ffprobe_info(video_path)) if video_path else {}
        metadata = {
            "source_type": "url",
            "url": target,
            "webpage_url": raw_meta.get("webpage_url") or target,
            "title": raw_meta.get("title") or "Untitled Video",
            "uploader": raw_meta.get("uploader") or raw_meta.get("channel") or "",
            "duration": stream_info.get("duration") or float(raw_meta.get("duration") or 0.0),
            "description": (raw_meta.get("description") or "")[:4000],
            "language": raw_meta.get("language") or "unknown",
            "chapters": raw_meta.get("chapters") or [],
            "heatmap_peaks": _top_heatmap_peaks(raw_meta.get("heatmap")),
            "video_path": str(video_path) if video_path else None,
            "subtitle_files": subtitle_files,
            "stream": stream_info,
        }
    else:
        local_path = Path(target).expanduser().resolve()
        if not local_path.is_file():
            print(json.dumps({"error": f"Local file not found: {local_path}"}), file=sys.stderr)
            return 1
        dest = out_dir / f"source{local_path.suffix.lower() or '.mp4'}"
        if local_path != dest:
            shutil.copy2(local_path, dest)
        stream_info = _extract_stream_summary(_ffprobe_info(dest))
        metadata = {
            "source_type": "local",
            "url": str(local_path),
            "webpage_url": "",
            "title": local_path.stem,
            "uploader": "",
            "duration": stream_info.get("duration") or 0.0,
            "description": "",
            "language": "unknown",
            "chapters": [],
            "heatmap_peaks": [],
            "video_path": str(dest),
            "subtitle_files": [],
            "stream": stream_info,
        }

    meta_path = out_dir / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"ok": True, "metadata_path": str(meta_path), "video_path": metadata["video_path"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
