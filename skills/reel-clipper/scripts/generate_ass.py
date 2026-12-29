#!/usr/bin/env python3
"""Generate viral 9:16 real-time animated ASS (and SRT) captions with optional first-3s hook banner."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

# ASS colors use &HAABBGGRR& (alpha, blue, green, red).
STYLES: dict[str, dict[str, Any]] = {
    "hormozi": {
        "primary": "&H00FFFFFF&",      # Crisp white base text
        "active": "&H0000EAFF&",       # Bright yellow-gold active word pop
        "emphasis": "&H0048FF5C&",     # Punch green for power words
        "outline": "&H00000000&",      # Jet black thick stroke
        "back": "&H80000000&",
        "font_size": 70,
        "outline_w": 6,
        "shadow": 3,
        "border_style": 1,
        "uppercase": True,
        "pop_scale": 112,
    },
    "neon": {
        "primary": "&H00F2F2F2&",
        "active": "&H00FFEB00&",       # Electric cyan
        "emphasis": "&H00B43CFF&",     # Hot magenta
        "outline": "&H00120818&",
        "back": "&H80000000&",
        "font_size": 68,
        "outline_w": 5,
        "shadow": 4,
        "border_style": 1,
        "uppercase": True,
        "pop_scale": 110,
    },
    "minimal": {
        "primary": "&H00FFFFFF&",
        "active": "&H00C8F5FF&",       # Soft warm cream highlight
        "emphasis": "&H0080DCFF&",
        "outline": "&H00181818&",
        "back": "&H50000000&",
        "font_size": 60,
        "outline_w": 3,
        "shadow": 2,
        "border_style": 1,
        "uppercase": False,
        "pop_scale": 106,
    },
    "boxed": {
        "primary": "&H00FFFFFF&",
        "active": "&H0000D5FF&",       # Amber highlight inside pill box
        "emphasis": "&H0066FF99&",
        "outline": "&H00141414&",
        "back": "&HAA000000&",         # Semi-opaque dark box
        "font_size": 62,
        "outline_w": 14,
        "shadow": 0,
        "border_style": 3,             # Opaque box background
        "uppercase": False,
        "pop_scale": 108,
    },
}

DEFAULT_FONTS: dict[str, str] = {
    "latin": "Arial Black",
    "devanagari": "Nirmala UI",
    "arabic": "Arial",
    "cjk": "Microsoft YaHei",
}


def _detect_script(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "devanagari"
    if re.search(r"[\u0600-\u06FF]", text):
        return "arabic"
    if re.search(r"[\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]", text):
        return "cjk"
    return "latin"


def _sanitize_ass_text(text: str) -> str:
    cleaned = text.replace("{", "(").replace("}", ")").replace("\\", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis >= 100:
        secs += 1
        centis = 0
    if secs >= 60:
        minutes += 1
        secs = 0
    if minutes >= 60:
        hours += 1
        minutes = 0
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _format_srt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        secs += 1
        millis = 0
    if secs >= 60:
        minutes += 1
        secs = 0
    if minutes >= 60:
        hours += 1
        minutes = 0
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _normalize_words(raw_words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for item in raw_words:
        text = _sanitize_ass_text(str(item.get("word", "")))
        if not text:
            continue
        start = max(0.0, float(item.get("start", 0.0)))
        end = max(start + 0.06, float(item.get("end", start + 0.2)))
        words.append(
            {
                "word": text,
                "start": start,
                "end": end,
                "highlight": bool(item.get("highlight", False)),
            }
        )
    words.sort(key=lambda w: w["start"])
    return words


def _chunk_words(
    words: list[dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 19,
    gap_threshold: float = 0.45,
) -> list[list[dict[str, Any]]]:
    chunks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []

    for word in words:
        if not current:
            current.append(word)
            continue
        prev = current[-1]
        gap = word["start"] - prev["end"]
        curr_chars = sum(len(w["word"]) + 1 for w in current) + len(word["word"])
        punct_break = prev["word"].endswith((".", "?", "!", "।"))

        if len(current) >= max_words or curr_chars > max_chars or gap > gap_threshold or punct_break:
            chunks.append(current)
            current = [word]
        else:
            current.append(word)

    if current:
        chunks.append(current)
    return chunks


def _wrap_banner_text(text: str, max_chars_per_line: int = 20) -> str:
    tokens = _sanitize_ass_text(text).upper().split()
    lines: list[str] = []
    cur: list[str] = []
    for tok in tokens:
        candidate = " ".join(cur + [tok])
        if cur and len(candidate) > max_chars_per_line:
            lines.append(" ".join(cur))
            cur = [tok]
        else:
            cur.append(tok)
    if cur:
        lines.append(" ".join(cur))
    return r"\N".join(lines[:3])


def build_ass_and_srt(
    words: list[dict[str, Any]],
    style_name: str = "hormozi",
    font_override: str | None = None,
    hook_text: str | None = None,
    hook_duration: float = 3.2,
    max_words: int = 3,
    margin_v: int = 665,
    layout: str = "standard",
) -> tuple[str, str]:
    style = STYLES.get(style_name, STYLES["hormozi"])
    norm_words = _normalize_words(words)
    sample_text = " ".join(w["word"] for w in norm_words[:60]) + " " + (hook_text or "")
    script_type = _detect_script(sample_text)
    font_name = font_override or DEFAULT_FONTS[script_type]
    use_upper = bool(style["uppercase"]) and script_type == "latin"

    # Reels / Shorts / TikTok safe-zone layout (1080x1920):
    # Standard ("smart-crop" / "center-crop" / "blur-pad"):
    # - Top danger zone:    y 0-290   (avoid completely)
    # - Text hook zone:     y 310-510 (Alignment=8, MarginV=320)
    # - Eyeline zone:       y 690-795 (handled by smart-crop / blur-pad in render_reel.py)
    # - Captions zone:      y 1125-1275 (Alignment=2, MarginV=665 -> bottom at y=1255)
    # - Images zone:        y 1295-1610 (handled by optional overlay_image in render_reel.py)
    # - Right buttons zone: x 865-1080 (MarginR=215 keeps text clear of UI buttons)
    # - Bottom danger zone: y 1630-1920 (avoid completely)
    #
    # Gaming PiP ("gaming-pip"):
    # - Top-left rectangular facecam: x=40..364, y=264..482
    # - Text hook beside facecam:     x=388..855, y=296..460 (Alignment=7, MarginL=388, MarginR=225, MarginV=296)
    # - Full crisp gameplay:          x=0..1080, y=500..1288 (approx 1080x788)
    # - Captions below gameplay:      x=80..855, y=1305..1410 (Alignment=2, MarginL=80, MarginR=225, MarginV=510)
    if layout == "gaming-pip":
        cap_style = (
            f"Style: Caption,{font_name},{min(int(style['font_size']), 66)},{style['primary']},{style['active']},"
            f"{style['outline']},{style['back']},-1,0,0,0,100,100,1,0,{style['border_style']},"
            f"{style['outline_w']},{style['shadow']},2,80,225,{margin_v},1"
        )
        hook_style = (
            f"Style: HookBanner,{font_name},44,&H00000000&,&H00000000&,&H0000EAFF&,&H0000EAFF&,"
            f"-1,0,0,0,100,100,1,0,3,14,0,7,388,225,296,1"
        )
        hook_wrap_chars = 18
    else:
        cap_style = (
            f"Style: Caption,{font_name},{style['font_size']},{style['primary']},{style['active']},"
            f"{style['outline']},{style['back']},-1,0,0,0,100,100,1,0,{style['border_style']},"
            f"{style['outline_w']},{style['shadow']},2,95,215,{margin_v},1"
        )
        hook_style = (
            f"Style: HookBanner,{font_name},58,&H00000000&,&H00000000&,&H0000EAFF&,&H0000EAFF&,"
            f"-1,0,0,0,100,100,1,0,3,18,0,8,95,215,320,1"
        )
        hook_wrap_chars = 20

    header = f"""[Script Info]
Title: Reel Clipper Real-Time Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{cap_style}
{hook_style}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    dialogue_lines: list[str] = []
    srt_entries: list[str] = []

    if hook_text and hook_text.strip():
        banner = _wrap_banner_text(hook_text, max_chars_per_line=hook_wrap_chars)
        banner_anim = r"{\fad(120,220)\fscx92\fscy92\t(0,140,\fscx100\fscy100)}"
        dialogue_lines.append(
            f"Dialogue: 1,{_format_ass_time(0.0)},{_format_ass_time(hook_duration)},HookBanner,,0,0,0,,{banner_anim}{banner}"
        )

    chunks = _chunk_words(norm_words, max_words=max_words)
    pop = style["pop_scale"]
    active_col = style["active"]
    emph_col = style["emphasis"]
    base_col = style["primary"]

    prev_end = 0.0
    for chunk_idx, chunk in enumerate(chunks, start=1):
        chunk_start = max(chunk[0]["start"], prev_end)
        chunk_end = max(chunk_start + 0.08, chunk[-1]["end"])
        plain_chunk = " ".join(w["word"].upper() if use_upper else w["word"] for w in chunk)
        srt_entries.append(
            f"{chunk_idx}\n{_format_srt_time(chunk_start)} --> {_format_srt_time(chunk_end)}\n{plain_chunk}\n"
        )

        # Emit strictly non-overlapping real-time highlight frames to prevent libass flicker/lag.
        for active_idx, word in enumerate(chunk):
            w_start = max(word["start"], prev_end)
            if active_idx + 1 < len(chunk):
                next_start = max(w_start + 0.05, chunk[active_idx + 1]["start"])
                w_end = next_start
            else:
                w_end = max(w_start + 0.08, word["end"])
            prev_end = w_end

            rendered_parts: list[str] = []
            for j, sibling in enumerate(chunk):
                token = sibling["word"].upper() if use_upper else sibling["word"]
                if j == active_idx:
                    col = emph_col if sibling["highlight"] else active_col
                    rendered_parts.append(
                        rf"{{\c{col}\fscx{pop}\fscy{pop}\t(0,75,\fscx100\fscy100)}}{token}{{\rCaption}}"
                    )
                elif sibling["highlight"] and j < active_idx:
                    rendered_parts.append(rf"{{\c{emph_col}}}{token}{{\c{base_col}}}")
                else:
                    rendered_parts.append(token)

            line_text = " ".join(rendered_parts)
            dialogue_lines.append(
                f"Dialogue: 0,{_format_ass_time(w_start)},{_format_ass_time(w_end)},Caption,,0,0,0,,{line_text}"
            )

    return header + "\n".join(dialogue_lines) + "\n", "\n".join(srt_entries)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate animated 9:16 ASS and SRT caption files.")
    parser.add_argument("--words", required=True, help="JSON file with list of words or {'words': [...]}.")
    parser.add_argument("--out-ass", required=True, help="Output .ass file path.")
    parser.add_argument("--out-srt", default=None, help="Optional output .srt file path.")
    parser.add_argument("--style", choices=tuple(STYLES.keys()), default="hormozi")
    parser.add_argument("--font", default=None, help="Override font family name.")
    parser.add_argument("--hook-text", default=None, help="Optional 0-3s hook banner text.")
    parser.add_argument("--hook-duration", type=float, default=3.2, help="Hook banner duration (seconds).")
    parser.add_argument("--max-words", type=int, default=3, help="Max words per caption chunk (default: 3).")
    parser.add_argument(
        "--margin-v",
        type=int,
        default=665,
        help="Vertical bottom margin for safe-zone caption placement (default: 665 -> y≈1200 center).",
    )
    parser.add_argument(
        "--layout",
        choices=("standard", "gaming-pip"),
        default="standard",
        help="Layout preset: standard (safe-zone vertical) or gaming-pip (top-left rectangular facecam).",
    )
    args = parser.parse_args()

    payload = json.loads(Path(args.words).read_text(encoding="utf-8"))
    words = payload["words"] if isinstance(payload, dict) else payload
    ass_text, srt_text = build_ass_and_srt(
        words=words,
        style_name=args.style,
        font_override=args.font,
        hook_text=args.hook_text,
        hook_duration=args.hook_duration,
        max_words=args.max_words,
        margin_v=args.margin_v,
        layout=args.layout,
    )

    out_ass = Path(args.out_ass).expanduser().resolve()
    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(ass_text, encoding="utf-8")

    out_srt_path = None
    if args.out_srt:
        out_srt = Path(args.out_srt).expanduser().resolve()
        out_srt.parent.mkdir(parents=True, exist_ok=True)
        out_srt.write_text(srt_text, encoding="utf-8")
        out_srt_path = str(out_srt)

    print(json.dumps({"ok": True, "ass": str(out_ass), "srt": out_srt_path, "style": args.style}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
