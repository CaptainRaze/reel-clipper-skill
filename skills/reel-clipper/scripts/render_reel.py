#!/usr/bin/env python3
"""Render smooth, zero-lag 9:16 vertical Reels/Shorts with first-3s hooks and real-time captions."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# Allow importing sibling generate_ass.py cleanly.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_ass import build_ass_and_srt  # noqa: E402

TARGET_W = 1080
TARGET_H = 1920
TARGET_FPS = 30

# Safe-zone constants (1080x1920) matched to the Reels/Shorts safe-zone blueprint:
SAFE_CENTER_X = 480          # Horizontal center of safe zone (x: 95..865, clears right buttons x>=865)
SAFE_EYELINE_RATIO = 0.385   # Speaker eyes land at ~38.5% down (~740px on 1920h)
BLUR_PAD_FG_Y = 530          # Top Y for foreground 16:9 frame (puts eyes at ~740px, hook above, captions below)
DEFAULT_MARGIN_V = 665       # Captions zone: bottom at y=1255 (~y 1125-1275 sweet spot)
IMAGE_ZONE_BOTTOM_Y = 1295   # Images zone below captions: y 1295..1610 (clears bottom danger zone y>=1630)
IMAGE_ZONE_BOTTOM_H = 310
IMAGE_ZONE_TOP_Y = 320       # Alternate images zone under top hook: y 320..560
IMAGE_ZONE_TOP_H = 240
IMAGE_ZONE_MAX_W = 680

# Gaming PiP ("gaming-pip") constants: big crystal-clear gameplay + compact top-left rectangular facecam.
GAMING_PIP_X = 40
GAMING_PIP_Y = 264
GAMING_PIP_W = 316
GAMING_PIP_H = 210
GAMING_PIP_BORDER = 4
GAMING_GAMEPLAY_Y = 500
GAMING_MARGIN_V = 510        # Captions sit cleanly below gameplay at y~1305..1410 (clear of YT/IG bottom UI)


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


def _probe_hw_encoder(encoder: str) -> bool:
    """Run a tiny 0.1s test encode to confirm a hardware H.264 encoder truly works on this host."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=256x256:r=30:d=0.1",
                "-c:v",
                encoder,
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _choose_video_encoder(preference: str, preset: str, crf: int) -> tuple[str, list[str]]:
    """Select the fastest reliable H.264 encoder with smooth hardware-friendly output flags."""
    common = [
        "-pix_fmt",
        "yuv420p",
        "-g",
        str(TARGET_FPS * 2),
    ]
    candidates = (
        ["h264_nvenc", "h264_videotoolbox", "h264_qsv", "h264_amf"]
        if preference == "auto"
        else []
    )

    if preference not in ("auto", "cpu"):
        candidates = [preference]

    for enc in candidates:
        if _probe_hw_encoder(enc):
            if enc == "h264_nvenc":
                return enc, ["-c:v", enc, "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-profile:v", "high", *common]
            if enc == "h264_videotoolbox":
                return enc, ["-c:v", enc, "-q:v", "65", "-profile:v", "high", *common]
            if enc == "h264_qsv":
                return enc, ["-c:v", enc, "-global_quality", str(crf), "-preset", "veryfast", "-profile:v", "high", *common]
            if enc == "h264_amf":
                return enc, ["-c:v", enc, "-quality", "speed", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf), *common]

    # Universal ultra-compatible software fallback: fast encode + zero-lag playback.
    return "libx264", [
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-keyint_min",
        str(TARGET_FPS),
        "-sc_threshold",
        "0",
        "-bf",
        "2",
        *common,
    ]


def _detect_face_focus(video_path: Path, start: float, end: float, src_w: int, src_h: int) -> tuple[int | None, int | None]:
    """Quickly sample up to 7 frames in [start, end] at 320px width for median speaker (x, eye_y)."""
    if importlib.util.find_spec("cv2") is None:
        return None, None
    try:
        import cv2  # type: ignore

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None, None
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)

        duration = max(0.5, end - start)
        sample_count = min(7, max(3, int(duration / 6.0) + 2))
        step = duration / sample_count
        xs: list[float] = []
        eye_ys: list[float] = []

        for i in range(sample_count):
            ts = start + (i + 0.5) * step
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(ts * fps))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            scale = 320.0 / max(frame.shape[1], 1)
            small = cv2.resize(frame, (320, max(1, int(frame.shape[0] * scale))))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=4, minSize=(22, 22))
            if len(faces) == 0:
                continue
            largest = max(faces, key=lambda f: f[2] * f[3])
            fx, fy, fw, fh = largest
            xs.append((fx + fw / 2.0) / scale)
            # Eyes sit roughly 38% down from top of frontal face bounding box.
            eye_ys.append((fy + fh * 0.38) / scale)

        cap.release()
        if not xs:
            return None, None
        xs.sort()
        eye_ys.sort()
        mid = len(xs) // 2
        return (
            int(max(0, min(src_w, round(xs[mid])))),
            int(max(0, min(src_h, round(eye_ys[mid])))),
        )
    except Exception:
        return None, None


def _detect_corner_facecam(
    video_path: Path,
    start: float,
    end: float,
    src_w: int,
    src_h: int,
) -> tuple[tuple[int, int, int, int] | None, tuple[int, int, int, int] | None]:
    """Auto-detect a small corner facecam box (x, y, w, h) and matching gameplay crop (no duplicate facecam)."""
    if importlib.util.find_spec("cv2") is None:
        return None, None
    try:
        import cv2  # type: ignore

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None, None
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)

        duration = max(0.5, end - start)
        sample_count = min(7, max(3, int(duration / 6.0) + 2))
        step = duration / sample_count
        corner_hits: list[tuple[float, float, float, float]] = []

        for i in range(sample_count):
            ts = start + (i + 0.5) * step
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(ts * fps))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            scale = 480.0 / max(frame.shape[1], 1)
            small = cv2.resize(frame, (480, max(1, int(frame.shape[0] * scale))))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.18, minNeighbors=4, minSize=(18, 18))
            for (fx, fy, fw, fh) in faces:
                cx = (fx + fw / 2.0) / scale
                cy = (fy + fh / 2.0) / scale
                # Accept faces sitting in left/right edge corner quadrants (typical streamer overlays).
                in_side = cx > src_w * 0.65 or cx < src_w * 0.35
                in_vert = cy < src_h * 0.45 or cy > src_h * 0.58
                if in_side and in_vert:
                    corner_hits.append((cx, cy, fw / scale, fh / scale))

        cap.release()
        if not corner_hits:
            return None, None

        corner_hits.sort(key=lambda item: item[0])
        mid = len(corner_hits) // 2
        cx, cy, fw, fh = corner_hits[mid]
        # Build a clean 3:2 rectangular facecam crop with comfortable headroom around detected face.
        fc_w = int(round(max(fw * 3.1, src_w * 0.19)))
        fc_w = min(fc_w, int(src_w * 0.30))
        fc_h = int(round(fc_w * (2.0 / 3.0)))
        fc_w -= fc_w % 2
        fc_h -= fc_h % 2
        fc_x = int(max(0, min(src_w - fc_w, round(cx - fc_w / 2.0))))
        fc_y = int(max(0, min(src_h - fc_h, round(cy - fc_h * 0.46))))

        # Trim the facecam column out of gameplay so the webcam isn't duplicated inside gameplay.
        if cx > src_w * 0.60:
            gp_w = max(int(src_w * 0.72), fc_x - 10)
            gp_w -= gp_w % 2
            gp_crop = (0, 0, gp_w, src_h - (src_h % 2))
        else:
            gp_x = min(int(src_w * 0.28), fc_x + fc_w + 10)
            gp_w = src_w - gp_x
            gp_w -= gp_w % 2
            gp_crop = (gp_x, 0, gp_w, src_h - (src_h % 2))
        return (fc_x, fc_y, fc_w, fc_h), gp_crop
    except Exception:
        return None, None


def _clamp_box(raw: Any, src_w: int, src_h: int) -> tuple[int, int, int, int] | None:
    if not (isinstance(raw, (list, tuple)) and len(raw) == 4):
        return None
    x, y, w, h = (int(round(float(v))) for v in raw)
    x = max(0, min(src_w - 2, x))
    y = max(0, min(src_h - 2, y))
    w = max(2, min(src_w - x, w))
    h = max(2, min(src_h - y, h))
    w -= w % 2
    h -= h % 2
    return (x, y, w, h)


def _build_gaming_pip_filter(
    src_w: int,
    src_h: int,
    fc_box: tuple[int, int, int, int] | None,
    gp_box: tuple[int, int, int, int] | None,
) -> tuple[str, int]:
    """Build crystal-clear gameplay + compact top-left rectangular facecam PiP layout.

    Returns (filter_expression_taking_[cv]_producing_[vr], gameplay_bottom_y).
    """
    gx, gy, gw, gh = gp_box if gp_box else (0, 0, src_w - (src_w % 2), src_h - (src_h % 2))
    gp_scaled_h = int(round(TARGET_W * (gh / max(gw, 1))))
    gp_scaled_h -= gp_scaled_h % 2
    # Cap gameplay height so captions + bottom YT/IG UI always have clean breathing room.
    max_gp_h = 800
    if gp_scaled_h > max_gp_h:
        gp_scaled_h = max_gp_h
        gp_fit = f"scale={TARGET_W}:{gp_scaled_h}:force_original_aspect_ratio=decrease:flags=bicubic"
    else:
        gp_fit = f"scale={TARGET_W}:{gp_scaled_h}:flags=bicubic"
    gp_bottom_y = GAMING_GAMEPLAY_Y + gp_scaled_h

    if fc_box:
        fx, fy, fw, fh = fc_box
        pad_w = GAMING_PIP_W + GAMING_PIP_BORDER * 2
        pad_h = GAMING_PIP_H + GAMING_PIP_BORDER * 2
        expr = (
            f"split=3[rawbg][rawgp][rawfc];"
            f"[rawbg]scale=270:480:force_original_aspect_ratio=increase:flags=fast_bilinear,"
            f"crop=270:480,gblur=sigma=8,eq=brightness=-0.18,"
            f"scale={TARGET_W}:{TARGET_H}:flags=fast_bilinear[gbg];"
            f"[rawgp]crop={gw}:{gh}:{gx}:{gy},{gp_fit}[ggp];"
            f"[rawfc]crop={fw}:{fh}:{fx}:{fy},"
            f"scale={GAMING_PIP_W}:{GAMING_PIP_H}:force_original_aspect_ratio=increase:flags=bicubic,"
            f"crop={GAMING_PIP_W}:{GAMING_PIP_H},"
            f"pad={pad_w}:{pad_h}:{GAMING_PIP_BORDER}:{GAMING_PIP_BORDER}:#FFE600[gfc];"
            f"[gbg][ggp]overlay=(W-w)/2:{GAMING_GAMEPLAY_Y}[gbg1];"
            f"[gbg1][gfc]overlay={GAMING_PIP_X}:{GAMING_PIP_Y},"
            f"drawbox=x=0:y={GAMING_GAMEPLAY_Y - 2}:w={TARGET_W}:h=3:color=#FFE600@0.85:t=fill,"
            f"drawbox=x=0:y={gp_bottom_y}:w={TARGET_W}:h=3:color=#FFE600@0.85:t=fill,setsar=1"
        )
        return expr, gp_bottom_y

    # No corner facecam detected: show clean full gameplay on blurred bg (never blind-zoom).
    expr = (
        f"split=2[rawbg][rawgp];"
        f"[rawbg]scale=270:480:force_original_aspect_ratio=increase:flags=fast_bilinear,"
        f"crop=270:480,gblur=sigma=8,eq=brightness=-0.18,"
        f"scale={TARGET_W}:{TARGET_H}:flags=fast_bilinear[gbg];"
        f"[rawgp]crop={gw}:{gh}:{gx}:{gy},{gp_fit}[ggp];"
        f"[gbg][ggp]overlay=(W-w)/2:{GAMING_GAMEPLAY_Y},"
        f"drawbox=x=0:y={GAMING_GAMEPLAY_Y - 2}:w={TARGET_W}:h=3:color=#FFE600@0.85:t=fill,"
        f"drawbox=x=0:y={gp_bottom_y}:w={TARGET_W}:h=3:color=#FFE600@0.85:t=fill,setsar=1"
    )
    return expr, gp_bottom_y


def _build_reframe_filter(
    src_w: int,
    src_h: int,
    mode: str,
    focus_x: int | None,
    eye_y: int | None,
) -> str:
    if mode == "blur-pad":
        # Place 16:9 foreground so speaker eyeline hits y~740 (38.5%), leaving hook above & captions below.
        fg_h = int(round(min(TARGET_H, TARGET_W * (src_h / max(src_w, 1)))))
        fg_y = BLUR_PAD_FG_Y if fg_h <= 700 else max(290, int(round((TARGET_H - fg_h) * 0.38)))
        return (
            f"split=2[bg][fg];"
            f"[bg]scale=270:480:force_original_aspect_ratio=increase:flags=fast_bilinear,"
            f"crop=270:480,gblur=sigma=8,eq=brightness=-0.12,"
            f"scale={TARGET_W}:{TARGET_H}:flags=fast_bilinear[bgb];"
            f"[fg]scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=decrease:flags=bicubic[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:{fg_y},setsar=1"
        )

    # Calculate 9:16 crop rectangle inside source dimensions.
    target_ratio = TARGET_W / TARGET_H
    src_ratio = src_w / max(src_h, 1)
    if src_ratio > target_ratio:
        crop_h = src_h
        crop_w = int(round(crop_h * target_ratio))
        crop_w -= crop_w % 2
        if focus_x is not None and mode == "smart-crop":
            # Align speaker horizontally toward safe-zone center (slightly left of UI buttons).
            target_in_crop_x = int(round(crop_w * (SAFE_CENTER_X / TARGET_W)))
            crop_x = int(max(0, min(src_w - crop_w, focus_x - target_in_crop_x)))
        else:
            crop_x = (src_w - crop_w) // 2
        crop_y = 0
    else:
        crop_w = src_w
        crop_h = int(round(crop_w / target_ratio))
        crop_h -= crop_h % 2
        crop_x = 0
        if eye_y is not None and mode == "smart-crop":
            # Align speaker's eyeline vertically to ~38.5% down the 9:16 frame.
            target_in_crop_y = int(round(crop_h * SAFE_EYELINE_RATIO))
            crop_y = int(max(0, min(src_h - crop_h, eye_y - target_in_crop_y)))
        else:
            crop_y = (src_h - crop_h) // 2

    return f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale={TARGET_W}:{TARGET_H}:flags=bicubic,setsar=1"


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
    encoder_name: str,
    encoder_args: list[str],
) -> dict[str, Any]:
    t0 = time.monotonic()
    clip_id = str(clip.get("id") or "reel")
    slug = _slugify(str(clip.get("slug") or clip.get("title") or clip_id))
    start = max(0.0, float(clip["start"]))
    end = float(clip["end"])
    main_dur = end - start
    if main_dur <= 0.2:
        raise ValueError(f"Clip {clip_id}: end ({end}) must be greater than start ({start})")

    style_name = str(clip.get("caption_style") or default_style)
    reframe_mode = str(clip.get("reframe_mode") or default_reframe)
    hook_text = clip.get("hook_text")
    hook_teaser = clip.get("hook_teaser")
    flash = bool(clip.get("flash_transition", True))
    words = clip.get("words") or []

    focus_x = None
    eye_y = None
    facecam_box: tuple[int, int, int, int] | None = None
    gameplay_box: tuple[int, int, int, int] | None = None
    is_gaming_pip = reframe_mode == "gaming-pip"

    if is_gaming_pip:
        facecam_box = _clamp_box(clip.get("facecam_crop"), src_w, src_h)
        gameplay_box = _clamp_box(clip.get("gameplay_crop"), src_w, src_h)
        if facecam_box is None:
            auto_fc, auto_gp = _detect_corner_facecam(source_video, start, end, src_w, src_h)
            facecam_box = auto_fc
            if gameplay_box is None:
                gameplay_box = auto_gp
        reframe_expr, gp_bottom_y = _build_gaming_pip_filter(src_w, src_h, facecam_box, gameplay_box)
        default_cap_margin_v = max(GAMING_MARGIN_V, TARGET_H - gp_bottom_y - 118)
        ass_layout = "gaming-pip"
    else:
        if reframe_mode == "smart-crop":
            focus_x, eye_y = _detect_face_focus(source_video, start, end, src_w, src_h)
        reframe_expr = _build_reframe_filter(src_w, src_h, reframe_mode, focus_x, eye_y)
        default_cap_margin_v = DEFAULT_MARGIN_V
        ass_layout = "standard"

    # Generate real-time ASS + SRT sidecar files inside the Reels/Shorts safe zone.
    ass_path = out_dir / f"{clip_id}_{slug}.ass"
    srt_path = out_dir / f"{clip_id}_{slug}.srt"
    ass_text, srt_text = build_ass_and_srt(
        words=words,
        style_name=style_name,
        font_override=font_override,
        hook_text=hook_text,
        hook_duration=float(clip.get("hook_duration", 3.2)),
        max_words=int(clip.get("max_words", 3)),
        margin_v=int(clip.get("margin_v", default_cap_margin_v)),
        layout=ass_layout,
    )
    ass_path.write_text(ass_text, encoding="utf-8")
    srt_path.write_text(srt_text, encoding="utf-8")

    out_mp4 = out_dir / f"{clip_id}_{slug}.mp4"
    escaped_ass = _escape_ass_path(ass_path)

    # Fast input-level seeking (-ss / -t before -i) skips decoding the video from 0:00!
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-threads", "0"]
    filter_parts: list[str] = []
    next_input_idx = 0

    if hook_teaser and isinstance(hook_teaser, dict):
        h_start = max(0.0, float(hook_teaser["start"]))
        h_end = float(hook_teaser["end"])
        h_dur = max(0.2, h_end - h_start)
        cmd += [
            "-ss", f"{h_start:.3f}", "-t", f"{h_dur:.3f}", "-i", str(source_video),
            "-ss", f"{start:.3f}", "-t", f"{main_dur:.3f}", "-i", str(source_video),
        ]
        next_input_idx = 2
        flash_out = f",fade=t=out:st={max(0.0, h_dur - 0.10):.3f}:d=0.10:color=white" if flash else ""
        flash_in = ",fade=t=in:st=0:d=0.10:color=white" if flash else ""
        filter_parts.append(
            f"[0:v]fps={TARGET_FPS},setpts=PTS-STARTPTS,settb=AVTB,setsar=1{flash_out}[hv]"
        )
        filter_parts.append(
            f"[1:v]fps={TARGET_FPS},setpts=PTS-STARTPTS,settb=AVTB,setsar=1{flash_in}[mv]"
        )
        if has_audio:
            filter_parts.append("[0:a]aresample=48000:async=1:first_pts=0,asetpts=PTS-STARTPTS[ha]")
            filter_parts.append("[1:a]aresample=48000:async=1:first_pts=0,asetpts=PTS-STARTPTS[ma]")
            filter_parts.append("[hv][ha][mv][ma]concat=n=2:v=1:a=1[cv][ca]")
        else:
            filter_parts.append("[hv][mv]concat=n=2:v=1:a=0[cv]")
        v_in = "[cv]"
        a_in = "[ca]"
    else:
        cmd += ["-ss", f"{start:.3f}", "-t", f"{main_dur:.3f}", "-i", str(source_video)]
        next_input_idx = 1
        filter_parts.append(f"[0:v]fps={TARGET_FPS},setpts=PTS-STARTPTS,setsar=1[cv]")
        if has_audio:
            filter_parts.append("[0:a]aresample=48000:async=1:first_pts=0,asetpts=PTS-STARTPTS[ca]")
        v_in = "[cv]"
        a_in = "[ca]"

    filter_parts.append(f"{v_in}{reframe_expr}[vr]")

    # Optional B-roll / image card placed inside the safe Images zone (bottom y=1295..1610 or top y=320..560).
    overlay_cfg = clip.get("overlay_image")
    v_before_ass = "[vr]"
    if isinstance(overlay_cfg, dict) and overlay_cfg.get("path"):
        img_path = Path(str(overlay_cfg["path"])).expanduser()
        if not img_path.is_absolute():
            img_path = (out_dir.parent / img_path).resolve()
        if img_path.is_file():
            img_idx = next_input_idx
            cmd += ["-i", str(img_path)]
            img_pos = str(overlay_cfg.get("position") or "bottom").lower()
            img_start = max(0.0, float(overlay_cfg.get("start", 0.0)))
            img_end = float(overlay_cfg.get("end", 9999.0))
            box_h = IMAGE_ZONE_TOP_H if img_pos == "top" else IMAGE_ZONE_BOTTOM_H
            box_y = IMAGE_ZONE_TOP_Y if img_pos == "top" else IMAGE_ZONE_BOTTOM_Y
            filter_parts.append(
                f"[{img_idx}:v]scale={IMAGE_ZONE_MAX_W}:{box_h}:force_original_aspect_ratio=decrease[ovimg]"
            )
            filter_parts.append(
                f"[vr][ovimg]overlay=x={SAFE_CENTER_X}-w/2:y={box_y}+({box_h}-h)/2:"
                f"enable='between(t,{img_start:.3f},{img_end:.3f})'[vov]"
            )
            v_before_ass = "[vov]"

    filter_parts.append(f"{v_before_ass}ass='{escaped_ass}',format=yuv420p[vout]")

    if has_audio:
        # Fast, zero-buffer dynamics polish (replaces slow buffering loudnorm filter).
        filter_parts.append(
            f"{a_in}acompressor=threshold=-18dB:ratio=3:attack=5:release=50:makeup=2,"
            f"alimiter=limit=0.92:attack=5:release=50[aout]"
        )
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
            "-ac",
            "2",
            "-ar",
            "48000",
            "-shortest",
        ]
    else:
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", "[vout]"]

    cmd += [
        *encoder_args,
        "-r",
        str(TARGET_FPS),
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed for {clip_id}:\n{proc.stderr.strip()}")

    out_probe = _ffprobe_stream(out_mp4)
    out_w, out_h, out_dur, out_has_audio = _video_dimensions(out_probe)
    render_secs = round(time.monotonic() - t0, 2)
    return {
        "id": clip_id,
        "title": clip.get("title") or slug,
        "video": str(out_mp4),
        "ass": str(ass_path),
        "srt": str(srt_path),
        "width": out_w,
        "height": out_h,
        "duration": round(out_dur, 2),
        "render_seconds": render_secs,
        "encoder": encoder_name,
        "has_audio": out_has_audio,
        "file_size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "viral_score": clip.get("viral_score"),
        "hook_strategy": clip.get("hook_strategy"),
        "hook_text": hook_text,
        "reframe_mode": reframe_mode,
        "face_focus_x": focus_x,
        "face_eye_y": eye_y,
        "facecam_crop": list(facecam_box) if facecam_box else None,
        "gameplay_crop": list(gameplay_box) if gameplay_box else None,
        "social_caption": clip.get("social_caption", ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render smooth 9:16 vertical reels from a clip plan JSON.")
    parser.add_argument("--plan", required=True, help="Path to clip_plan.json.")
    parser.add_argument("--input", default=None, help="Override source_video path from plan JSON.")
    parser.add_argument("--out", required=True, help="Directory to save rendered 9:16 reels.")
    parser.add_argument("--font", default=None, help="Override caption font family.")
    parser.add_argument(
        "--encoder",
        default="auto",
        choices=("auto", "cpu", "libx264", "h264_nvenc", "h264_videotoolbox", "h264_qsv", "h264_amf"),
        help="Video encoder selection (default: auto-detect GPU encoder with libx264 fallback).",
    )
    parser.add_argument(
        "--preset",
        default="veryfast",
        choices=("ultrafast", "superfast", "veryfast", "faster", "fast", "medium"),
        help="x264 speed preset when using CPU encoding (default: veryfast).",
    )
    parser.add_argument("--crf", type=int, default=21, help="Quality target (lower = better, default: 21).")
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

    encoder_name, encoder_args = _choose_video_encoder(args.encoder, args.preset, args.crf)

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
                encoder_name=encoder_name,
                encoder_args=encoder_args,
            )
        )

    summary = {
        "ok": True,
        "source_video": str(source_video),
        "caption_language": plan.get("caption_language", "auto"),
        "encoder": encoder_name,
        "reels_count": len(results),
        "reels": results,
    }
    summary_path = out_dir / "reels_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
