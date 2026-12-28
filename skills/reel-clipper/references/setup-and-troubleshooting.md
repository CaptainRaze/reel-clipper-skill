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
- The default `--model auto` automatically uses `base` on CPU (and `small` on CUDA) with `beam_size=1` and extracted 16kHz mono WAV audio.
- For even faster drafts, use `--model tiny`, or pass `--prefer-subs` to reuse YouTube auto-captions in ~1 second.
- If you have an NVIDIA GPU, `faster-whisper` automatically detects CUDA and uses `float16`.

### Rendered video is slow to generate or lags during playback
- `render_reel.py` automatically probes hardware H.264 encoders (`h264_nvenc`, `h264_videotoolbox`, `h264_qsv`, `h264_amf`) and falls back to `libx264 -preset veryfast -crf 21` with strict 30fps CFR, `-profile:v high -level 4.1`, `-g 60`, and `+faststart`.
- For ultra-fast CPU test renders, pass `--preset superfast` or `--preset ultrafast`.
- If a hardware encoder causes issues with a driver update, force CPU encoding with `--encoder cpu`.

### Hindi/Arabic captions show empty boxes (tofu)
Install the matching Noto font:
- **Linux:** `sudo apt-get install -y fonts-noto-core`
- **Windows/macOS:** Download **Noto Sans Devanagari** / **Noto Sans Arabic** from Google Fonts and pass `--font "Noto Sans Devanagari"`.

### Video has two speakers side-by-side in a podcast
Switch `reframe_mode` to `"blur-pad"` in `clip_plan.json` so both speakers stay visible over a sleek blurred 9:16 background.
