# re-edit

**Reverse-engineer, rebuild, and frame-by-frame verify any video edit, motion graphic, or web/3D animation — with one skill.**

`re-edit` fuses two complementary workflows into a single AI coding-agent skill and CLI:

1. **Macro video forensics** (inspired by & built around [`JuneYaooo/rea-video`](https://github.com/JuneYaooo/rea-video), Apache-2.0): shot-by-shot classification across 11 production types, AI-edit detection, cuts & transitions, OCR subtitles/styled text/stickers, audio stems/BPM/key/SFX/beat-sync, live-action lighting/camera/grade, real-material inventory, special moments/reveals, `VIDEO.md` 4-layer packages, and remake/adapt planning.
2. **Micro motion & shader cloning** (bundling [`NiazMorshed2007/reanimate`](https://github.com/NiazMorshed2007/reanimate) motion scripts under `scripts/motion/`, MIT): deterministic virtual-clock capture, WebGL/WebGPU/Canvas2D/three.js tracing, DOM tracking, 23-preset cubic-bezier & spring curve fitting, pixelmatch diffs, activity curves, and Chromium-rendered side-by-side contact sheets.

Plus **3 new bridges** neither tool had alone:
- **`re_edit.py queue`** — auto-queues every `code_render`, `anim_2d`, `still_motion`, `cg_3d`, animated overlay/caption, and non-cut transition from `breakdown.json` into `.re-edit/<slug>/micro/` with starter `spec.md` contracts and `@frame` indices.
- **`re_edit.py track-video`** — OpenCV-to-`reanimate` bridge (`fg` / `camera` / `region` / `auto`) that turns raw `.mp4`/`.mov`/`.webm`/`.gif` shots into `track.json`, unlocking **`easing.ts` curve fitting on any video**, not just live websites.
- **`re_edit.py verify-edit`** — Dual Macro + Micro verification gate checking container parity, cut-boundary F1 (`±frames`), per-shot mismatch/PSNR/activity correlation (worst shots ranked first), and optional audio duration / onset sync offset / LUFS loudness delta.

---

## Architecture

```mermaid
flowchart TD
    A["Input: Video / GIF / Lottie / Rive / Live URL"] --> B["re_edit.py init (.re-edit/slug/)"]
    B -->|"Video"| C["Macro: rea-video survey + decompose + review"]
    B -->|"Web / 3D URL"| D["Micro: capture.ts --clock virtual --gl --assets"]
    C --> E["re_edit.py queue (auto-links VIDEO.md -> micro specs)"]
    E --> F["frames.ts + re_edit.py track-video -> track.json"]
    D & F --> G["easing.ts + spec.md"]
    G --> H["Build / Remake (Remotion, HyperFrames, CSS/GSAP/Three.js, AI, DIY)"]
    H --> I["Dual Verify: verify-edit (cuts + audio + worst shots) + compare.ts + gl.ts + sheet.ts"]
    I -->|"FAIL (<= 5 rounds)"| H
    I -->|"PASS / Residual Report"| J["Standalone Report + Side-by-Side Sheets"]
```

## Quick Install

### Windows (PowerShell)
```powershell
git clone https://github.com/zakir5954b-ui/re-edit.git
cd re-edit
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -WithOcr -LinkSkill
```
Add `-WithAsr` for local speech recognition & speaker diarization (`sherpa-onnx`).

### macOS / Linux
```bash
git clone https://github.com/zakir5954b-ui/re-edit.git
cd re-edit
bash scripts/setup.sh --ocr --link
```
Add `--asr` for local speech recognition & speaker diarization.

### Check Health Anytime
```bash
python scripts/re_edit.py doctor
```

## Usage

Once linked into your agent's skill directory (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/config/skills`, `~/.agents/skills`), just describe what you want — **no need to mention any sub-skills**:

- *"Break down `launch.mp4`, tell me how every shot was made, and rebuild the motion graphics in Remotion."*
- *"Clone this hero animation from `https://example.com` and verify it frame by frame."*
- *"Make our intro move and cut just like `ref.mp4`, with our own copy and product."*
- *"Compare `remake.mp4` against `ref.mp4` and tell me which shots and cuts are off."*

### Direct CLI Cheatsheet
```bash
python scripts/re_edit.py doctor
python scripts/re_edit.py init ref.mp4 --fidelity motion-faithful
python scripts/re_edit.py queue .re-edit/ref
python scripts/re_edit.py track-video --in ref.mp4 --out .re-edit/ref/micro/shot_001/ref/track.json --start 0 --end 2.5 --fps 25 --mode auto --smooth 3
bun scripts/motion/easing.ts --track .re-edit/ref/micro/shot_001/ref/track.json --selector subject --prop translateY
python scripts/re_edit.py verify-edit --ref ref.mp4 --clone remake.mp4 --breakdown .re-edit/ref/macro/breakdown.json --out .re-edit/ref/verify --with-audio
python scripts/re_edit.py status .re-edit/ref
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Layout

```text
re-edit/
  SKILL.md                  # Unified router, fidelity contract & non-negotiable rules
  references/               # 8 deep playbooks (setup, video-forensics, packaging-and-remake,
                            #   capture-and-trace, motion-spec, webgl-and-3d, implementation, verification)
  scripts/
    re_edit.py              # Unified Python CLI (doctor, init, queue, track-video, verify-edit, status)
    setup.ps1 / setup.sh    # Cross-platform installers
    motion/                 # Bun/TS capture, GL/3D tracer, easing fit, compare & sheet tools (MIT)
  tests/test_re_edit.py     # End-to-end synthetic video + Bun easing bridge tests
  LICENSE / NOTICE / THIRD_PARTY_NOTICES.md
```

## Credits & Licensing

Original `re-edit` code, skill docs, and bridge tools are licensed under **MIT** (see [LICENSE](LICENSE)).

Built with full attribution to:
- **[`JuneYaooo/rea-video`](https://github.com/JuneYaooo/rea-video)** — Apache License 2.0 (see [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). Installed as an upstream Python dependency; not vendored here.
- **[`NiazMorshed2007/reanimate`](https://github.com/NiazMorshed2007/reanimate)** — MIT License (`Copyright (c) 2026 Niaz Morshed`, verbatim license retained at [scripts/motion/LICENSE-reanimate](scripts/motion/LICENSE-reanimate)).
