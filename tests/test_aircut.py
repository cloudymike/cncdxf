"""Offline regression tests using the owner's reconstructed square export."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_retention_validation import export_blocks, ROOT, PLAN, FIXTURE
from fixture_geometry import load_fixture
from machine_travel import load_snapshot, parse_snapshot
from retention_tabs import load_plan
from generate_aircut import generate
from validate_gcode import Limits, parse_line, validate

SNAPSHOT = ROOT / "config/grbl/aircut_session_2026-12-29.json"


class AirCutTests(unittest.TestCase):
    def setUp(self):
        self.source = export_blocks()
        self.fixture = load_fixture(FIXTURE)
        self.limits = Limits(fixture=self.fixture,min_z=-2.0)
        self.plan = load_plan(PLAN)
        self.machine = load_snapshot(SNAPSHOT)

    def generate(self, source=None, offset=3, machine=None):
        return generate(self.source if source is None else source, offset,
                        self.limits, self.plan, machine)

    def test_actual_square_preserves_every_non_spindle_word_and_moves(self):
        output, original, air = self.generate(machine=self.machine)
        before = [w for line in self.source.splitlines() if (w := parse_line(line)[0])]
        after = [w for line in output.splitlines() if (w := parse_line(line)[0])]
        self.assertEqual(after.pop(0), [("M", 5), ("S", 0)])
        self.assertEqual(len(before), len(after))
        for old, new in zip(before, after):
            expected = [(k, v + 3 if k == "Z" else 5 if k == "M" and v == 3
                         else 0 if k == "S" else v) for k, v in old]
            self.assertEqual(expected, new)
        self.assertEqual((air.moves, air.arc_moves), (90,16))
        self.assertEqual(air.bounds, [0,0,1,60.8,60.8,15])
        self.assertTrue(original.tab_screen["passed"])
        self.assertTrue(air.machine_screen["passed"])
        self.assertEqual(air.machine_screen["bounds_status"], "nominal-unverified")
        for got, expected in zip(air.machine_screen["swept_bounds_mm"],
                                 [26.033,7.242,-24.876,86.838,68.047,-10.876]):
            # Arc tolerance only extends the square contour, not origin rapids.
            self.assertAlmostEqual(got, expected, places=6)
        self.assertIn("(AIR CUT ONLY", output)

    def test_shift_works_for_modal_z_and_preserves_dwell(self):
        original = self.source.replace("G1 Z  -0.500", "G1\nZ  -0.500", 1)
        out, _, air = self.generate(original)
        self.assertIn("\nG1\nZ2.5\n", out)
        self.assertIn("G4 P2", out)
        self.assertTrue(air.passed)

    def test_reject_invalid_offsets(self):
        for offset in (0,-3,2,2.999,float("nan"),float("inf"),40):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.generate(offset=offset)

    def test_reject_original_unsupported_or_retention_failure(self):
        for old,new in (("M3","M4"),("G90","G91"),("G54","G55"),
                        ("G0 Z  12.000","G53 G0 Z12"),
                        ("G1 Z  -1.400","G1 Z  -1.500"),
                        ("G2 X  39.200","G2 A1 X  39.200")):
            with self.subTest(new=new),self.assertRaisesRegex(ValueError,"Original"):
                self.generate(self.source.replace(old,new,1))
        with self.assertRaises(ValueError):
            generate(self.source,3,Limits())

    def test_reject_aircut_tampering_and_double_generation(self):
        out, _, _ = self.generate()
        for bad in (out.replace("M5 S0","M3 S10000",1),
                    out.replace("S0","S10000",1),
                    out.replace("Z1","Z0.9",1),
                    out.replace("G0 Z15","G0 Z12",1),
                    out.replace("M5 S0","",1).replace("M5","",1)):
            with self.subTest(bad=bad[:90]):
                self.assertFalse(validate(bad,self.limits,air_offset=3).passed)
        with self.assertRaises(ValueError):
            self.generate(out)
        with self.assertRaises(ValueError):
            validate(out,self.limits,self.plan,air_offset=3)

    def test_optional_machine_check_and_current_start(self):
        out, orig, air = self.generate()
        self.assertIsNone(orig.machine_screen)
        self.assertIsNone(air.machine_screen)
        self.assertTrue(validate(out,self.limits,machine=self.machine,air_offset=3).passed)
        data = json.loads(SNAPSHOT.read_text())
        data["machine_max_xyz_mm"][2] = -12
        short = parse_snapshot(data)
        # Actual cutting file fits, but the +15 air retract does not.
        self.assertTrue(validate(self.source,self.limits,self.plan,machine=short).passed)
        with self.assertRaisesRegex(ValueError,"Machine Z"):
            self.generate(machine=short)
        data = json.loads(SNAPSHOT.read_text())
        data["mpos_xyz_mm"][2] = -25.5
        with self.assertRaisesRegex(ValueError,"starting position"):
            self.generate(machine=parse_snapshot(data))

    def test_machine_arc_sweep_not_just_endpoints(self):
        # Semicircle extending +X despite both endpoints sharing X.
        code = ("G21 G90 G17 G54 G94 M5\nG0 Z12\nG0 X50 Y40\n"
                "G2 X50 Y60 I0 J10 F250\nG0 Z12\nM5 M2\n")
        # G2 from bottom to top extends left, reverse with G3 to extend right.
        code = code.replace("G2 X","G3 X")
        self.assertTrue(validate(code).passed)
        d = json.loads(SNAPSHOT.read_text())
        d["machine_max_xyz_mm"][0] = 83
        r = validate(code,machine=parse_snapshot(d))
        self.assertFalse(r.passed)
        self.assertIn("Machine X",r.errors[0].message)
        self.assertFalse(r.machine_screen["passed"])

    def test_snapshot_strict_input(self):
        for key,val in (("schema_version",True),("units","inch"),
                        ("controller_state","Run"),("coordinate_system","G55"),
                        ("captured_on","12/29/26"),("g92_xyz_mm",[0,0,.1]),
                        ("tool_length_offset_mm",.1),("tool_length_offset_mm",False),
                        ("g54_xyz_mm",[0,0,float("nan")]),
                        ("mpos_xyz_mm",[True,0,0]),("mpos_xyz_mm",[999,0,0]),
                        ("machine_min_xyz_mm",[153,0,-39]),("bounds_status","verified"),
                        ("unknown",0)):
            with self.subTest(key=key,val=val):
                d = json.loads(SNAPSHOT.read_text())
                d[key] = val
                with self.assertRaises(ValueError):
                    parse_snapshot(d)

    def test_new_default_air_offset(self):
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"cut.nc"; src.write_text(self.source)
            out=Path(td)/"air.nc"
            cmd=[sys.executable,str(ROOT/"tools/generate_aircut.py"),str(src),str(out),"--fixture",str(FIXTURE)]
            rejected=subprocess.run(cmd+["--z-offset-mm","3"],capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertFalse(out.exists())
            result=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("raised by 3.1 mm",out.read_text())
            self.assertTrue(validate(out.read_text(),Limits(fixture=self.fixture),air_offset=3.1).passed)

    def test_cli_create_no_overwrite_and_independent_validation(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)/"cut.nc"; src.write_text(self.source)
            out = Path(td)/"air.nc"
            cmd=[sys.executable,str(ROOT/"tools/generate_aircut.py"),str(src),str(out),
                 "--fixture",str(FIXTURE),"--tab-plan",str(PLAN),"--require-tabs",
                 "--machine-snapshot",str(SNAPSHOT),"--require-machine","--overcut-mm","0.1"]
            def run(cmd):
                return subprocess.run(cmd,capture_output=True,text=True)
            r=run(cmd)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(src.read_text(),self.source)
            original=out.read_bytes()
            self.assertNotEqual(run(cmd).returncode,0)
            self.assertEqual(out.read_bytes(),original)
            out.unlink()
            out.symlink_to(src)
            self.assertNotEqual(run(cmd).returncode,0)
            out.unlink()
            self.assertNotEqual(run(cmd[:3]+[str(src)]+cmd[4:]).returncode,0)
            self.assertEqual(src.read_text(),self.source)
            self.assertNotEqual(run(cmd+["--z-offset-mm","2"]).returncode,0)
            self.assertFalse(out.exists())
            self.assertEqual(run(cmd).returncode,0)
            validator=[sys.executable,str(ROOT/"tools/validate_gcode.py"),str(out),
                       "--fixture",str(FIXTURE),"--require-fixture",
                       "--air-cut-offset-mm","3","--overcut-mm","0.1","--machine-snapshot",str(SNAPSHOT),
                       "--require-machine","--json"]
            r=run(validator)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue(json.loads(r.stdout)["machine_screen"]["passed"])
            self.assertNotEqual(run(validator[:3]+["--require-machine"]).returncode,0)


if __name__ == "__main__":
    unittest.main()
