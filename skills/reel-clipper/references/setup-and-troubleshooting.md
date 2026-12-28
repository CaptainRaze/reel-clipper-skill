# Setup & Troubleshooting

## Quick Dependency Install

### 1. System Requirement: FFmpeg (with `libass`)
- **Windows:** `winget install Gyan.FFmpeg`
- **macOS:** `brew install ffmpeg`
- **Ubuntu / Debian:** `sudo apt-get update && sudo apt-get install -y ffmpeg`

Verify `libass` subtitle filter support:
```bash
ffmpeg -hide_banner -filters | grep -E "ass|subtitles"
```
*(PowerShell: `ffmpeg -hide_banner -filters | Select-String "ass|subtitles"`)*

### 2. Python Dependencies (Python 3.10+)
```bash
pip install -r requirements.txt
```
This installs:
- `yt-dlp` — video downloads, metadata, chapters, YouTube heatmaps
- `faster-whisper` — fast word-level speech transcription
- `opencv-python-headless` + `numpy` — optional smart face-centered 9:16 reframing

## Common Issues & Fixes

### `yt-dlp` fails with "Sign in to confirm you're not a bot" or age restriction
Pass browser cookies:
```bash
python skills/reel-clipper/scripts/download_video.py --url "<url>" --out "./reel_work/job" --cookies-from-browser chrome
```
*(Supported browsers: `chrome`, `edge`, `firefox`, `brave`.)*

### FFmpeg says `No such filter: 'ass'`
Your FFmpeg build lacks `libass`. Install a full build:
- Windows: `winget install Gyan.FFmpeg`
- macOS: `brew install homebrew-ffmpeg/ffmpeg/ffmpeg --with-libass` (or standard recent `brew install ffmpeg` if compiled with libass)
- Linux: install `libass9` / `ffmpeg` full package.

### Whisper is slow on CPU
- Use `--model tiny` or `--model base` for quick drafts (`--model small` is the best default balance).
- If you have an NVIDIA GPU, `faster-whisper` automatically detects CUDA and uses `float16`.
- Or pass `--fallback-sub source.en.vtt` to reuse YouTube auto-captions with zero Whisper time.

### Hindi/Arabic captions show empty boxes (tofu)
Install the matching Noto font:
- **Linux:** `sudo apt-get install -y fonts-noto-core`
- **Windows/macOS:** Download **Noto Sans Devanagari** / **Noto Sans Arabic** from Google Fonts and pass `--font "Noto Sans Devanagari"`.

### Video has two speakers side-by-side in a podcast
Switch `reframe_mode` to `"blur-pad"` in `clip_plan.json` so both speakers stay visible over a sleek blurred 9:16 background.
