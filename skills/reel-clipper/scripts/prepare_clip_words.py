#!/usr/bin/env python3
"""Slice and shift word-level timestamps from transcript.json for a single reel (with optional cold-open hook)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _slice_words(
    all_words: list[dict[str, Any]],
    start: float,
    end: float,
    offset: float,
    section: str,
) -> list[dict[str, Any]]:
    sliced: list[dict[str, Any]] = []
    for w in all_words:
        w_start = float(w.get("start", 0.0))
        w_end = float(w.get("end", w_start + 0.05))
        if w_end <= start or w_start >= end:
            continue
        clamped_start = max(start, w_start) - start + offset
        clamped_end = min(end, w_end) - start + offset
        text = str(w.get("word", "")).strip()
        if not text:
            continue
        sliced.append(
            {
                "word": text,
                "start": round(max(0.0, clamped_start), 3),
                "end": round(max(clamped_start + 0.05, clamped_end), 3),
                "highlight": bool(w.get("highlight", False)),
                "section": section,
            }
        )
    return sliced


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract shifted word timestamps for a clip + optional hook teaser.")
    parser.add_argument("--transcript", required=True, help="Path to transcript.json.")
    parser.add_argument("--start", type=float, required=True, help="Main clip start time (seconds).")
    parser.add_argument("--end", type=float, required=True, help="Main clip end time (seconds).")
    parser.add_argument("--hook-start", type=float, default=None, help="Optional cold-open hook start (seconds).")
    parser.add_argument("--hook-end", type=float, default=None, help="Optional cold-open hook end (seconds).")
    parser.add_argument("--out", required=True, help="Output JSON file path.")
    args = parser.parse_args()

    if args.end <= args.start:
        raise ValueError(f"--end ({args.end}) must be greater than --start ({args.start})")

    data = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
    all_words = data.get("words", []) if isinstance(data, dict) else data

    result_words: list[dict[str, Any]] = []
    hook_duration = 0.0
    if args.hook_start is not None and args.hook_end is not None:
        if args.hook_end <= args.hook_start:
            raise ValueError(f"--hook-end ({args.hook_end}) must be greater than --hook-start ({args.hook_start})")
        hook_duration = args.hook_end - args.hook_start
        result_words.extend(_slice_words(all_words, args.hook_start, args.hook_end, 0.0, "hook"))

    result_words.extend(_slice_words(all_words, args.start, args.end, hook_duration, "main"))

    payload = {
        "hook_duration": round(hook_duration, 3),
        "main_duration": round(args.end - args.start, 3),
        "total_duration": round(hook_duration + (args.end - args.start), 3),
        "word_count": len(result_words),
        "words": result_words,
    }
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out_path), "word_count": len(result_words), "total_duration": payload["total_duration"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
