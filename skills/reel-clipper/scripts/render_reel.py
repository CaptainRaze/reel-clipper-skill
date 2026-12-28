#!/usr/bin/env python3
"""Render 9:16 vertical Reels/Shorts with first-3s hook teaser, smart crop, and burned-in captions."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# Allow importing sibling generate_ass.py cleanly.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_ass import build_ass_and_srt  # noqa: E402

TARGET_W = 1080
TARGET_H = 1920


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "reel"


def _ffprobe_stream(path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _video_dimensions(probe: dict[str, Any]) -> tuple[int, int, float, bool]:
    streams = probe.get("streams", [])
    fmt = probe.get("format", {})
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return (
        int(v.get("width") or 1920),
        int(v.get("height") or 1080),
        float(fmt.get("duration") or v.get("duration") or 0.0),
        a is not None,
    )


def _escape_ass_path(path: Path) -> str:
    """Escape a filesystem path for FFmpeg libass filter (handles Windows drive colons & spaces)."""
    posix = path.resolve().as_posix()
    posix = posix.replace("\\", "/")
    posix = posix.replace(":", r"\:")
    posix = posix.replace("'", r"\'")
    posix = posix.replace(",", r"\,")
    return posix


def _detect_face_center_x(video_path: Path, start: float, end: float, src_w: int) -> int | None:
    """Sample frames in [start, end] and return median speaker face X center, or None."""
    if importlib.util.find_spec("cv2") is None:
        return None
    try:
        import cv2  # type: ignore

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)

        duration = max(0.5, end - start)
        sample_count = min(20, max(5, int(duration * 1.0)))
        step = duration / sample_count
        centers: list[float] = []

        for i in range(sample_count):
            ts = start + i * step
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(ts * fps))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            scale = 640.0 / max(frame.shape[1], 1)
            small = cv2.resize(frame, (640, max(1, int(frame.shape[0] * scale))))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(36, 36))
            if len(faces) == 0:
                continue
            largest = max(faces, key=lambda f: f[2] * f[3])
            fx, _, fw, _ = largest
            centers.append((fx + fw / 2.0) / scale)

        cap.release()
        if not centers:
            return None
        centers.sort()
        median_x = centers[len(centers) // 2]
        return int(max(0, min(src_w, round(median_x))))
    except Exception:
        return None


def _build_reframe_filter(
    src_w: int,
    src_h: int,
    mode: str,
    focus_x: int | None,
) -> str:
    if mode == "blur-pad":
        return (
            f"split=2[bg][fg];"
            f"[bg]scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_W}:{TARGET_H},boxblur=24:4,eq=brightness=-0.12[bgb];"
            f"[fg]scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )

    # Calculate 9:16 crop rectangle inside source dimensions.
    target_ratio = TARGET_W / TARGET_H
    src_ratio = src_w / max(src_h, 1)
    if src_ratio > target_ratio:
        crop_h = src_h
        crop_w = int(round(crop_h * target_ratio))
        crop_w -= crop_w % 2
        if focus_x is not None and mode == "smart-crop":
            crop_x = int(max(0, min(src_w - crop_w, focus_x - crop_w // 2)))
        else:
            crop_x = (src_w - crop_w) // 2
        crop_y = 0
    else:
        crop_w = src_w
        crop_h = int(round(crop_w / target_ratio))
        crop_h -= crop_h % 2
        crop_x = 0
        crop_y = (src_h - crop_h) // 2

    return f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale={TARGET_W}:{TARGET_H}:flags=lanczos,setsar=1"


def _render_single_reel(
    source_video: Path,
    src_w: int,
    src_h: int,
    has_audio: bool,
    clip: dict[str, Any],
    out_dir: Path,
    default_style: str,
    default_reframe: str,
    font_override: str | None,
) -> dict[str, Any]:
    clip_id = str(clip.get("id") or "reel")
    slug = _slugify(str(clip.get("slug") or clip.get("title") or clip_id))
    start = float(clip["start"])
    end = float(clip["end"])
    if end <= start:
        raise ValueError(f"Clip {clip_id}: end ({end}) must be greater than start ({start})")

    style_name = str(clip.get("caption_style") or default_style)
    reframe_mode = str(clip.get("reframe_mode") or default_reframe)
    hook_text = clip.get("hook_text")
    hook_teaser = clip.get("hook_teaser")
    flash = bool(clip.get("flash_transition", True))
    words = clip.get("words") or []

    focus_x = None
    if reframe_mode == "smart-crop":
        focus_x = _detect_face_center_x(source_video, start, end, src_w)

    # Generate real-time ASS + SRT sidecar files.
    ass_path = out_dir / f"{clip_id}_{slug}.ass"
    srt_path = out_dir / f"{clip_id}_{slug}.srt"
    ass_text, srt_text = build_ass_and_srt(
        words=words,
        style_name=style_name,
        font_override=font_override,
        hook_text=hook_text,
        hook_duration=float(clip.get("hook_duration", 3.2)),
        max_words=int(clip.get("max_words", 4)),
        margin_v=int(clip.get("margin_v", 480)),
    )
    ass_path.write_text(ass_text, encoding="utf-8")
    srt_path.write_text(srt_text, encoding="utf-8")

    out_mp4 = out_dir / f"{clip_id}_{slug}.mp4"
    escaped_ass = _escape_ass_path(ass_path)
    reframe_expr = _build_reframe_filter(src_w, src_h, reframe_mode, focus_x)

    filter_parts: list[str] = []
    if hook_teaser and isinstance(hook_teaser, dict):
        h_start = float(hook_teaser["start"])
        h_end = float(hook_teaser["end"])
        h_dur = max(0.2, h_end - h_start)
        flash_expr = f",fade=t=out:st={max(0.0, h_dur - 0.10):.3f}:d=0.10:color=white" if flash else ""
        fade_in_main = ",fade=t=in:st=0:d=0.10:color=white" if flash else ""
        filter_parts.append(
            f"[0:v]trim=start={h_start:.3f}:end={h_end:.3f},setpts=PTS-STARTPTS{flash_expr}[hv]"
        )
        filter_parts.append(
            f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS{fade_in_main}[mv]"
        )
        if has_audio:
            filter_parts.append(
                f"[0:a]atrim=start={h_start:.3f}:end={h_end:.3f},asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0[ha]"
            )
            filter_parts.append(
                f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0[ma]"
            )
            filter_parts.append("[hv][ha][mv][ma]concat=n=2:v=1:a=1[cv][ca]")
        else:
            filter_parts.append("[hv][mv]concat=n=2:v=1:a=0[cv]")
        v_in = "[cv]"
        a_in = "[ca]"
    else:
        filter_parts.append(f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[cv]")
        if has_audio:
            filter_parts.append(f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[ca]")
        v_in = "[cv]"
        a_in = "[ca]"

    filter_parts.append(f"{v_in}{reframe_expr}[vr]")

    filter_parts.append(f"[vr]ass='{escaped_ass}',format=yuv420p[vout]")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source_video)]
    if has_audio:
        filter_parts.append(f"{a_in}aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        cmd += [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
        ]
    else:
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", "[vout]"]

    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-r",
        "30",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed for {clip_id}:\n{proc.stderr.strip()}")

    out_probe = _ffprobe_stream(out_mp4)
    out_w, out_h, out_dur, out_has_audio = _video_dimensions(out_probe)
    return {
        "id": clip_id,
        "title": clip.get("title") or slug,
        "video": str(out_mp4),
        "ass": str(ass_path),
        "srt": str(srt_path),
        "width": out_w,
        "height": out_h,
        "duration": round(out_dur, 2),
        "has_audio": out_has_audio,
        "file_size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "viral_score": clip.get("viral_score"),
        "hook_strategy": clip.get("hook_strategy"),
        "hook_text": hook_text,
        "reframe_mode": reframe_mode,
        "face_focus_x": focus_x,
        "social_caption": clip.get("social_caption", ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render 9:16 vertical reels from a clip plan JSON.")
    parser.add_argument("--plan", required=True, help="Path to clip_plan.json.")
    parser.add_argument("--input", default=None, help="Override source_video path from plan JSON.")
    parser.add_argument("--out", required=True, help="Directory to save rendered 9:16 reels.")
    parser.add_argument("--font", default=None, help="Override caption font family.")
    args = parser.parse_args()

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print(json.dumps({"error": "ffmpeg and ffprobe are required on PATH."}), file=sys.stderr)
        return 1

    plan_path = Path(args.plan).expanduser().resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    source_raw = args.input or plan.get("source_video")
    if not source_raw:
        print(json.dumps({"error": "No source video specified via --input or plan JSON."}), file=sys.stderr)
        return 1

    source_video = Path(source_raw).expanduser()
    if not source_video.is_absolute():
        source_video = (plan_path.parent / source_video).resolve()
    if not source_video.is_file():
        print(json.dumps({"error": f"Source video not found: {source_video}"}), file=sys.stderr)
        return 1

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    probe = _ffprobe_stream(source_video)
    src_w, src_h, _, has_audio = _video_dimensions(probe)
    default_style = str(plan.get("caption_style") or "hormozi")
    default_reframe = str(plan.get("reframe_mode") or "smart-crop")
    clips = plan.get("clips") or []
    if not clips:
        print(json.dumps({"error": "No clips defined in plan JSON."}), file=sys.stderr)
        return 1

    results: list[dict[str, Any]] = []
    for clip in clips:
        results.append(
            _render_single_reel(
                source_video=source_video,
                src_w=src_w,
                src_h=src_h,
                has_audio=has_audio,
                clip=clip,
                out_dir=out_dir,
                default_style=default_style,
                default_reframe=default_reframe,
                font_override=args.font,
            )
        )

    summary = {
        "ok": True,
        "source_video": str(source_video),
        "caption_language": plan.get("caption_language", "auto"),
        "reels_count": len(results),
        "reels": results,
    }
    summary_path = out_dir / "reels_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
