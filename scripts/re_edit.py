#!/usr/bin/env python3
"""re-edit: Unified CLI bridging macro video forensics (rea-video) and micro motion verification (reanimate).

Commands:
  doctor       Check Python, OpenCV headless, rea-video, Bun, Playwright, ffmpeg, optional OCR/ASR/VLM.
  init         Create a .re-edit/<slug>/ workspace and auto-detect mode (full-video | motion-clone | hybrid-video-motion).
  queue        Read macro/breakdown.json (+ frames/scenes.json, packaging/timeline.json) and generate micro shot queue & starter specs.
  track-video  Extract a reanimate-compatible track.json from any MP4/MOV/WebM/GIF shot using OpenCV (fg | camera | region | auto).
  verify-edit  Run Macro + Micro Dual Verification Gate comparing reference vs remake videos (cuts, per-shot diff, audio sync/LUFS).
  status       Print a compact status summary of a .re-edit/<slug>/ project.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
MOTION_DIR = SKILL_ROOT / "scripts" / "motion"
SCHEMA_VERSION = "re-edit.v1"

MICRO_SHOT_LABELS = {"code_render", "anim_2d", "still_motion", "cg_3d"}
TRANSITION_KINDS_TO_QUEUE = {
    "fade", "flash", "dissolve", "wipe", "slide", "whip", "zoom", "spin", "blur", "glitch", "shake", "morph", "mg_transition",
}
ANIMATED_TEXT_KINDS = {"pop", "slide", "reveal", "fade", "pop_out", "slide_out", "fade_out"}


# --------------------------------------------------------------------------- helpers

def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _slugify(text: str) -> str:
    stem = re.sub(r"^https?://", "", text.strip())
    if Path(text).exists():
        stem = Path(text).stem
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", stem).strip("-").lower()[:48]
    return slug or "project"


def _parse_time(value: str | float | int | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("ms"):
        return float(s[:-2]) / 1000.0
    if ":" in s:
        parts = [float(p) for p in s.split(":")]
        if len(parts) == 2:
            return parts[0] * 60.0 + parts[1]
        if len(parts) == 3:
            return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    return float(s.rstrip("s"))


def _parse_crop(value: str | None) -> tuple[int, int, int, int] | None:
    if not value:
        return None
    nums = [int(round(float(p))) for p in str(value).split(",")]
    if len(nums) != 4 or nums[2] <= 0 or nums[3] <= 0:
        raise ValueError(f"Invalid --crop '{value}', expected x,y,w,h with positive w,h")
    return nums[0], nums[1], nums[2], nums[3]


def _run_quiet(cmd: list[str], timeout: int = 30) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except Exception as exc:  # noqa: BLE001
        return 1, "", str(exc)


def _detect_source_kind(source: str) -> str:
    low = source.strip().lower()
    if low.startswith(("http://", "https://")):
        if re.search(r"\.(mp4|mov|webm|mkv|avi)(\?|#|$)", low):
            return "video_url"
        if re.search(r"\.gif(\?|#|$)", low):
            return "gif_url"
        return "web_url"
    ext = Path(source).suffix.lower()
    if ext in {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}:
        return "video_file"
    if ext == ".gif":
        return "gif_file"
    if ext in {".json", ".lottie"}:
        return "lottie"
    if ext == ".riv":
        return "rive"
    if ext in {".html", ".htm"}:
        return "html_file"
    return "unknown"


def _matrix_css(sx: float, sy: float, rot_deg: float, tx: float, ty: float) -> str:
    rad = math.radians(rot_deg)
    c, s = math.cos(rad), math.sin(rad)
    a, b, cc, d = sx * c, sx * s, -sy * s, sy * c
    return f"matrix({a:.5f}, {b:.5f}, {cc:.5f}, {d:.5f}, {tx:.2f}, {ty:.2f})"


def _smooth_series(values: list[float], window: int) -> list[float]:
    if window <= 1 or len(values) < 3:
        return values
    w = max(3, window if window % 2 == 1 else window + 1)
    half = w // 2
    out: list[float] = []
    for i in range(len(values)):
        if i == 0 or i == len(values) - 1:
            out.append(values[i])
            continue
        lo, hi = max(0, i - half), min(len(values), i + half + 1)
        seg = sorted(values[lo:hi])
        out.append(seg[len(seg) // 2])
    return out


def _require_cv2_np():
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
        return cv2, np
    except ImportError as exc:
        raise SystemExit(
            f"Missing dependency ({exc}). Install with: pip install numpy opencv-python-headless"
        ) from exc


# --------------------------------------------------------------------------- doctor

def cmd_doctor(args: argparse.Namespace) -> int:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str, fix: str = "", optional: bool = False) -> None:
        checks.append({"name": name, "ok": ok, "optional": optional, "detail": detail, "fix": fix})

    py_ok = sys.version_info >= (3, 10)
    add("python", py_ok, f"{sys.version.split()[0]} ({sys.executable})", "Install Python 3.10–3.14")

    for pkg, opt, fix in [
        ("numpy", False, "pip install numpy"),
        ("cv2", False, "pip install opencv-python-headless"),
        ("PIL", True, "pip install Pillow"),
        ("yaml", True, "pip install PyYAML"),
        ("videomd", True, 'pip install "videomd>=1.2"'),
        ("onnxruntime", True, "pip install onnxruntime"),
        ("rapidocr_onnxruntime" if sys.version_info < (3, 13) else "rapidocr", True, 'pip install "rea-video[ocr]"'),
        ("sherpa_onnx", True, 'pip install "rea-video[asr]"'),
    ]:
        try:
            mod = __import__(pkg)
            ver = getattr(mod, "__version__", "installed")
            add(f"py:{pkg}", True, str(ver), optional=opt)
        except Exception as exc:  # noqa: BLE001
            add(f"py:{pkg}", False, f"missing ({type(exc).__name__})", fix, optional=opt)

    # Detect OpenCV GUI vs headless collision
    if sys.version_info < (3, 13):
        rc, out, _ = _run_quiet([sys.executable, "-m", "pip", "list", "--format=json"])
        if rc == 0 and out:
            try:
                pkgs = {p["name"].lower() for p in json.loads(out)}
                if "opencv-python" in pkgs and "opencv-python-headless" in pkgs:
                    add(
                        "cv2-conflict",
                        False,
                        "Both opencv-python and opencv-python-headless are installed",
                        'pip uninstall -y opencv-python && pip install --force-reinstall --no-deps "opencv-python-headless>=4.8,<5"',
                    )
            except json.JSONDecodeError:
                pass

    for tool, opt, fix in [
        ("rea-video", False, 'pip install "rea-video[ocr] @ git+https://github.com/JuneYaooo/rea-video"'),
        ("bun", False, "Install Bun: https://bun.sh"),
        ("node", True, "Install Node.js 20+ (needed for Remotion / HyperFrames)"),
        ("ffmpeg", False, "Windows: winget install Gyan.FFmpeg | macOS: brew install ffmpeg | Linux: apt install ffmpeg"),
        ("ffprobe", True, "Bundled with FFmpeg"),
        ("git", True, "Install Git"),
    ]:
        path = shutil.which(tool)
        if tool == "rea-video" and path:
            rc, _, err = _run_quiet([tool, "--help"], timeout=10)
            if rc != 0:
                note = "PermissionError (.local sandbox)" if "PermissionError" in err else err.splitlines()[-1][:100] if err else "error"
                add(tool, False, f"{path} (failed to run: {note})", "Reinstall rea-video outside .local or run outside sandbox")
                continue
        add(tool, bool(path), path or "not found on PATH", fix, optional=opt)

    pw_ok = (MOTION_DIR / "node_modules" / "playwright").exists()
    ff_static_ok = (
        (MOTION_DIR / "node_modules" / "ffmpeg-static" / "ffmpeg").exists()
        or (MOTION_DIR / "node_modules" / "ffmpeg-static" / "ffmpeg.exe").exists()
    )
    add(
        "motion:node_modules",
        pw_ok and ff_static_ok,
        f"playwright={'ok' if pw_ok else 'missing'}, ffmpeg-static={'ok' if ff_static_ok else 'missing'}",
        f"cd \"{MOTION_DIR}\" && bun install && bunx playwright install chromium",
    )

    has_vlm = bool(os.environ.get("GEMINI_API_KEY") or (os.environ.get("REA_VLM_BASE_URL") and os.environ.get("REA_VLM_API_KEY")))
    add(
        "vlm-key",
        has_vlm,
        "configured" if has_vlm else "not set (optional — multimodal agent can review frames directly)",
        "Set GEMINI_API_KEY or REA_VLM_BASE_URL/REA_VLM_API_KEY/REA_VLM_MODEL",
        optional=True,
    )

    core_ok = all(c["ok"] for c in checks if not c["optional"])
    payload = {"ok": core_ok, "skillRoot": str(SKILL_ROOT), "checks": checks}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"re-edit doctor ({SKILL_ROOT})")
        print("-" * 78)
        for c in checks:
            tag = "OK " if c["ok"] else ("OPT" if c["optional"] else "ERR")
            print(f"[{tag}] {c['name']:24s} {c['detail']}")
            if not c["ok"] and c["fix"]:
                print(f"      -> {c['fix']}")
        print("-" * 78)
        print("STATUS:", "READY (core checks pass)" if core_ok else "NEEDS SETUP (see [ERR] items above)")
    return 0 if core_ok else 1


# --------------------------------------------------------------------------- init

def cmd_init(args: argparse.Namespace) -> int:
    source = args.source
    kind = _detect_source_kind(source)
    slug = args.slug or _slugify(source)
    base = Path(args.root).resolve() / slug
    for sub in ("macro", "micro", "verify"):
        (base / sub).mkdir(parents=True, exist_ok=True)

    mode = args.mode
    if mode == "auto":
        if kind in {"web_url", "html_file", "lottie", "rive", "gif_file", "gif_url"}:
            mode = "motion-clone"
        elif kind in {"video_file", "video_url"}:
            mode = "hybrid-video-motion"
        else:
            mode = "hybrid-video-motion"

    manifest = {
        "schema": SCHEMA_VERSION,
        "slug": slug,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "source": str(Path(source).resolve()) if Path(source).exists() else source,
        "sourceKind": kind,
        "mode": mode,
        "fidelity": args.fidelity,
        "targetStack": args.stack or "auto",
        "paths": {
            "macro": "macro",
            "micro": "micro",
            "verify": "verify",
            "queue": "micro/queue.json",
        },
        "additions": args.additions or [],
    }
    _write_json(base / "manifest.json", manifest)
    print(json.dumps({"project": str(base), **manifest}, indent=2))
    return 0


# --------------------------------------------------------------------------- queue

def _shot_label(shot: dict[str, Any]) -> str:
    base_label = (shot.get("base") or {}).get("label")
    if base_label:
        return str(base_label)
    probs = (shot.get("deterministic") or {}).get("probs") or {}
    return max(probs, key=probs.get) if probs else "unknown"


def _looks_like_particles(shot: dict[str, Any], scenes: list[dict[str, Any]]) -> bool:
    desc = json.dumps({
        "d": shot.get("description", ""),
        "s": shot.get("code_style", ""),
        "m": [sc.get("measure", {}) for sc in scenes],
    }, ensure_ascii=False).lower()
    if any(k in desc for k in ("particle", "point_cloud", "point cloud", "wireframe", "lineart", "spark", "dot", "constellation", "粒子", "点云", "线框")):
        return True
    for sc in scenes:
        m = sc.get("measure") or {}
        if (m.get("pieces") or 0) >= 80 and (m.get("cover") or 1.0) < 0.25:
            return True
    return False


def _render_starter_spec(item: dict[str, Any], source_video: str, fps: float, size: list[int], fidelity: str, scenes: list[dict[str, Any]]) -> str:
    lines = [
        f"# {item['id']} motion spec",
        "",
        f"Target: `{source_video}` {item['start']:.3f}s–{item['end']:.3f}s (@{item['frameStart']}–@{item['frameEnd']})   "
        f"Size: {size[0]}x{size[1]}   Fps: {fps:g}",
        f"Macro link: shot #{item.get('shot')} ({item['kind']} / {item.get('label', 'n/a')})",
        f"Fidelity: {fidelity}" + ("  (recommended compare flag: `--blur 4`)" if item.get("blurRecommended") else ""),
        f"Recommended tracking: `{item['trackCommand']}`",
        "",
        "## Structure (static)",
        "| element | role / selector (ref -> clone) | box at rest (x,y,w,h) | notes (overflow, origin, ground/glow hex) |",
        "|---|---|---|---|",
    ]
    if scenes:
        for sc in scenes:
            m = sc.get("measure") or {}
            cols = ", ".join(c.get("hex", "") for c in (m.get("colours") or [])[:3])
            glow = (m.get("glow") or {}).get("colour", "none")
            lines.append(
                f"| {sc.get('id')} | drawn layer | {m.get('box', '?')} | ground={m.get('ground', '?')}, glow={glow}, fg=[{cols}], enter={sc.get('enter', '?')} |"
            )
    else:
        lines.append("| ? | ? | ? | fill from frames/sheets |")

    lines += [
        "",
        "## Timeline (t = 0 is shot/cue start @" + str(item["frameStart"]) + ")",
        "| # | element | property | from -> to | start ms (@f) | duration ms (f) | easing | stagger / repeat | source |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    ev_rows = item.get("seedEvents") or []
    if ev_rows:
        for idx, ev in enumerate(ev_rows, 1):
            t0_ms = round((float(ev.get("t0", item["start"])) - item["start"]) * 1000)
            dur_ms = round((float(ev.get("t1", item["start"])) - float(ev.get("t0", item["start"]))) * 1000)
            hint = ev.get("slide") or ev.get("sweep") or ("scale" if ev.get("scale") else ev.get("kind", "change"))
            lines.append(
                f"| {idx} | elem-{idx} | {hint} | ? -> ? | {t0_ms} (@{round(item['frameStart'] + t0_ms * fps / 1000)}) "
                f"| {dur_ms} | {ev.get('easing', '?')} | ? | breakdown.json (refine with track-video + easing.ts!) |"
            )
    else:
        lines.append("| 1 | subject | ? | ? -> ? | ? | ? | ? | - | run track-video + easing.ts |")

    lines += [
        "",
        "## Style facts",
        "colours / fonts / sizes / radii / audio cues (@frame): ?",
        "",
        "## Verification",
        f"- Frames: `bun <skill>/scripts/motion/frames.ts --in \"{source_video}\" --out ref/frames --fps {fps:g} --start {item['start']:.3f} --end {item['end']:.3f}`",
        f"- Filmstrip: `bun <skill>/scripts/motion/sheet.ts filmstrip --frames ref/frames --out ref/sheets`",
        f"- Compare: `bun <skill>/scripts/motion/compare.ts --ref ref/frames --clone clone-1/frames --out compare-1"
        + (" --blur 4" if item.get("blurRecommended") else "") + "`",
        "",
    ]
    return "\n".join(lines)


def cmd_queue(args: argparse.Namespace) -> int:
    proj = Path(args.project).resolve()
    manifest_path = proj / "manifest.json"
    manifest = _read_json(manifest_path) if manifest_path.exists() else {}
    macro_dir = proj / "macro"
    bd_path = Path(args.breakdown).resolve() if args.breakdown else macro_dir / "breakdown.json"
    if not bd_path.exists():
        raise SystemExit(f"breakdown.json not found: {bd_path}. Run `rea-video decompose` first.")

    bd = _read_json(bd_path)
    src = bd.get("source") or {}
    source_video = str(src.get("path") or manifest.get("source") or "")
    fps = float(src.get("fps") or 25.0)
    size = [int(src.get("width") or 1920), int(src.get("height") or 1080)]
    fidelity = args.fidelity or manifest.get("fidelity") or "motion-faithful"

    scenes_path = macro_dir / "frames" / "scenes.json"
    scenes_by_shot: dict[int, list[dict[str, Any]]] = {}
    if scenes_path.exists():
        for sc in (_read_json(scenes_path).get("scenes") or []):
            s_idx = sc.get("shot")
            if s_idx is not None:
                scenes_by_shot.setdefault(int(s_idx), []).append(sc)

    items: list[dict[str, Any]] = []
    shots = bd.get("shots") or []
    for shot in shots:
        idx = int(shot.get("index", 0))
        st, en = float(shot.get("start", 0.0)), float(shot.get("end", 0.0))
        if en <= st:
            continue
        label = _shot_label(shot)
        tr_in = str(shot.get("transition_in") or "cut")
        tr_obj = shot.get("transition") or {}

        if label in MICRO_SHOT_LABELS:
            item_id = f"shot_{idx:03d}_{label}"
            sc_list = scenes_by_shot.get(idx, [])
            blur_rec = label == "code_render" and _looks_like_particles(shot, sc_list)
            track_mode = "camera" if label == "still_motion" else "fg"
            track_cmd = (
                f"python <skill>/scripts/re_edit.py track-video --in \"{source_video}\" "
                f"--out .re-edit/{proj.name}/micro/{item_id}/ref/track.json "
                f"--start {st:.3f} --end {en:.3f} --fps {fps:g} --mode {track_mode} --smooth 3"
            )
            seed_events = ((shot.get("motion") or {}).get("events") or [])[:12]
            item = {
                "id": item_id,
                "kind": "shot",
                "shot": idx,
                "label": label,
                "start": round(st, 3),
                "end": round(en, 3),
                "frameStart": round(st * fps),
                "frameEnd": round(en * fps),
                "fps": fps,
                "trackMode": track_mode,
                "blurRecommended": blur_rec,
                "scenes": [s.get("id") for s in sc_list],
                "trackCommand": track_cmd,
                "seedEvents": seed_events,
                "priority": "high" if label in {"code_render", "cg_3d"} else "medium",
            }
            items.append(item)

        if tr_in in TRANSITION_KINDS_TO_QUEUE:
            ts = float(tr_obj.get("start", max(0.0, st - 0.35)))
            te = float(tr_obj.get("end", st + 0.35))
            if te <= ts:
                ts, te = max(0.0, st - 0.3), st + 0.3
            item_id = f"tr_{idx:03d}_{tr_in}"
            items.append({
                "id": item_id,
                "kind": "transition",
                "shot": idx,
                "label": tr_in,
                "start": round(ts, 3),
                "end": round(te, 3),
                "frameStart": round(ts * fps),
                "frameEnd": round(te * fps),
                "fps": fps,
                "trackMode": "camera" if tr_in in {"whip", "zoom", "spin", "shake", "slide"} else "fg",
                "blurRecommended": tr_in in {"blur", "whip", "glitch"},
                "scenes": [],
                "trackCommand": (
                    f"python <skill>/scripts/re_edit.py track-video --in \"{source_video}\" "
                    f"--out .re-edit/{proj.name}/micro/{item_id}/ref/track.json "
                    f"--start {ts:.3f} --end {te:.3f} --fps {fps:g} --mode camera"
                ),
                "seedEvents": [],
                "priority": "medium",
            })

    # Queue animated non-scene text overlays (limit to top 15 distinct cues unless --all-overlays)
    text_cues = (bd.get("packaging") or {}).get("text_cues") or []
    ov_count = 0
    for c_idx, cue in enumerate(text_cues, 1):
        if cue.get("part_of_picture"):
            continue
        anim_in = str(cue.get("anim_in") or "")
        anim_out = str(cue.get("anim_out") or "")
        kind = str(cue.get("kind") or "label")
        if kind == "scene":
            continue
        if anim_in not in ANIMATED_TEXT_KINDS and anim_out not in ANIMATED_TEXT_KINDS and kind not in {"huazi", "counter", "title"}:
            continue
        if not args.all_overlays and ov_count >= 15:
            break
        ts = max(0.0, float(cue.get("start", 0.0)) - 0.1)
        te = float(cue.get("end", ts + 0.8)) + 0.1
        if te <= ts:
            continue
        ov_count += 1
        item_id = f"ov_{c_idx:03d}_{kind}"
        crop_arg = ""
        box = cue.get("box")
        if isinstance(box, list) and len(box) == 4:
            bx, by, bw, bh = box
            x0 = max(0, int((bx - 0.04) * size[0]))
            y0 = max(0, int((by - 0.05) * size[1]))
            cw = min(size[0] - x0, max(32, int((bw + 0.08) * size[0])))
            ch = min(size[1] - y0, max(32, int((bh + 0.10) * size[1])))
            crop_arg = f" --crop {x0},{y0},{cw},{ch}"
        items.append({
            "id": item_id,
            "kind": "overlay",
            "shot": cue.get("shot"),
            "label": f"{kind}:{anim_in or 'static'}",
            "text": str(cue.get("text") or "")[:60],
            "start": round(ts, 3),
            "end": round(te, 3),
            "frameStart": round(ts * fps),
            "frameEnd": round(te * fps),
            "fps": fps,
            "trackMode": "region",
            "blurRecommended": False,
            "scenes": [],
            "trackCommand": (
                f"python <skill>/scripts/re_edit.py track-video --in \"{source_video}\" "
                f"--out .re-edit/{proj.name}/micro/{item_id}/ref/track.json "
                f"--start {ts:.3f} --end {te:.3f} --fps {fps:g} --mode region{crop_arg} --smooth 3"
            ),
            "seedEvents": [],
            "priority": "medium" if kind in {"huazi", "title", "counter"} else "low",
        })

    queue_payload = {
        "schema": SCHEMA_VERSION,
        "source": source_video,
        "fps": fps,
        "size": size,
        "fidelity": fidelity,
        "count": len(items),
        "items": items,
    }
    micro_dir = proj / "micro"
    _write_json(micro_dir / "queue.json", queue_payload)

    written_specs = 0
    for item in items:
        idir = micro_dir / item["id"]
        (idir / "ref").mkdir(parents=True, exist_ok=True)
        spec_path = idir / "spec.md"
        if args.force or not spec_path.exists():
            sc_list = scenes_by_shot.get(int(item["shot"]), []) if item["kind"] == "shot" and item.get("shot") is not None else []
            spec_path.write_text(_render_starter_spec(item, source_video, fps, size, fidelity, sc_list), encoding="utf-8")
            written_specs += 1

    print(json.dumps({
        "queue": str(micro_dir / "queue.json"),
        "queuedItems": len(items),
        "starterSpecsWritten": written_specs,
        "byKind": {k: sum(1 for i in items if i["kind"] == k) for k in ("shot", "transition", "overlay")},
    }, indent=2))
    return 0


# --------------------------------------------------------------------------- track-video (CV-to-reanimate bridge)

def _load_video_frames(path: str, start: float, end: float | None, target_fps: float | None, crop: tuple[int, int, int, int] | None):
    cv2, np = _require_cv2_np()
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video: {path}")
    src_fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if src_fps <= 0:
        src_fps = 25.0
    fps = float(target_fps) if target_fps else src_fps
    start_s = max(0.0, float(start))
    end_s = float(end) if end is not None else (total / src_fps if total > 0 else start_s + 10.0)
    if end_s <= start_s:
        cap.release()
        raise SystemExit(f"Invalid range: start={start_s}, end={end_s}")

    frames: list[Any] = []
    times_ms: list[float] = []
    dt = 1.0 / fps
    t = start_s
    while t <= end_s + 1e-6:
        idx = int(round(t * src_fps))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            break
        if crop:
            x, y, w, h = crop
            fh, fw = frame.shape[:2]
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(fw, x + w), min(fh, y + h)
            frame = frame[y0:y1, x0:x1]
        frames.append(frame)
        times_ms.append(round((t - start_s) * 1000.0, 2))
        t += dt
    cap.release()
    if len(frames) < 4:
        raise SystemExit(f"Too few frames extracted ({len(frames)}). Check --start/--end/--in.")
    return frames, times_ms, fps, src_fps


def _border_ground(frame):
    _, np = _require_cv2_np()
    border = np.concatenate([frame[0], frame[-1], frame[:, 0], frame[:, -1]], axis=0)
    return np.median(border, axis=0)


def _track_camera_mode(frames: list[Any], times_ms: list[float], smooth: int) -> list[dict[str, float]]:
    cv2, np = _require_cv2_np()
    h, w = frames[0].shape[:2]
    # Track cumulative rigid affine (scale, rotation, tx, ty) relative to frame 0
    M_cum = np.eye(3, dtype=np.float64)
    raw_tx, raw_ty, raw_sx, raw_sy, raw_rot = [0.0], [0.0], [1.0], [1.0], [0.0]
    prev_gray = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)

    for i in range(1, len(frames)):
        gray = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)
        pts0 = cv2.goodFeaturesToTrack(prev_gray, maxCorners=400, qualityLevel=0.01, minDistance=8)
        ok_step = False
        if pts0 is not None and len(pts0) >= 6:
            pts1, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, pts0, None, winSize=(21, 21), maxLevel=3)
            good0 = pts0[st.ravel() == 1]
            good1 = pts1[st.ravel() == 1]
            if len(good0) >= 6:
                M, _ = cv2.estimateAffinePartial2D(good0, good1, method=cv2.RANSAC, ransacReprojThreshold=3.0)
                if M is not None:
                    M3 = np.eye(3, dtype=np.float64)
                    M3[:2, :] = M
                    M_cum = M3 @ M_cum
                    ok_step = True
        if ok_step:
            sx = float(math.hypot(M_cum[0, 0], M_cum[1, 0]))
            sy = float(math.hypot(M_cum[0, 1], M_cum[1, 1]))
            rot = float(math.degrees(math.atan2(M_cum[1, 0], M_cum[0, 0])))
            # Motion of frame center under cumulative transform
            cx, cy = w / 2.0, h / 2.0
            nx = M_cum[0, 0] * cx + M_cum[0, 1] * cy + M_cum[0, 2]
            ny = M_cum[1, 0] * cx + M_cum[1, 1] * cy + M_cum[1, 2]
            raw_tx.append(nx - cx)
            raw_ty.append(ny - cy)
            raw_sx.append(sx)
            raw_sy.append(sy)
            raw_rot.append(rot)
        else:
            raw_tx.append(raw_tx[-1])
            raw_ty.append(raw_ty[-1])
            raw_sx.append(raw_sx[-1])
            raw_sy.append(raw_sy[-1])
            raw_rot.append(raw_rot[-1])
        prev_gray = gray

    raw_tx = _smooth_series(raw_tx, smooth)
    raw_ty = _smooth_series(raw_ty, smooth)
    raw_sx = _smooth_series(raw_sx, smooth)
    raw_sy = _smooth_series(raw_sy, smooth)
    raw_rot = _smooth_series(raw_rot, smooth)

    out = []
    for i in range(len(frames)):
        out.append({
            "x": round(raw_tx[i], 2),
            "y": round(raw_ty[i], 2),
            "w": round(w * raw_sx[i], 2),
            "h": round(h * raw_sy[i], 2),
            "opacity": 1.0,
            "tx": raw_tx[i],
            "ty": raw_ty[i],
            "sx": raw_sx[i],
            "sy": raw_sy[i],
            "rot": raw_rot[i],
        })
    return out


def _track_fg_or_region(frames: list[Any], mode: str, diff_thresh: float, smooth: int) -> list[dict[str, float]]:
    cv2, np = _require_cv2_np()
    h, w = frames[0].shape[:2]
    # For region mode, pick reference background as frame with lower spatial variance (rest/empty frame)
    if mode == "region":
        std0, stdn = float(frames[0].std()), float(frames[-1].std())
        ref = frames[0] if std0 <= stdn else frames[-1]
        ref_f = ref.astype(np.float32)
    else:
        g_col = _border_ground(frames[len(frames) // 2])
        ref_f = np.broadcast_to(g_col.astype(np.float32), frames[0].shape)

    xs, ys, ws, hs, cxs, cys, areas, strengths, rots = [], [], [], [], [], [], [], [], []
    prev_rot = 0.0
    kernel = np.ones((3, 3), np.uint8)

    for fr in frames:
        diff = np.abs(fr.astype(np.float32) - ref_f).max(axis=2)
        mask = (diff > diff_thresh).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        ys_idx, xs_idx = np.nonzero(mask)
        if len(xs_idx) < 8:
            xs.append(xs[-1] if xs else 0.0)
            ys.append(ys[-1] if ys else 0.0)
            ws.append(ws[-1] if ws else 0.0)
            hs.append(hs[-1] if hs else 0.0)
            cxs.append(cxs[-1] if cxs else w / 2.0)
            cys.append(cys[-1] if cys else h / 2.0)
            areas.append(0.0)
            strengths.append(0.0)
            rots.append(prev_rot)
            continue

        x0, x1 = float(np.percentile(xs_idx, 1)), float(np.percentile(xs_idx, 99))
        y0, y1 = float(np.percentile(ys_idx, 1)), float(np.percentile(ys_idx, 99))
        xs.append(x0)
        ys.append(y0)
        ws.append(max(1.0, x1 - x0))
        hs.append(max(1.0, y1 - y0))
        cxs.append(float(xs_idx.mean()))
        cys.append(float(ys_idx.mean()))
        areas.append(float(len(xs_idx)))
        strengths.append(float(diff[mask > 0].mean()) * (float(len(xs_idx)) / float(h * w)))

        pts = np.column_stack([xs_idx, ys_idx]).astype(np.float32)
        if len(pts) >= 20:
            rect = cv2.minAreaRect(pts)
            ang = float(rect[2])
            if ang > 45.0:
                ang -= 90.0
            elif ang < -45.0:
                ang += 90.0
            # Unwrap relative to previous angle
            while ang - prev_rot > 45.0:
                ang -= 90.0
            while ang - prev_rot < -45.0:
                ang += 90.0
            prev_rot = ang
        rots.append(prev_rot)

    # Pick anchor frame for relative translate/scale/rotate: first active frame or last active frame
    active = [i for i, a in enumerate(areas) if a > 0]
    if not active:
        raise SystemExit("No moving/foreground pixels detected. Lower --diff-thresh or try --mode camera.")
    anchor = active[-1] if mode == "region" and active[0] > 0 else active[0]
    ax, ay = cxs[anchor], cys[anchor]
    base_scale_ref = math.sqrt(max(areas[anchor], 1.0))
    base_rot = rots[anchor]
    max_strength = max(strengths) or 1.0

    # Backfill initial empty frames with first visible bbox so translate curves stay anchored cleanly
    first_act = active[0]
    for i in range(first_act):
        xs[i], ys[i], ws[i], hs[i], cxs[i], cys[i], rots[i] = (
            xs[first_act], ys[first_act], ws[first_act], hs[first_act], cxs[first_act], cys[first_act], rots[first_act]
        )

    txs = _smooth_series([c - ax for c in cxs], smooth)
    tys = _smooth_series([c - ay for c in cys], smooth)
    sxs = _smooth_series([math.sqrt(max(a, 0.0)) / base_scale_ref for a in areas], smooth)
    ops = _smooth_series([min(1.0, max(0.0, s / max_strength)) for s in strengths], smooth)
    rrs = _smooth_series([r - base_rot for r in rots], smooth)
    xs_s = _smooth_series(xs, smooth)
    ys_s = _smooth_series(ys, smooth)
    ws_s = _smooth_series(ws, smooth)
    hs_s = _smooth_series(hs, smooth)

    return [
        {
            "x": round(xs_s[i], 2),
            "y": round(ys_s[i], 2),
            "w": round(ws_s[i], 2),
            "h": round(hs_s[i], 2),
            "opacity": round(ops[i], 3),
            "tx": txs[i],
            "ty": tys[i],
            "sx": sxs[i],
            "sy": sxs[i],
            "rot": rrs[i],
        }
        for i in range(len(frames))
    ]


def _pick_auto_mode(frames: list[Any], crop: tuple[int, int, int, int] | None, diff_thresh: float) -> str:
    if crop is not None:
        return "region"
    cv2, np = _require_cv2_np()
    # If >60% of frame shifts coherently via optical flow between early & mid frames, assume camera motion
    g0 = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
    gm = cv2.cvtColor(frames[len(frames) // 2], cv2.COLOR_BGR2GRAY)
    pts0 = cv2.goodFeaturesToTrack(g0, maxCorners=200, qualityLevel=0.01, minDistance=8)
    if pts0 is not None and len(pts0) >= 12:
        pts1, st, _ = cv2.calcOpticalFlowPyrLK(g0, gm, pts0, None)
        good0, good1 = pts0[st.ravel() == 1], pts1[st.ravel() == 1]
        if len(good0) >= 10:
            disp = np.linalg.norm(good1 - good0, axis=1)
            if float(np.median(disp)) > 2.5:
                return "camera"
    # Check if border itself changes across the clip -> camera
    b0 = _border_ground(frames[0])
    bm = _border_ground(frames[len(frames) // 2])
    if float(np.abs(b0 - bm).max()) > diff_thresh * 0.8:
        return "camera"
    return "fg"


def cmd_track_video(args: argparse.Namespace) -> int:
    start = _parse_time(args.start) or 0.0
    end = _parse_time(args.end)
    crop = _parse_crop(args.crop)
    frames, times_ms, fps, src_fps = _load_video_frames(args.input, start, end, args.fps, crop)
    mode = _pick_auto_mode(frames, crop, args.diff_thresh) if args.mode == "auto" else args.mode
    if mode == "camera":
        series = _track_camera_mode(frames, times_ms, args.smooth)
    else:
        series = _track_fg_or_region(frames, mode, args.diff_thresh, args.smooth)

    sel = args.selector
    samples = []
    for t_ms, row in zip(times_ms, series):
        samples.append({
            "t": t_ms,
            "scrollY": 0,
            "els": {
                sel: {
                    "x": row["x"],
                    "y": row["y"],
                    "w": row["w"],
                    "h": row["h"],
                    "opacity": row["opacity"],
                    "transform": _matrix_css(row["sx"], row["sy"], row["rot"], row["tx"], row["ty"]),
                }
            },
        })

    payload = {
        "selectors": [sel],
        "playbackRate": 1,
        "source": "re-edit track-video",
        "input": str(Path(args.input).resolve()),
        "mode": mode,
        "fps": fps,
        "sourceFps": src_fps,
        "startS": start,
        "endS": end,
        "crop": list(crop) if crop else None,
        "note": "t in ms from clip start; compatible directly with scripts/motion/easing.ts --track <file> --selector <sel> --prop <translateX|translateY|scale|rotate|opacity|x|y|w|h>",
        "samples": samples,
    }
    out_path = Path(args.out).resolve()
    _write_json(out_path, payload)
    print(json.dumps({
        "out": str(out_path),
        "mode": mode,
        "selector": sel,
        "samples": len(samples),
        "fps": fps,
        "size": [int(frames[0].shape[1]), int(frames[0].shape[0])],
        "hint": f"bun <skill>/scripts/motion/easing.ts --track \"{out_path}\" --selector {sel} --prop translateY",
    }, indent=2))
    return 0


# --------------------------------------------------------------------------- verify-edit (Dual Gate)

def _probe_video(path: str) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        rc, out, _ = _run_quiet([
            ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path
        ])
        if rc == 0 and out:
            data = json.loads(out)
            vstream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
            astream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
            num_s, _, den_s = str(vstream.get("r_frame_rate") or "25/1").partition("/")
            fps = float(num_s) / float(den_s or 1) if float(den_s or 1) > 0 else 25.0
            dur = float(data.get("format", {}).get("duration") or vstream.get("duration") or 0.0)
            return {
                "path": path,
                "width": int(vstream.get("width") or 0),
                "height": int(vstream.get("height") or 0),
                "fps": round(fps, 3),
                "duration": round(dur, 3),
                "hasAudio": astream is not None,
                "audioDuration": round(float(astream.get("duration") or dur), 3) if astream else None,
            }
    cv2, _ = _require_cv2_np()
    cap = cv2.VideoCapture(path)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return {"path": path, "width": w, "height": h, "fps": round(fps, 3), "duration": round(frames / max(fps, 1e-3), 3), "hasAudio": False, "audioDuration": None}


def _detect_cuts(path: str, work_w: int = 160) -> tuple[list[float], float]:
    cv2, np = _require_cv2_np()
    cap = cv2.VideoCapture(path)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    prev_hist = None
    prev_gray = None
    scores: list[tuple[float, float]] = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        scale = work_w / max(w, 1)
        small = cv2.resize(frame, (work_w, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev_hist is not None:
            hist_dist = float(1.0 - cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL))
            pix_frac = float((np.abs(gray - prev_gray) > 25.0).mean())
            score = 0.65 * hist_dist + 0.35 * pix_frac
            scores.append((idx / fps, score))
        prev_hist, prev_gray = hist, gray
        idx += 1
    cap.release()

    cuts: list[float] = []
    min_gap = 0.12
    vals = [s for _, s in scores]
    for i, (t, s) in enumerate(scores):
        lo, hi = max(0, i - 5), min(len(vals), i + 6)
        nbrs = [vals[j] for j in range(lo, hi) if j != i]
        med = float(np.median(nbrs)) if nbrs else 0.0
        if s >= 0.32 and s > max(0.18, med * 3.0):
            if not cuts or (t - cuts[-1]) >= min_gap:
                cuts.append(round(t, 3))
    return cuts, fps


def _match_cuts(ref_cuts: list[float], clone_cuts: list[float], tol_s: float) -> dict[str, Any]:
    pairs = []
    used_r: set[int] = set()
    used_c: set[int] = set()
    candidates = sorted(
        (abs(rc - cc), ri, ci, cc - rc)
        for ri, rc in enumerate(ref_cuts)
        for ci, cc in enumerate(clone_cuts)
        if abs(rc - cc) <= tol_s
    )
    for _, ri, ci, delta in candidates:
        if ri in used_r or ci in used_c:
            continue
        used_r.add(ri)
        used_c.add(ci)
        pairs.append({"ref": ref_cuts[ri], "clone": clone_cuts[ci], "errMs": round(delta * 1000.0, 1)})

    tp = len(pairs)
    prec = tp / len(clone_cuts) if clone_cuts else (1.0 if not ref_cuts else 0.0)
    rec = tp / len(ref_cuts) if ref_cuts else (1.0 if not clone_cuts else 0.0)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    errs = [abs(p["errMs"]) for p in pairs]
    return {
        "refCuts": ref_cuts,
        "cloneCuts": clone_cuts,
        "toleranceS": round(tol_s, 3),
        "matched": pairs,
        "missed": [ref_cuts[i] for i in range(len(ref_cuts)) if i not in used_r],
        "extra": [clone_cuts[i] for i in range(len(clone_cuts)) if i not in used_c],
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
        "meanAbsErrMs": round(sum(errs) / len(errs), 1) if errs else 0.0,
        "maxAbsErrMs": round(max(errs), 1) if errs else 0.0,
    }


def _shot_visual_scores(ref_path: str, clone_path: str, spans: list[tuple[int, float, float]], sample_fps: float, blur_r: int, pixel_diff_thresh: int = 24) -> tuple[list[dict[str, Any]], float, float]:
    cv2, np = _require_cv2_np()
    rcap = cv2.VideoCapture(ref_path)
    ccap = cv2.VideoCapture(clone_path)
    rfps = float(rcap.get(cv2.CAP_PROP_FPS) or 25.0)
    cfps = float(ccap.get(cv2.CAP_PROP_FPS) or 25.0)

    def read_at(cap, fps: float, t: float):
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(round(t * fps))))
        ok, fr = cap.read()
        return fr if ok else None

    shot_rows: list[dict[str, Any]] = []
    all_mm: list[float] = []
    all_psnr: list[float] = []

    for shot_idx, st, en in spans:
        if en <= st:
            continue
        ts = []
        t = st
        dt = 1.0 / max(1.0, sample_fps)
        while t < en:
            ts.append(t)
            t += dt
        if not ts:
            ts = [(st + en) / 2.0]
        # Cap samples per shot to keep verification fast on long videos
        if len(ts) > 25:
            step = len(ts) / 25.0
            ts = [ts[int(i * step)] for i in range(25)]

        mms, psnrs, r_act, c_act = [], [], [], []
        prev_r = prev_c = None
        for tt in ts:
            fr_r = read_at(rcap, rfps, tt)
            fr_c = read_at(ccap, cfps, tt)
            if fr_r is None or fr_c is None:
                continue
            w = min(480, fr_r.shape[1])
            h = max(1, int(round(fr_r.shape[0] * (w / fr_r.shape[1]))))
            sr = cv2.resize(fr_r, (w, h), interpolation=cv2.INTER_AREA)
            sc = cv2.resize(fr_c, (w, h), interpolation=cv2.INTER_AREA)
            if blur_r > 0:
                k = max(3, blur_r * 2 + 1)
                sr = cv2.GaussianBlur(sr, (k, k), 0)
                sc = cv2.GaussianBlur(sc, (k, k), 0)
            diff = np.abs(sr.astype(np.int16) - sc.astype(np.int16))
            mm = float((diff.max(axis=2) > pixel_diff_thresh).mean())
            mse = float((diff.astype(np.float32) ** 2).mean())
            psnr = 99.0 if mse < 1e-6 else float(10.0 * math.log10((255.0 ** 2) / mse))
            mms.append(mm)
            psnrs.append(psnr)
            all_mm.append(mm)
            all_psnr.append(psnr)
            if prev_r is not None:
                r_act.append(float((np.abs(sr.astype(np.int16) - prev_r).max(axis=2) > 16).mean()))
                c_act.append(float((np.abs(sc.astype(np.int16) - prev_c).max(axis=2) > 16).mean()))
            prev_r, prev_c = sr.astype(np.int16), sc.astype(np.int16)

        act_corr = None
        if len(r_act) >= 3 and np.std(r_act) > 1e-5 and np.std(c_act) > 1e-5:
            act_corr = round(float(np.corrcoef(r_act, c_act)[0, 1]), 3)

        shot_rows.append({
            "shot": shot_idx,
            "start": round(st, 3),
            "end": round(en, 3),
            "meanMismatch": round(sum(mms) / len(mms), 4) if mms else 1.0,
            "maxMismatch": round(max(mms), 4) if mms else 1.0,
            "meanPsnrDb": round(sum(psnrs) / len(psnrs), 2) if psnrs else 0.0,
            "activityCorr": act_corr,
        })

    rcap.release()
    ccap.release()
    mean_mm = sum(all_mm) / len(all_mm) if all_mm else 1.0
    mean_psnr = sum(all_psnr) / len(all_psnr) if all_psnr else 0.0
    return sorted(shot_rows, key=lambda r: -r["meanMismatch"]), round(mean_mm, 4), round(mean_psnr, 2)


def _extract_audio_pcm(path: str, sr: int = 8000):
    _, np = _require_cv2_np()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        return None
    return np.frombuffer(proc.stdout, dtype=np.float32)


def _measure_lufs(path: str) -> float | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    _, _, err = _run_quiet([ffmpeg, "-hide_banner", "-i", path, "-af", "ebur128=framelog=quiet", "-f", "null", "-"], timeout=60)
    matches = re.findall(r"I:\s*(-?[\d.]+)\s*LUFS", err)
    return float(matches[-1]) if matches else None


def _audio_compare(ref_path: str, clone_path: str) -> dict[str, Any]:
    _, np = _require_cv2_np()
    sr = 8000
    ra = _extract_audio_pcm(ref_path, sr)
    ca = _extract_audio_pcm(clone_path, sr)
    if ra is None or ca is None or len(ra) < sr // 4 or len(ca) < sr // 4:
        return {"available": False, "reason": "Audio stream missing or ffmpeg decode failed on one/both files."}

    dur_r, dur_c = len(ra) / sr, len(ca) / sr
    # Onset energy envelope in 10 ms hops
    hop = sr // 100
    def env(x):
        n = len(x) // hop
        if n < 4:
            return np.zeros(0, dtype=np.float32)
        rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
        flux = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
        std = float(flux.std())
        return (flux - flux.mean()) / std if std > 1e-6 else np.zeros_like(flux)

    er, ec = env(ra), env(ca)
    max_lag = min(150, max(1, min(len(er), len(ec)) // 2))  # ±1.5 s
    best_corr, best_lag = 0.0, 0
    if len(er) > 10 and len(ec) > 10:
        for lag in range(-max_lag, max_lag + 1):
            if lag >= 0:
                a, b = er[: len(er) - lag], ec[lag:]
            else:
                a, b = er[-lag:], ec[: len(ec) + lag]
            m = min(len(a), len(b))
            if m < 10:
                continue
            corr = float(np.dot(a[:m], b[:m]) / m)
            if corr > best_corr:
                best_corr, best_lag = corr, lag

    lufs_r, lufs_c = _measure_lufs(ref_path), _measure_lufs(clone_path)
    rms_r = 20.0 * math.log10(float(np.sqrt((ra ** 2).mean())) + 1e-9)
    rms_c = 20.0 * math.log10(float(np.sqrt((ca ** 2).mean())) + 1e-9)

    return {
        "available": True,
        "refDurationS": round(dur_r, 3),
        "cloneDurationS": round(dur_c, 3),
        "durationErrS": round(dur_c - dur_r, 3),
        "syncOffsetMs": int(best_lag * 10),
        "onsetCorr": round(best_corr, 3),
        "refLufs": round(lufs_r, 2) if lufs_r is not None else None,
        "cloneLufs": round(lufs_c, 2) if lufs_c is not None else None,
        "lufsDelta": round(lufs_c - lufs_r, 2) if (lufs_r is not None and lufs_c is not None) else None,
        "refRmsDb": round(rms_r, 2),
        "cloneRmsDb": round(rms_c, 2),
    }


def cmd_verify_edit(args: argparse.Namespace) -> int:
    ref_p = str(Path(args.ref).resolve())
    clone_p = str(Path(args.clone).resolve())
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    ref_info = _probe_video(ref_p)
    clone_info = _probe_video(clone_p)
    ref_fps = float(args.fps or ref_info["fps"] or 25.0)
    tol_s = float(args.cut_tol_frames) / max(ref_fps, 1e-3)

    # Cuts: prefer breakdown.json reference cuts when supplied (unless --detect-ref-cuts)
    spans: list[tuple[int, float, float]] = []
    if args.breakdown and not args.detect_ref_cuts and Path(args.breakdown).exists():
        bd = _read_json(Path(args.breakdown))
        shots = bd.get("shots") or []
        ref_cuts = [round(float(s["start"]), 3) for s in shots[1:] if float(s.get("start", 0)) > 0.05]
        spans = [(int(s.get("index", i + 1)), float(s["start"]), float(s["end"])) for i, s in enumerate(shots)]
    else:
        ref_cuts, _ = _detect_cuts(ref_p)
        bounds = [0.0] + ref_cuts + [ref_info["duration"]]
        spans = [(i + 1, bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] > bounds[i]]

    clone_cuts, _ = _detect_cuts(clone_p)
    cut_report = _match_cuts(ref_cuts, clone_cuts, tol_s)

    shot_rows, mean_mm, mean_psnr = _shot_visual_scores(
        ref_p, clone_p, spans, sample_fps=args.sample_fps, blur_r=args.blur
    )

    audio_report = _audio_compare(ref_p, clone_p) if args.with_audio else {"available": False, "reason": "skipped (pass --with-audio)"}

    dur_err = round(clone_info["duration"] - ref_info["duration"], 3)
    res_match = (ref_info["width"], ref_info["height"]) == (clone_info["width"], clone_info["height"])
    fps_match = abs(ref_info["fps"] - clone_info["fps"]) <= 0.1

    gates = {
        "cuts": (cut_report["f1"] >= 0.90) if (ref_cuts or clone_cuts) else True,
        "duration": abs(dur_err) <= max(0.15, tol_s),
        "visual": mean_mm <= args.threshold,
        "audioSync": (abs(audio_report["syncOffsetMs"]) <= 80) if audio_report.get("available") else None,
        "audioLoudness": (abs(audio_report["lufsDelta"]) <= 1.5) if (audio_report.get("available") and audio_report.get("lufsDelta") is not None) else None,
    }
    overall_pass = all(v is not False for v in gates.values())

    report = {
        "schema": SCHEMA_VERSION,
        "ref": ref_info,
        "clone": clone_info,
        "parity": {"resolutionMatch": res_match, "fpsMatch": fps_match, "durationErrS": dur_err},
        "threshold": args.threshold,
        "blur": args.blur,
        "cuts": cut_report,
        "visual": {"meanMismatch": mean_mm, "meanPsnrDb": mean_psnr, "worstShots": shot_rows[:10], "shots": shot_rows},
        "audio": audio_report,
        "gates": gates,
        "pass": overall_pass,
    }
    _write_json(out_dir / "report.json", report)

    def pf(v: bool | None) -> str:
        return "SKIP" if v is None else ("PASS" if v else "FAIL")

    lines = [
        f"# verify-edit: {Path(ref_p).name} vs {Path(clone_p).name}",
        "",
        f"- **Overall**: **{'PASS' if overall_pass else 'FAIL'}**",
        f"- **Container**: ref `{ref_info['width']}x{ref_info['height']} @ {ref_info['fps']} fps ({ref_info['duration']:.2f}s)` vs "
        f"clone `{clone_info['width']}x{clone_info['height']} @ {clone_info['fps']} fps ({clone_info['duration']:.2f}s)` "
        f"(dur Δ `{dur_err:+.3f}s` -> {pf(gates['duration'])}, res `{'match' if res_match else 'DIFF'}`, fps `{'match' if fps_match else 'DIFF'}`)",
        f"- **Cuts** (tol `±{args.cut_tol_frames}f` / `±{tol_s*1000:.0f} ms`): "
        f"ref `{len(ref_cuts)}`, clone `{len(clone_cuts)}`, F1 **`{cut_report['f1']:.3f}`**, "
        f"mean err `{cut_report['meanAbsErrMs']} ms`, max err `{cut_report['maxAbsErrMs']} ms` -> {pf(gates['cuts'])}",
        f"- **Visual** (mean mismatch{f' blur={args.blur}' if args.blur else ''}): "
        f"**`{mean_mm * 100:.2f}%`** (threshold `{args.threshold * 100:.1f}%`), mean PSNR `{mean_psnr:.2f} dB` -> {pf(gates['visual'])}",
    ]
    if audio_report.get("available"):
        lines.append(
            f"- **Audio**: dur Δ `{audio_report['durationErrS']:+.3f}s`, sync offset **`{audio_report['syncOffsetMs']:+d} ms`** "
            f"(corr `{audio_report['onsetCorr']:.3f}`) -> {pf(gates['audioSync'])}, "
            f"LUFS Δ `{audio_report['lufsDelta']}` -> {pf(gates['audioLoudness'])}"
        )
    else:
        lines.append(f"- **Audio**: {audio_report.get('reason', 'skipped')}")

    if cut_report["missed"] or cut_report["extra"]:
        lines += ["", "## Cut mismatches", f"- Missed ref cuts: `{cut_report['missed']}`", f"- Extra clone cuts: `{cut_report['extra']}`"]

    lines += [
        "",
        "## Worst shots (fix these first)",
        "| shot | start–end (s) | mean mismatch | max mismatch | PSNR (dB) | activity corr |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for r in shot_rows[:10]:
        ac = "n/a" if r["activityCorr"] is None else f"{r['activityCorr']:.3f}"
        lines.append(f"| #{r['shot']} | {r['start']:.2f}–{r['end']:.2f} | {r['meanMismatch']*100:.2f}% | {r['maxMismatch']*100:.2f}% | {r['meanPsnrDb']:.1f} | {ac} |")

    md = "\n".join(lines) + "\n"
    (out_dir / "report.md").write_text(md, encoding="utf-8")
    print(md)
    return 0 if overall_pass else 2


# --------------------------------------------------------------------------- status

def cmd_status(args: argparse.Namespace) -> int:
    proj = Path(args.project).resolve()
    manifest = _read_json(proj / "manifest.json") if (proj / "manifest.json").exists() else {}
    has_macro = (proj / "macro" / "VIDEO.md").exists() or (proj / "macro" / "breakdown.json").exists()
    q_path = proj / "micro" / "queue.json"
    queue = _read_json(q_path) if q_path.exists() else None
    v_path = proj / "verify" / "report.json"
    verify = _read_json(v_path) if v_path.exists() else None

    micro_dirs = [p for p in (proj / "micro").iterdir() if p.is_dir()] if (proj / "micro").exists() else []
    compared = sum(1 for d in micro_dirs if any(d.glob("compare-*")))

    print(f"re-edit status: {proj.name}")
    print(f"  source   : {manifest.get('source', '?')} ({manifest.get('sourceKind', '?')})")
    print(f"  mode     : {manifest.get('mode', '?')} | fidelity: {manifest.get('fidelity', '?')}")
    print(f"  macro    : {'DONE' if has_macro else 'pending'} ({proj / 'macro' / 'VIDEO.md'})")
    print(f"  micro    : {queue['count'] if queue else 0} queued, {len(micro_dirs)} dirs, {compared} with compare rounds")
    if verify:
        print(f"  verify   : {'PASS' if verify.get('pass') else 'FAIL'} | cuts F1={verify['cuts']['f1']} | visual mm={verify['visual']['meanMismatch']*100:.2f}%")
    else:
        print("  verify   : pending")
    return 0


# --------------------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="re-edit", description="Unified macro video forensics + micro motion verification CLI.")
    sub = p.add_subparsers(dest="cmd", required=True)

    doc = sub.add_parser("doctor", help="Check Python, rea-video, OpenCV, Bun, Playwright, ffmpeg, OCR/ASR/VLM.")
    doc.add_argument("--json", action="store_true")
    doc.set_defaults(func=cmd_doctor)

    ini = sub.add_parser("init", help="Initialize a .re-edit/<slug>/ workspace.")
    ini.add_argument("source", help="Video file, GIF, Lottie/Rive export, HTML file, or URL.")
    ini.add_argument("--slug", help="Project slug (defaults to normalized source name).")
    ini.add_argument("--root", default=".re-edit", help="Workspace root directory (default: .re-edit).")
    ini.add_argument("--mode", choices=["auto", "full-video", "motion-clone", "hybrid-video-motion"], default="auto")
    ini.add_argument("--fidelity", choices=["motion-faithful", "pixel-faithful", "mixed"], default="motion-faithful")
    ini.add_argument("--stack", help="Target stack hint (e.g. remotion, hyperframes, react-framer, css, threejs).")
    ini.add_argument("--additions", nargs="*", help="Additions/swaps for mixed fidelity.")
    ini.set_defaults(func=cmd_init)

    q = sub.add_parser("queue", help="Generate micro motion queue & starter specs from macro/breakdown.json.")
    q.add_argument("project", help="Path to .re-edit/<slug> directory.")
    q.add_argument("--breakdown", help="Explicit path to breakdown.json.")
    q.add_argument("--fidelity", choices=["motion-faithful", "pixel-faithful", "mixed"])
    q.add_argument("--all-overlays", action="store_true", help="Do not cap queued overlay cues at 15.")
    q.add_argument("--force", action="store_true", help="Overwrite existing spec.md files.")
    q.set_defaults(func=cmd_queue)

    tv = sub.add_parser("track-video", help="Extract reanimate-compatible track.json from a video shot using OpenCV.")
    tv.add_argument("--in", dest="input", required=True, help="Input video/GIF path.")
    tv.add_argument("--out", required=True, help="Output track.json path.")
    tv.add_argument("--start", default="0", help="Start time (seconds, mm:ss, or Nms).")
    tv.add_argument("--end", help="End time (same formats).")
    tv.add_argument("--fps", type=float, help="Target sampling fps (default: source fps).")
    tv.add_argument("--crop", help="Optional crop x,y,w,h in source pixels.")
    tv.add_argument("--mode", choices=["auto", "fg", "camera", "region"], default="auto")
    tv.add_argument("--selector", default="subject", help="Logical selector name written into track.json.")
    tv.add_argument("--diff-thresh", type=float, default=22.0, help="Foreground difference threshold (0-255).")
    tv.add_argument("--smooth", type=int, default=0, help="Odd median smoothing window (try 3 for compressed video).")
    tv.set_defaults(func=cmd_track_video)

    ve = sub.add_parser("verify-edit", help="Dual Macro + Micro verification comparing reference vs remake video.")
    ve.add_argument("--ref", required=True, help="Reference video path.")
    ve.add_argument("--clone", required=True, help="Remake/clone video path.")
    ve.add_argument("--breakdown", help="Optional macro/breakdown.json for canonical reference cuts/shots.")
    ve.add_argument("--detect-ref-cuts", action="store_true", help="Detect cuts on ref video even if breakdown.json is supplied.")
    ve.add_argument("--out", required=True, help="Output directory for report.json and report.md.")
    ve.add_argument("--cut-tol-frames", type=float, default=2.0, help="Cut alignment tolerance in frames (default: 2).")
    ve.add_argument("--fps", type=float, help="Override fps for tolerance math.")
    ve.add_argument("--sample-fps", type=float, default=4.0, help="Per-shot visual comparison sampling fps (default: 4).")
    ve.add_argument("--threshold", type=float, default=0.05, help="Max mean pixel mismatch fraction (default: 0.05; use 0.02 for pixel-faithful).")
    ve.add_argument("--blur", type=int, default=0, help="Gaussian blur radius in px for stochastic particles/grain.")
    ve.add_argument("--with-audio", action="store_true", help="Compare audio duration, onset sync offset, and LUFS loudness.")
    ve.set_defaults(func=cmd_verify_edit)

    st = sub.add_parser("status", help="Show compact status of a .re-edit/<slug> workspace.")
    st.add_argument("project", help="Path to .re-edit/<slug> directory.")
    st.set_defaults(func=cmd_status)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
