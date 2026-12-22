# Reading Frames & Writing `spec.md`

Every micro target (a shot from `re_edit.py queue`, an animated caption/overlay, a transition, or a standalone web/3D animation) gets a `micro/<id>/spec.md` before coding. Every row becomes a testable verification check.

## `spec.md` Template

```markdown
# <id> motion spec

Target: <url + selector | video + start–end (@frameStart–@frameEnd)>   Viewport/Size: 1440x900   Fps: 25
Source shot / macro link: <shot #N (code_render | still_motion | anim_2d | overlay | transition) | standalone>
Destination: <path/Component.tsx> (<React + Remotion | HyperFrames | CSS | Framer Motion | GSAP | three.js …>)
Fidelity: motion-faithful | pixel-faithful | mixed (additions/swaps: …)
Reference capture: .re-edit/<slug>/micro/<id>/ref  (command: …)

## Structure (static)
| element | role / selector (ref → clone) | box at rest (x,y,w,h) | notes (overflow, z-index, origin, clip, ground/glow hex) |

## Timeline (t = 0 is the trigger / shot start @frameStart)
| # | element | property | from → to | start ms (@f) | duration ms (f) | easing | stagger / repeat | source |
| 1 | h1 | opacity | 0 → 1 | 200 (@5) | 700 (17.5f) | cubic-bezier(.16,1,.3,1) | – | inspect.json |
| 2 | h1 | translateY | 40px → 0 | 200 (@5) | 700 (17.5f) | same | – | track-video + easing.ts |
| 3 | card-glow | three:Card.rotation.x | 0 → 0.26 rad | 30 | 630 | ease-in-out (lag k=0.004/ms) | pointer lag | gl-track.json + easing.ts --channel |
| 4 | p | opacity, translateY | 0→1, 30px→0 | 400 (@10) | 700 | same | +200 ms after h1 | track.json + easing.ts |

Trigger: load | enters viewport (threshold ~25%) | hover | click | scroll-linked (0–600px) | cut-in (@frame) | loop (period N ms)
Total length: <ms>   Last visible change: <ms>

## Style facts (motion-critical, plus full palette/type/assets if pixel-faithful)
fonts (closest match if video; exact loaded face if web), sizes, hex colours, radii, shadows, gaps, audio cue timestamps (@frame)

## Additions / Swaps (mixed only)
what is new/swapped, where it lives, how it stays isolated from compared regions or why timing is unaffected
```

## Source Hierarchy (Best Evidence First)

1. **`inspect.json › animations` / `keyframes`** — exact CSS/WAAPI `delay`, `duration`, per-keyframe `easing`, `iterations`, `direction`, `transitionProperty`.
2. **`easing.ts` on `track.json`** — works for *both* live DOM (`capture.ts`) *and* video clips (`re_edit.py track-video`)! Reports `delayMs`, `visibleDurationMs`, `overshootPct`, and top 5 fits from 23 cubic-bezier presets searching declared duration `1.0×..2.0×` (catches long expo tails). Overshoot `> 2%` flags spring/back motion — record overshoot % and settle time.
3. **`gl-track.json` + `easing.ts --channel <key>`** — uniforms, camera/object transforms, material uniforms, WebGPU buffer floats. Use `gl.ts summary` channel kinds (`clock`, `transition`, `there-and-back`, `oscillation`, `steps`).
4. **Macro video outputs (`VIDEO.md` / `rhythm.md` / `frames/scenes.json` / `packaging/timeline.json`)** — exact source `@frame` cut/transition/keyframe indices, ground/glow/foreground hex colours, scene pan/zoom/rotate/drift, text entrance/exit kinds (`pop`, `fade`, `slide`, `reveal`).
5. **Frame-by-frame reading on filmstrip sheets** — `start = firstChange / fps`, `duration = (lastChange - firstChange + 1) / fps`. Midpoint check: `> 50%` distance at `1/3` duration = ease-out; `< 25%` = ease-in; symmetric = ease-in-out; constant steps = linear; passes target then returns = spring/back.

## Common Motion Patterns

| Pattern | Tell-tale evidence | Typical numbers |
|---|---|---|
| Fade-up stagger | Siblings rise 16–48 px while fading, sequential starts | 500–800 ms, ease-out-expo/quint, stagger 60–150 ms |
| Text reveal (lines/words/chars) | Pieces rise inside `overflow: hidden` line boxes | 600–1000 ms, stagger 20–50 ms |
| Clip / mask reveal | Uncovers along edge without fade | 800–1200 ms, ease-in-out, `clip-path: inset()` |
| Scale-in (modal, pop-in caption) | Grows from `0.9–0.96` (or `0.6–0.85` for *huazi*) + fade | 150–250 ms, ease-out / back-out |
| Hover lift | Moves up 2–8 px + shadow grows | 150–300 ms, ease-out; check hover-out separately |
| Marquee | Continuous duplicated `translateX` | linear, period 10–40 s |
| Scroll-linked | Moves strictly with `scrollY`, stops when scroll stops | Map `scrollY` endpoints → value |
| Pinned / parallax | Fixed `y` over scroll span / layers at `0.2 / 0.5 / 1×` deltas | Record scroll range + ratio |
| Count-up / typewriter | Discrete digit/char steps per frame | Duration + easing + step cadence |
| Spring | Overshoots target then settles (`overshootPct > 2%`) | Match overshoot % and settle time (`references/implementation.md`) |
| Pulse / skeleton / glow breath | Oscillates opacity or gradient | Period 1–2 s, ease-in-out, infinite alternate |
| Ken Burns (`still_motion`) | Whole-frame rigid scale/pan (`--mode camera`) | Constant/gentle ease across shot duration |
| Shader clock | `clock` channel (e.g. `u_time` `+1000/s` or `+1/s`) | Drive by elapsed time, no easing |
| Pointer lag (WebGL) | Chases pointer, `x += (target - x) · k` | Fit rate `k` over one pointer leg |
| Keyframed model (glTF) | `AnimationMixer` clip in `gl/summary.md` | Exact clip name, duration, loop, `timeScale` |

## Sheet-Reading Checklist
- Go row by row using frame/time labels; note first moving frame and rest frame for **every** element (not just the hero).
- Watch secondary motion: backdrop fades, growing shadows, tightening letter-spacing, clearing blur, rotating icons, border reveals.
- Note what stays **still** — animating a static element fails verification just as much as missing a moving one.
- Check for audio sync cues in `macro/video/sound.md` (SFX hits often coincide with entrance peak or landing frame).
