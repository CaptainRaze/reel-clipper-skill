<p align="center">
  <img src="./assets/social-preview.png" alt="reel-clipper-skill — Turn long videos into viral 9:16 Reels, Shorts & TikToks" width="100%" />
</p>

<h1 align="center">Reel Clipper AI Skill</h1>

<p align="center">
  <strong>Turn any long-form video link into scroll-stopping 9:16 Reels, YouTube Shorts &amp; TikToks — with first-3-second hooks, smart face-crop, and real-time word-by-word captions in English, Hinglish, Hindi &amp; more.</strong>
</p>

<p align="center">
  <a href="https://github.com/CaptainRaze/reel-clipper-skill/actions/workflows/ci.yml"><img src="https://github.com/CaptainRaze/reel-clipper-skill/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/CaptainRaze/reel-clipper-skill/releases"><img src="https://img.shields.io/github/v/release/CaptainRaze/reel-clipper-skill?style=flat-square" alt="Latest Release" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FFmpeg-9%3A16%20H.264-007808?style=flat-square&logo=ffmpeg&logoColor=white" alt="FFmpeg" />
  <a href="https://github.com/CaptainRaze/reel-clipper-skill/stargazers"><img src="https://img.shields.io/github/stars/CaptainRaze/reel-clipper-skill?style=flat-square" alt="GitHub Stars" /></a>
</p>

---

Turn any long-form video link (YouTube, podcasts, X/Twitter, Vimeo, or local `.mp4`) into scroll-stopping **9:16 vertical Reels / Shorts / TikToks** — with:

- **AI Best-Moment Detection** — scores segments out of 100 using transcript storytelling cues + YouTube "Most Replayed" heatmap peaks.
- **First-3-Second Hooks** — every reel grabs attention from `0:00–0:03` using direct peak opens, prepended cold-open teasers with a crisp flash transition, and bold top hook banners.
- **Real-Time Word-by-Word Captions** — animated pop-in karaoke subtitles locked to the strict **9:16 safe-zone blueprint** (hook in `y: 310–510`, eyeline at `~38.5%`, captions in `y: 1125–1275`, images slot in `y: 1295–1610`, clear of top/bottom/right-button danger zones) in **English, Hinglish (Romanized Hindi + English), Hindi, Spanish, Arabic, or any language** you pick.
- **Smart Auto-Reframing** — OpenCV speaker face-centering (`smart-crop`), `center-crop`, or blurred vertical fill (`blur-pad`).
- **Fast & Smooth Zero-Lag Rendering** — single-pass `yt-dlp` download (prefers ≤30fps H.264), fast `faster-whisper` (`auto` model + 16kHz WAV + `beam_size=1`), input-level `-ss` seeking, auto hardware H.264 encoding (`nvenc`/`videotoolbox`/`qsv`/`amf` with `libx264 veryfast` fallback), downscaled `blur-pad`, and strict 30fps CFR (`High@L4.1`, `yuv420p`, `+faststart`).
- **Creator-Ready Output** — `1080×1920` H.264/AAC MP4 + `.ass` + `.srt` + ready-to-post caption & hashtags.

---

## One-Prompt Setup (Easiest)

Just paste this into your AI agent (Antigravity, Claude Code, Cursor, Codex, Gemini CLI):

```text
https://github.com/CaptainRaze/reel-clipper-skill install this skill
```

Your AI agent will read [`INSTALL.md`](./INSTALL.md), place the skill in the right directory, check your environment (`ffmpeg`, `yt-dlp`, `faster-whisper`, `opencv`), and offer to install anything missing.

### Optional Script Install

**macOS / Linux:**
```bash
git clone --depth 1 https://github.com/CaptainRaze/reel-clipper-skill.git
cd reel-clipper-skill && bash install.sh
```

**Windows (PowerShell):**
```powershell
git clone --depth 1 https://github.com/CaptainRaze/reel-clipper-skill.git
cd reel-clipper-skill; .\install.ps1
```

---

## How to Use

Send this prompt to your AI:

```text
/reel-clipper use this skill to clip this video into reels video link "https://youtube.com/watch?v=YOUR_VIDEO"
```

The AI will immediately **ask you which caption language you want**:
- **English** (native or translated)
- **Hinglish** (Romanized Hindi + English, e.g., *"Ye 1 galti aapke views kill kar degi!"*)
- **Hindi (Devanagari)**
- **Auto-detect**
- **Other** (Spanish, French, Tamil, Marathi, Arabic, etc.)

*(You can also pick clip count, duration, caption style, and reframing mode — or just pick the language and use smart defaults!)*

---

## Caption Styles

| Style | Visual Vibe |
|---|---|
| `hormozi` *(default)* | Bold white uppercase, thick black outline, bright yellow active word pop, green emphasis words |
| `neon` | Electric cyan active word + magenta power words |
| `minimal` | Clean sentence-case white with warm soft highlight |
| `boxed` | Dark translucent pill box behind text with amber active pop |

---

## Repository Structure

```text
reel-clipper-skill/
├── INSTALL.md                                      # Step-by-step agent install instructions
├── README.md
├── CONTRIBUTING.md                                 # Contribution guidelines
├── plugin.json                                     # Antigravity plugin manifest
├── requirements.txt                                # yt-dlp, faster-whisper, opencv-python-headless
├── install.sh / install.ps1                        # Optional shell installers
├── assets/
│   └── social-preview.png                          # Repo banner (1280×640)
├── examples/
│   └── sample_clip_plan.json                       # Reference clip plan schema
└── skills/
    └── reel-clipper/
        ├── SKILL.md                                # Main AI workflow runbook
        ├── references/
        │   ├── safe-zone-blueprint.md              # Exact 1080×1920 safe-zone pixel layout
        │   ├── hook-and-viral-scoring.md           # 100-pt rubric & 3s hook strategies
        │   ├── caption-styles-and-languages.md     # ASS styles, safe zones & Hinglish rules
        │   └── setup-and-troubleshooting.md        # OS install & error fixes
        ├── resources/
        │   └── sample_clip_plan.json               # Self-contained clip plan schema
        └── scripts/
            ├── check_env.py                        # Environment & dependency checker
            ├── download_video.py                   # yt-dlp download + metadata + heatmap peaks
            ├── transcribe.py                       # Word-level STT (faster-whisper / whisper / VTT fallback)
            ├── prepare_clip_words.py               # Timestamp slicer/shifter for cold-open hooks
            ├── generate_ass.py                     # Real-time word-pop ASS & SRT generator
            └── render_reel.py                      # 9:16 FFmpeg renderer + smart face crop + loudnorm
```

---

## Pair With `youtube-automation-mcp` (Full AI Creator Stack)

Turn this skill into an end-to-end automated pipeline:

1. **Clip** long videos into 9:16 Reels/Shorts with **`reel-clipper-skill`** *(this repo)*
2. **Optimize & schedule** uploads, research keywords, check thumbnails/audio loudness, and diagnose retention cliffs with **[`youtube-automation-mcp`](https://github.com/CaptainRaze/youtube-automation-mcp)**

---

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](./CONTRIBUTING.md) or open an issue/PR.

## License

MIT — see [LICENSE](./LICENSE).
