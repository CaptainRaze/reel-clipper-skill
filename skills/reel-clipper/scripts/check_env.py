#!/usr/bin/env python3
"""Check local environment readiness for the reel-clipper skill."""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Any


def _run_cmd(args: list[str], timeout: int = 10) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode == 0, output.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _check_ffmpeg_ass_filter() -> bool:
    ok, out = _run_cmd(["ffmpeg", "-hide_banner", "-filters"], timeout=10)
    if not ok:
        return False
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] in ("ass", "subtitles"):
            return True
    return False


def _check_cuda() -> bool:
    try:
        import ctranslate2  # type: ignore

        return int(ctranslate2.get_cuda_device_count()) > 0
    except Exception:
        pass
    ok, _ = _run_cmd(["nvidia-smi", "-L"], timeout=5)
    return ok


def _install_hints(system: str, missing: list[str]) -> list[str]:
    hints: list[str] = []
    if "ffmpeg" in missing or "ffprobe" in missing:
        if system == "Windows":
            hints.append("winget install Gyan.FFmpeg")
        elif system == "Darwin":
            hints.append("brew install ffmpeg")
        else:
            hints.append("sudo apt-get update && sudo apt-get install -y ffmpeg")
    if "ffmpeg_libass" in missing:
        hints.append(
            "Install a full FFmpeg build with libass enabled (e.g., Gyan.FFmpeg on Windows, "
            "homebrew-ffmpeg/ffmpeg on macOS, or ffmpeg + libass-dev on Linux)."
        )
    pip_needed = [
        pkg
        for key, pkg in [
            ("yt_dlp", "yt-dlp>=2024.10.0"),
            ("whisper", "faster-whisper>=1.0.3"),
            ("opencv", "opencv-python-headless>=4.9.0"),
        ]
        if key in missing
    ]
    if pip_needed:
        hints.append(f"{sys.executable} -m pip install " + " ".join(pip_needed))
    return hints


def main() -> int:
    system = platform.system()
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    yt_dlp_bin = shutil.which("yt-dlp")
    yt_dlp_mod = _has_module("yt_dlp")
    faster_whisper = _has_module("faster_whisper")
    openai_whisper = _has_module("whisper")
    opencv = _has_module("cv2")
    numpy = _has_module("numpy")
    ffmpeg_libass = _check_ffmpeg_ass_filter() if ffmpeg_path else False
    cuda = _check_cuda()

    ffmpeg_version = None
    if ffmpeg_path:
        ok, out = _run_cmd(["ffmpeg", "-version"])
        if ok and out:
            ffmpeg_version = out.splitlines()[0]

    missing_required: list[str] = []
    missing_optional: list[str] = []

    if not ffmpeg_path:
        missing_required.append("ffmpeg")
    elif not ffmpeg_libass:
        missing_required.append("ffmpeg_libass")
    if not ffprobe_path:
        missing_required.append("ffprobe")
    if not (yt_dlp_bin or yt_dlp_mod):
        missing_required.append("yt_dlp")
    if not (faster_whisper or openai_whisper):
        missing_optional.append("whisper")
    if not opencv:
        missing_optional.append("opencv")

    report: dict[str, Any] = {
        "os": f"{system} {platform.release()}",
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "ready": len(missing_required) == 0,
        "fully_featured": len(missing_required) == 0 and len(missing_optional) == 0,
        "tools": {
            "ffmpeg": {"installed": bool(ffmpeg_path), "path": ffmpeg_path, "version": ffmpeg_version},
            "ffprobe": {"installed": bool(ffprobe_path), "path": ffprobe_path},
            "ffmpeg_libass": {"installed": ffmpeg_libass},
            "yt_dlp": {"installed": bool(yt_dlp_bin or yt_dlp_mod), "binary": yt_dlp_bin, "module": yt_dlp_mod},
            "faster_whisper": {"installed": faster_whisper},
            "openai_whisper": {"installed": openai_whisper},
            "opencv": {"installed": opencv},
            "numpy": {"installed": numpy},
            "cuda": {"available": cuda},
        },
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "install_hints": _install_hints(system, missing_required + missing_optional),
        "font_note": (
            "Ensure Noto Sans Devanagari (Hindi), Noto Sans Arabic (Arabic), or "
            "Montserrat/Arial Black (Latin/Hinglish) are installed for crisp caption rendering."
        ),
    }

    if os.environ.get("REEL_CLIPPER_COMPACT") == "1":
        print(json.dumps(report))
    else:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
