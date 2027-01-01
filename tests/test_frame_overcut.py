"""The two explicit frame profiles must not be interchanged or silently widened."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nested_retention import SOURCE, PLAN, FIXTURE, synthetic
from batch_dxf2gcode import ReviewProfile
from nested_retention import screen, load_plan, EXPERIMENT_DEPTHS, depths_for_overcut
from review_job import run_review
from frame_test import check


class FrameOvercutTests(unittest.TestCase):
    def test_depth_match_is_strict(self):
        plan = load_plan(PLAN, SOURCE)
        self.assertEqual(depths_for_overcut("0.2"), (-0.5,-1,-1.5,-2,-2.1))
        self.assertTrue(screen(synthetic(depths=EXPERIMENT_DEPTHS), plan, overcut_mm="0.2")["passed"])
        self.assertFalse(screen(synthetic(), plan, overcut_mm="0.2")["passed"])
        self.assertFalse(screen(synthetic(depths=EXPERIMENT_DEPTHS), plan)["passed"])
        self.assertFalse(screen(synthetic(depths=EXPERIMENT_DEPTHS,bad_tab=True), plan, overcut_mm="0.2")["passed"])
        for value in ("0.15","0.3","NaN","-0.1"):
            with self.subTest(value=value), self.assertRaises((ValueError,ArithmeticError)):
                depths_for_overcut(value)

    def test_new_profile_both_phases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            output=root/"review"
            def fake_cam(src,dst,**kwargs):
                self.assertEqual(float(kwargs["review_profile"].final_z),-2.1)
                dst.write_text(synthetic(depths=EXPERIMENT_DEPTHS))
                return "synthetic"
            with patch("review_job.export_review",side_effect=fake_cam):
                report=run_review(SOURCE,output,fixture_path=FIXTURE,nested_tab_plan=PLAN,
                                  profile=ReviewProfile("1.9","0.2",1.6))
            self.assertEqual(report["status"],"static_screen_passed",report)
            snapshot=dict(schema_version=1,captured_on="2026-12-31",units="mm",
                          controller_state="Idle",coordinate_system="G54",bounds_status="nominal-unverified",
                          g54_xyz_mm=[26,5,-26],mpos_xyz_mm=[76,55,-14],g92_xyz_mm=[0,0,0],
                          tool_length_offset_mm=0,machine_min_xyz_mm=[0,0,-39],machine_max_xyz_mm=[152,113,0])
            start=root/"start.json"
            end=root/"end.json"
            start.write_text(json.dumps(snapshot))
            air=check(output,FIXTURE,start,"air")
            self.assertEqual(air["air_offset_mm"],3.1)
            self.assertAlmostEqual(air["air_screen"]["bounds"][2],1)
            self.assertEqual(air["air_screen"]["bounds"][5],15.1)
            self.assertTrue(all(c["passes"]==5 for c in air["retention"]["contours"]))
            self.assertTrue(all(t["deep_traverses"]==3 and t["nominal_thickness_mm"]==0.5
                                for c in air["retention"]["contours"] for t in c["tabs"]))
            snapshot["mpos_xyz_mm"]=[26,5,-11]
            end.write_text(json.dumps(snapshot))
            with self.assertRaisesRegex(ValueError,"air-cut end"):
                check(output,FIXTURE,end,"cut")
            snapshot["mpos_xyz_mm"]=[26,5,-10.9]
            end.write_text(json.dumps(snapshot))
            cut=check(output,FIXTURE,end,"cut")
            self.assertEqual(cut["air_sha256"],air["air_sha256"])
            self.assertFalse(cut["machining_approved"])

    def test_other_profiles_and_ornament_rejected_before_cam(self):
        cases=[(SOURCE,PLAN,ReviewProfile("1.9","0.3",1.6)),
               (SOURCE,PLAN,ReviewProfile("2.0","0.2",1.6)),
               (SOURCE.parent/"06_ornament.dxf",PLAN.parent/"06_ornament_nested.json",ReviewProfile("1.9","0.2",1.6))]
        with tempfile.TemporaryDirectory() as tmp, patch("review_job.export_review") as cam:
            for source,plan,profile in cases:
                with self.subTest(source=source,profile=profile), self.assertRaises(ValueError):
                    run_review(source,Path(tmp)/"review",fixture_path=FIXTURE,nested_tab_plan=plan,profile=profile)
            cam.assert_not_called()
