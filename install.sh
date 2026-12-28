#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${1:-$HOME/.gemini/config/skills/reel-clipper}"

echo "Installing reel-clipper skill to: $TARGET_DIR"
mkdir -p "$TARGET_DIR"
cp -R "$SCRIPT_DIR/skills/reel-clipper/." "$TARGET_DIR/"

echo "Skill files copied!"
if command -v python3 >/dev/null 2>&1; then
  echo ""
  echo "Checking environment..."
  python3 "$TARGET_DIR/scripts/check_env.py" || true
elif command -v python >/dev/null 2>&1; then
  echo ""
  echo "Checking environment..."
  python "$TARGET_DIR/scripts/check_env.py" || true
else
  echo "Note: Python 3.10+ is required to run the video clipping scripts."
fi

echo ""
echo "Done! Try asking your AI:"
echo '  /reel-clipper use this skill to clip this video into reels video link "https://youtube.com/watch?v=..."'
