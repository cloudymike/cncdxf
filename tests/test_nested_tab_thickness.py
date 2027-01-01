"""Bounded configurable nominal thickness, independent of tab geometry."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nested_retention import ROOT, SOURCE, PLAN, FIXTURE, synthetic
from nested_retention import load_plan, render_breaks, screen, EXPERIMENT_DEPTHS
from nested_candidates import reference_pair
from prepare_dxf import prepare, read_contours
from review_job import run_review
from batch_dxf2gcode import ReviewProfile

LANTERN=ROOT/"designs/examples/07_lantern_window.dxf"
THICK=ROOT/"config/tabs/07_lantern_window_nested_07mm.json"


class NestedThicknessTests(unittest.TestCase):
    def test_legacy_and_experimental_layer_and_exact_pairs(self):
        legacy=load_plan(PLAN,SOURCE)
        self.assertEqual(legacy.tab_thickness_mm,0.5)
        self.assertEqual(legacy.tab_z,-1.4)
        thick=load_plan(THICK,LANTERN)
        thin=load_plan(THICK.with_name("07_lantern_window_nested.json"),LANTERN)
        self.assertEqual(thick.targets,thin.targets)
        self.assertEqual(thick.tab_z,-1.2)
        ordered,_=prepare(read_contours(LANTERN))
        dxf=render_breaks(ordered,thick)
        self.assertEqual(dxf.count("  8\nBREAKS! Md!-1.2 FeedZ!40 FeedXY!250\n"),10)
        self.assertNotIn("Md!-1.4",dxf)
        sha=hashlib.sha256(LANTERN.read_bytes()).hexdigest()
        self.assertEqual(reference_pair(sha,THICK.read_bytes(),preflight=True),(LANTERN,THICK))
        self.assertIsNone(reference_pair(sha,THICK.read_bytes()+b"\n",preflight=True))

    def test_actual_path_depth_and_mismatch(self):
        thin=load_plan(PLAN,SOURCE)
        thick=replace(thin,tab_thickness_mm=0.7)
        old=synthetic(depths=EXPERIMENT_DEPTHS)
        new=old.replace("G1 Z-1.4 F40","G1 Z-1.2 F40")
        result=screen(new,thick,overcut_mm="0.2")
        self.assertTrue(result["passed"],result)
        self.assertTrue(all(t["nominal_thickness_mm"]==0.7 and t["deep_traverses"]==3
                            for c in result["contours"] for t in c["tabs"]))
        self.assertFalse(screen(old,thick,overcut_mm="0.2")["passed"])
        self.assertFalse(screen(new,thin,overcut_mm="0.2")["passed"])
        breached=new.replace("G1 Z-1.2 F40","G1 Z-1.3 F40",1)
        self.assertFalse(screen(breached,thick,overcut_mm="0.2")["passed"])

    def test_invalid_thickness_and_unapproved_pair(self):
        raw=json.loads(THICK.read_text())
        with tempfile.TemporaryDirectory() as tmp, patch("review_job.export_review") as cam:
            p=Path(tmp)/"candidate.json"
            for value in (True,"0.7",None,0,0.6,1.9,float("nan"),float("inf")):
                with self.subTest(value=value):
                    raw["tab_thickness_mm"]=value
                    p.write_text(json.dumps(raw))
                    with self.assertRaisesRegex(ValueError,"thickness"):
                        load_plan(p,LANTERN)
            p.write_bytes(THICK.read_bytes()+b"\n")
            for plan,profile in ((p,ReviewProfile()),(p,ReviewProfile("1.9","0.1",1.6)),
                                 (THICK,ReviewProfile("1.9","0.1",1.6))):
                with self.assertRaises(ValueError):
                    run_review(LANTERN,Path(tmp)/"review",fixture_path=FIXTURE,
                               nested_tab_plan=plan,profile=profile)
            cam.assert_not_called()

    def test_preflight_rejects_thick_plan_with_legacy_depth(self):
        from frame_test import check
        with tempfile.TemporaryDirectory() as tmp:
            package=Path(tmp)
            artifacts={"UNAPPROVED_review.nc":b"", "prepared_review.dxf":b"",
                       "fixture.json":FIXTURE.read_bytes(), "nested_tab_plan.json":THICK.read_bytes(),
                       "cam.log":b""}
            report={"schema_version":1,"status":"static_screen_passed","machining_approved":False,
                    "source":{"sha256":hashlib.sha256(LANTERN.read_bytes()).hexdigest()},
                    "cam":{"profile":{"stock_thickness_mm":"1.9","tool_diameter_mm":1.6,"overcut_mm":"0.1"},
                           "final_z_mm":-2.0,"stepdown_mm":0.5,"retract_mm":12},
                    "artifacts":{name:{"sha256":hashlib.sha256(data).hexdigest()}
                                 for name,data in artifacts.items()}}
            for name,data in artifacts.items():
                (package/name).write_bytes(data)
            (package/"review.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError,"thicker tabs require 0.2"):
                check(package,FIXTURE,package/"missing-snapshot.json","air")
