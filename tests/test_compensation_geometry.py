"""Offline regression for the independent compensation experiment evaluator."""
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from compensation_geometry import evaluate, reference
from test_decorative_examples import parse
from test_dxf2gcode_integration import disk_export
from test_retention_validation import export_blocks

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests/integration"))
from run_compensation_experiment import cases, findings
from fixture_geometry import load_fixture
from validate_gcode import Limits
from batch_dxf2gcode import isolated_profile, export_review
import test_batch_dxf2gcode


class CompensationRegression(unittest.TestCase):
    def test_disk_expected_vs_uncompensated_and_wrong_size(self):
        with tempfile.TemporaryDirectory() as t:
            source = cases(Path(t))[0][1]
            refs = reference(parse(source))
            result = evaluate(disk_export(),refs,0.8)
            self.assertTrue(result["geometry_pass"],result)
            self.assertFalse(evaluate(disk_export(),refs,0)["geometry_pass"])
            self.assertFalse(evaluate(disk_export(),refs,-0.8)["geometry_pass"])

    def test_explicit_five_pass_profile_not_interchangeable(self):
        with tempfile.TemporaryDirectory() as t:
            refs = reference(parse(cases(Path(t))[0][1]))
            four = disk_export()
            last_pass = four[four.index("F40\nG1 Z  -2.000"):four.index("F40\nG1 Z   1.000")]
            five = four.replace(last_pass, last_pass + last_pass.replace("-2.000", "-2.100"))
            expected = (-0.5, -1.0, -1.5, -2.0, -2.1)
            self.assertTrue(evaluate(five, refs, 0.8, expected_depths=expected)["geometry_pass"])
            self.assertFalse(evaluate(five, refs, 0.8)["geometry_pass"])
            self.assertFalse(evaluate(four, refs, 0.8, expected_depths=expected)["geometry_pass"])
            self.assertFalse(evaluate(five.replace("-2.100", "-2.050"), refs, 0.8,
                                      expected_depths=expected)["geometry_pass"])

    def test_square_full_passes_and_tab_path(self):
        refs = reference(parse(ROOT/"designs/calibration/cubiko_square_20mm_tabs.dxf"))
        self.assertTrue(evaluate(export_blocks(),refs,0.8)["geometry_pass"])
        # Changed third/fourth depth is a failure even if the path extents match.
        bad = export_blocks().replace("Z  -2.000","Z  -1.900").replace("Z-2.000","Z-1.900")
        if bad == export_blocks():
            bad = export_blocks().replace("Z-2.0","Z-1.9").replace("Z-2\n","Z-1.9\n")
        self.assertNotEqual(bad,export_blocks())
        self.assertFalse(evaluate(bad,refs,0.8)["geometry_pass"])

    def test_reversed_reference_preserves_bounds(self):
        with tempfile.TemporaryDirectory() as t:
            all_cases = cases(Path(t))
            first=reference(parse(all_cases[2][1]))[0]
            reverse=reference(parse(all_cases[3][1]))[0]
            for a,b in zip(first.box,reverse.box):
                self.assertAlmostEqual(a,b,places=7)
            # Reverse the actual signed shoelace area, not just the box.
            def area(poly):
                return sum(a[0]*b[1]-b[0]*a[1] for a,b in
                           zip(poly,poly[1:]+poly[:1]))
            self.assertAlmostEqual(area(first.polygon),-area(reverse.polygon),places=5)

    def test_nested_order_inferred_from_motion_not_comments(self):
        # Two known circles with four passes each; identical geometric
        # correctness, opposite execution order. No CAM layer comments.
        from compensation_geometry import Contour
        import math
        def ref(layer,r):
            return Contour(layer,(50-r,50-r,50+r,50+r),
                           [(50+r*math.cos(i*math.tau/240),50+r*math.sin(i*math.tau/240))
                            for i in range(240)])
        def group(r):
            text=f"G0 X{50+r} Y50\nM3\n"
            for z in (-0.5,-1,-1.5,-2):
                text+=f"G1 Z{z}\nG2 X{50-r} Y50 I{-r} J0\nG2 X{50+r} Y50 I{r} J0\n"
            return text+"G0 Z12\nM5\n"
        refs=[ref("OUTSIDE",10),ref("INSIDE",4)]
        outside,inside=group(10.8),group(3.2)
        for code,expected in ((inside+outside,True),(outside+inside,False)):
            report=evaluate(code,refs,0.8)
            self.assertTrue(report["geometry_pass"],report)
            self.assertEqual(report["inside_before_outside"],expected)
        wrong=evaluate(group(4.8)+outside,refs,0.8)
        self.assertFalse(wrong["geometry_pass"])
        self.assertFalse(evaluate(outside,refs,0.8)["geometry_pass"])

    def test_experimental_flag_changes_only_temporary_config(self):
        with tempfile.TemporaryDirectory() as t:
            work=Path(t)
            env=isolated_profile(work,automatic_compensation=True)
            config=Path(env["XDG_CONFIG_HOME"])/"dxf2gcode/config/config.cfg"
            self.assertIn("automatic_cutter_compensation = True",config.read_text())
            self.assertIn("done_by_machine = False",config.read_text())

    @patch("batch_dxf2gcode.shutil.which",return_value="/fake/program")
    def test_experimental_export_explicitly_marked(self,_):
        with tempfile.TemporaryDirectory() as t:
            source=Path(t)/"input.dxf"
            source.write_text("test input")
            output=Path(t)/"out.nc"
            with patch("batch_dxf2gcode.run_cam",side_effect=test_batch_dxf2gcode.BatchWrapperTests.fake_cam):
                export_review(source,output,automatic_compensation=True)
            self.assertIn("EXPERIMENT: AUTOMATIC COMPENSATION ON",output.read_text())


if __name__ == "__main__":
    unittest.main()
