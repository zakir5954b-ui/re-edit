# Packaging, `VIDEO.md`, Remake Planning & Memory

## 1. Reading `VIDEO.md` Layer by Layer (Save ~95% Tokens)

Never dump `breakdown.json` or `report.md` into context. Read top-down:

| Layer | File | Approx. Size | Contains |
|---|---|---|---|
| L0 | `macro/VIDEO.md` front matter | ~150 tokens | `made_mix` (share by duration), `confidence`, `readers`, `source.sha256` |
| L1 | `macro/VIDEO.md` body | ~1–2k tokens | Verdict, overview, story line, remake summary, real assets, open questions, file map (`path \| ~tokens \| contents`) |
| L2 | `macro/video/timeline.md` | ~2–4k tokens | One shot/line: `story`, `seen`, `act`, `layers`, `camera`, `transition`, `overlay`, **`made~`** (inferred), **`material~`** (inferred), `remake`, `flag` (`~` = inferred; no `~` = directly observed/measured) |
| L2 topics | `macro/video/{content,cast,sound,rhythm,moments,look,packaging,remake}.md` | On demand | Open only what your current task needs; `rhythm.md` carries exact `@frame` cut/transition/keyframe indices |
| L3 | `macro/video/shots/<id>.md` | On demand | Single shot evidence, inference, prompts, keyframe refs |
| L4 | `breakdown.json`, `shots/`, `stems/`, `sfx/`, `packaging/`, `frames/` | Raw | Used programmatically by `re_edit.py` and `rea-video` |

Validate any modified package with `rea-video videomd .re-edit/<slug>/macro --check`.

## 2. Editing & Packaging Layer (`macro/packaging/`)

- **Text cues** (`text_cues` in `breakdown.json`, `packaging/timeline.json`, SRT/ASS exports):
  - `subtitle` — rolling dialogue line in a fixed lane (timeline & colours reliable; confirm font family visually).
  - `huazi` (`styled_text`) — decorative/emphatic pop-in text (large, coloured, tilted, stroked, multi-colour keyword highlight).
  - `title` — long-lived top/header text.
  - `label` — chapter cards, tags, object-tracking callouts.
  - `counter` — animated numeric counter.
  - `scene` — real text printed inside the scene (NOT an overlay!).
- **Permanent layers:** disclaimers, title bars, corner bugs spanning across cuts (add once across timeline).
- **Anchor-to-line mapping:** when rewriting copy, anchor `huazi` and stickers to the matching *spoken line/word*, **not** the original second timestamp.
- **Stickers / GIFs / PiP:** verify flagged items (`packaging/sticker_XX.jpg`) in `review_answers.json` (`packaging.stickers`: `is_overlay`, `what`; `packaging.missed` for anything missed). Tools intentionally skip emerging 3D/animation objects — only add actual post-production overlays.
- **SFX alignment:** SFX mapped to text/sticker pop-ins or cuts; deterministic-only candidates (`deterministic_anchored`) hit ~40% precision — note uncertainty unless confirmed.
- **Clean separation rule:** never bake subtitles/styled text/stickers into AI generation prompts or raw reference frames (`remake/refs/` erases them); composite them back at the end so typography stays crisp and copy stays swappable.

## 3. Remake Plan & Physical-Feasibility `adapt` Check

Keep **decomposition** (what exists, shot by shot) separate from **remake planning** (grouped into generation units, shoot sessions, and code scenes for a target model/stack).

### AI / Mixed Shots (`macro/remake/intent.yaml`)
```yaml
model: seedance-2.5          # or user's choice / `prefs engine` / default minimax-h3
generate: ai                 # ai = AI shots only (live action gets shoot plan); all = generate every shot
swaps:
  - from: original host
    to: short-haired male presenter in dark blazer
  - from: original lipstick
    to: insulated bottle
    image: /abs/path/product.jpg
adapt:                       # REQUIRED whenever swapping subjects/products! Check every physical interaction
  - at: 7.5                  # seconds in source (omit = whole segment)
    source: grabs open vest lapels and pulls outward
    why: source vest has no zipper; new jacket is zipped to the chest
    now: pinches fabric gently outward on both sides of the closed zipper without opening the jacket
```
**Workflow:**
1. Inspect target model capabilities: `rea-video models` and `rea-video models <id>` (check freshness against official docs if needed; override via `~/.rea-video/capabilities/models/<id>.yaml`).
2. Run `rea-video plan .re-edit/<slug>/macro` (optional `--strategy auto|edit|remix|keyframes|frames|text`, `--rewrite-prompts`).
3. Verify zero `❌` errors in the plan check. Write final model-tailored prompts to `macro/remake/prompts.json` (`{"G1": "..."}`) and re-run `plan`.
4. Show the user: call count, inputs per unit, `adapt` items, and check results. **Confirm before any billed generation.**

### Code-Rendered Shots (`code_render`)
- Hand `video/rhythm.md` (`@N` frame numbers — never rounded seconds!), `shots/shot_XXX.jpg`, `frames/scenes.json`, `packaging/timeline.json`, and your `micro/<id>/spec.md` (from `re_edit.py queue` + `track-video` + `easing.ts`) to the code builder (Remotion, HyperFrames, HTML/CSS/Canvas/GSAP/Three.js).
- For dark-ground particle/point-cloud/lineart scenes, `rea-video code-remake .re-edit/<slug>/macro` generates an editable quick-draft `code/` project (`spec.json`, `render.py`, `overlays.ass`, `remake.mp4`) scored with `layers.py compare` — tweak `spec.json` (`count`, `dot`, `gain`, `motion`, `glow`) or swap `points/*.json` and re-run (pass `--reset` only to discard manual edits). For rich UI/motion-graphics/illustrated scenes, build directly with `references/implementation.md` and verify through Step 7.

### Dance & Full-Body Action (`drive`)
- Flag `performance.move`, `movers`, `full_body`, `backdrop` during review.
- Run `rea-video drive .re-edit/<slug>/macro` (creates clean text-erased driving videos cut near beat pauses: `drive/seg_XX.mp4`, `seg_XX_first.jpg`, `seg_XX_music.wav`, `segments.jpg`; `--depth` if background differs heavily — note depth/clay loses facial expressions!).
- Inspect `drive/segments.jpg` for erased limbs before generating. Put results in `drive/results.json`, run `rea-video drive .re-edit/<slug>/macro --join`, then `rea-video remake`.

### Still Pan/Zoom, User Footage & Final Assembly
- `still_motion` / `static_hold`: rebuild locally from measured curves (zero model cost).
- Manual/user clips: record paths in `macro/remake/mine.json`:
  ```json
  { "results": { "3": { "video": "/abs/path/shot3.mp4" }, "G2": { "unit": "G2", "shots": [4,5,6], "video": "/abs/path/g2.mp4", "trim_to": 6.5 } } }
  ```
- Assemble on exact source frame boundaries: `rea-video remake .re-edit/<slug>/macro` (or `rea-video assemble breakdown.json results.json --overlays`). Inspect `remake/status.md` to confirm which shots are rebuilt vs placeholder and whether audio stems still need swapping.
- **Audio remake:** prepare 3 separate tracks — TTS/voice (matching tone & slot duration), BGM (matching BPM/key/mood, aligned to section cuts), and SFX (placed on motion entry/peak/exit; tonal SFX tuned to BGM key).

## 4. Persistent Memory (`prefs`, `correct`, `memory`)

Only record explicit user corrections/preferences (never your own guesses):
```bash
rea-video correct .re-edit/<slug>/macro --shots 3,5 --label stop_motion --note "<user's exact words>"
rea-video prefs engine kling2.1
rea-video prefs lang en
rea-video prefs --note "Prefer Remotion and concise reports"
rea-video memory [--export-labels eval/user_labels.yaml]
```

## 5. Neutral Tool Options (Mention Only When User Wants to Build/Remake)

Do **not** list remake tools for pure identification questions ("is this AI?"). When the user wants to remake/build, list relevant options concisely and neutrally:
- **Code/motion rebuild (free/open-source frameworks):** direct HTML/CSS/Canvas/SVG/Three.js, [Remotion](https://www.remotion.dev) (React-based, Node.js; commercial license check for companies), or [HyperFrames](https://github.com/heygen-com/hyperframes) (HTML/CSS-to-MP4, Apache-2.0, Node.js 22+).
- **Local particle/lineart draft:** `rea-video code-remake` (Python/OpenCV, free).
- **Local AI-shot pipeline:** [capsule-cinema](https://github.com/JuneYaooo/capsule-cinema) (your own models/keys, billed per model call; always `--dry-run` first).
- **DIY / NLE editing:** shoot/edit in Premiere, DaVinci Resolve, CapCut, After Effects, or generate manually in any video model and stitch with `rea-video remake` / `assemble`.
- **Hosted AI video editors:** e.g. multi-track web/desktop AI editors if the user prefers zero local model setup (note account/credit costs honestly).
