"""Offline frame preflight: synthetic NC and snapshots, never machine access."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nested_retention import SOURCE, PLAN, FIXTURE, synthetic
from review_job import run_review, ReviewProfile
from frame_test import check, AIR, NC


class FramePreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.package = self.root / "review"
        def fake_cam(src, dst, **kwargs):
            dst.write_text(synthetic())
            return "synthetic"
        with patch("review_job.export_review", side_effect=fake_cam):
            result = run_review(SOURCE, self.package, fixture_path=FIXTURE, nested_tab_plan=PLAN, profile=ReviewProfile("1.9","0.1",1.6))
        self.assertEqual(result["status"], "static_screen_passed", result)
        self.start = self.snapshot("start", [76, 55, -14])
        self.end = self.snapshot("end", [26, 5, -11])

    def snapshot(self, name, position, offset=(26, 5, -26)):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(dict(schema_version=1, captured_on="2026-12-31",
            units="mm", controller_state="Idle", coordinate_system="G54",
            bounds_status="nominal-unverified", g54_xyz_mm=list(offset),
            mpos_xyz_mm=position, g92_xyz_mm=[0,0,0], tool_length_offset_mm=0,
            machine_min_xyz_mm=[0,0,-39], machine_max_xyz_mm=[152,113,0])))
        return path

    def air(self):
        return check(self.package, FIXTURE, self.start, "air")

    def cut(self, snapshot=None):
        return check(self.package, FIXTURE, snapshot or self.end, "cut")

    def test_two_phases(self):
        original = (self.package / NC).read_bytes()
        air = self.air()
        self.assertFalse(air["machining_approved"])
        self.assertTrue(air["air_screen"]["passed"])
        self.assertEqual(len(air["retention"]["contours"]), 2)
        self.assertIn("AIR CUT ONLY", (self.package / "air_preflight" / AIR).read_text())
        self.assertEqual(original, (self.package / NC).read_bytes())
        with self.assertRaises(FileExistsError):
            self.air()
        final = self.cut()
        self.assertEqual(final["air_sha256"], air["air_sha256"])
        self.assertFalse(final["machining_approved"])
        with self.assertRaises(FileExistsError):
            self.cut()

    def test_no_air_or_wrong_end(self):
        with self.assertRaises(FileNotFoundError):
            self.cut()
        self.air()
        with self.assertRaisesRegex(ValueError, "air-cut end"):
            self.cut(self.start)
        with self.assertRaisesRegex(ValueError, "G54 changed"):
            self.cut(self.snapshot("shifted", [27,5,-11], (27,5,-26)))
        self.assertFalse((self.package / "cut_preflight.json").exists())

    def test_changed_air(self):
        self.air()
        path = self.package / "air_preflight" / AIR
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "Air-cut file changed"):
            self.cut()

    def test_changed_source_or_fixture(self):
        different = self.root / "fixture.json"
        different.write_bytes(FIXTURE.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "fixture differs"):
            check(self.package, different, self.start, "air")
        path = self.package / NC
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.air()
        self.assertFalse((self.package / "air_preflight").exists())

    def test_machine_range_rejected(self):
        snapshot = self.snapshot("limited", [76,55,-14])
        data = json.loads(snapshot.read_text())
        data["machine_max_xyz_mm"][0] = 100
        snapshot.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Original cutting file rejected"):
            check(self.package, FIXTURE, snapshot, "air")
        self.assertFalse((self.package / "air_preflight").exists())
