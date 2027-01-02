"""Real native CAM trials: strict success for lantern, characterize circular tabs."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
from review_job import run_review
from frame_test import check
from run_compensation_experiment import findings
from validate_gcode import Limits
from fixture_geometry import load_fixture


class DecorativeNestedNative(unittest.TestCase):
    def test_decorative_trials(self):
        fixture = ROOT / "config/fixtures/job-measured-height-aware.json"
        for name, contours, tabs, thick in (("07_lantern_window", 4, 10, False),
                                     ("07_lantern_window", 4, 10, True),
                                     ("03_flower", 2, 6, False), ("04_butterfly", 5, 12, False)):
            with self.subTest(name=name, thick=thick), tempfile.TemporaryDirectory() as tmp:
                source = ROOT / "designs/examples" / (name + ".dxf")
                plan = ROOT / "config/tabs" / (name + ("_nested_07mm.json" if thick else "_nested.json"))
                job = Path(tmp) / "review"
                report = run_review(source, job, fixture_path=fixture, nested_tab_plan=plan)
                print("DECORATIVE_NESTED_RESULT", name, thick, json.dumps({
                    "status": report["status"], "errors": report["validation"]["errors"],
                    "retention": report["nested_retention"]}), flush=True)
                if report["status"] != "static_screen_passed":
                    self.assertFalse(job.exists())
                    self.assertFalse(report["nested_retention"]["passed"])
                    self.assertTrue(report["validation"]["errors"])
                    # The lantern is the next intended physically testable design.
                    self.assertNotEqual(name, "07_lantern_window", report["validation"]["errors"])
                    continue
                retained = report["nested_retention"]["contours"]
                self.assertEqual(len(retained), contours)
                self.assertEqual(sum(len(c["tabs"]) for c in retained), tabs)
                self.assertTrue(all(c["passes"] == 5 for c in retained))
                self.assertTrue(all(t["deep_traverses"] == 3 for c in retained for t in c["tabs"]))
                self.assertTrue(all(t["nominal_thickness_mm"] == (0.7 if thick else 0.5)
                                    for c in retained for t in c["tabs"]))
                self.assertFalse(report["machining_approved"])
                geometric = findings((job / f"{job.name}_milling.nc").read_text(), source, None, True,
                    Limits(fixture=load_fixture(fixture), min_z=-2.1),
                    expected_depths=(-0.5, -1.0, -1.5, -2.0, -2.1))
                self.assertTrue(geometric["geometry_pass"], geometric)
                self.assertTrue(geometric["inside_before_outside"], geometric)
                if name == "07_lantern_window":
                    snapshot = dict(schema_version=1, captured_on="2026-12-31", units="mm",
                        controller_state="Idle", coordinate_system="G54", bounds_status="nominal-unverified",
                        g54_xyz_mm=[26,5,-26], mpos_xyz_mm=[76,55,-14], g92_xyz_mm=[0,0,0],
                        tool_length_offset_mm=0, machine_min_xyz_mm=[0,0,-39], machine_max_xyz_mm=[152,113,0])
                    start = Path(tmp) / "start.json"
                    end = Path(tmp) / "end.json"
                    start.write_text(json.dumps(snapshot))
                    snapshot["mpos_xyz_mm"] = [26,5,-10.9]
                    end.write_text(json.dumps(snapshot))
                    air = check(job, fixture, start, "air")
                    cut = check(job, fixture, end, "cut")
                    self.assertEqual(air["air_sha256"], cut["air_sha256"])
                    self.assertFalse(cut["machining_approved"])
                    self.assertEqual(air["retention"], cut["retention"])
                    self.assertEqual(cut["retention"], report["nested_retention"])
