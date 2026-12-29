---
name: reel-clipper
description: >-
  Use this skill whenever the user wants to clip a long-form video (URL or local file)
  into viral 9:16 vertical Reels, YouTube Shorts, or TikToks — including prompts like
  "/reel-clipper use this skill to clip this video into reels video link \"<url>\"",
  turning podcasts/YouTube videos into short clips, finding the best moments with
  a strong first-3-second hook, or adding real-time word-by-word captions in English,
  Hinglish, Hindi, or any other language.
---

# Reel Clipper (9:16 Viral Reels + 3s Hooks + Real-Time Captions)

Turn any long-form video link (or local video file) into scroll-stopping **1080×1920 (9:16)** Reels/Shorts with:
- AI-selected high-retention moments scored out of 100
- Engineered **first-3-second hooks** (direct peak open, cold-open teaser + white flash, and/or top hook banner)
- **Real-time word-by-word animated captions** in English, **Hinglish** (Romanized Hindi + English), Hindi, Spanish, or any language the user picks
- Smart speaker-centered reframing (`smart-crop`, `center-crop`, or `blur-pad`) and loudness normalization (`-14 LUFS`)

## Workflow (Follow Every Step in Order)

### Step 1 — Ask for Caption Language FIRST (Mandatory)

As soon as the user invokes this skill with a video link (for example:
`/reel-clipper use this skill to clip this video into reels video link "https://..."`), **pause before downloading or rendering** and ask the user what caption language they want (unless they already explicitly specified it in their prompt):

- If your environment has an interactive question tool (e.g., `ask_question`), use it. Otherwise ask concisely in plain text.
- **Required question — Caption Language:**
  - `English` (native or translated to English)
  - `Hinglish` (Romanized Hindi + English, e.g., *"Ye 1 galti aapke views kill kar rahi hai"*)
  - `Hindi (Devanagari)`
  - `Auto-detect (same as audio)`
  - `Other` (let user type any language: Spanish, Tamil, Marathi, Arabic, French, etc.)
- **Optional quick defaults (confirm or let user override in the same turn):**
  - Number of reels: **Top 3** (default)
  - Duration per reel: **30–60s** (max 90s)
  - Caption style: **`hormozi`** (bold yellow active-word pop) | `neon` | `minimal` | `boxed`
  - Reframing mode: **`smart-crop`** (talking head / podcast) | **`gaming-pip`** (gameplay + compact top-left rectangular facecam!) | `center-crop` | `blur-pad` (wide screen recordings)

Wait for the user's answer before running transcription or rendering.

### Step 2 — Check Environment

Run the environment checker script (locate the script relative to this `SKILL.md`):

```bash
python skills/reel-clipper/scripts/check_env.py
```

*(If installed directly into `.agents/skills/reel-clipper/`, run `python .agents/skills/reel-clipper/scripts/check_env.py` — always use the path relative to this `SKILL.md`: [check_env.py](./scripts/check_env.py).)*

- If `ready` is `false`, clearly list `missing_required` and `install_hints` from the JSON output and ask permission before installing system packages or pip packages.
- If `whisper` is missing (`missing_optional`), let the user know you can install `faster-whisper` for accurate word-level timestamps, OR fall back to downloaded YouTube VTT captions if available.
- If `opencv` is missing, `render_reel.py` automatically falls back from `smart-crop` to `center-crop` (or you can use `blur-pad`).
- See [setup-and-troubleshooting.md](./references/setup-and-troubleshooting.md) if any tool fails.

### Step 3 — Download Video & Extract Metadata

Create a dedicated working directory (e.g., `./reel_work/<video_slug>/`) and run [download_video.py](./scripts/download_video.py):

```bash
python <skill_dir>/scripts/download_video.py \
  --url "<VIDEO_URL_OR_LOCAL_PATH>" \
  --out "./reel_work/<video_slug>" \
  --max-height 1080
```

Read `metadata.json` from the output directory:
- Note `title`, `duration`, `chapters`, and especially `heatmap_peaks` (YouTube "Most Replayed" spikes — strong signals for high-retention moments!).
- Note `subtitle_files` (VTT fallback if Whisper is unavailable).

**Mandatory Layout Check (Inspect 1 Frame Before Choosing Reframe Mode):**
Extract one sample frame (`ffmpeg -y -ss 10 -i source.mp4 -frames:v 1 sample_frame.png`) and inspect it visually:
- If the video is **gaming / reaction / screen-capture with a corner facecam**: **ALWAYS use `"reframe_mode": "gaming-pip"`**! NEVER use a huge vertical split-screen facecam stack and NEVER center-crop gameplay (which hides action & HUD!). Record the exact pixel boxes in `clip_plan.json`:
  - `"facecam_crop": [x, y, w, h]` (crop tightly inside any webcam border)
  - `"gameplay_crop": [x, y, w, h]` (exclude the side column containing the baked-in webcam so it isn't duplicated inside gameplay!)
  *(If omitted, `render_reel.py` auto-detects the corner facecam via OpenCV and trims its column automatically.)*
- If the video is a **single talking head**: use `"smart-crop"`.
- If the video has **2+ wide speakers or full-frame screen demo with no facecam**: use `"blur-pad"`.

### Step 4 — Transcribe with Word-Level Timestamps

Run [transcribe.py](./scripts/transcribe.py) using the user's chosen language:

- **English captions from English audio:** `--language en --task transcribe`
- **English captions from non-English audio:** `--language auto --task translate`
- **Hinglish captions:** `--language hinglish --task transcribe` (Whisper transcribes spoken Hindi/English with exact timestamps; you will transliterate Devanagari → crisp Romanized Hinglish in Step 6!)
- **Hindi (Devanagari):** `--language hi --task transcribe`
- **Other language (e.g., Spanish `es`):** `--language <code> --task transcribe` (or transcribe source language and translate text in Step 6 if audio is a different language!)

```bash
python <skill_dir>/scripts/transcribe.py \
  --input "./reel_work/<video_slug>/source.mp4" \
  --out "./reel_work/<video_slug>/transcript.json" \
  --model auto \
  --language "<lang>" \
  --task "<transcribe|translate>"
```

Verify `transcript.json` has non-empty `segments` and `words`. `--model auto` picks `base` on CPU (fast!) and `small` on CUDA GPU with `beam_size=1` and extracted 16kHz mono WAV audio. Add `--prefer-subs` to reuse downloaded YouTube captions instantly for quick drafts, or `--model medium --beam-size 5` on GPU for maximum accuracy on Hindi/code-switched speech.

### Step 5 — Select Best Moments & Engineer First-3-Second Hooks

Read [hook-and-viral-scoring.md](./references/hook-and-viral-scoring.md) before picking clips.

Analyze `transcript.json` + `metadata.json` (`chapters` and `heatmap_peaks`) and rank candidate moments out of **100**:
- **Hook Power (0–30)** — strong bold claim, curiosity gap, question, surprising number, conflict, or laugh in the first 3 seconds
- **Standalone Clarity (0–20)** — makes complete sense with zero prior context
- **Emotional / Value Density (0–25)** — punchy insight, story payoff, transformation, or actionable takeaway
- **Retention & Pacing (0–15)** — tight start/end, zero filler ("so basically um..."), brisk momentum
- **Loop / Replay Potential (0–10)** — satisfying ending or seamless loop back to the hook

**Non-Negotiable First-3-Second Rule:** Every selected reel MUST hook viewers between `0.0s` and `3.0s`. Choose the strongest combo:
1. **`direct_hook`** — trim straight to the high-energy opening sentence (no intros/greetings).
2. **`cold_open_teaser`** — pull the most shocking/clickable 2.0–3.0s payoff line from later in the clip and prepend it at `0:00–0:03` using `hook_teaser: {"start": ..., "end": ...}` with `flash_transition: true`.
3. **`hook_banner`** — add a short, punchy 4–8 word curiosity-gap headline in `hook_text` (shown at top safe zone for `0.0–3.2s` in the user's chosen caption language!).

Combine `cold_open_teaser` or `direct_hook` **with** `hook_banner` for maximum watch-through rate.

*(Optional tip: if the user didn't specify preferences or wants to review before rendering long videos, show the proposed clip list with timestamps, viral scores, and hook lines before rendering.)*

### Step 6 — Prepare Real-Time Captions (Language Polishing & Transliteration)

Read [caption-styles-and-languages.md](./references/caption-styles-and-languages.md) and [safe-zone-blueprint.md](./references/safe-zone-blueprint.md).

All elements follow the strict **9:16 safe-zone layout** (`1080×1920`):
- **Top (`y: 0–290`) & Bottom (`y: 1630–1920`) & Right (`x: 865–1080`)**: kept completely empty (danger zones).
- **Text Hook (`y: 310–510`)**, **Eyeline (`y: 690–795`)**, **Captions (`y: 1125–1275`, NOT top/bottom!)**, **Images/B-roll (`y: 1295–1610`)**.

For each chosen clip, run [prepare_clip_words.py](./scripts/prepare_clip_words.py) so timestamps are accurately sliced and shifted for any prepended `hook_teaser`:

```bash
python <skill_dir>/scripts/prepare_clip_words.py \
  --transcript "./reel_work/<video_slug>/transcript.json" \
  --start <CLIP_START> \
  --end <CLIP_END> \
  --hook-start <OPTIONAL_HOOK_START> \
  --hook-end <OPTIONAL_HOOK_END> \
  --out "./reel_work/<video_slug>/clip_01_words.json"
```

Now polish the `words` array **without changing `start`/`end` timestamps**:
- **If user chose `Hinglish`:** Transliterate every Devanagari word into natural, readable Romanized Hindi (e.g., `"तो दोस्तों आज"` → `"Toh doston aaj"`, `"वीडियो"` → `"video"`), keeping native English words untouched. Write crisp creator-style Hinglish, NOT robotic dictionary spelling.
- **If user chose a translation language (different from audio & not supported by Whisper's English translate):** Translate each phrase naturally while keeping word timing distributed evenly across each phrase's `[start, end]`.
- **Clean punctuation & casing:** Fix obvious Whisper typos (names, brands, numbers like `10x`, `90%`, `$100`).
- **Mark power words:** Set `"highlight": true` on 1–2 punch words per 4–6 words (numbers, emotional verbs, core nouns) so they pop in the accent color!

Assemble `clip_plan.json` matching [sample_clip_plan.json](./resources/sample_clip_plan.json).

### Step 7 — Render 9:16 Reels

Run [render_reel.py](./scripts/render_reel.py):

```bash
python <skill_dir>/scripts/render_reel.py \
  --plan "./reel_work/<video_slug>/clip_plan.json" \
  --out "./reel_work/<video_slug>/reels"
```

This script:
- Uses **fast input-level seeking** (`-ss`/`-t` before `-i`) instead of decoding from `0:00`
- Generates strictly non-overlapping animated word-by-word `.ass` captions (+ `.srt` sidecar) locked to the **safe-zone blueprint** (`y: 1125–1275`, `MarginR=215` clear of buttons, hook banner in `y: 310–510`, optional `overlay_image` in `y: 1295–1610`)
- Prepends any `hook_teaser` with a crisp white-flash transition and synced audio
- Reframes to `1080×1920` (9:16):
  - **`gaming-pip`**: BIG crystal-clear gameplay (`1080px` wide at `y=500`, zero duplicate webcam) + **compact rectangular facecam PiP (`316×210`) in the top-left corner** (`x=40, y=264`) + hook banner neatly beside facecam + captions cleanly below gameplay (`MarginR=225`, `MarginV≥510` clear of YouTube Shorts & Instagram Reels buttons!)
  - **`smart-crop`**: aligns speaker **eyeline near `y≈38.5%` (`740px`)** using fast 7-frame OpenCV face/eye centering
  - **`blur-pad`**: 16:9 frame positioned at `y=530` with hook above & captions cleanly below!
  - **`center-crop`**: centered 9:16 crop
- Polishes audio with zero-buffer dynamics (`acompressor` + `alimiter`) for smooth playback with no audio drift
- Auto-detects a working hardware H.264 encoder (`nvenc`, `videotoolbox`, `qsv`, `amf`) and falls back to `libx264 -preset veryfast -crf 21`
- Enforces smooth constant frame rate (`30fps` CFR, `-profile:v high -level 4.1 -g 60`, `yuv420p`, `+faststart`, `-shortest`)
- Writes `reels_summary.json` with verified dimensions, durations, `render_seconds`, `encoder`, and file sizes

*(Optional speed/quality overrides: `--encoder cpu`, `--preset ultrafast|superfast|veryfast|fast|medium`, `--crf 18..26`.)*

### Step 8 — Validate & Deliver

Check `reels_summary.json` to confirm every output file:
- Exists and `file_size_mb > 0`
- Has `width == 1080` and `height == 1920` (true 9:16)
- Has `has_audio == true`
- Matches expected duration (including any prepended 2–3s hook teaser)

Present the user with a concise summary table containing:
- Reel file link (`.mp4`) + caption files (`.ass` / `.srt`)
- Viral score & duration
- First-3-second hook strategy + hook text
- Ready-to-post Instagram/Shorts caption & hashtags
- Mention that if they want a different language, caption style, crop mode, or hook tweak on any reel, you can re-render in seconds from the existing `source.mp4` and `transcript.json`.
