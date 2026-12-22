# Third-Party Notices

`re-edit` integrates two open-source projects with full attribution under their respective permissive licenses:

## 1. `reanimate` (MIT License)

Files included under `scripts/motion/` (`capture.ts`, `compare.ts`, `easing.ts`, `frames.ts`, `gl.ts`, `lib.ts`, `sheet.ts`, `inpage/clock.js`, `inpage/gl-hooks.js`, `package.json`, `bun.lock`, `setup.sh`) originate from:

- Repository: https://github.com/NiazMorshed2007/reanimate
- Copyright (c) 2026 Niaz Morshed
- License: MIT (full verbatim license text in `scripts/motion/LICENSE-reanimate`)

## 2. `rea-video` (Apache License 2.0)

`re-edit` installs and invokes `rea-video` as an external Python package dependency (no `rea-video` source files are vendored in this repository). Its shot taxonomy, `VIDEO.md` layered package conventions, review-fusion discipline, and remake workflow guidance inform `references/video-forensics.md` and `references/packaging-and-remake.md`, and `scripts/re_edit.py` consumes `rea-video`'s `breakdown.json` and `frames/scenes.json` schemas.

- Repository: https://github.com/JuneYaooo/rea-video
- Upstream `NOTICE`:
  > rea-video
  > Copyright 2026 JuneYaooo
  > Licensed under the Apache License, Version 2.0.
- License: https://www.apache.org/licenses/LICENSE-2.0
