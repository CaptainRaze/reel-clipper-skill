# AI Agent Installation Instructions (`INSTALL.md`)

> **If a user asked you to install this skill using a prompt like:**
> `https://github.com/CaptainRaze/reel-clipper-skill install this skill`
> **follow the exact steps below.**

## 1. Detect the Target Skill Directory

Pick the right destination for the AI tool you are running inside:

| AI Agent / IDE | Global Install Path | Workspace Install Path |
|---|---|---|
| **Antigravity** | `~/.gemini/config/skills/reel-clipper` | `.agents/skills/reel-clipper` |
| **Claude Code** | `~/.claude/skills/reel-clipper` | `.claude/skills/reel-clipper` |
| **Cursor** | `~/.cursor/skills/reel-clipper` | `.cursor/skills/reel-clipper` |
| **Codex / OpenAI CLI** | `~/.codex/skills/reel-clipper` | `.agents/skills/reel-clipper` |
| **Gemini CLI** | `~/.gemini/skills/reel-clipper` | `.gemini/skills/reel-clipper` |

*(If unsure, install to **`.agents/skills/reel-clipper`** inside the current workspace, or **`~/.gemini/config/skills/reel-clipper`** if no workspace is open.)*

## 2. Clone and Copy the Skill

```bash
# macOS / Linux
git clone --depth 1 https://github.com/CaptainRaze/reel-clipper-skill.git /tmp/reel-clipper-skill
mkdir -p "<TARGET_SKILL_DIR>"
cp -r /tmp/reel-clipper-skill/skills/reel-clipper/* "<TARGET_SKILL_DIR>/"
rm -rf /tmp/reel-clipper-skill
```

```powershell
# Windows (PowerShell)
$tmp = Join-Path $env:TEMP "reel-clipper-skill"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
git clone --depth 1 https://github.com/CaptainRaze/reel-clipper-skill.git $tmp
New-Item -ItemType Directory -Force -Path "<TARGET_SKILL_DIR>" | Out-Null
Copy-Item -Recurse -Force "$tmp\skills\reel-clipper\*" "<TARGET_SKILL_DIR>\"
Remove-Item $tmp -Recurse -Force
```

*(Alternatively, run `bash install.sh` on macOS/Linux or `powershell -ExecutionPolicy Bypass -File install.ps1` on Windows from the cloned repo.)*

## 3. Verify Environment & Offer Dependency Setup

Run the bundled environment check script:

```bash
python "<TARGET_SKILL_DIR>/scripts/check_env.py"
```

- Show the user what is already installed and anything in `missing_required` / `missing_optional`.
- **Ask before installing** system packages (`ffmpeg`) or Python packages (`yt-dlp`, `faster-whisper`, `opencv-python-headless`).
- Once confirmed:
  ```bash
  pip install yt-dlp faster-whisper opencv-python-headless numpy
  ```
  and for FFmpeg:
  - Windows: `winget install Gyan.FFmpeg`
  - macOS: `brew install ffmpeg`
  - Linux (Debian/Ubuntu): `sudo apt-get update && sudo apt-get install -y ffmpeg`

## 4. Confirm Installation to the User

Once `SKILL.md` is in `<TARGET_SKILL_DIR>/SKILL.md`, reply confirming:
1. Where the skill was installed
2. Which tools are ready (`ffmpeg`, `yt-dlp`, `faster-whisper`, `opencv`)
3. How to use it immediately:
   ```text
   /reel-clipper use this skill to clip this video into reels video link "https://youtube.com/watch?v=..."
   ```
   Mention that the skill will ask for their preferred **caption language** (`English`, `Hinglish`, `Hindi`, `Other`, etc.) before clipping!
