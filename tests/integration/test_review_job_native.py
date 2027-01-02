"""Native review-job regression: no retained NC, no controller or live profile."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"tests")]
from batch_dxf2gcode import ReviewProfile
from review_job import run_review
from run_compensation_experiment import findings
from fixture_geometry import load_fixture
from validate_gcode import Limits


class ReviewJobNative(unittest.TestCase):
    def test_nested_examples(self):
        fixture=ROOT/"config/fixtures/job-measured-height-aware.json"
        for name in ("05_decorative_frame","06_ornament"):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                original=ROOT/"designs/examples"/(name+".dxf")
                dest=Path(tmp)/"review"
                report=run_review(original,dest,fixture_path=fixture,center=True,profile=ReviewProfile("1.9","0.1",1.6))
                self.assertEqual(report["status"],"static_screen_passed",report)
                check=findings((dest/f"{dest.name}_milling.nc").read_text(),original,None,True,
                               Limits(fixture=load_fixture(fixture)))
                self.assertTrue(check["geometry_pass"],check)
                self.assertTrue(check["inside_before_outside"],check)
                print("REVIEW_JOB_RESULT",name,"static, geometry and order PASS",flush=True)

    def test_custom_profile(self):
        # Synthetic fixture for test coverage ONLY: not actual machine measurements.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=json.loads((ROOT/"config/fixtures/job-measured-height-aware.json").read_text())
            data.update(tool_diameter_mm=2.0,stock_top_above_spoilboard_mm=3.9)
            fixture=root/"synthetic.json"
            fixture.write_text(json.dumps(data))
            dest=root/"review"
            report=run_review(ROOT/"designs/examples/05_decorative_frame.dxf",dest,
                              fixture_path=fixture,profile=ReviewProfile("2.0","0.1",2.0))
            self.assertEqual(report["status"],"static_screen_passed",report)
            self.assertAlmostEqual(report["validation"]["bounds"][2],-2.1)
            self.assertEqual(report["cam"]["profile"]["tool_diameter_mm"],2.0)
            bounds=report["validation"]["cutting_xy_bounds"]
            for a,b in zip(bounds,(11.5,11.5,88.5,88.5)):
                self.assertAlmostEqual(a,b,delta=0.005)
            print("REVIEW_JOB_RESULT synthetic custom profile PASS",flush=True)
