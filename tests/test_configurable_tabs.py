"""Schema-2 plan and proposed two-tab DXF; synthetic path, not actual CAM output."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_retention_tabs import ROOT, BREAK_LAYER, records, by_code, rectangle
from test_retention_validation import export_blocks
from fixture_geometry import load_fixture
from retention_tabs import load_plan, parse_plan
from validate_gcode import Limits, validate

PLAN = ROOT / "config/tabs/square_20mm_two_tabs.json"
DRAWING = ROOT / "designs/calibration/cubiko_square_20mm_2tabs.dxf"
FOUR = ROOT / "config/tabs/square_20mm_four_tabs.json"
FIXTURE = ROOT / "config/fixtures/job-measured.json"


def synthetic_two_tabs(multi_east=False):
    """Independent explicit expected DXF2GCODE-like path, not a live export."""
    lines = ["G21 G90 G17 G40 G54 G94 M5", "G0 Z12", "(Tool 1)",
             "S10000", "G0 X40 Y39.2", "M3", "G4 P2", "G0 Z1"]

    def traverse(start, end, depth):
        lines.append("G1 " + start + " F250")
        if depth < -1.4:
            lines.append("G1 Z-1.4 F40")
        lines.append("G1 " + end + " F250")
        if depth < -1.4:
            lines.append(f"G1 Z{depth} F40")

    for depth in (-0.5,-1.0,-1.5,-2.0):
        lines.extend([f"G1 Z{depth} F40", "G2 X39.2 Y40 I0 J0.8 F250"])
        traverse("X39.2 Y47.7", "X39.2 Y52.3", depth)
        lines.extend(["G1 X39.2 Y60 F250", "G2 X40 Y60.8 I0.8 J0",
                      "G1 X60 Y60.8", "G2 X60.8 Y60 I0 J-0.8"])
        if multi_east:
            traverse("X60.8 Y58", "X60.8 Y53.4", depth)
            traverse("X60.8 Y46.6", "X60.8 Y42", depth)
        else:
            traverse("X60.8 Y52.3", "X60.8 Y47.7", depth)
        lines.extend(["G1 X60.8 Y40 F250","G2 X60 Y39.2 I-0.8 J0","G1 X40 Y39.2"])
    lines.extend(["G1 Z1 F40","G0 Z12","M5","G0 X0 Y0","M5 M2"])
    return "\n".join(lines) + "\n"


class ConfigurableTabsTests(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(PLAN)
        self.source = synthetic_two_tabs()
        self.limits = Limits(fixture=load_fixture(FIXTURE))

    def test_dxf_structure_and_plan_consistency(self):
        lines = DRAWING.read_text().splitlines()
        self.assertEqual(len(lines) % 2, 0)
        pairs = [(int(lines[i]), lines[i+1].strip()) for i in range(0,len(lines),2)]
        i = pairs.index((9,"$INSUNITS"))
        self.assertEqual(pairs[i+1],(70,"4"))
        entities = list(records(pairs,"ENTITIES"))
        self.assertEqual(len(entities),3)
        for r in entities:
            self.assertEqual(r[0],(0,"LWPOLYLINE"))
            self.assertEqual(by_code(r,90),["4"])
            self.assertTrue(int(by_code(r,70)[0]) & 1)
            self.assertTrue(all(float(v)==0 for v in by_code(r,42)))
            x0,y0,x1,y1 = rectangle(r)
            self.assertEqual(set(zip(map(float,by_code(r,10)),map(float,by_code(r,20)))),
                             {(x0,y0),(x0,y1),(x1,y0),(x1,y1)})
        outside = [rectangle(r) for r in entities if by_code(r,8)==["OUTSIDE"]]
        breaks = [rectangle(r) for r in entities if by_code(r,8)==[BREAK_LAYER]]
        self.assertEqual(outside,[self.plan.rect])
        self.assertCountEqual(breaks,[(37,47.7,43,52.3),(57,47.7,63,52.3)])
        self.assertEqual([t.side for t in self.plan.tabs],["west","east"])
        for offset in (0,0.8):
            for x in (40-offset,60+offset):
                cross = [(y0,y1) for x0,y0,x1,y1 in breaks if x0<x<x1]
                self.assertEqual(cross,[(47.7,52.3)])
            for y in (40-offset,60+offset):
                self.assertFalse(any(y0<y<y1 for _,y0,_,y1 in breaks))

    def test_two_tabs_both_fixtures_and_counts(self):
        for fixture in ("job-measured.json","job-measured-height-aware.json"):
            r = validate(self.source,Limits(fixture=load_fixture(ROOT/"config/fixtures"/fixture)),self.plan)
            self.assertTrue(r.passed,r.errors)
            self.assertEqual((r.moves,r.arc_moves),(66,16))
            t = r.tab_screen
            self.assertEqual(t["schema_version"],2)
            self.assertTrue(t["passed"])
            self.assertEqual((t["pass_count"],t["verified_tab_traverses"]),(4,8))
            self.assertEqual(len(t["tabs"]),2)
            for tab in t["tabs"]:
                self.assertEqual((tab["nominal_width_mm"],tab["nominal_thickness_mm"]),(3,0.5))
                self.assertEqual((tab["start_mm"],tab["end_mm"]),(47.7,52.3))
                self.assertEqual(tab["verified_passes"],4)

    def test_legacy_schema_preserved_and_wrong_plan_rejected(self):
        four = load_plan(FOUR)
        self.assertTrue(validate(export_blocks(),self.limits,four).passed)
        self.assertFalse(validate(export_blocks(),self.limits,self.plan).passed)
        self.assertFalse(validate(self.source,self.limits,four).passed)
        raw = json.loads(PLAN.read_text()); raw["schema_version"]=1
        with self.assertRaises(ValueError):
            parse_plan(raw)

    def test_reject_extra_or_missing_motion_and_tab_depth(self):
        for old,new in (("G1 X39.2 Y52.3 F250","G1 X39.2 Y52.4 F250"),
                        ("G1 Z-1.4 F40","G1 Z-1.5 F40"),
                        ("G1 X60 Y60.8","G1 X50 Y60.8\nG1 X60 Y60.8"),
                        ("G2 X40 Y60.8 I0.8 J0","G3 X40 Y60.8 I0.8 J0")):
            with self.subTest(new=new):
                self.assertIn(old,self.source)
                # Change the deepest relevant pass where possible.
                a,b = self.source.rsplit(old,1)
                changed = a+new+b
                self.assertTrue(validate(changed,self.limits).passed)
                self.assertFalse(validate(changed,self.limits,self.plan).passed)

    def test_multiple_intervals_on_same_side_and_reverse_travel(self):
        raw=json.loads(PLAN.read_text())
        east=raw["tabs"].pop()
        raw["tabs"].extend([dict(east,start_mm=53.4,end_mm=58),
                            dict(east,start_mm=42,end_mm=46.6)])
        plan=parse_plan(raw)
        self.assertEqual([(t.side,t.start) for t in plan.tabs],[("west",47.7),("east",42),("east",53.4)])
        multi=synthetic_two_tabs(multi_east=True)
        r=validate(multi,self.limits,plan)
        self.assertTrue(r.passed,r.errors)
        self.assertEqual(r.tab_screen["verified_tab_traverses"],12)
        self.assertEqual([(t["side"],t["start_mm"],t["verified_passes"]) for t in r.tab_screen["tabs"]],
                         [("west",47.7,4),("east",42,4),("east",53.4,4)])
        self.assertFalse(validate(multi,self.limits,self.plan).passed)
        self.assertFalse(validate(self.source,self.limits,plan).passed)

    def test_schema2_invalid_interval_sets(self):
        base=json.loads(PLAN.read_text())
        for change in (
            lambda d: d.update(tabs=[]),
            lambda d: d.update(tabs=d["tabs"][:1]),
            lambda d: d["tabs"].append(copy.deepcopy(d["tabs"][0])),
            lambda d: d["tabs"].append(dict(d["tabs"][0],start_mm=49,end_mm=54)),
            lambda d: d["tabs"].append(dict(d["tabs"][0],start_mm=52.3,end_mm=56.9)),
            lambda d: d["tabs"][1].update(side="west",start_mm=42,end_mm=46.6),
            lambda d: d["tabs"][1].update(start_mm=40),
            lambda d: d["tabs"][1].update(end_mm=51),
            lambda d: d["tabs"][1].update(max_cut_z_mm=-1.5),
            lambda d: d["tabs"][1].update(side="unknown"),
            lambda d: d.update(schema_version=3),
        ):
            d=copy.deepcopy(base);change(d)
            with self.subTest(d=d),self.assertRaises(ValueError):
                parse_plan(d)

    def test_cli_requires_exact_plan_and_no_source_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"hypothetical.txt";src.write_text(self.source)
            before=src.read_bytes()
            cmd=[sys.executable,str(ROOT/"tools/validate_gcode.py"),str(src),
                 "--fixture",str(FIXTURE),"--require-fixture","--require-tabs","--json"]
            def run(*args):
                return subprocess.run(cmd+list(args),capture_output=True,text=True)
            r=run("--tab-plan",str(PLAN))
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout)["tab_screen"]["verified_tab_traverses"],8)
            self.assertEqual(run("--tab-plan",str(FOUR)).returncode,1)
            self.assertEqual(run().returncode,2)
            self.assertEqual(src.read_bytes(),before)

if __name__ == "__main__":
    unittest.main()
