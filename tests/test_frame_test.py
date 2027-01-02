"""Offline frame preflight: synthetic NC and snapshots, never machine access."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nested_retention import SOURCE, PLAN, FIXTURE, synthetic
from review_job import run_review, ReviewProfile
from frame_test import check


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
        original = (self.package / "review_milling.nc").read_bytes()
        air = self.air()
        self.assertFalse(air["machining_approved"])
        self.assertTrue(air["air_screen"]["passed"])
        self.assertEqual(len(air["retention"]["contours"]), 2)
        self.assertIn("AIR CUT ONLY", (self.package / "review_aircut.nc").read_text())
        self.assertEqual(original, (self.package / "review_milling.nc").read_bytes())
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
        self.assertFalse((self.package / "evidence/cut_preflight.json").exists())

    def test_changed_air(self):
        self.air()
        path = self.package / "review_aircut.nc"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "Air-cut file changed"):
            self.cut()

    def test_changed_source_or_fixture(self):
        different = self.root / "fixture.json"
        different.write_bytes(FIXTURE.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "fixture differs"):
            check(self.package, different, self.start, "air")
        path = self.package / "review_milling.nc"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.air()
        self.assertFalse((self.package / "evidence/air_preflight.json").exists())

    def test_machine_range_rejected(self):
        snapshot = self.snapshot("limited", [76,55,-14])
        data = json.loads(snapshot.read_text())
        data["machine_max_xyz_mm"][0] = 100
        snapshot.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Original cutting file rejected"):
            check(self.package, FIXTURE, snapshot, "air")
        self.assertFalse((self.package / "evidence/air_preflight.json").exists())

    def test_legacy_package_stays_in_place(self):
        job = self.package
        evidence = job / "evidence"
        report = json.loads((evidence / "review.json").read_text())
        artifacts = report["artifacts"]
        del artifacts["source.dxf"]
        (job / "source.dxf").unlink()
        for current, historical in (("review_milling.nc", "UNAPPROVED_review.nc"),
                                    ("evidence/cam.log", "cam.log")):
            (job / current).rename(job / historical)
            artifacts[historical] = artifacts.pop(current)
        (evidence / "review.json").unlink()
        evidence.rmdir()
        manifest = job / "review.json"
        manifest.write_text(json.dumps(report))
        original = manifest.read_bytes()
        self.air()
        self.assertTrue((job / "air_preflight/frame_aircut.nc").is_file())
        self.assertFalse(self.cut()["machining_approved"])
        self.assertTrue((job / "cut_preflight.json").is_file())
        self.assertEqual(manifest.read_bytes(), original)
        self.assertFalse(evidence.exists())

    def test_bound_inputs_and_stale_evidence(self):
        for name in ("source.dxf", "nested_tab_plan.json", "evidence/cam.log", "prepared_review.dxf"):
            path = self.package / name
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "hash changed"):
                self.air()
            path.write_bytes(original)
        self.air()
        evidence = self.package / "evidence"
        self.assertEqual(self.start.read_bytes(), (evidence / "start.json").read_bytes())
        for name in ("air_preflight.json", "start.json", "review.json"):
            path = evidence / name
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "evidence"):
                self.cut()
            path.write_bytes(original)
        self.assertFalse((evidence / "cut_preflight.json").exists())
