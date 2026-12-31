"""Native BREAKS regression on nested designs; no physical machining."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"tests")]
from review_job import run_review
from run_compensation_experiment import findings
from fixture_geometry import load_fixture
from validate_gcode import Limits


class NativeNestedRetention(unittest.TestCase):
    def test_frame(self):
        original=ROOT/"designs/examples/05_decorative_frame.dxf"
        plan=ROOT/"config/tabs/05_decorative_frame_nested.json"
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            report=run_review(original,output,fixture_path=fixture,nested_tab_plan=plan)
            print("NESTED_TAB_RESULT frame",report.get("nested_retention"),flush=True)
            self.assertEqual(report["status"],"static_screen_passed",report)
            self.assertEqual(len(report["nested_retention"]["contours"]),2)
            self.assertEqual(sum(len(c["tabs"]) for c in report["nested_retention"]["contours"]),8)
            for c in report["nested_retention"]["contours"]:
                self.assertEqual(c["passes"],4)
                self.assertTrue(all(t["deep_traverses"]==2 for t in c["tabs"]))
            independent=findings((output/"UNAPPROVED_review.nc").read_text(),original,None,True,
                                 Limits(fixture=load_fixture(fixture)))
            self.assertTrue(independent["geometry_pass"],independent)
            self.assertTrue(independent["inside_before_outside"],independent)

    def test_ornament_characterization(self):
        # Arc-break behavior is uncertain. Do not treat a rejected candidate
        # as a workflow success; ensure rejection prevents publication.
        original=ROOT/"designs/examples/06_ornament.dxf"
        plan=ROOT/"config/tabs/06_ornament_nested.json"
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            report=run_review(original,output,fixture_path=fixture,nested_tab_plan=plan)
            print("NESTED_TAB_RESULT ornament",report.get("nested_retention"),flush=True)
            print("NESTED_TAB_STATIC_ERRORS ornament",report["validation"]["errors"],flush=True)
            if report["status"]=="static_screen_passed":
                self.assertEqual(len(report["nested_retention"]["contours"]),9)
                self.assertEqual(sum(len(c["tabs"]) for c in report["nested_retention"]["contours"]),20)
                independent=findings((output/"UNAPPROVED_review.nc").read_text(),original,None,True,
                                     Limits(fixture=load_fixture(fixture)))
                self.assertTrue(independent["geometry_pass"],independent)
                self.assertTrue(independent["inside_before_outside"],independent)
            else:
                self.assertFalse(output.exists())
                self.assertFalse(report["nested_retention"]["passed"])
