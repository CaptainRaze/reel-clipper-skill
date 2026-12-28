#!/usr/bin/env python3
"""Transcribe video/audio with word-level timestamps for real-time reel captions.

Backend priority:
1. faster-whisper (best speed + accuracy + word timestamps)
2. openai-whisper (fallback)
3. Existing VTT/SRT subtitle file (lightweight fallback with estimated word timings)
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _detect_device() -> tuple[str, str]:
    try:
        import ctranslate2  # type: ignore

        if int(ctranslate2.get_cuda_device_count()) > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


def _extract_audio_wav(media_path: Path, tmp_dir: Path) -> Path:
    """Extract lightweight 16kHz mono PCM WAV so Whisper doesn't decode 1080p video frames."""
    if not shutil.which("ffmpeg") or media_path.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac", ".ogg"):
        return media_path
    wav_path = tmp_dir / "audio_16k.wav"
    proc = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(media_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and wav_path.is_file() and wav_path.stat().st_size > 0:
        return wav_path
    return media_path


def _transcribe_faster_whisper(
    media_path: Path,
    model_size: str,
    language: str | None,
    task: str,
    device_arg: str,
    initial_prompt: str | None = None,
    beam_size: int = 1,
) -> dict[str, Any]:
    from faster_whisper import WhisperModel  # type: ignore

    if device_arg == "auto":
        device, compute_type = _detect_device()
    else:
        device = device_arg
        compute_type = "float16" if device == "cuda" else "int8"

    resolved_model = model_size
    if model_size == "auto":
        resolved_model = "small" if device == "cuda" else "base"

    cpu_threads = max(1, (os.cpu_count() or 4) - 1)
    model = WhisperModel(
        resolved_model,
        device=device,
        compute_type=compute_type,
        cpu_threads=cpu_threads,
    )
    lang = None if not language or language in ("auto", "hinglish") else language
    with tempfile.TemporaryDirectory(prefix="reel_asr_") as tmp_str:
        audio_input = _extract_audio_wav(media_path, Path(tmp_str))
        segments_iter, info = model.transcribe(
            str(audio_input),
            language=lang,
            task=task,
            initial_prompt=initial_prompt,
            beam_size=beam_size,
            best_of=beam_size,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
        )

        segments: list[dict[str, Any]] = []
        words: list[dict[str, Any]] = []
        for idx, seg in enumerate(segments_iter):
            seg_words: list[dict[str, Any]] = []
            for w in seg.words or []:
                text = (w.word or "").strip()
                if not text:
                    continue
                item = {
                    "word": text,
                    "start": round(float(w.start), 3),
                    "end": round(max(float(w.end), float(w.start) + 0.05), 3),
                    "probability": round(float(getattr(w, "probability", 1.0)), 3),
                }
                seg_words.append(item)
                words.append(item)
            segments.append(
                {
                    "id": idx,
                    "start": round(float(seg.start), 3),
                    "end": round(float(seg.end), 3),
                    "text": (seg.text or "").strip(),
                    "words": seg_words,
                }
            )

    return {
        "backend": "faster-whisper",
        "model": resolved_model,
        "device": device,
        "beam_size": beam_size,
        "detected_language": getattr(info, "language", lang or "unknown"),
        "language_probability": round(float(getattr(info, "language_probability", 0.0)), 3),
        "task": task,
        "duration": round(float(getattr(info, "duration", 0.0)), 3),
        "segments": segments,
        "words": words,
    }


def _transcribe_openai_whisper(
    media_path: Path,
    model_size: str,
    language: str | None,
    task: str,
) -> dict[str, Any]:
    import whisper  # type: ignore

    model = whisper.load_model(model_size)
    lang = None if not language or language in ("auto", "hinglish") else language
    result = model.transcribe(
        str(media_path),
        language=lang,
        task=task,
        word_timestamps=True,
        verbose=False,
    )
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    for idx, seg in enumerate(result.get("segments", [])):
        seg_words: list[dict[str, Any]] = []
        for w in seg.get("words", []) or []:
            text = (w.get("word") or "").strip()
            if not text:
                continue
            start = float(w.get("start", seg["start"]))
            end = max(float(w.get("end", start + 0.1)), start + 0.05)
            item = {
                "word": text,
                "start": round(start, 3),
                "end": round(end, 3),
                "probability": round(float(w.get("probability", 1.0)), 3),
            }
            seg_words.append(item)
            words.append(item)
        segments.append(
            {
                "id": idx,
                "start": round(float(seg["start"]), 3),
                "end": round(float(seg["end"]), 3),
                "text": (seg.get("text") or "").strip(),
                "words": seg_words,
            }
        )

    duration = segments[-1]["end"] if segments else 0.0
    return {
        "backend": "openai-whisper",
        "model": model_size,
        "detected_language": result.get("language") or lang or "unknown",
        "language_probability": 1.0,
        "task": task,
        "duration": round(float(duration), 3),
        "segments": segments,
        "words": words,
    }


_TS_RE = re.compile(
    r"(?P<start>(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*(?P<end>(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3})"
)
_TAG_RE = re.compile(r"<[^>]+>")


def _parse_ts(ts: str) -> float:
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 2:
        hours, mins, secs = 0.0, float(parts[0]), float(parts[1])
    else:
        hours, mins, secs = float(parts[0]), float(parts[1]), float(parts[2])
    return hours * 3600.0 + mins * 60.0 + secs


def _parse_vtt_or_srt(sub_path: Path) -> dict[str, Any]:
    raw = sub_path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\r?\n\r?\n+", raw.strip())
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    seen_texts: list[tuple[float, str]] = []

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines or lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "Kind:", "Language:")):
            continue
        ts_idx = next((i for i, ln in enumerate(lines) if _TS_RE.search(ln)), None)
        if ts_idx is None:
            continue
        match = _TS_RE.search(lines[ts_idx])
        if not match:
            continue
        start = _parse_ts(match.group("start"))
        end = _parse_ts(match.group("end"))
        if end <= start:
            continue
        text_lines = lines[ts_idx + 1 :]
        text = html.unescape(_TAG_RE.sub(" ", " ".join(text_lines)))
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        # Deduplicate rolling YouTube auto-caption cues.
        if seen_texts and abs(start - seen_texts[-1][0]) < 0.08 and text == seen_texts[-1][1]:
            continue
        if seen_texts and text.startswith(seen_texts[-1][1]) and len(text) > len(seen_texts[-1][1]):
            text_delta = text[len(seen_texts[-1][1]) :].strip()
            if not text_delta:
                continue
            text = text_delta
        seen_texts.append((start, text))

        tokens = text.split()
        span = max(end - start, 0.1)
        total_chars = sum(max(len(t), 1) for t in tokens) or 1
        cursor = start
        seg_words: list[dict[str, Any]] = []
        for tok in tokens:
            w_dur = span * (max(len(tok), 1) / total_chars)
            w_end = min(end, cursor + max(w_dur, 0.05))
            item = {
                "word": tok,
                "start": round(cursor, 3),
                "end": round(max(w_end, cursor + 0.05), 3),
                "probability": 0.7,
            }
            seg_words.append(item)
            words.append(item)
            cursor = w_end

        segments.append(
            {
                "id": len(segments),
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text,
                "words": seg_words,
            }
        )

    duration = segments[-1]["end"] if segments else 0.0
    return {
        "backend": f"subtitle-fallback:{sub_path.name}",
        "model": "none",
        "detected_language": "unknown",
        "language_probability": 0.0,
        "task": "transcribe",
        "duration": round(float(duration), 3),
        "segments": segments,
        "words": words,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate word-level timestamped transcript JSON.")
    parser.add_argument("--input", required=True, help="Path to source video/audio file.")
    parser.add_argument("--out", required=True, help="Output transcript JSON path.")
    parser.add_argument(
        "--model",
        default="auto",
        help="Whisper model size: auto (base on CPU, small on CUDA), tiny, base, small, medium, large-v3.",
    )
    parser.add_argument(
        "--beam-size",
        type=int,
        default=1,
        help="Whisper beam size (default: 1 for fast transcription; use 5 for max accuracy).",
    )
    parser.add_argument(
        "--prefer-subs",
        action="store_true",
        help="Use existing downloaded VTT/SRT subtitles immediately when present (fastest).",
    )
    parser.add_argument(
        "--language",
        default="auto",
        help="Spoken language code (auto, en, hi, es, fr, etc.) or 'hinglish'.",
    )
    parser.add_argument(
        "--task",
        choices=("transcribe", "translate"),
        default="transcribe",
        help="Use 'translate' to output English from non-English audio.",
    )
    parser.add_argument(
        "--device",
        choices=("auto", "cpu", "cuda"),
        default="auto",
        help="Inference device for faster-whisper.",
    )
    parser.add_argument(
        "--prompt",
        default=None,
        help="Optional initial prompt for Whisper (auto-set for Hinglish to avoid Urdu script).",
    )
    parser.add_argument(
        "--fallback-sub",
        default=None,
        help="Optional VTT/SRT file to parse if Whisper is not installed.",
    )
    args = parser.parse_args()

    media_path = Path(args.input).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not media_path.is_file():
        print(json.dumps({"error": f"Input file not found: {media_path}"}), file=sys.stderr)
        return 1

    # For Hinglish, transcribe with Hindi/auto first so Whisper captures exact timings;
    # the AI agent then transliterates Devanagari words to punchy Romanized Hinglish.
    whisper_lang = None if args.language in ("auto", "hinglish") else args.language
    initial_prompt = args.prompt
    if not initial_prompt and args.language == "hinglish":
        initial_prompt = "यह हिंदी और English mixed वीडियो है, जिसमें Hinglish बोला जा रहा है।"

    sibling_subs = sorted(media_path.parent.glob("*.vtt")) + sorted(media_path.parent.glob("*.srt"))
    if args.prefer_subs and args.fallback_sub and Path(args.fallback_sub).is_file():
        data = _parse_vtt_or_srt(Path(args.fallback_sub))
    elif args.prefer_subs and sibling_subs:
        data = _parse_vtt_or_srt(sibling_subs[0])
    elif _has_module("faster_whisper"):
        data = _transcribe_faster_whisper(
            media_path,
            args.model,
            whisper_lang,
            args.task,
            args.device,
            initial_prompt=initial_prompt,
            beam_size=args.beam_size,
        )
    elif _has_module("whisper"):
        openai_model = "base" if args.model == "auto" else args.model
        data = _transcribe_openai_whisper(media_path, openai_model, whisper_lang, args.task)
    elif args.fallback_sub and Path(args.fallback_sub).is_file():
        data = _parse_vtt_or_srt(Path(args.fallback_sub))
    elif sibling_subs:
        data = _parse_vtt_or_srt(sibling_subs[0])
    else:
        print(
            json.dumps(
                {
                    "error": (
                        "No speech-to-text backend found. Install faster-whisper "
                        "(pip install faster-whisper) or pass --fallback-sub <file.vtt>."
                    )
                }
            ),
            file=sys.stderr,
        )
        return 1

    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "transcript_path": str(out_path),
                "backend": data["backend"],
                "detected_language": data["detected_language"],
                "segments": len(data["segments"]),
                "words": len(data["words"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
