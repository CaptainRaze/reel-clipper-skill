# Security Policy

## Reporting a Vulnerability

If you discover a security issue in **`reel-clipper-skill`** (for example, shell/argument handling in FFmpeg or `yt-dlp` wrappers, path traversal, or unsafe file operations), please **do not open a public issue**.

Instead, report it privately via **Security → Advisories → Report a vulnerability** on this repository.

## Safe Usage Notes

- Only run the scripts on videos and URLs you trust and have permission to download/process.
- Keep `yt-dlp`, `faster-whisper`, `ffmpeg`, and `opencv-python-headless` up to date.
- When running through an AI coding agent, review generated clip plans and output paths before executing batch renders.

## Supported Versions

| Version | Supported |
|---|---|
| `1.0.x` (`main`) | Yes |
