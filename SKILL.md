---
name: re-edit
description: Reverse-engineer, rebuild, and frame-by-frame verify any video, edit, motion graphic, or web/3D animation end to end. Combines full-video forensic breakdown (shot-by-shot classification across 11 production types, AI-edit detection, cuts and transitions, OCR overlays/subtitles/stickers, audio stems/BPM/key/SFX/beat-sync, live-action camera/lighting/grade, real-material inventory, special moments/reveals, VIDEO.md 4-layer spec, and remake/adapt planning) with frame-accurate motion cloning and closed-loop verification (virtual clock, WebGL/WebGPU/Canvas2D/three.js shader and uniform tracing, DOM tracking, CV-to-track easing/spring fitting on raw MP4s, pixelmatch diffs, activity curves, side-by-side contact sheets, and macro+micro dual pass/fail gates). Use whenever the user shares a video, recording, GIF, Lottie/Rive export, or live URL and asks how it was made, whether it is AI, how it is edited, to clone/copy/replicate/recreate/port a section, widget, animation, scene, effect, or whole video, to match timing/easing/cuts/transitions/style, to grab highlights or explain a magic trick/reveal, or to add their own copy/content/product on top.
---

# re-edit

Reverse-engineer **what every shot and layer is made of**, **how every element moves**, rebuild it in the user's stack, and **prove both the edit and the motion match** with numbers and side-by-side contact sheets. Never stop at "it looks about right", and never guess what you did not inspect.

This skill unifies macro video forensics (shot-level production breakdown, audio, packaging, remake planning) and micro motion verification (exact curves, shaders, virtual-clock capture, frame-by-frame diffing) behind one workflow and one workspace — plus a CV-to-track easing bridge and dual macro+micro verification gate so video remakes get the same quantitative proof as web animation clones.

## 1. Mode Router (Auto-Detect — Never Ask the User to Name Sub-Tools)

Pick the mode from the user's request and state it (plus fidelity level) in your first reply:

| Mode | Trigger examples | Run |
|---|---|---|
| **`full-video`** | "How was this video made?", "Is this AI?", "Break down this edit", "Remake this reel/short", "Explain this magic trick / find highlights" | Macro Pipeline (Step 2) → Visual Review (Step 3) → Packaging/Audio/Materials → Remake Plan (Step 6) → Macro Verify if rebuilt (Step 7) |
| **`motion-clone`** | "Clone this hero/card/shader from URL", "Match this GIF/clip animation exactly", "Port this 3D globe / marquee / hover effect" | Fidelity Level → Capture/Extract (Step 4) → `spec.md` (Step 5) → Build in user's stack (Step 6) → Micro Verify Loop ≤ 5 rounds (Step 7) |
| **`hybrid-video-motion`** *(default for video remakes with graphics/motion)* | "Recreate this video edit", "Rebuild this launch video / explainer in Remotion/HyperFrames", "Clone this site's animation and drop it into our edit" | Macro Pipeline (Step 2–3) → `re_edit.py queue` auto-queues every `code_render`, `anim_2d`, `still_motion`, `cg_3d`, animated overlay/caption, and non-cut transition → Micro Motion Extract + `track-video` + `easing.ts` (Step 4–5) → Build/Assemble (Step 6) → **Dual Macro + Micro Verify Loop** (Step 7) |
| **`verify-only`** | "Compare my edit/remake against the reference", "Why does my animation feel off?" | `re_edit.py verify-edit` + `scripts/motion/compare.ts` + `sheet.ts compare` + `easing.ts --compare-track` (+ `gl.ts compare` if canvas/3D) |

## 2. Fidelity Contract

Declare one fidelity level before any capture or edit plan (determines pass criteria in `references/verification.md`):

| Level | When | Must match | May differ |
|---|---|---|---|
| **`motion-faithful`** *(default)* | "same feel/timing", "clone this edit with our brand/copy", "make ours move like theirs" | Trigger/cuts (`±2` frames or `±0.08 s`), sequence & order, stagger (`±0.04 s`), easing family (RMSE `≤ 0.05` or `meanAbsDiff ≤ 5%`), travel distance (`±10%` relative to size), layout proportions | Copy, colours, fonts, brand assets, swapped subjects/products |
| **`pixel-faithful`** | "1:1", "exact", "pixel-perfect", "every detail should match" | Everything above + fonts, sizes, colours, spacing, radii, shadows, assets; mean frame mismatch `≤ 2%`, no frame `> 5%`, rest frames `≤ 0.5%` | Nothing the user did not ask to change |
| **`mixed`** | "clone X and add Y", "same reel structure with our product" | Cloned shots/regions at one of the levels above (`--region` for added UI; `intent.yaml` `swaps`+`adapt` for swapped subjects) | Additions — isolated, described, verified not to break cloned timing |

Narrow the scope strictly to what the user asked for (one section, one widget, one shot, or a time range like `0:12–0:15`).

## 3. Unified Workspace (`.re-edit/<slug>/`)

Keep every artifact in `.re-edit/<slug>/` inside the user's project (add `.re-edit/` to `.gitignore` unless they want evidence committed):

```text
.re-edit/<slug>/
  manifest.json            # source, mode, fidelity, target stack, tool versions, linked shots
  macro/                   # rea-video output (when video mode runs)
    VIDEO.md               # L0 card + L1 overview & token-sized file map (read FIRST)
    video/                 # L2 topic files (timeline.md, rhythm.md, sound.md, packaging.md, look.md, cast.md, remake.md, moments.md, shots/<id>.md)
    breakdown.json         # full Video IR (never paste wholesale into chat or context)
    shots/  stems/  sfx/  packaging/  frames/  code/  remake/  survey/  moments/
    storyboard.jpg  audio.png  report.html
  micro/
    queue.json             # auto-generated by `re_edit.py queue` from macro breakdown
    <id>/                  # per shot, overlay, transition, or standalone web/UI target
      spec.md              # element × property timeline contract
      ref/                 # frames/, frames.json, inspect.json, track.json, gl/, gl-track.json, assets/, sheets/
      clone-N/             # identical capture settings as ref/
      compare-N/           # report.json, report.md, diff/, sheets/
  verify/
    report.md  report.json # unified Dual Gate (macro cuts/audio + micro motion/pixels)
```

`<skill>` below is the directory containing this `SKILL.md`.

## 4. Non-Negotiable Principles

1. **Read before claiming.** Never state live-action vs AI, font name, transition type, or easing curve without looking at the frames/sheets or reading the trace.
2. **Separate observation from inference.** Mark every claim with its source: measured (`breakdown.json`, `track.json`, `gl-track.json`, `easing.ts`), seen (`shot_XXX.jpg`, `sheet-NN.png`, timestamp), heard (`stems/`, `sound.md`), or inferred.
3. **Same setup on both sides.** Reference and clone captures must share viewport, scale, crop, fps, trigger, duration, pre-roll, clock, seed, and GPU mode. `compare.ts` warns on mismatch — fix capture before editing code.
4. **Never lose `rea-video`'s forensic guardrails:**
   - Do not classify by art style alone (3D-cartoon style can be Blender *or* AI video — check deformation, flicker, geometry stability).
   - Text drawn as part of a `code_render` scene is the *picture*, not an overlay layer.
   - Real user materials (filmed footage, photos, screenshots, screen recordings, embedded clips) are **never** marked "can be AI-generated".
   - Missing metadata is **not** evidence against AI (social platforms strip metadata).
   - Never call billed AI generation (`remake-run`, paid APIs) before showing the plan/cost and getting explicit user confirmation.
   - When swapping subjects/products in `intent.yaml`, check physical feasibility per shot (`adapt` entries) — never blindly copy actions that fail on the new subject.
5. **Never lose `reanimate`'s verification discipline:**
   - Do not judge motion from first and last frames alone — easing lives in the middle frames; inspect every sheet.
   - Use `--clock virtual --seed 1` for canvas, WebGL, WebGPU, particles, and JS-driven animations; read shaders/constants from `gl/shaders/` and `gl/gl.json` before writing GLSL.
   - Max **5 verification rounds**. If a row still fails after 5 rounds or hits a real limit (missing font, proprietary shader/model, approximated spring), stop and report the exact numbers and reason. Never silently loosen thresholds.
6. **Follow the user's language.** Order: explicit request > prompt language > `rea-video prefs lang` > English. Keep source quotes and JSON schema keys intact.
7. **Respect IP and source boundaries.** Recreate structure, pacing, layout, and motion techniques; never copy proprietary footage, music, logos, or scripts without permission. Never bypass logins or download restrictions — ask the user for a local recording when a link is gated or unsupported.

## 5. Step-by-Step Workflow

### Step 0 — Setup & Environment Check
Run once per machine (and when a tool fails):
```bash
# Unified health check (Python, rea-video, OpenCV headless, Bun, Playwright, ffmpeg, OCR/ASR/VLM)
python <skill>/scripts/re_edit.py doctor
```
If anything is missing, read `references/setup.md` and run `scripts/setup.ps1` (Windows) or `bash scripts/setup.sh` (macOS/Linux).

### Step 1 — Scope & Initialize
```bash
python <skill>/scripts/re_edit.py init "<url-or-file>" --slug <slug> --fidelity motion-faithful
```
If the user gave a video URL from a site requiring login or unsupported download, ask for the local file/screen recording and continue scoping everything else. For `full-video` / `hybrid-video-motion`, also check persistent memory: `rea-video memory`.

### Step 2 — Macro Video Decompose *(skip for pure web/UI `motion-clone`)*
Read `references/video-forensics.md` before interpreting results.
```bash
# 1) Optional/recommended when multimodal agent has no external VLM: survey cuts/transitions/keyframes first (JEV loop)
rea-video survey "<video>" -o .re-edit/<slug>/macro

# 2) Full deterministic decomposition (+ --vlm if configured, --lang en|zh, --ocr-lang en|ja|ko, --asr-lang bn)
rea-video decompose "<video>" -o .re-edit/<slug>/macro --lang en

# 3) Compact summary — check the `VLM:` line (failed / not_configured == VLM off!)
rea-video summary .re-edit/<slug>/macro/breakdown.json
```
**Token-efficient reading order:** read `macro/VIDEO.md` first (~1–2k tokens) → `macro/video/timeline.md` → specific `macro/video/<topic>.md` (`rhythm.md`, `sound.md`, `packaging.md`, `look.md`, `cast.md`, `moments.md`, `remake.md`) → `macro/video/shots/<id>.md` only for shots needing verification. **Never** dump `breakdown.json` or `report.md` whole into context.

### Step 3 — Mandatory Multimodal Visual Review *(skip if no macro run)*
If you can view images, **always** run this — even when a VLM ran (verify independently; VLMs fabricate reasons):
```bash
rea-video review .re-edit/<slug>/macro
# Inspect storyboard.jpg, audio.png, high-priority shots/shot_XXX.jpg, packaging/sticker_XX.jpg
# Use `rea-video tiles <video> --start S --end E --every 0.1 --grid -o ...` for close-ups
# Fill review_answers.json: label_probs, evidence, description, narrative, performance (+ move/movers for dance/action),
#   cast, story, aspects (for live action), overlay_text, same_clip_as, split_suggestion, packaging.stickers/text/missed
rea-video apply-review .re-edit/<slug>/macro --by <agent-name>
rea-video summary .re-edit/<slug>/macro/breakdown.json
```
If you **cannot** view images and `VLM:` is off/failed: follow the blind-agent rules in `references/video-forensics.md` — state at the top of your reply that live-action vs AI could not be determined, do not override tool labels, and explain how to enable a VLM.

For magic tricks, twists, climaxes, or continuity errors (or when asked for highlights): run `rea-video moments .re-edit/<slug>/macro` (iterating on its visual Q&A until done). If the user corrects a label or states a lasting preference: record with `rea-video correct` / `rea-video prefs` (see `references/packaging-and-remake.md`).

### Step 4 — Auto-Queue & Micro Motion Capture
Read `references/capture-and-trace.md` (and `references/webgl-and-3d.md` for canvas/WebGL/WebGPU/3D).

- **From macro breakdown (`hybrid-video-motion`):** auto-generate the micro motion queue and starter specs:
  ```bash
  python <skill>/scripts/re_edit.py queue .re-edit/<slug>
  ```
  Reads `breakdown.json` (+ `frames/scenes.json`, `packaging/timeline.json`), queues every `code_render`, `anim_2d`, `still_motion`, `cg_3d`, animated overlay/caption, and non-cut transition with exact `@frame` ranges and recommended verification flags (e.g., `--blur 4` for particle/lineart shots).
- **Live website (DOM / CSS / JS / Canvas / WebGL / 3D):**
  ```bash
  bun <skill>/scripts/motion/capture.ts --url "<url>" --out .re-edit/<slug>/micro/<id>/ref \
    --viewport 1440x900 --selector "<css>" --trigger load|scroll|hover|leave|move|drag|click|none \
    --duration 3000 --track "<moving css>" [--clock virtual --seed 1 --gl --assets]
  ```
  For canvas/WebGL/3D, inspect `gl/summary.md` (`bun <skill>/scripts/motion/gl.ts summary <ref>`).
- **Video shot / GIF / screen recording (CV-to-track bridge!):**
  ```bash
  # High-fps frames + labelled filmstrip sheets
  bun <skill>/scripts/motion/frames.ts --in "<video>" --out .re-edit/<slug>/micro/<id>/ref/frames \
    --fps 25 --start <S> --end <E> [--crop x,y,w,h]
  bun <skill>/scripts/motion/sheet.ts filmstrip --frames .re-edit/<slug>/micro/<id>/ref/frames \
    --out .re-edit/<slug>/micro/<id>/ref/sheets

  # NEW bridge: track foreground / camera / cropped region directly into reanimate track.json!
  python <skill>/scripts/re_edit.py track-video --in "<video>" \
    --out .re-edit/<slug>/micro/<id>/ref/track.json --start <S> --end <E> --fps 25 \
    --mode auto|fg|camera|region [--crop x,y,w,h] --smooth 3
  ```
- **Lottie / Rive / prototype export:** read Lottie JSON directly as ground truth (`fr`, `ip`/`op`, `ks` tracks); treat `.riv` and MP4 prototype exports via the video path.

Read **every** generated contact sheet (`sheet-NN.png`).

### Step 5 — Write the Motion Spec (`micro/<id>/spec.md`)
Read `references/motion-spec.md`. Fill one row per element per property (trigger, start ms, duration ms, delay/stagger, from → to, easing, source). Pull numbers in order of preference:
1. `inspect.json › animations` / `keyframes` (CSS/WAAPI exact declarations)
2. `easing.ts` on `track.json` (DOM *or* CV-tracked video!) or `gl-track.json --channel <key>`
3. `macro/frames/scenes.json` + `macro/video/rhythm.md` (`@N` exact frame numbers) + `macro/packaging/timeline.json`
4. Direct frame-by-frame reading on filmstrip sheets

Every `?` in `spec.md` means reading is not finished.

### Step 6 — Build / Plan the Remake
Read `references/implementation.md` (motion/code builds) and/or `references/packaging-and-remake.md` (AI shots, live shoots, dance/action `drive`, audio, overlays, assembly).

- **Code-rendered shots, UI animations, animated captions, 3D scenes:** match the user's stack (CSS / WAAPI / Framer Motion / GSAP / Three.js / Remotion / HyperFrames). Align keyframes to exact source `@frame` numbers when rebuilding video shots. Keep overlays separate from generated footage. Optional fast particle/lineart draft: `rea-video code-remake .re-edit/<slug>/macro`.
- **Still pan/zoom & held frames:** rebuild locally from measured motion parameters (no AI model calls).
- **AI / live-action / avatar / film footage / stop-motion:** follow `intent.yaml` → `rea-video models <id>` → `rea-video plan` (checking `adapt` physical feasibility for any subject swap) → final `prompts.json` → re-run `plan` until zero errors → present plan & cost before any billed call.
- **Dance / full-body action:** `rea-video drive .re-edit/<slug>/macro` → inspect `segments.jpg` → generate → `drive --join`.
- **Assembly:** put user/generated clips into `remake/mine.json` → `rea-video remake .re-edit/<slug>/macro` (or `assemble --overlays`).
- Expose every rebuilt web/Remotion/HTML shot at a capturable route matching the reference viewport/fps/trigger.

### Step 7 — Dual Closed-Loop Verification (Macro + Micro)
Read `references/verification.md`. Repeat up to **5 rounds**; fix the single smallest root cause each round.

- **Micro shot/component check (same command as `ref/`, swapping URL/file and `--out clone-N`):**
  ```bash
  bun <skill>/scripts/motion/compare.ts --ref <ref>/frames --clone <clone-N>/frames --out <compare-N> [--blur 4] [--region x,y,w,h]
  bun <skill>/scripts/motion/sheet.ts compare --ref <ref>/frames --clone <clone-N>/frames --diff <compare-N>/diff --out <compare-N>/sheets --every 2
  bun <skill>/scripts/motion/easing.ts --track <clone-N>/track.json --selector "<sel>" --prop <prop> --compare-track <ref>/track.json
  # For canvas / WebGL / WebGPU / 3D:
  bun <skill>/scripts/motion/gl.ts compare --ref <ref> --clone <clone-N>
  ```
- **Macro full-video check (cuts, transitions, duration, fps, resolution, worst shots, audio LUFS/sync/beat-cut alignment):**
  ```bash
  python <skill>/scripts/re_edit.py verify-edit --ref "<ref-video>" --clone "<remake-video>" \
    --breakdown .re-edit/<slug>/macro/breakdown.json --out .re-edit/<slug>/verify --with-audio
  ```
Inspect **every** compare sheet visually every round. Numbers locate *that* something is off; sheets show *what*.

### Step 8 — Standalone Final Report
Your final message must stand alone:
- Mode, fidelity level, what was analyzed/cloned, and what was added or swapped.
- For `full-video` / `hybrid`: one-line verdict, content & cast, narrative line, shot table (observed vs inferred separated), camera/lighting/editing (live action), packaging layer, audio (stems/BPM/key/SFX/source caveats), real materials to supply, uncertain points, remake plan (by generation unit / shoot session / code scene), and `macro/report.html` path (`rea-video pdf` if PDF requested).
- For `motion-clone` / `hybrid`: destination code files, how to trigger, last-round verification table (timing err, easing ref → clone, mean/worst mismatch, GL channels if any, cut F1 & audio sync if full video, PASS/FAIL), embedded/linked compare sheet paths, and any residuals with exact numbers and reasons.
- Mention neutral remake tooling options (HTML/CSS/GSAP/Three.js, Remotion, HyperFrames, local `code-remake`, `capsule-cinema`, manual DIY/NLE, AI editors) only when the user wants to remake/build, not for pure "is this AI?" queries.

## 6. Reference Playbooks (Read Before Executing That Phase)

| File | Read when |
|---|---|
| `references/setup.md` | First run, missing dependency, Windows/macOS install, `cv2` conflict, OCR/ASR/VLM config |
| `references/video-forensics.md` | Any `full-video` / `hybrid` run: 11 shot types, `ai_edits`, confusion matrix, transitions, review/fusion/transcode/blind-agent rules, `moments`, `audio`, `materials`, live-action `aspects` |
| `references/packaging-and-remake.md` | Overlays/stickers/subtitles, `VIDEO.md` schema, `intent.yaml` + `adapt`, `plan` + `prompts.json`, `drive`, `code-remake`, `remake`/`assemble`, `memory`/`prefs`/`correct`, neutral tool matrix |
| `references/capture-and-trace.md` | Capturing any live URL, video, GIF, Lottie/Rive/prototype, or running `track-video` |
| `references/motion-spec.md` | Writing `spec.md`, fitting easings/springs, reading filmstrip sheets, bridging macro rhythm/packaging into micro specs |
| `references/webgl-and-3d.md` | Any `<canvas>`, WebGL 1/2, WebGPU, three.js, Pixi, Babylon, PlayCanvas, OGL, shader, or 3D scene |
| `references/implementation.md` | Building animations in CSS, WAAPI, Framer Motion, GSAP, Three.js, Remotion, or HyperFrames |
| `references/verification.md` | Dual Gate pass criteria, `verify-edit` / `compare.ts` / `gl.ts` reading, failure→fix tables, report templates |
