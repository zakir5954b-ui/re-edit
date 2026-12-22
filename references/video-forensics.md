# Video Forensics Reference (Macro Decomposition)

Complete shot-classification, transition, review-fusion, audio, material, and special-moment rules for `full-video` and `hybrid-video-motion` runs.

## 1. The 11 Core Shot Types

Classify every shot's underlying base picture into one of 11 labels:

| Label | Meaning | Typical Evidence | Default Remake Route |
|---|---|---|---|
| `live_action` | Filmed footage shot by the creator/client | Sensor noise `σ > 1`, temporal noise `> 0.8`, static-pixel ratio `< 0.55`, handheld jitter, native `60 fps`, camera metadata | Shoot plan (lighting + gear) or AI approximation if user chooses |
| `ai_video` | AI-generated video | Photo-like texture without sensor noise, `24→30` duplicate frames or interpolation cadence, smooth floating camera, warping hands/text/edges, texture boil | AI generation unit (multi-shot or first/last-frame) |
| `avatar` | Digital human / talking-head avatar | Fixed frontal camera, only mouth/head animate, audio-driven | TTS/voice clone + avatar driver |
| `cg_3d` | True 3D render | Clean/flat materials, non-frozen background, stable geometry, no warping/boil, consistent shadows/physics | Blender/C4D/Three.js (trace with `--gl` if web URL exists) or AI approx |
| `code_render` | Code/template/motion-graphics render | Flat blocks `> 20%`, `< 70` colours, axis-aligned edges; frozen background with local animated elements; smooth gradients/glow/shader fields; dark-ground particles/lines | **Send to Micro Motion Pipeline** → rebuild in Remotion / HyperFrames / HTML-CSS-Canvas-Three.js & verify |
| `screen_capture` | Screen recording, screenshot, or **gameplay with HUD** | Light UI panels with dense small text, low saturation, full-page scroll; *or* live game with HP bar, minimap, crosshair, damage numbers | Real screen/game recording by user (list exact UI/game & HUD) |
| `still_motion` | Still image with pan/zoom (Ken Burns) | Rigid whole-frame transform inliers `> 95%`, residual `< 0.3 px`, no residual after compensation, no `24 fps` cadence | **Send to Micro Motion (`--mode camera`)** → rebuild locally with exact zoom/pan curve |
| `static_hold` | Held/frozen frame | `≥ 85%` frames pixel-identical | Single image hold (if flat graphic card, classify as `code_render` instead) |
| `anim_2d` | 2D character/cel/rigged animation | **Eyes only** (tools cannot detect): stable lines/flat fills, rigged/frame-by-frame character acting, often animated on twos | Character sheet + keyframes or AE/Live2D/Spine; verify timing with Micro pipeline |
| `stop_motion` | Physical stop-motion | **Eyes only**: real tactile materials (clay, felt, paper), stepped cadence, slight flicker, constant real-world lighting | Physical shoot (~12 fps locked camera); AI only approximates |
| `film_footage` | Movie/TV/short-drama clip cut into the edit | **Eyes only** (tools give clues: letterbox bars, `24/25 fps` source): recognizable actors/shows, crew-scale lighting/sets/extras, watermark/logo, clean scene text | Obtain licensed source clip (flag copyright!) or reshoot/AI approx |

Notes:
- `anim_2d` / `stop_motion` / `film_footage` rely on visual review. If only one reviewer (VLM *or* agent) judged it, mark **needs confirmation**.
- `live_action` is strictly footage filmed by the creator/client — never clips from movies, dramas, or TV shows (`film_footage`).
- Stock b-roll (aerials, skylines, generic hands/office): flag in `description` as *suspected stock footage* and list separately from creator-shot originals.

## 2. AI Post-Processing on Live/Stop-Motion (`ai_edits`)

When base footage is `live_action` or `stop_motion`, inspect for secondary AI edits:

| `kind` | Visual Clues | Remake Step |
|---|---|---|
| `face_swap` | Flickering hairline/jaw edges, face vs neck skin/light mismatch, profile drift | Video-edit face replacement |
| `lip_sync` | Mouth/chin desync, soft teeth, localized quality shift around lips | Lip-sync dubbing pass |
| `restyle` | Human motion with anime/oil/clay look, drifting frame-to-frame texture | Video-to-video restyle |
| `outfit_swap` | Shimmering fabric texture, soft arm/garment seam | Try-on reference + video edit |
| `bg_replace` | Hair halo/aliasing, mismatched light direction or perspective | Green screen / mattes / video edit |
| `object_edit` | Flickering added/removed object edges, missing contact shadows | Inpainting / video edit |
| `beautify` | Over-smoothed skin, curved background lines near face | Standard beauty filter |

## 3. High-Risk Confusion Matrix (Check Explicitly During Review)

1. **Live action vs AI video:** live has frame-varying grain, clean hands/text/background faces, natural physics. AI has over-perfect skin/light, garbled background text, boiling edges, floaty motion, end-of-shot freezes. Compare `24 fps` source cadence vs native `60 fps` (watch `sharp_period_ac > 0.45` for AI interpolation to `60 fps`).
2. **Cartoon 3D AI vs real 3D render:** real 3D has locked geometry/materials, physical cloth/hair, exact loops, low colour count. AI 3D subtly morphs objects, flickers textures, photo-like colour count (`> 100`).
3. **Dark-background particle graphics vs 3D / AI / night footage:** particles/point-clouds/wireframes on near-black ground = **`code_render`** (no continuous shaded surfaces). Describe *what shape* particles form, colour, flow/morph/orbit direction, callouts, and counters — never just "particle background".
4. **Code gradients / glow / shader fields vs 3D render:** smooth colour gradients, glassmorphism, neon type, CSS 3D flips, plasma/fractal shaders with no material micro-texture = **`code_render`**, even when the whole frame moves. (Heavy film grain `σ ≥ 3` over a flat poster can fool tools — inspect with eyes.)
5. **Code render vs screen capture:** large brand typography, vector sharpness, entrance animation = `code_render`. Light dense small UI controls scrolled/zoomed = `screen_capture`. Embedded screenshot inside a code template = `code_render` base + screenshot listed in real materials.
6. **`still_motion` vs slow AI push-in:** `still_motion` renders every timeline frame uniquely with zero `24→30` duplicate cadence. AI push-in keeps `24 fps` duplicates and subtle breathing/blinking.
7. **2D animation vs code motion vs AI anime:** character acting + locked lines + animated on twos = `anim_2d`. Text/UI/shape choreography with no character acting = `code_render`. Drifting lines/morphing details = `ai_video`.
8. **Stop-motion vs AI stop-motion:** real fingerprints/fuzz + constant lighting + physical stepped jitter = `stop_motion`. Changing clay texture across frames = `ai_video`.
9. **Film footage vs AI short drama vs self-shot:** crew sets, extras, legible signage, logos, multi-cam shot-reverse-shot = `film_footage`. Over-perfect similar faces, bad hands/text, sparse blurry backgrounds, 5–10 s solo close-ups = `ai_video` (disclaimers like "dramatized" appear on both — not standalone proof).
10. **Gameplay vs CG trailer:** HUD elements (health bar, minimap, crosshair, damage numbers, chat) = **`screen_capture`** (note game name & HUD layout). Cinematic trailer without HUD = `cg_3d`.
11. **Motion comic (`manhua`):** pan/zoom only on static panels = `still_motion`; local blink/hair/mouth animation = `anim_2d`; drifting lines/morphing = `ai_video`.
12. **Static hold (AI image vs real photo vs graphic card):** flat low-colour card = `code_render`; AI image vs real photo cannot be proven deterministically — mark pending if uncertain.

## 4. Cuts, Transitions & In-Shot Beats

- **Hard cut:** histogram + pixel spike, changed area `> 25%`. Element pop-ins are **not** cuts.
- **Jump cut / punch-in:** same camera/bg, sudden framing jump (`> 17%` area, `> 2.5×` neighbor delta, stable before/after, doesn't revert).
- **Flash/strobe (non-cut):** 1–2 frames bright then reverts. If bright fades into a *new* shot, it *is* a `flash` transition.
- **Short shot:** clean hard-cut span `≥ 0.12 s` is kept.
- **Transition types** (inspect suspected multi-frame transitions with `tiles` or `sheet.ts filmstrip` — scrolling/fast pans masquerade as transitions):
  `fade` (via black/white), `flash` (burn/light leak), `dissolve` (linear blend `α ∈ [0.2, 0.8]`, residual `< 0.2`, ruled out camera push via optical flow), `wipe` (directional / `center_out` / `edges_in`), `slide` (`push` / `cover` / `reveal`), `whip` (pan + motion blur around cut), `zoom` / `spin`, `blur` (defocus/refocus), `glitch` (repeated jump back/forth), `shake` (oscillating displacement around cut).
- **Motion-graphic beat (non-cut):** within a long `code_render` shot, `hold → animate → hold` where holds differ `> 12%`. Log as beat/scene, not cut (send each beat to `micro/` if needed).

## 5. Review, Fusion, Transcode & Blind-Agent Rules

### Visual Review (`rea-video review` → `apply-review`)
- Look at `storyboard.jpg`, `audio.png`, and `shots/shot_XXX.jpg` for every `priority=high` / low-confidence / disputed shot. Use `rea-video tiles <video> --start S --end E --every 0.1 --grid` for fast edits or transitions.
- **Fusion discipline:**
  - Single visual reviewer (only VLM *or* only agent) merges with deterministic hard evidence (`24→30` duplicates, native `24 fps`, `≥ 48 fps`, device metadata, AIGC tags). Do **not** assume your guess overrides hard cadence or AIGC tags.
  - Both VLM and agent responded: major class agreement wins; if both contradict the tool, normal fusion applies.
  - Disputed shots (tool vs VLM disagree on live vs AI): **always inspect pixels** — VLMs hallucinate visual reasons.
  - Shots flagged with past user corrections from `rea-video memory`: inspect closely.
- **Single-take / unwatermarked originals:** if there is no AIGC tag and no `24→30` cadence, list **counter-evidence** before calling it AI; keep confidence `≤ 0.7` and mark pending if no clear AI artifacts appear.
- **Platform-transcoded videos (`video_context.transcoded` — WeChat/Douyin/TikTok re-encodes):** sensor-noise evidence is **void** (re-compression destroys grain and fakes cadence). Trust only: (1) regular `24→30` duplicates (native `30 fps` suggests phone), (2) AIGC implicit tags (e.g., GB 45438 `Label=1`), (3) actual visual content (hands, physics, consistency). If `24→30` + AIGC tag conflict with "looks real", keep *"leaning AI, live-action unconfirmed"*.
- **Blind-agent fallback (cannot view images AND `VLM:` is `off`/`failed`/`not_configured`):**
  1. State at the very top of your reply that live-action vs AI could not be determined visually.
  2. Do **not** override production-method labels using pixel stats (you would only repeat/degrade the tool's heuristics).
  3. Still check timeline/cuts, OCR false positives, stem levels, metadata/AIGC tags, and list low-confidence shots + VLM setup instructions (`references/setup.md`).

### Optional `review_answers.json` Rich Fields
- `narrative`: `{ role, point }` (`hook`, `context`, `info`, `proof`, `twist`, `conclusion`, `cta`, `mood`) → builds story line.
- `performance`: emotion, intensity, visible expression/action, progression, vocal tone. If large full-body motion is the showcase (dance/fight/fitness), also fill `move`, `movers`, `full_body`, `backdrop` so remake routes to `drive`.
- `cast` (top-level): unify characters/scenes/props across shots so each gets one consistent reference image + visual style sentence.
- `story` (top-level): `summary`, `hook`, `highlights` (2–4 repeatable techniques with timestamps + why they work).
- `overlay_text`: exact post-production overlay strings when real-world text (signs, phone screens) appears inside the shot.
- `same_clip_as`: shot index when identical footage repeats (e.g., teaser + full shot) so it is rebuilt/generated once.
- `split_suggestion`: `{ cuts, labels, note }` when two dark-ground shots merged into one.
- `aspects` (per shot & top-level for live action): camera angle, handheld vs tripod, key-light source/direction/height/softness/ratio/colour-temp, fill/rim/practical lights, outdoor vs indoor, estimated gear, video format (talking head, tabletop, vlog, product). Report keeps measured, VLM, and agent sources side-by-side without averaging. Note: platform transcoding crushes shadows, making softness/fill measurements conservative.

## 6. Audio Forensics & Source Judgment

Read `macro/video/sound.md`, `audio.png`, and listen to `stems/vocals.wav` + `stems/music.wav` (plus `voice_S1.wav`... when `rea-video[asr]` diarizes multiple speakers).
- **Local stems:** UVR MDX-Net Inst HQ 3 (~67 MB) splits vocals/music; BandIt v2 (~149 MB) splits dialogue/music/SFX so SFX candidates come from the isolated effects stem.
- **Measurement trust levels:**
  - High: voice presence (3–8 Hz syllable modulation + pauses), BGM presence (harmonic ratio `> 0.62`, excludes `steady_tone`), BPM (percussive onset autocorrelation; "no clear beat" if non-percussive pad).
  - Medium-high: musical key (chroma + Krumhansl), beat-cut sync ratio (vs random chance).
  - Medium: section boundaries (chroma/loudness novelty), pitch/gender hint (`< 150 Hz` male, `> 200 Hz` female).
  - **Low:** deterministic SFX candidates in full mixes (~20% precision without stems; `deterministic_anchored` ~40% — label as *"possible"* unless confirmed by VLM/listening/visual event).
- **Source trap (always warn!):**
  - Full-video singing MV (`sustained_note_ratio > 0.3` or `chorus_repeat_share > 0.1` + music `> 85%`) → likely AI song (e.g., Suno).
  - Spoken narration + backing music → prior is stock library, **but** AI workflows routinely use Suno instrumentals too. Always mark *"leaning stock / AI possible — pending confirmation"* and list confirmation steps (platform music tag, ACRCloud/Shazam fingerprint, high-frequency metallic artifacts or abrupt/looped endings).
  - Noise-floor jump at cuts (`per_clip_audio.resets_at_cuts`) indicates native clip audio (live sync sound or native-audio video model).

## 7. Real Materials vs Reference Assets

- **Real embedded materials** (must be supplied by user — never "AI-generated"): live footage, real photos, screenshots, screen recordings, embedded video clips, pasted logos/product cutouts.
- **Reference assets** (appear inside AI/3D/live shots as subjects/props): tracked in `material.references` as reference images (`@imageN`) for generation/shooting.
- **Known misses to check manually:** dark semi-transparent background photos, dark-mode UI screenshots (detector looks for light panels), small logos/products pasted onto live/AI footage.

## 8. Special Moments (`rea-video moments`)

For magic reveals, plot twists, climaxes, or continuity errors (or user highlight requests): run `rea-video moments .re-edit/<slug>/macro`. Answer its overview/zoom contact sheets iteratively until done (key frames: initial state, method/action, change instant — often earlier than reactions! — and reaction). Only place red circles when exact coordinates are verified (`tiles --grid`). Outputs `M1.jpg`, `M1_slow_*.mp4`, `M1_reveal_*.mp4`, and `video/moments.md`.
