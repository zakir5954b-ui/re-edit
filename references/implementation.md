# Implementing Motion & Video Code

Always match the project's existing stack — do not inject GSAP into a pure-CSS repo or Framer Motion into Vue. Order of preference when starting fresh:
- **Web/UI:** CSS (keyframes/transitions/scroll-driven) → WAAPI → framework motion library (Framer Motion/`motion` for React, `@vueuse/motion` for Vue, Svelte transitions) → GSAP for complex multi-step timelines.
- **Video-code (`code_render`, animated captions, launch videos):** match existing video framework (**Remotion**, **HyperFrames**, HTML/CSS/Canvas/SVG/Three.js).

## 1. Easing Equivalents

| Reference curve | CSS | Framer Motion / `motion` | GSAP | Remotion `interpolate`/`Easing` |
|---|---|---|---|---|
| easeOutExpo `cubic-bezier(0.16,1,0.3,1)` | same | `[0.16, 1, 0.3, 1]` | `"expo.out"` | `Easing.bezier(0.16, 1, 0.3, 1)` |
| easeOutQuint `cubic-bezier(0.22,1,0.36,1)` | same | `[0.22, 1, 0.36, 1]` | `"quint.out"` | `Easing.bezier(0.22, 1, 0.36, 1)` |
| easeOutCubic `cubic-bezier(0.33,1,0.68,1)` | same | `[0.33, 1, 0.68, 1]` | `"power2.out"` | `Easing.out(Easing.cubic)` |
| easeInOutCubic `cubic-bezier(0.65,0,0.35,1)` | same | `[0.65, 0, 0.35, 1]` | `"power2.inOut"` | `Easing.inOut(Easing.cubic)` |
| Material standard `cubic-bezier(0.4,0,0.2,1)` | same | `[0.4, 0, 0.2, 1]` | `"power1.inOut"` ≈ | `Easing.bezier(0.4, 0, 0.2, 1)` |
| easeOutBack `cubic-bezier(0.34,1.56,0.64,1)` | same | `[0.34, 1.56, 0.64, 1]` | `"back.out(1.7)"` | `Easing.back(1.7)` |
| Spring (~10% overshoot, ~600 ms settle) | `linear(...)` sampled curve or WAAPI keyframes | `{ type: "spring", stiffness: 300, damping: 20 }` | `"elastic.out(1, 0.5)"` | `spring({ fps, frame, config })` |
| linear | `linear` | `"linear"` | `"none"` | `undefined` |

### Spring Tuning Math
- Overshoot fraction: $o \approx \exp\!\left(-\frac{\pi \zeta}{\sqrt{1 - \zeta^2}}\right)$, where $\zeta = \frac{\text{damping}}{2\sqrt{\text{stiffness} \cdot \text{mass}}}$
  - `10%` overshoot → $\zeta \approx 0.59$
  - `5%` overshoot → $\zeta \approx 0.69$
  - `20%` overshoot → $\zeta \approx 0.46$
- Settle time: $t_s \approx \frac{4}{\zeta \omega}$, where $\omega = \sqrt{\text{stiffness} / \text{mass}}$.
- Start with `mass: 1`, solve $\zeta$ from measured `overshootPct`, solve $\omega$ (and `stiffness`) from `visibleDurationMs`, then verify with `easing.ts`.

## 2. Core Patterns
- **Fade-up stagger:** keep `animation-fill-mode: forwards` in CSS (`calc(var(--i) * step + base)`) or Framer `staggerChildren` + `delayChildren`.
- **Enter-viewport:** match `IntersectionObserver` `threshold` / Framer `viewport={{ once: true, amount }}` to the visible fraction when the reference starts (from `track.json`).
- **Scroll-linked:** CSS `animation-timeline: scroll()`, GSAP `ScrollTrigger scrub: true`, or Framer `useScroll` + `useTransform([scrollStart, scrollEnd], [v0, v1])`.
- **Line/word text reveal:** wrap each line/word in `overflow: hidden`, animate `translateY(110%) → 0`; preserve accessibility (`aria-label` on wrapper, `aria-hidden` on split spans).
- **Hover lift:** animate `transform` + `box-shadow` (never `top`/`left`); verify hover-out frames too.
- **Marquee:** duplicate content once, `translateX(0) → translateX(-50%)`, `linear infinite` at exact measured period.
- **Clip/mask reveal:** `clip-path: inset(0 100% 0 0) → inset(0 0 0 0)` or animated `mask-image`.
- **Idle / loop:** `infinite alternate`; measure period from activity curve.
- **Canvas / WebGL / 3D:** rebuild from trace constants and shaders (`references/webgl-and-3d.md`).

## 3. Video-Code Specific Rules (Remotion / HyperFrames / HTML-to-MP4)
- **Use exact source frame numbers (`@N`) from `macro/video/rhythm.md`**, matching source `fps` — never rounded seconds (eliminates cumulative drift across cuts!).
- **Separate layers cleanly:** keep base scenes (`code_render`, `still_motion`, generated/filmed clips), overlays (subtitles, *huazi*, titles, stickers from `packaging/timeline.json`), and audio (voice, music, SFX aligned to entrance/peak frames) as independent layers/tracks.
- **Do not use raw reference pixels inside code remakes** unless explicitly building a `mixed`/composited shot with approved assets.
- **Make every rebuilt shot capturable:** expose a route/composition (or render to MP4 at matching resolution & fps) so Step 7 can verify both the standalone shot (`compare.ts`, `easing.ts`) and the full stitched edit (`re_edit.py verify-edit`).

## 4. Make-or-Break Details
- `transform-origin` (read from `inspect.json › nodes` if non-default).
- `overflow: hidden` clipping wrappers.
- Transform order matters: `translate() scale()` ≠ `scale() translate()` — use individual CSS properties when supported.
- Render initial pre-motion state in CSS to prevent a flash of end-state before JS boots.
- `will-change: transform` / `translateZ(0)` on composited elements to avoid software-GL jitter.
- Wrap non-essential web motion in `prefers-reduced-motion: no-preference` (or `useReducedMotion()`) and note it in the report.
- For `pixel-faithful` web captures, await `document.fonts.ready` before capturing so fallback fonts never cause full-frame mismatch.
