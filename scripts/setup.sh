#!/usr/bin/env bash
# Unified setup for re-edit on macOS / Linux.
# Usage: bash scripts/setup.sh [--ocr] [--asr] [--link]
set -euo pipefail

WITH_OCR=0
WITH_ASR=0
LINK_SKILL=0
for arg in "$@"; do
  case "$arg" in
    --ocr) WITH_OCR=1 ;;
    --asr) WITH_ASR=1 ;;
    --link) LINK_SKILL=1 ;;
    -h|--help) echo "Usage: bash scripts/setup.sh [--ocr] [--asr] [--link]"; exit 0 ;;
    *) echo "Unknown flag: $arg" >&2; exit 1 ;;
  esac
done

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_ROOT="$(cd "$HERE/.." && pwd)"
MOTION_DIR="$HERE/motion"

PY="${PYTHON_BIN:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "python3 (>= 3.10) is required" >&2
  exit 1
fi

EXTRAS=""
if [ "$WITH_OCR" -eq 1 ] && [ "$WITH_ASR" -eq 1 ]; then EXTRAS="[ocr,asr]"
elif [ "$WITH_OCR" -eq 1 ]; then EXTRAS="[ocr]"
elif [ "$WITH_ASR" -eq 1 ]; then EXTRAS="[asr]"
fi

echo "== re-edit setup =="
echo "Skill root: $SKILL_ROOT"
"$PY" -m pip install --upgrade "numpy>=1.24,<3" "opencv-python-headless>=4.8,<5"
"$PY" -m pip install "rea-video${EXTRAS} @ git+https://github.com/JuneYaooo/rea-video"

if [ "$WITH_OCR" -eq 1 ] && "$PY" -c "import sys; raise SystemExit(0 if sys.version_info < (3,13) else 1)"; then
  "$PY" -m pip uninstall -y opencv-python >/dev/null 2>&1 || true
  "$PY" -m pip install --force-reinstall --no-deps "opencv-python-headless>=4.8,<5"
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "WARNING: ffmpeg missing (macOS: brew install ffmpeg | Ubuntu: sudo apt install ffmpeg)" >&2
fi

if ! command -v bun >/dev/null 2>&1; then
  echo "WARNING: bun missing (https://bun.sh)" >&2
else
  bash "$MOTION_DIR/setup.sh"
fi

if [ "$LINK_SKILL" -eq 1 ]; then
  for d in "$HOME/.claude/skills" "$HOME/.codex/skills" "$HOME/.gemini/config/skills" "$HOME/.agents/skills"; do
    if [ -d "$d" ] && [ ! -e "$d/re-edit" ]; then
      ln -s "$SKILL_ROOT" "$d/re-edit"
      echo "Linked skill: $d/re-edit -> $SKILL_ROOT"
    fi
  done
fi

"$PY" "$HERE/re_edit.py" doctor
