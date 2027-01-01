"""Synthetic frame paths, planned breaking geometry and failure gates."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from nested_retention import load_plan, screen, render_breaks, BREAK_LAYER, DEPTHS
from prepare_dxf import prepare, read_contours, sections, records
from review_job import run_review
from validate_gcode import validate, Limits
from fixture_geometry import load_fixture

SOURCE=ROOT/"designs/examples/05_decorative_frame.dxf"
PLAN=ROOT/"config/tabs/05_decorative_frame_nested.json"
FIXTURE=ROOT/"config/fixtures/job-measured-height-aware.json"


def synthetic(inside_first=True, bad_tab=False, no_tabs=False, missing_pass=False, depths=DEPTHS):
    """Known nominal compensated rounded frame, independently defined from CAD dimensions."""
    lines=["G21 G90 G17 G40 G54 G94 M5","G0 Z12","(Tool 1)","S10000"]
    order=[(26.3,73.7,29.5,70.5),(11.7,88.3,18.5,81.5)]
    if not inside_first:
        order.reverse()
    for lo,hi,c0,c1 in order:
        r=c0-lo
        lines.extend([f"G0 X{lo} Y{c0}","M3","G4 P2","G0 Z1"])
        for depth in depths[:-1] if missing_pass else depths:
            lines.append(f"G1 Z{depth} F40")
            for a,b,ij,axis,constant,start,stop in (
                ((lo,c0),(c0,lo),(r,0),"X",lo,c0,c1),
                ((c1,lo),(hi,c0),(0,r),"Y",hi,c0,c1),
                ((hi,c1),(c1,hi),(-r,0),"X",hi,c1,c0),
                ((c0,hi),(lo,c1),(0,-r),"Y",lo,c1,c0)):
                lines.append(f"G3 X{b[0]} Y{b[1]} I{ij[0]:.3f} J{ij[1]:.3f} F250")
                u,v=(48.18,51.82) if start<stop else (51.82,48.18)
                point=lambda t: (t,constant) if axis=="X" else (constant,t)
                for p in (point(u),):
                    lines.append(f"G1 X{p[0]} Y{p[1]}")
                raised=depth < -1.4 and not no_tabs
                if raised:
                    lines.append(f"G1 Z{-1.5 if bad_tab else -1.4} F40")
                p=point(v)
                lines.append(f"G1 X{p[0]} Y{p[1]} F250")
                if raised:
                    lines.append(f"G1 Z{depth} F40")
                p=point(stop)
                lines.append(f"G1 X{p[0]} Y{p[1]} F250")
        lines.extend(["G1 Z1 F40","G0 Z12","M5"])
    return "\n".join(lines+["G0 X0 Y0","M5 M2"])+"\n"


class NestedRetentionTests(unittest.TestCase):
    def test_declared_breaks_and_source_preserved(self):
        original=SOURCE.read_bytes()
        plan=load_plan(PLAN,SOURCE)
        ordered,_=prepare(read_contours(SOURCE))
        with tempfile.TemporaryDirectory() as tmp:
            dxf=Path(tmp)/"breaks.dxf"
            dxf.write_text(render_breaks(ordered,plan))
            tags=records(sections(dxf)["ENTITIES"])
            self.assertEqual(len(tags),10)
            self.assertEqual(sum((8,BREAK_LAYER) in t for t in tags),8)
            self.assertEqual(sum((8,"0") in t for t in tags),2)
        self.assertEqual(SOURCE.read_bytes(),original)

    def test_frame_passes_and_rejections(self):
        plan=load_plan(PLAN,SOURCE)
        code=synthetic()
        self.assertTrue(validate(code,Limits(fixture=load_fixture(FIXTURE))).passed)
        result=screen(code,plan)
        self.assertTrue(result["passed"],result)
        self.assertEqual([c["role"] for c in result["contours"]],["INSIDE","OUTSIDE"])
        self.assertEqual(sum(len(c["tabs"]) for c in result["contours"]),8)
        self.assertTrue(all(t["deep_traverses"]==2 and t["min_nominal_width_mm"]>=2
                            for c in result["contours"] for t in c["tabs"]))
        for candidate in (synthetic(inside_first=False),synthetic(no_tabs=True),
                          synthetic(bad_tab=True),synthetic(missing_pass=True),
                          code.replace("G1 X48.18 Y26.3","G1 X48.18 Y26.5",1)):
            with self.subTest(candidate=candidate[:90]):
                self.assertFalse(screen(candidate,plan)["passed"])

    def test_plan_source_hash_and_all_contours(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"bad.json"
            raw=json.loads(PLAN.read_text())
            raw["targets"].pop()
            dest.write_text(json.dumps(raw))
            with self.assertRaises(ValueError):
                load_plan(dest,SOURCE)
            with self.assertRaises(ValueError):
                load_plan(PLAN,ROOT/"designs/examples/06_ornament.dxf")

    def test_workflow_rejects_untabbed_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"review"
            def fake_cam(src,dst,**kwargs):
                self.assertIn(BREAK_LAYER,src.read_text())
                dst.write_text(synthetic(no_tabs=True))
                return "synthetic"
            with patch("review_job.export_review",side_effect=fake_cam):
                result=run_review(SOURCE,output,fixture_path=FIXTURE,nested_tab_plan=PLAN)
            self.assertEqual(result["status"],"rejected")
            self.assertFalse(output.exists())
            self.assertFalse(result["nested_retention"]["passed"])
