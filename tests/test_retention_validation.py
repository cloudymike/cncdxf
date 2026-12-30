"""Regression reconstructed from the owner's 2026-12-29 square export.

Inline test blocks only, not a standalone executable machining program.
"""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from fixture_geometry import load_fixture
from retention_tabs import load_plan, parse_plan
from validate_gcode import Limits, validate

PLAN = ROOT/"config/tabs/square_20mm_four_tabs.json"
FIXTURE = ROOT/"config/fixtures/job-measured.json"


def export_blocks():
    blocks = ["(Generated with: DXF2GCODE)",
              "(Used Postprocessor: cubiko_grbl.cfg)", "G21 (Units in millimeters)",
              "G90 (Absolute programming)", "G17 G40 G54 G94 M5",
              "G0 Z  12.000 ", "(*** LAYER: OUTSIDE ***)",
              "(Tool 1 - verify installed bit)", "S10000", "(* SHAPE Nr: 0 *)",
              "G0 X  40.000 Y  39.200", "M3", "G4 P2", "G0 Z   1.000 "]
    sides = [
        ("G2 X  39.200 Y  40.000 I   0.000 J   0.800",
         "G1 X  39.200 Y  47.700","G1 X  39.200 Y  52.300","G1 X  39.200 Y  60.000"),
        ("G2 X  40.000 Y  60.800 I   0.800 J   0.000",
         "G1 X  47.700 Y  60.800","G1 X  52.300 Y  60.800","G1 X  60.000 Y  60.800"),
        ("G2 X  60.800 Y  60.000 I   0.000 J  -0.800",
         "G1 X  60.800 Y  52.300","G1 X  60.800 Y  47.700","G1 X  60.800 Y  40.000"),
        ("G2 X  60.000 Y  39.200 I  -0.800 J   0.000",
         "G1 X  52.300 Y  39.200","G1 X  47.700 Y  39.200","G1 X  40.000 Y  39.200"),
    ]
    for depth in (-0.5,-1.0,-1.5,-2.0):
        blocks.extend(["F40", f"G1 Z {depth:7.3f}", "F250"])
        for arc,approach,traverse,depart in sides:
            blocks.extend([arc,approach])
            if depth < -1.4:
                blocks.extend(["F40","G1 Z  -1.400","F250",traverse,
                               "F40",f"G1 Z {depth:7.3f}","F250"])
            else:
                blocks.append(traverse)
            blocks.append(depart)
    blocks.extend(["F40","G1 Z   1.000","G0 Z  12.000 ","M5",
                   "G0 X   0.000 Y   0.000","M5 M2"])
    return "\n".join(blocks)+"\n"


class RetentionValidationTests(unittest.TestCase):
    def setUp(self):
        self.code=export_blocks()
        self.plan=load_plan(PLAN)

    def test_observed_export_both_models(self):
        for name in ("job-measured.json","job-measured-height-aware.json"):
            with self.subTest(name=name):
                fixture=load_fixture(ROOT/"config/fixtures"/name)
                r=validate(self.code,Limits(fixture=fixture),self.plan)
                self.assertTrue(r.passed,r.errors)
                self.assertEqual((r.moves,r.arc_moves),(90,16))
                self.assertEqual(r.bounds,[0,0,-2,60.8,60.8,12])
                self.assertTrue(r.tab_screen["passed"])
                self.assertEqual(r.tab_screen["pass_count"],4)
                self.assertEqual(r.tab_screen["verified_tab_traverses"],16)
                self.assertEqual(len(r.tab_screen["tabs"]),4)
                for tab in r.tab_screen["tabs"]:
                    self.assertEqual(tab["nominal_width_mm"],3.0)
                    self.assertEqual(tab["nominal_thickness_mm"],0.5)
                    self.assertEqual(tab["deepest_z_mm"],-1.4)
                    self.assertEqual(tab["verified_passes"],4)

    def assert_tab_failure_only(self,code):
        self.assertTrue(validate(code).passed)
        r=validate(code,tab_plan=self.plan)
        self.assertFalse(r.passed)
        self.assertFalse(r.tab_screen["passed"])
        self.assertIn("Retention tab plan",r.errors[0].message)

    def test_missing_tab_on_final_pass(self):
        # Remove both lift and lower around one final-depth traverse.
        old = ("F40\nG1 Z  -1.400\nF250\nG1 X  39.200 Y  52.300\n"
               "F40\nG1 Z  -2.000\nF250")
        self.assertIn(old,self.code)
        self.assert_tab_failure_only(self.code.replace(old,"G1 X  39.200 Y  52.300",1))

    def test_depth_shift_or_width_error(self):
        for old,new in (("G1 Z  -1.400","G1 Z  -1.450"),
                        ("G1 X  39.200 Y  47.700","G1 X  39.200 Y  47.800"),
                        ("G1 X  39.200 Y  52.300","G1 X  39.200 Y  52.200"),
                        ("G1 Z  -0.500","G1 Z  -0.600")):
            with self.subTest(new=new):
                self.assertIn(old,self.code)
                self.assert_tab_failure_only(self.code.replace(old,new,1))

    def test_later_recut_rejected(self):
        end="G1 Z   1.000\nG0 Z  12.000 "
        recut=("G1 Z   1.000\nG1 Z  -2.000 F40\n"
               "G2 X39.2 Y40 I0 J0.8 F250\nG1 X39.2 Y52.3\n"
               "G1 Z1 F40\nG0 Z  12.000 ")
        self.assert_tab_failure_only(self.code.replace(end,recut,1))

    def test_wrong_corner_direction_and_extra_motion(self):
        self.assert_tab_failure_only(self.code.replace("G2 X  39.200","G3 X  39.200",1))
        old="G1 X  39.200 Y  47.700"
        self.assert_tab_failure_only(self.code.replace(old,old+"\n"+old,1))

    def test_missing_pass(self):
        a=self.code.index("F40\nG1 Z  -0.500")
        b=self.code.index("F40\nG1 Z  -1.000")
        self.assert_tab_failure_only(self.code[:a]+self.code[b:])

    def test_fixture_mismatch_and_base_failure(self):
        f=replace(load_fixture(FIXTURE),tool_diameter_mm=3.0)
        r=validate(self.code, Limits(fixture=f),self.plan)
        self.assertFalse(r.passed)
        self.assertIn("tool diameter differs",r.errors[0].message)
        r=validate(self.code.replace("M3","M6",1),tab_plan=self.plan)
        self.assertFalse(r.passed)
        self.assertTrue(r.tab_screen["not_run"])

    def test_invalid_plan(self):
        base=json.loads(PLAN.read_text())
        changes=[
            lambda d:d.update(schema_version=True),
            lambda d:d.update(tool_diameter_mm="1.6"),
            lambda d:d.update(stock_thickness_mm=float("nan")),
            lambda d:d.update(pass_depths_mm=[-0.5,-0.4,-2]),
            lambda d:d.update(pass_depths_mm=[-0.5,-1.0]),
            lambda d:d["tabs"][0].update(side="north"),
            lambda d:d["tabs"][0].update(start_mm=39),
            lambda d:d["tabs"][0].update(end_mm=48),
            lambda d:d["tabs"][0].update(max_cut_z_mm=-1.8),
            lambda d:d["tabs"][0].update(min_width_mm=3.1),
            lambda d:d.update(typo=0),
        ]
        for change in changes:
            d=copy.deepcopy(base)
            change(d)
            with self.subTest(plan=d),self.assertRaises(ValueError):
                parse_plan(d)

    def test_cli_require_and_json_preserves_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"inline_test.txt"
            src.write_text(self.code)
            before=src.read_bytes()
            cmd=[sys.executable,str(ROOT/"tools/validate_gcode.py"),str(src),
                 "--fixture",str(FIXTURE),"--require-fixture"]
            def run(*args):
                return subprocess.run(cmd+list(args),capture_output=True,text=True)
            self.assertEqual(run("--require-tabs").returncode,2)
            r=run("--tab-plan",str(PLAN),"--require-tabs","--json")
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue(json.loads(r.stdout)["tab_screen"]["passed"])
            self.assertEqual(src.read_bytes(),before)
            self.assertEqual(run("--tab-plan",str(PLAN),"--stock-thickness-mm","2.1").returncode,2)
            r=run("--json")
            self.assertEqual(r.returncode,0)
            self.assertIsNone(json.loads(r.stdout)["tab_screen"])
            src.write_text(self.code.replace("G1 Z  -1.400","G1 Z  -1.450",1))
            self.assertEqual(run("--tab-plan",str(PLAN),"--require-tabs").returncode,1)


if __name__=="__main__":
    unittest.main()
