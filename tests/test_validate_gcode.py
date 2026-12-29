"""Synthetic offline cases; not executable machining examples."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from validate_gcode import Clamp, Limits, arc_box, validate

HEADER = "G21\nG90\nG17 G40 G54 G94 M5\n(Tool 16 - verify installed bit)\nS10000\nG0 Z12\nG0 X20 Y20\nM3\nG4 P2\nG0 Z1\nF40\nG1 Z-.5\nF250\n"
END = "\nG0 Z12\nM5 M2\n"
GOOD = HEADER + "G1 X30 Y20\nX30 Y30" + END


class ValidatorTests(unittest.TestCase):
    def assert_error(self, code, message, limits=None):
        r = validate(code, limits)
        self.assertFalse(r.passed)
        self.assertIn(message, r.errors[0].message)

    def test_valid_modal_linear_and_comments(self):
        result = validate(GOOD)
        self.assertTrue(result.passed, result.errors)
        self.assertEqual(result.bounds, [20,20,-.5,30,30,12])
        self.assertGreater(result.moves, 0)
        self.assertTrue(result.warnings)

    def test_arc_quadrant_and_full_circle(self):
        s = HEADER + "G3 X30 Y20 I5 J0\nG2 I-5 J0" + END
        r = validate(s)
        self.assertTrue(r.passed, r.errors)
        self.assertEqual(r.arc_moves, 2)
        self.assertEqual(r.bounds, [20,15,-.5,30,25,12])

    def test_arc_extrema_outside_even_when_endpoints_inside(self):
        s = HEADER.replace("X20 Y20","X95 Y50") + "G3 I5 J0" + END
        self.assert_error(s, "swept bounds")

    def test_bad_arc_radius_and_unsupported_radius_format(self):
        self.assert_error(HEADER+"G2 X30 Y20 I2 J0"+END, "radius")
        self.assert_error(HEADER+"G2 X30 Y20 R5"+END, "Unsupported")

    def test_arc_clockwise_counterclockwise_bounds(self):
        self.assertEqual(arc_box(0,0,10,0,5,0,True,.005), (0,0,10,5))
        for observed, expected in zip(arc_box(0,0,10,0,5,0,False,.005), (0,-5,10,0)):
            self.assertAlmostEqual(observed, expected)

    def test_unsupported_commands_and_parse_errors(self):
        for block in ("G41","G42","G64","G20","G91","G53","G92 X0","G43.1 Z2","M6","M8","M9","T10","G1 Xnan","G1 X2 X3","G0 X20 ; comment\nG1 X2?","(missing","G0 G1 X25","G1 X31 P2"):
            with self.subTest(block=block):
                self.assertFalse(validate(GOOD.replace("G1 X30 Y20",block)).passed)

    def test_missing_explicit_units_and_modes(self):
        self.assert_error(GOOD.replace("G21\n",""), "Explicit")

    def test_first_xy_before_z(self):
        self.assert_error(GOOD.replace("G0 Z12\n","",1), "before explicit Z")

    def test_low_rapid_xy_and_combined_move(self):
        self.assert_error(GOOD.replace("G1 X30 Y20","G0 X30 Y20"), "Rapid XY")
        self.assert_error(GOOD.replace("G1 X30 Y20","G0 X30 Y20 Z12"), "Rapid XY")

    def test_depth_feed_speed_limits(self):
        for replacement, msg in (("G1 Z-2.001","Z target"),("G1 Z-.5 F41","Z feed"),
                                 ("G0 Z-.2","Rapid Z"),("G1 Z-.5 F900","Feed outside")):
            self.assert_error(GOOD.replace("G1 Z-.5",replacement),msg)
        self.assert_error(GOOD.replace("S10000","S10001"),"Spindle command")
        self.assert_error(GOOD.replace("G1 X30 Y20","G1 X101 Y20"),"swept bounds")

    def test_spindle_and_dwell(self):
        self.assert_error(GOOD.replace("M3\n",""),"active spindle")
        self.assert_error(GOOD.replace("G4 P2","G4 P1"),"startup dwell")
        self.assert_error(GOOD.replace("M5 M2","M2"),"spindle still")

    def test_end_checks(self):
        self.assert_error(GOOD.replace("M5 M2","M5"),"Missing M2")
        self.assert_error(GOOD + "\nG0 X0 Y0","after program end")
        self.assert_error(GOOD.replace("G0 Z12\nM5 M2","M5 M2"),"below retract")

    def test_tool_change_comment(self):
        self.assert_error(GOOD.replace("F250","(Tool 30 - verify installed bit)\nF250"),"Different tool")

    def test_clamp_collision_and_clearance(self):
        lim = Limits(clamps=(Clamp(25,19,28,21,9,.8,1),))
        self.assert_error(GOOD,"Potential clamp",lim)
        safe = Limits(clamps=(Clamp(1,1,5,5,9,.8,1),))
        self.assertTrue(validate(GOOD,safe).passed)
        self.assertTrue(validate(GOOD.replace("X30 Y30","X20 Y30"),safe).passed)

    def test_configured_limits_and_empty_input(self):
        for args in ({"retract":5}, {"max_rpm":10001}, {"min_z":float("nan")}, {"max_z":11}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Limits(**args)
        self.assertFalse(validate("").passed)

    def test_cli_json_and_error_exit(self):
        script = Path(__file__).resolve().parents[1] / "tools/validate_gcode.py"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"synthetic.txt"
            p.write_text(GOOD)
            cmd=[sys.executable,str(script),str(p),"--json"]
            r=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue(json.loads(r.stdout)["passed_static_screen"])
            p.write_text(GOOD+"M6")
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(cmd+["--retract","5"],capture_output=True).returncode,2)


if __name__ == "__main__":
    unittest.main()
