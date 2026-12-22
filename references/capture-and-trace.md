# Capturing References & Clones (Web, Video, CV Bridge, Exports)

Core rule: capture the **reference** and the **clone** with identical viewport, scale, crop, fps, trigger, duration, pre-roll, clock, seed, and GPU mode — otherwise comparison measures your setup instead of your work.

## 1. Live Website (DOM, CSS, WAAPI, JS, Canvas, WebGL, 3D)

```bash
bun <skill>/scripts/motion/capture.ts --url "<url>" --out .re-edit/<slug>/micro/<id>/ref \
  --viewport 1440x900 --selector "section.hero" --trigger load --duration 3000 \
  --track "section.hero h1, section.hero p, section.hero .cta"
```

Discover selectors first with `--no-video --selector body` (writes `inspect.json` with rects & styles). Prefer semantic tags, `id`, or stable classes over generated hashes (`css-1x2y3z`).

### Triggers

| Motion starts when… | `--trigger` | Key options |
|---|---|---|
| Page loads | `load` | Window starts at navigation |
| Section enters viewport | `scroll` | Starts just below fold; same `--scroll-ms` (default 600) & `--scroll-steps` (12) on clone |
| Page reaches scroll position | `scroll --scroll-to 1800` | Scroll-linked (parallax, pinned); compare by `scrollY` in `track.json` |
| Pointer enters | `hover --target ".card"` | `--hover-at FX,FY` (default `0.5,0.5`) |
| Pointer leaves | `leave --pre-hover ".card"` | `--pre-hover-ms` (1500), `--leave-to X,Y` |
| Pointer-follow (glow, tilt, spotlight) | `move --target ".card" --path "0.1,0.1;0.9,0.1;0.9,0.9"` | `--path-ms` per leg (default 400) |
| Drag / inertia / fling (globe, carousel, slider) | `drag --target ".globe" --path "0.3,0.5;0.7,0.5"` | Mouse down at start, glide, release while moving |
| Click (menu, tab, accordion, toggle) | `click --target "button[aria-label=Menu]"` | Add `--pre-js` to reach initial state |
| Continuous loop (marquee, loader, idle) | `none` | Capture 2–3 periods; measure period from activity curve |

### Key Capture Flags
- `--pre-js FILE|CODE` — dismiss cookie banners or enter initial state before trigger.
- `--playback-rate 0.25` — slows CSS/WAAPI 4× via CDP (does **not** affect JS; use `--clock virtual` for JS).
- `--clock virtual --seed 1` — freezes real time and advances frame by frame; deterministic `Math.random` (even in workers), exact frames at any `--fps`, byte-identical repeat captures. **Always use for canvas/WebGL/particles/heavy JS.**
- `--gl` (`--gl-buffers 16`, `--assets`, `--gpu software|hardware`) — full GPU/3D/shader/scene-graph trace (`references/webgl-and-3d.md`).
- `--clip x,y,w,h` / `--pad 24` — when motion overflows initial box or has shadows/overshoot.
- `--color-scheme dark` / `--reduced-motion reduce` — match theme and capture reduced-motion variant too.

### Capture Artifacts
| File | Use |
|---|---|
| `inspect.json › animations` | Exact CSS/WAAPI timing (`delay`, `duration`, per-keyframe `easing`, `iterations`, `direction`) |
| `inspect.json › keyframes` | `@keyframes` rules (cross-origin sheets listed as unreadable) |
| `inspect.json › nodes` | Up to 150 nodes with rects and computed styles (fonts, colours, radii, shadows, overflow, transforms) |
| `inspect.json › libs` / `canvases` | Detects GSAP, Framer Motion, Lottie, Rive, Spline, Unicorn Studio, three.js, Babylon, PlayCanvas, Pixi, OGL, Lenis, Webflow, CSS scroll-driven, WebGL/WebGPU/2D |
| `track.json` | Per-rAF sample per tracked selector (`x, y, w, h, opacity, transform, clipPath`) |
| `frames/` + `frames.json` | Numbered PNGs + `fps`, `triggerFrame` |
| `gl/`, `gl-track.json`, `three/` | Only with `--gl` (`references/webgl-and-3d.md`) |
| `assets/` + `assets.json` | Only with `--assets` (models, shaders, sampled textures, Lottie/Spline/Rive files, scripts) |

**Login-walled or bot-blocked sites:** use an interactive browser tool (Playwright/Chrome DevTools MCP) to record the motion at the target viewport and dump `document.getAnimations()`, then extract frames with `frames.ts` — or ask the user for a screen recording.

## 2. Video, Screen Recording & GIF

```bash
bun <skill>/scripts/motion/frames.ts --in ref.mp4 --probe
bun <skill>/scripts/motion/frames.ts --in ref.mp4 --out .re-edit/<slug>/micro/<id>/ref/frames \
  --fps 25 --start 0:12 --end 0:15.5 [--crop x,y,w,h] [--width 800]
bun <skill>/scripts/motion/sheet.ts filmstrip --frames .re-edit/<slug>/micro/<id>/ref/frames \
  --out .re-edit/<slug>/micro/<id>/ref/sheets
```
- Probe first; extract at 2 fps if you need to locate crop/range, then re-extract at **25–30 fps** (GIFs: use their native fps from `--probe`; treat GIF timings as `±1` frame).
- Crop out browser chrome, cursors, and recorder overlays.
- Retina/scaled recordings: `distance_css = distance_video × (reference_viewport_width / crop_width)`.
- Unsupported streaming links (YouTube/Loom/Vimeo): ask the user for a local recording or original file rather than attempting unsupported scraping.

## 3. CV-to-Track Bridge on Raw Video (`re_edit.py track-video`)

Unlike standalone `reanimate` (which drops to eyeballing frames on `.mp4` sources), `re-edit` extracts genuine `track.json` curves directly from video pixels using OpenCV — ready for `easing.ts`:

```bash
python <skill>/scripts/re_edit.py track-video \
  --in ref.mp4 --out .re-edit/<slug>/micro/<id>/ref/track.json \
  --start 12.0 --end 14.5 --fps 25 --mode auto|fg|camera|region \
  [--crop x,y,w,h] [--selector subject] [--smooth 3] [--diff-thresh 22]
```

| `--mode` | Best for | What it tracks |
|---|---|---|
| `fg` | Isolated moving element/title/card on a mostly steady ground (e.g. `code_render` shot) | Foreground mask vs median border ground: bbox `(x, y, w, h)`, centroid-relative `translateX`/`translateY`, `scale` (sqrt area/extent ratio), `opacity` proxy (coverage share normalized to max), `rotate` (minAreaRect angle delta when compact) |
| `camera` | Whole-frame pan/zoom/rotate (`still_motion`, Ken Burns, whip/zoom transitions) | Feature-based rigid affine (`estimateAffinePartial2D` RANSAC) chained from frame 0 → exact cumulative `translateX`, `translateY`, `scale`, `rotate` |
| `region` | One cropped widget/caption/card inside a busy scene | Tracks inside `--crop` using frame-to-rest foreground energy (good for entrance/exit pop/slide/fade curves of overlays!) |
| `auto` | Default | Chooses `camera` if full-frame background moves coherently, else `fg` (or `region` when `--crop` is given) |

Then fit curves identically to a live website:
```bash
bun <skill>/scripts/motion/easing.ts --track .re-edit/<slug>/micro/<id>/ref/track.json --selector subject --prop translateY
bun <skill>/scripts/motion/easing.ts --track .re-edit/<slug>/micro/<id>/ref/track.json --selector subject --prop scale
bun <skill>/scripts/motion/easing.ts --track .re-edit/<slug>/micro/<id>/ref/track.json --selector subject --prop opacity
```
Tips: use `--smooth 3` on compressed H.264/social videos to suppress 1–2 px quantization jitter; leave `--smooth 0` on crisp synthetic/screen-capture sources to preserve snappy starts.

## 4. Prototype & Animation Exports
- **Lottie (`.json` / `.lottie`):** file *is* the spec (`fr`, `ip`/`op`, `ks` bezier tracks). Embed when licensed; otherwise port keyframes to CSS/WAAPI/Remotion.
- **Rive (`.riv`):** binary; capture rendered canvas as video/frames (or `--clock virtual` on a web embed).
- **Figma / Framer / AE / Jitter exports:** export MP4 → video + `track-video` path. (Framer live sites expose transitions directly in `inspect.json`; Figma Smart Animate defaults to `ease-out 300 ms`.)

## 5. Capturing the Clone
Reuse the reference command verbatim, swapping only `--url` (or `--in`) and `--out clone-N`. When cloning a video reference in a browser/Remotion preview, size the viewport/crop to match the reference frame dimensions (avoid relying on `compare.ts` rescaling). Always pass matching `--fps`, `--duration`, `--pre-roll`, trigger, `--clock`, `--seed`, and `--gpu`.
