# Canvas, WebGL, WebGPU & 3D Scenes

Pixels hide what produced them, but every frame passes through a small set of API calls: shader sources, uniform values, draw calls, textures, and scene graphs. `capture.ts --gl` traces those calls and `--clock virtual` makes every capture deterministic frame for frame.

## 1. Capture Command

```bash
bun <skill>/scripts/motion/capture.ts --url "<url>" --out .re-edit/<slug>/micro/<id>/ref \
  --viewport 1440x900 --selector ".hero" \
  --trigger move --target ".hero canvas" --path "0.5,0.5;0.2,0.3;0.8,0.7" \
  --duration 3000 --clock virtual --seed 1 --gl --assets
bun <skill>/scripts/motion/gl.ts summary .re-edit/<slug>/micro/<id>/ref
```

| Flag | Purpose | When to use |
|---|---|---|
| `--clock virtual` | Advances `performance.now`, `Date`, timers, `rAF` (`--raf-hz`, default 60), CSS/WAAPI, `<video>`, `Event.timeStamp` deterministically; network & worker replies look instant; repeat captures are byte-identical | Always for canvas, WebGL, WebGPU, particles, heavy JS |
| `--seed N` | Seeds `Math.random` (`mulberry32`) in page and workers (default `1` with virtual clock) | Any stochastic particles, noise, or procedural arcs |
| `--gl` | Traces WebGL 1/2, WebGPU, Canvas 2D, and scene graphs of **three.js**, **Pixi**, **PlayCanvas**, **Babylon**, **OGL** (including `OffscreenCanvas` in workers) | Every canvas target |
| `--gl-buffers 16` | Dumps vertex/index buffers (first upload, up to MB) | Exact point-cloud / particle geometry |
| `--assets` | Saves `.glb`/`.gltf`/`.hdr`/`.ktx2`/`.drc`/`.usdz`/`.splat`/`.splinecode`/`.riv`/`.lottie`, shader files, GPU-sampled textures, and scripts | Scenes backed by external assets or shaders |
| `--gpu hardware` | Real GPU instead of SwiftShader (also enables WebGPU) | WebGPU pages or heavy scenes — keep identical on reference and clone (`compare.ts` warns on mismatch) |

## 2. Trace Artifacts

| File | What to read |
|---|---|
| `gl/summary.md` | Start here: canvases (size, CSS rect, pixelRatio, context attrs), engine revision, renderer settings, scene tree, drawn programs (fixed + animated uniforms & attributes), per-canvas pass order, textures, animated channels |
| `gl/shaders/` | Compiled GLSL (`.vert`/`.frag`) and WGSL (`.wgsl`) modules. For three.js, clean user-authored `vertexShader`/`fragmentShader` sit in `three/scene-N.json` |
| `gl/gl.json` | Full static GPU state: uniform types/values, attribute layouts, blend/depth/cull state, framebuffers, `AnimationMixer` clips + keyframes, loader URLs, `constants` |
| `gl-track.json` | Per-rendered-frame animated values: uniforms (`p3:ShaderMaterial.u_progress`, `.x/.y/.z/.w`, `[i]`), scene values (`three:s0/Card#12.rotation.x`, `pixi:...`, `babylon:...`, `playcanvas:...`, `ogl:...`), WebGPU floats (`gpu:gb3@0[4]`) |
| `gl/draws.json` | Every draw call per frame — check render cadence (every frame vs every other frame) and pass order |
| `three/scene-N.json` | Loadable via `new THREE.ObjectLoader().parse(json)` |
| `gl/buffers/`, `gl/textures/` | Binary buffer dumps and canvas-generated texture PNGs |
| `gl/canvas2d-c1.txt` | Full Canvas 2D call log on every 15th frame |
| `assets/` + `assets.json` | Harvested files indexed by URL hash |

## 3. Channel Kinds → Motion Spec Rows

| Channel `kind` | Meaning | Spec row / clone strategy |
|---|---|---|
| `clock` | Constant rate throughout (e.g., `u_time +1000/s`) | Drive by elapsed ms (or s); no easing |
| `transition` | Rest → rest | Fit with `easing.ts --track gl-track.json --channel <key>` |
| `there-and-back` | Rises and returns once (e.g., hover in/out) | Split at turning point using `--from-ms` / `--to-ms` |
| `oscillation` | Repeating (`periodMs`) | Record period, amplitude, waveform (confirm in shader/script) |
| `steps` | Discrete jumps | Record values and switch timestamps |

- **Fixed uniforms are exact constants — copy them, do not guess.**
- **Find driving code:** search `assets/scripts/*` for the uniform name (minified bundles preserve uniform identifiers).
- **Pointer lag:** `x += (target - x) · k` per frame (keep frame-rate independent with `1 - (1 - k)^(dt / 16.67)`).
- **Post-processing passes:** `framebuffer f4 → texture t5` sampled by a screen pass = render-target chain / `EffectComposer`.
- **Render cadence:** `0.5` draws/frame means half-rate rendering — match it.
- **glTF / `AnimationMixer` / Spline / Rive / Unicorn Studio / Lottie:** the scene/clip file *is* the spec.

## 4. Building Accurately
- **Match engine & revision** (e.g., `three.js r152` changed color management; `r155` changed lighting units). Copy `outputColorSpace`, `toneMapping`, `toneMappingExposure`, clear colour/alpha, `autoClear`, context attributes (`antialias`, `alpha`, `premultipliedAlpha`), and pixel ratio.
- **Blend state → three.js mapping:**
  - `SRC_ALPHA, ONE_MINUS_SRC_ALPHA, ONE, ONE_MINUS_SRC_ALPHA` → `NormalBlending` (`transparent: true`)
  - `ONE, ONE_MINUS_SRC_ALPHA, ONE, ONE_MINUS_SRC_ALPHA` → `NormalBlending` (`premultipliedAlpha: true`)
  - `SRC_ALPHA, ONE, ONE, ONE` or `ONE, ONE` → `AdditiveBlending`
  - `DST_COLOR, ONE_MINUS_SRC_ALPHA, ZERO, ONE` → `MultiplyBlending` (`premultipliedAlpha: true`)
  - Anything else → `CustomBlending` with exact `blendSrc`/`blendDst`/`blendEquation`
- **Randomness:** port generator call order under the same seed, or verify density/motion with `compare.ts --blur 4` (report both sharp and blurred scores!).

## 5. Verification
```bash
bun <skill>/scripts/motion/compare.ts --ref <ref>/frames --clone <clone-N>/frames --out <compare-N> [--blur 4]
bun <skill>/scripts/motion/gl.ts compare --ref <ref> --clone <clone-N> [--grep "<filter>"] [--map "ref=clone"]
bun <skill>/scripts/motion/easing.ts --track <clone-N>/gl-track.json --channel <key> --compare-track <ref>/gl-track.json
```
Pass bar: every non-clock channel present with matching `kind`, start/end within `80 ms`, mean `|Δ| ≤ 5%` of reference range, matching canvas attrs/renderer settings/draw structure.

## 6. Known Limits & Ethics
- Workers are seeded and traced (`OffscreenCanvas` included), but worker *clocks* run in real time and nested sub-workers are not reached.
- Iframes are not exported — capture the iframe URL directly.
- WebGPU uniforms are raw floats (`gpu:gb3@0[4]`) — map to WGSL struct offsets.
- GPU compute particle sims only expose inputs (uniforms/buffers); motion logic sits in the shader.
- Shaders, 3D models, and textures belong to their authors — inspect to learn the technique; copy assets only with permission.
