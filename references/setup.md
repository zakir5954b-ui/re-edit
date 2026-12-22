# Setup & Environment Guide

`re-edit` combines a **Python** layer (`re_edit.py` + `rea-video`) and a **Bun/TypeScript** layer (`scripts/motion/*` with Playwright Chromium and `ffmpeg-static`). Run the health check first:

```bash
python <skill>/scripts/re_edit.py doctor
```

## Quick Install

### Windows (PowerShell)
```powershell
powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup.ps1
```
Optional flags:
- `-WithOcr` — installs `rea-video[ocr]` and automatically resolves the `opencv-python` vs `opencv-python-headless` clash on Python `<= 3.12`.
- `-WithAsr` — adds `sherpa-onnx` for local speech recognition (SenseVoice / Bengali model) and speaker diarization (pyannote + 3D-Speaker).
- `-LinkSkill` — creates directory junctions (no admin needed) in existing agent skill folders (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/config/skills`, `~/.agents/skills`).

Manual prerequisite helpers on Windows:
- Python 3.10–3.14: `winget install Python.Python.3.12`
- FFmpeg + FFprobe: `winget install Gyan.FFmpeg` (reopen terminal afterward)
- Bun: `powershell -c "irm bun.sh/install.ps1 | iex"`

### macOS / Linux (Bash)
```bash
bash <skill>/scripts/setup.sh --ocr            # add --asr and/or --link as needed
```
Manual prerequisite helpers:
- macOS: `brew install ffmpeg python@3.12` and `curl -fsSL https://bun.sh/install | bash`
- Ubuntu/Debian: `sudo apt install ffmpeg python3 python3-venv` and `curl -fsSL https://bun.sh/install | bash`

## Common Setup Issues & Exact Fixes

| Problem | Fix |
|---|---|
| `opencv-python` collides with `opencv-python-headless` (Python `<= 3.12` after installing `rea-video[ocr]`) | `pip uninstall -y opencv-python && pip install --force-reinstall --no-deps "opencv-python-headless>=4.8,<5"` |
| `PermissionError` accessing `.local\share\rea-video\...` inside a restricted agent sandbox | Avoid editable installs under `.local` when running inside sandboxed agents; install `rea-video` into your normal Python `site-packages` or project `.venv` (e.g., `pip install "rea-video[ocr] @ git+https://github.com/JuneYaooo/rea-video"`). |
| `rea-video` not found on `PATH` after pip install on Windows | Check `py -0p`, install with `py -3.12 -m pip install ...`, or invoke `py -3.12 -m rea_video`. |
| Playwright Chromium missing / version mismatch | Inside `<skill>/scripts/motion/`: `bunx playwright install chromium`. |
| `ffmpeg-static` missing inside `scripts/motion/` | Inside `<skill>/scripts/motion/`: `bun install`. (System `ffmpeg` is used by `re_edit.py` and `rea-video`; `ffmpeg-static` is used by `scripts/motion/*.ts`.) |
| `rea-video pdf` cannot find Chrome/Edge | Set `REA_CHROME=/path/to/chrome` (or Edge/Chromium). |
| Slow first `rea-video decompose` | Expected once: audio separation models download to `~/.cache/rea-video/models` (override with `REA_VIDEO_MODELS`): UVR MDX-Net (~67 MB) + BandIt v2 (~149 MB). Optional ASR adds ~160 MB (SenseVoice) + ~35 MB (diarization); `--asr-lang bn` ~90 MB; `--ocr-lang ja/ko` ~10–14 MB. |
| CPU thread tuning | Set `REA_VIDEO_THREADS=N` if you need to cap or tune ONNX/OCR threads (default auto-detects up to 8). |

## Optional VLM Configuration (Improves Live-Action vs AI vs 3D Accuracy)

Not required — multimodal agents can perform visual review directly via `rea-video survey` + `rea-video review` + `apply-review`. If you want an external VLM during `decompose`:

- **Gemini (watches clips with sound):** set `GEMINI_API_KEY` (optional: `REA_GEMINI_MODEL`).
- **Any OpenAI-compatible multimodal endpoint:** set `REA_VLM_BASE_URL`, `REA_VLM_API_KEY`, `REA_VLM_MODEL`.
- **Env file:** pass `rea-video --env-file /path/to/.env decompose ... --vlm`.
- **Verify it actually worked:** check the `VLM:` line in `rea-video summary` — `ok` = worked, `partial` = some shots, `failed` / `not_configured` = treat as no VLM, `off` = not requested.

## Language & Preferences

Default `re-edit` report language follows the user's prompt (explicit request > prompt language > saved `rea-video prefs lang` > `en`). To persist defaults:
```bash
rea-video prefs lang en
rea-video prefs ocr_lang en     # en | ja | ko (leave default for mixed CJK/English)
rea-video prefs asr_lang bn     # only for Bengali speech; auto otherwise
```
