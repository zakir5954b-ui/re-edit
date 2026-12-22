"""End-to-end verification tests for re-edit CLI, CV-to-easing bridge, queue, verify-edit, and SKILL.md integrity."""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = REPO_ROOT / "scripts" / "re_edit.py"
EASING_TS = REPO_ROOT / "scripts" / "motion" / "easing.ts"


def _ease_out_expo(t: float) -> float:
    return 1.0 if t >= 1.0 else 1.0 - (2.0 ** (-10.0 * t))


def _make_slide_video(path: Path, fps: int = 30, dur_s: float = 1.6, start_s: float = 0.2, anim_s: float = 0.8, delay_s: float = 0.0, size: tuple[int, int] = (320, 180)) -> None:
    """Create a dark-ground video with a crisp white rectangle rising along easeOutExpo."""
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    total = int(round(fps * dur_s))
    for i in range(total):
        t = i / fps - (start_s + delay_s)
        p = 0.0 if t <= 0 else (1.0 if t >= anim_s else _ease_out_expo(t / anim_s))
        y = int(round(110 - 70 * p))
        frame = np.full((h, w, 3), 16, dtype=np.uint8)
        cv2.rectangle(frame, (110, y), (210, y + 36), (245, 245, 245), -1)
        writer.write(frame)
    writer.release()


def _make_zoom_video(path: Path, fps: int = 25, dur_s: float = 1.6, size: tuple[int, int] = (320, 180)) -> None:
    """Create a textured frame that smoothly zooms in (Ken Burns / still_motion)."""
    w, h = size
    rng = np.random.default_rng(42)
    canvas = np.full((h * 2, w * 2, 3), 24, dtype=np.uint8)
    for _ in range(80):
        cx, cy = int(rng.integers(20, w * 2 - 20)), int(rng.integers(20, h * 2 - 20))
        r = int(rng.integers(6, 18))
        col = tuple(int(c) for c in rng.integers(80, 250, size=3))
        cv2.circle(canvas, (cx, cy), r, col, -1)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    total = int(round(fps * dur_s))
    for i in range(total):
        p = i / max(1, total - 1)
        scale = 1.0 + 0.35 * p
        crop_w, crop_h = w / scale, h / scale
        x0 = w - crop_w / 2.0
        y0 = h - crop_h / 2.0
        src = np.float32([[x0, y0], [x0 + crop_w, y0], [x0, y0 + crop_h]])
        dst = np.float32([[0, 0], [w, 0], [0, h]])
        M = cv2.getAffineTransform(src, dst)
        frame = cv2.warpAffine(canvas, M, (w, h))
        writer.write(frame)
    writer.release()


def _make_cut_video(path: Path, cut_times: list[float], fps: int = 25, dur_s: float = 3.0, size: tuple[int, int] = (320, 180)) -> None:
    w, h = size
    colours = [(220, 40, 40), (30, 190, 60), (40, 80, 230), (220, 200, 30)]
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    total = int(round(fps * dur_s))
    for i in range(total):
        t = i / fps
        seg = sum(1 for c in cut_times if t >= c)
        col = colours[seg % len(colours)]
        frame = np.full((h, w, 3), col, dtype=np.uint8)
        cv2.putText(frame, f"S{seg+1}", (120, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
        writer.write(frame)
    writer.release()


class TestSkillIntegrity(unittest.TestCase):
    def test_skill_frontmatter_and_reference_links(self) -> None:
        skill_md = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---\n"))
        self.assertIn("name: re-edit", skill_md)
        self.assertIn("description:", skill_md)
        refs = sorted(set(re.findall(r"references/[a-zA-Z0-9._-]+\.md", skill_md)))
        self.assertGreaterEqual(len(refs), 8)
        for rel in refs:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing referenced file: {rel}")


class TestReEditCli(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="re_edit_test_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8")

    def test_init_and_queue_and_status(self) -> None:
        vid = self.tmp / "sample.mp4"
        _make_cut_video(vid, [1.0, 2.0])
        r = self._run("init", str(vid), "--slug", "demo", "--root", str(self.tmp / ".re-edit"))
        self.assertEqual(r.returncode, 0, r.stderr)
        proj = self.tmp / ".re-edit" / "demo"
        manifest = json.loads((proj / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "hybrid-video-motion")

        # Write realistic rea-video-compatible breakdown.json + scenes.json
        bd = {
            "schema": "rea_video.breakdown.v1",
            "source": {"path": str(vid), "filename": vid.name, "width": 320, "height": 180, "fps": 25.0, "duration": 3.0},
            "shots": [
                {"index": 1, "start": 0.0, "end": 1.0, "transition_in": "cut", "base": {"label": "code_render"}, "description": "particle globe intro", "motion": {"events": [{"t0": 0.1, "t1": 0.6, "kind": "appear", "slide": "up", "easing": "ease_out"}]}},
                {"index": 2, "start": 1.0, "end": 2.0, "transition_in": "dissolve", "transition": {"start": 0.85, "end": 1.15}, "base": {"label": "live_action"}},
                {"index": 3, "start": 2.0, "end": 3.0, "transition_in": "cut", "base": {"label": "still_motion"}},
            ],
            "packaging": {
                "text_cues": [
                    {"shot": 1, "start": 0.2, "end": 0.9, "kind": "huazi", "anim_in": "pop", "text": "LAUNCH", "box": [0.2, 0.7, 0.6, 0.15], "part_of_picture": False},
                    {"shot": 2, "start": 1.1, "end": 1.8, "kind": "scene", "anim_in": "cut", "text": "STORE SIGN", "part_of_picture": True},
                ]
            },
        }
        (proj / "macro" / "breakdown.json").write_text(json.dumps(bd), encoding="utf-8")
        (proj / "macro" / "frames").mkdir(parents=True, exist_ok=True)
        (proj / "macro" / "frames" / "scenes.json").write_text(json.dumps({
            "scenes": [{"id": "scene_01", "shot": 1, "start": 0.0, "end": 1.0, "enter": "cut", "measure": {"ground": "#0a0a0a", "box": [0.1, 0.1, 0.9, 0.9], "pieces": 150, "cover": 0.12, "colours": [{"hex": "#ffffff"}]}}]
        }), encoding="utf-8")

        rq = self._run("queue", str(proj))
        self.assertEqual(rq.returncode, 0, rq.stderr)
        qdata = json.loads((proj / "micro" / "queue.json").read_text(encoding="utf-8"))
        self.assertEqual(qdata["count"], 4)  # shot1 code_render + tr_002 dissolve + shot3 still_motion + ov_001 huazi
        ids = {i["id"]: i for i in qdata["items"]}
        self.assertTrue(ids["shot_001_code_render"]["blurRecommended"])
        self.assertEqual(ids["shot_003_still_motion"]["trackMode"], "camera")
        self.assertIn("ov_001_huazi", ids)
        self.assertTrue((proj / "micro" / "shot_001_code_render" / "spec.md").is_file())

        rs = self._run("status", str(proj))
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertIn("4 queued", rs.stdout)

    def test_track_video_fg_and_easing_ts_bridge(self) -> None:
        vid = self.tmp / "slide.mp4"
        _make_slide_video(vid)
        track = self.tmp / "track.json"
        r = self._run("track-video", "--in", str(vid), "--out", str(track), "--mode", "fg", "--fps", "30", "--selector", "card")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(track.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data["samples"]), 40)

        bun = shutil.which("bun")
        if bun:
            re_eas = subprocess.run([bun, str(EASING_TS), "--track", str(track), "--selector", "card", "--prop", "translateY"], capture_output=True, text=True)
            self.assertEqual(re_eas.returncode, 0, re_eas.stderr)
            fit = json.loads(re_eas.stdout)
            self.assertLess(fit["change"], -55.0)
            self.assertGreater(fit["change"], -85.0)
            self.assertLess(fit["bestFits"][0]["rmse"], 0.08)
            self.assertIn("out", fit["bestFits"][0]["name"].lower())

    def test_track_video_camera_zoom(self) -> None:
        vid = self.tmp / "zoom.mp4"
        _make_zoom_video(vid)
        track = self.tmp / "cam_track.json"
        r = self._run("track-video", "--in", str(vid), "--out", str(track), "--mode", "camera", "--fps", "25")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(track.read_text(encoding="utf-8"))
        last_mat = data["samples"][-1]["els"]["subject"]["transform"]
        nums = [float(x) for x in re.search(r"matrix\(([^)]+)\)", last_mat).group(1).split(",")]
        final_scale = math.hypot(nums[0], nums[1])
        self.assertGreater(final_scale, 1.25)
        self.assertLess(final_scale, 1.48)

    def test_verify_edit_pass_and_fail(self) -> None:
        ref = self.tmp / "ref.mp4"
        same = self.tmp / "same.mp4"
        shifted = self.tmp / "shifted.mp4"
        _make_cut_video(ref, [1.0, 2.0])
        shutil.copyfile(ref, same)
        _make_cut_video(shifted, [1.4, 2.3])

        rp = self._run("verify-edit", "--ref", str(ref), "--clone", str(same), "--out", str(self.tmp / "v_pass"))
        self.assertEqual(rp.returncode, 0, rp.stdout + rp.stderr)
        rep_pass = json.loads((self.tmp / "v_pass" / "report.json").read_text(encoding="utf-8"))
        self.assertTrue(rep_pass["pass"])
        self.assertGreaterEqual(rep_pass["cuts"]["f1"], 0.99)
        self.assertEqual(rep_pass["visual"]["meanMismatch"], 0.0)

        rf = self._run("verify-edit", "--ref", str(ref), "--clone", str(shifted), "--out", str(self.tmp / "v_fail"))
        self.assertEqual(rf.returncode, 2, rf.stdout + rf.stderr)
        rep_fail = json.loads((self.tmp / "v_fail" / "report.json").read_text(encoding="utf-8"))
        self.assertFalse(rep_fail["pass"])
        self.assertFalse(rep_fail["gates"]["cuts"])
        self.assertGreater(rep_fail["visual"]["meanMismatch"], 0.2)

    def test_track_video_region_crop_and_audio_verify(self) -> None:
        vid = self.tmp / "slide_region.mp4"
        _make_slide_video(vid)
        track = self.tmp / "region.json"
        r = self._run(
            "track-video", "--in", str(vid), "--out", str(track),
            "--mode", "region", "--crop", "90,25,140,130", "--fps", "30", "--smooth", "3",
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(track.read_text(encoding="utf-8"))
        self.assertEqual(data["mode"], "region")
        self.assertGreaterEqual(len(data["samples"]), 40)

        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            base_v = self.tmp / "base.mp4"
            _make_cut_video(base_v, [1.0], dur_s=2.0)
            ref_a = self.tmp / "ref_a.mp4"
            shift_a = self.tmp / "shift_a.mp4"
            subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(base_v),
                 "-f", "lavfi", "-i", "sine=frequency=880:duration=0.15",
                 "-filter_complex", "[1:a]adelay=500|500,apad=whole_dur=2.0[a]",
                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(ref_a)],
                check=True,
            )
            subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(base_v),
                 "-f", "lavfi", "-i", "sine=frequency=880:duration=0.15",
                 "-filter_complex", "[1:a]adelay=700|700,apad=whole_dur=2.0[a]",
                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(shift_a)],
                check=True,
            )

            rp = self._run("verify-edit", "--ref", str(ref_a), "--clone", str(ref_a), "--out", str(self.tmp / "va_pass"), "--with-audio")
            self.assertEqual(rp.returncode, 0, rp.stdout + rp.stderr)
            pa = json.loads((self.tmp / "va_pass" / "report.json").read_text(encoding="utf-8"))
            self.assertTrue(pa["audio"]["available"])
            self.assertEqual(pa["audio"]["syncOffsetMs"], 0)
            self.assertTrue(pa["gates"]["audioSync"])

            rf = self._run("verify-edit", "--ref", str(ref_a), "--clone", str(shift_a), "--out", str(self.tmp / "va_fail"), "--with-audio")
            self.assertEqual(rf.returncode, 2, rf.stdout + rf.stderr)
            fa = json.loads((self.tmp / "va_fail" / "report.json").read_text(encoding="utf-8"))
            self.assertFalse(fa["gates"]["audioSync"])
            self.assertGreaterEqual(abs(fa["audio"]["syncOffsetMs"]), 150)


if __name__ == "__main__":
    unittest.main()
