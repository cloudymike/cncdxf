"""Native BREAKS regression on nested designs; no physical machining."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"tests")]
from review_job import run_review
from batch_dxf2gcode import ReviewProfile
from run_compensation_experiment import findings
from fixture_geometry import load_fixture
from validate_gcode import Limits
from frame_test import check as frame_preflight


class NativeNestedRetention(unittest.TestCase):
    def test_frame(self):
        original=ROOT/"designs/examples/05_decorative_frame.dxf"
        plan=ROOT/"config/tabs/05_decorative_frame_nested.json"
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            report=run_review(original,output,fixture_path=fixture,nested_tab_plan=plan,profile=ReviewProfile("1.9","0.1",1.6))
            print("NESTED_TAB_RESULT frame",report.get("nested_retention"),flush=True)
            self.assertEqual(report["status"],"static_screen_passed",report)
            self.assertEqual(len(report["nested_retention"]["contours"]),2)
            self.assertEqual(sum(len(c["tabs"]) for c in report["nested_retention"]["contours"]),8)
            for c in report["nested_retention"]["contours"]:
                self.assertEqual(c["passes"],4)
                self.assertTrue(all(t["deep_traverses"]==2 for t in c["tabs"]))
            independent=findings((output/f"{output.name}_milling.nc").read_text(),original,None,True,
                                 Limits(fixture=load_fixture(fixture)))
            self.assertTrue(independent["geometry_pass"],independent)
            self.assertTrue(independent["inside_before_outside"],independent)

            # Synthetic coordinates are deliberately not live machine readings.
            snapshot = dict(schema_version=1, captured_on="2026-12-31", units="mm",
                controller_state="Idle", coordinate_system="G54", bounds_status="nominal-unverified",
                g54_xyz_mm=[26,5,-26], mpos_xyz_mm=[76,55,-14], g92_xyz_mm=[0,0,0],
                tool_length_offset_mm=0, machine_min_xyz_mm=[0,0,-39],
                machine_max_xyz_mm=[152,113,0])
            start=Path(tmp)/"start.json"
            end=Path(tmp)/"end.json"
            start.write_text(json.dumps(snapshot))
            snapshot["mpos_xyz_mm"]=[26,5,-11]
            end.write_text(json.dumps(snapshot))
            air=frame_preflight(output,fixture,start,"air")
            cut=frame_preflight(output,fixture,end,"cut")
            self.assertEqual(air["air_sha256"],cut["air_sha256"])
            self.assertFalse(cut["machining_approved"])
            print("FRAME_PREFLIGHT native air and cut static PASS (synthetic snapshots)",flush=True)

    def test_frame_overcut_02(self):
        original=ROOT/"designs/examples/05_decorative_frame.dxf"
        plan=ROOT/"config/tabs/05_decorative_frame_nested.json"
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            report=run_review(original,output,fixture_path=fixture,nested_tab_plan=plan,
                              profile=ReviewProfile())
            print("FRAME_OVERCUT_02_NATIVE",report["nested_retention"],report["validation"]["errors"],flush=True)
            self.assertEqual(report["status"],"static_screen_passed",report)
            self.assertEqual(report["validation"]["bounds"][2],-2.1)
            self.assertEqual(len(report["nested_retention"]["contours"]),2)
            for c in report["nested_retention"]["contours"]:
                self.assertEqual(c["passes"],5)
                self.assertEqual(len(c["tabs"]),4)
                self.assertTrue(all(t["deep_traverses"]==3 and t["nominal_thickness_mm"]==0.5
                                    for t in c["tabs"]))
            snapshot=dict(schema_version=1,captured_on="2026-12-31",units="mm",
                controller_state="Idle",coordinate_system="G54",bounds_status="nominal-unverified",
                g54_xyz_mm=[26,5,-26],mpos_xyz_mm=[76,55,-14],g92_xyz_mm=[0,0,0],
                tool_length_offset_mm=0,machine_min_xyz_mm=[0,0,-39],
                machine_max_xyz_mm=[152,113,0])
            start=Path(tmp)/"start.json"
            end=Path(tmp)/"end.json"
            start.write_text(json.dumps(snapshot))
            snapshot["mpos_xyz_mm"]=[26,5,-10.9]
            end.write_text(json.dumps(snapshot))
            air=frame_preflight(output,fixture,start,"air")
            cut=frame_preflight(output,fixture,end,"cut")
            self.assertAlmostEqual(air["air_screen"]["bounds"][2],1.0)
            self.assertEqual(air["air_screen"]["bounds"][5],15.1)
            self.assertEqual(air["air_sha256"],cut["air_sha256"])
            self.assertFalse(cut["machining_approved"])
            print("FRAME_OVERCUT_02_PREFLIGHT native +3.1 mm air and cut static PASS",flush=True)

    def test_ornament_characterization(self):
        # Arc-break behavior is uncertain. Do not treat a rejected candidate
        # as a workflow success; ensure rejection prevents publication.
        original=ROOT/"designs/examples/06_ornament.dxf"
        plan=ROOT/"config/tabs/06_ornament_nested.json"
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            report=run_review(original,output,fixture_path=fixture,nested_tab_plan=plan,profile=ReviewProfile("1.9","0.1",1.6))
            print("NESTED_TAB_RESULT ornament",report.get("nested_retention"),flush=True)
            print("NESTED_TAB_STATIC_ERRORS ornament",report["validation"]["errors"],flush=True)
            if report["status"]=="static_screen_passed":
                self.assertEqual(len(report["nested_retention"]["contours"]),9)
                self.assertEqual(sum(len(c["tabs"]) for c in report["nested_retention"]["contours"]),20)
                independent=findings((output/f"{output.name}_milling.nc").read_text(),original,None,True,
                                     Limits(fixture=load_fixture(fixture)))
                self.assertTrue(independent["geometry_pass"],independent)
                self.assertTrue(independent["inside_before_outside"],independent)
            else:
                self.assertFalse(output.exists())
                self.assertFalse(report["nested_retention"]["passed"])
