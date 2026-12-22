# Dual Closed-Loop Verification (Macro Edit + Micro Motion)

Every build or edit remake is verified **quantitatively** and **visually**. Keep every round (`clone-1`, `compare-1`, `clone-2`, …) so progress is provable.

## 1. Verification Commands

### Micro Check (per shot, overlay, transition, or web/3D component)
```bash
bun <skill>/scripts/motion/compare.ts --ref <ref>/frames --clone <clone-N>/frames --out <compare-N> [--blur 4] [--region x,y,w,h] [--threshold 0.02]
bun <skill>/scripts/motion/sheet.ts compare --ref <ref>/frames --clone <clone-N>/frames --diff <compare-N>/diff --out <compare-N>/sheets --every 2
bun <skill>/scripts/motion/easing.ts --track <clone-N>/track.json --selector "<sel>" --prop <prop> --compare-track <ref>/track.json
# Canvas / WebGL / WebGPU / 3D:
bun <skill>/scripts/motion/gl.ts compare --ref <ref> --clone <clone-N>
```
If the shot was a `code_render` shot with `macro/frames/scenes.json`, you can also score foreground layout/shape overlap independently of background colour:
```bash
rea-video compare "<ref-video>" "<clone-video>" --scenes .re-edit/<slug>/macro/frames/scenes.json -o .re-edit/<slug>/verify/layers
```

### Macro Check (full edited video — cuts, timing, worst shots, audio)
```bash
python <skill>/scripts/re_edit.py verify-edit \
  --ref "<ref-video>" --clone "<clone-video>" \
  [--breakdown .re-edit/<slug>/macro/breakdown.json] \
  --out .re-edit/<slug>/verify \
  [--cut-tol-frames 2] [--blur 0] [--with-audio]
```
Outputs `verify/report.json` + `verify/report.md` covering:
1. Container parity (width × height, aspect, fps, duration delta)
2. Cut-boundary alignment (Precision, Recall, F1, mean/max cut error in ms & frames, missed & extra cuts)
3. Per-shot pixel mismatch / PSNR / activity-curve correlation — **worst shots ranked first** so you know exactly which shot to fix next!
4. Audio parity (duration delta, loudness LUFS/RMS delta, onset-envelope sync offset in ms & correlation)

## 2. Pass Criteria by Fidelity Level

### `motion-faithful` *(default)*
- Cut boundaries & trigger start/end error: `≤ 0.08 s` (`≤ 2 frames` at `25 fps`); cut F1 `≥ 0.90` on full-video remakes
- Duration error per shot/element: `≤ 0.08 s`
- Easing: same best-fit family (`out` / `in` / `in-out` / `linear` / `spring`), RMSE `≤ 0.05` or `meanAbsDiff ≤ 5%` of travel distance
- Stagger order & gaps: within `0.04 s`
- Travel distance: within `10%` of reference relative to element size, same direction
- Audio sync (when `--with-audio`): onset sync offset `≤ 80 ms` (about 2 frames) and duration delta `≤ 0.15 s`
- Zero stray motion on static elements; compare sheets match state-by-state allowing copy/colour/subject changes

### `pixel-faithful`
- Everything above **plus**:
- Mean pixel mismatch `≤ 2%`, worst frame `≤ 5%`, rest frames `≤ 0.5%` (`--threshold 0.02`)
- Identical loaded fonts (`inspect.json › fonts`), colours, sizes, and assets
- Full-video resolution, fps, and aspect exact match; audio loudness within `±1.5 LUFS`

### `mixed`
- Cloned regions/shots pass the chosen level above (`--region` for web additions; exclude swapped subjects/copy intentionally while verifying cut timing, motion windows, camera paths, and overlays).
- Additions are shown on sheets and verified not to disturb cloned timing.

### Canvas / WebGL / 3D (`gl.ts compare`)
- Every non-clock channel present, same `kind`, start/end within `80 ms`, mean `|Δ| ≤ 5%` of reference range (`--map ref=clone` if renamed)
- Same clock rate on `clock` channels
- Matching canvas attributes, renderer settings, colour space/tone mapping, and draw-call cadence
- Stochastic particles: report **both** sharp mismatch and `--blur 4` mismatch

## 3. Reading Failures → Targeted Fixes

| Symptom | Likely Cause | Fix |
|---|---|---|
| Everything shifted by constant offset, shape identical | Trigger latency, missing delay, or leading frame trim | Adjust initial delay / `--wait-before` / shot start `@frame` |
| Clone shorter & front-loaded | Easing too aggressive (expo vs quint) or visible duration used as declared | Set fitted `durationMs` from `easing.ts` |
| Clone ends on time, starts late | Delay too long + duration too short | Adjust both together |
| Activity bars even in clone, spiky in ref | Linear / ease-in-out instead of ease-out | Switch easing family |
| High mismatch on rest frames | Crop/viewport drift, fallback font, size/spacing error | Fix capture crop first; load matching fonts |
| Reference overshoots, clone doesn't | Bezier used instead of spring/back | Use spring (ζ/ω math) or `back.out` / CSS `linear()` |
| Stagger gaps drift | Index/step math mismatch | `delay = base + index × step` |
| Motion in clone where ref is still | Stray transition or mouse resting over hover target | Move mouse out / remove stray transition |
| Only final frames differ | Missing `forwards` fill mode or rounding | Set `fill-mode: forwards` / final keyframe hold |
| Cut F1 low or growing drift across video | Rounded seconds instead of `@frame` numbers, or fps mismatch | Use exact source `fps` and `@frame` cut indices from `rhythm.md` |
| Audio sync offset > 80 ms | Wrong trim/lead-in silence or encoder priming delay | Align audio start to offset reported by `verify-edit` |
| Canvas shapes right, colours slightly off | `outputColorSpace`, texture colour space, tone mapping, three.js rev | Copy renderer settings & revision from `gl/summary.md` |
| Canvas motion steppier/smoother | Render cadence (every other frame) or frame-dependent lerp `k` | Match cadence and convert `k` with `dt / 16.67` |
| Particles misplaced, same density | Different PRNG call order/seed | Match call order, or report sharp + `--blur 4` |

## 4. Stop Rule & Noise Floor
- **Stop when every row passes** and the final compare sheets visually match state-by-state.
- **Stop after 5 rounds** without progress on a row (or upon hitting an external constraint: font license, uncopyable shader/model, third-party embed, approximated physics). Report the row, last measured numbers, and exact reason — **never** silently lower thresholds.
- If a web reference varies between loads, capture with `--clock virtual --seed 1` first; anything still varying (A/B test, server randomness) is the noise floor (measure by comparing reference capture A vs B).

## 5. Final Verification Report Block

```markdown
## Verification (round N of M)
- Mode: <full-video | motion-clone | hybrid-video-motion>  |  Fidelity: <motion-faithful | pixel-faithful | mixed>
- Macro edit: res/fps/dur <ok/delta> | cuts F1 <x.xx> (max err <n>f / <ms> ms) | audio sync <±ms> (LUFS Δ <x.x>)
| shot / element / prop | timing err (start/end/dur) | easing (ref → clone) | mismatch mean / worst | result |
|---|---|---|---|:---:|
| shot_04 title translateY | +0.00 / −0.04 / −0.04 s | easeOutExpo 700 → easeOutExpo 700 | 0.4% / 1.2% | PASS |
Sheets: .re-edit/<slug>/micro/<id>/compare-N/sheets/compare-01.png …
Macro report: .re-edit/<slug>/verify/report.md
Residuals: <none | row, numbers, reason>
```
