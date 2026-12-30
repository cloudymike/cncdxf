"""Offline segment-envelope tests; synthetic motions are not machining programs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fixture_geometry import load_fixture, parse_fixture
from validate_gcode import Limits, validate
from test_fixture_geometry import synthetic
from test_validate_gcode import GOOD, HEADER, END

V1_PATH = ROOT / "config/fixtures/job-measured.json"
V2_PATH = ROOT / "config/fixtures/job-measured-height-aware.json"


def two_segment():
    raw = synthetic()
    raw.update(schema_version=2, envelope_radius_mm=10.0,
               tool_shank_diameter_mm=3.175, tool_stickout_mm=20.0,
               collet_envelope_diameter_mm=20.0)
    return raw


class HeightAwareTests(unittest.TestCase):
    def test_measured_fixture_revision_preserves_clamps(self):
        a, b = load_fixture(V1_PATH), load_fixture(V2_PATH)
        self.assertEqual(a.schema_version, 1)
        self.assertEqual(b.schema_version, 2)
        self.assertEqual(a.clamps, b.clamps)
        self.assertEqual(a.stock_top_above_spoilboard_mm, b.stock_top_above_spoilboard_mm)
        self.assertEqual(a.minimum_clearance_z, b.minimum_clearance_z)
        self.assertEqual(b.stock_top_above_spoilboard_mm, 3.7)
        self.assertAlmostEqual(b.minimum_clearance_z, 8.7)
        self.assertAlmostEqual(12-b.minimum_clearance_z, 3.3)
        self.assertAlmostEqual(b.lower_envelope_radius_mm, 1.5875)
        self.assertAlmostEqual(b.lower_envelope_radius_mm+b.xy_clearance_mm, 3.5875)

    def test_backing_conservative_height_allowance(self):
        for path in (V1_PATH, V2_PATH):
            with self.subTest(path=path):
                raw = json.loads(path.read_text())
                self.assertEqual(raw["stock_top_above_spoilboard_mm"], 3.7)
                self.assertTrue(all(c["height_above_spoilboard_mm"] == 10.4
                                    for c in raw["clamps"]))
                conservative = parse_fixture(raw)
                raw["stock_top_above_spoilboard_mm"] = 3.8
                nominal = parse_fixture(raw)
                raw["stock_top_above_spoilboard_mm"] = 1.9
                historical = parse_fixture(raw)
                self.assertAlmostEqual(conservative.minimum_clearance_z, 8.7)
                self.assertAlmostEqual(nominal.minimum_clearance_z, 8.6)
                self.assertAlmostEqual(historical.minimum_clearance_z, 10.5)
                self.assertAlmostEqual(conservative.minimum_clearance_z
                                       - nominal.minimum_clearance_z, 0.1)

    def test_height_aware_template_rejected(self):
        with self.assertRaisesRegex(ValueError, "unmeasured"):
            load_fixture(ROOT / "config/fixtures/four_clamp_height_aware_template.json")

    def test_v1_remains_strict(self):
        raw = synthetic()
        raw["tool_stickout_mm"] = 20
        with self.assertRaises(ValueError):
            parse_fixture(raw)

    def test_v2_requires_every_new_field_and_rejects_invalid(self):
        for k in ("tool_shank_diameter_mm", "tool_stickout_mm", "collet_envelope_diameter_mm"):
            for v in (None, True, "20", 0, -1, float("nan"), float("inf")):
                with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                    raw = two_segment()
                    raw[k] = v
                    parse_fixture(raw)
            raw = two_segment()
            del raw[k]
            with self.assertRaises(ValueError):
                parse_fixture(raw)
        for k, v in (("collet_envelope_diameter_mm", 19),
                     ("tool_shank_diameter_mm", 21), ("tool_diameter_mm", 21)):
            with self.subTest(k=k), self.assertRaises(ValueError):
                raw = two_segment()
                raw[k] = v
                parse_fixture(raw)

    def test_wider_cutter_bounds_lower_radius(self):
        raw = two_segment()
        raw["tool_diameter_mm"] = 5
        self.assertEqual(parse_fixture(raw).lower_envelope_radius_mm, 2.5)

    def test_v1_rejects_v2_clears_same_near_clamp_motion(self):
        a, b = load_fixture(V1_PATH), load_fixture(V2_PATH)
        code = GOOD.replace("X20 Y20", "X15 Y75").replace("X30 Y20", "X25 Y75").replace("X30 Y30", "X25 Y78")
        self.assertFalse(validate(code, Limits(fixture=a)).passed)
        result = validate(code, Limits(fixture=b))
        self.assertTrue(result.passed, result.errors)
        self.assertEqual(result.fixture_schema_version, 2)
        self.assertEqual(result.fixture_collision_model, "height-aware-two-segment")

    def test_lower_boundary_contact_and_retract(self):
        f = load_fixture(V2_PATH)
        c = f.clamps[0]
        x = c.xmax + f.lower_envelope_radius_mm + f.xy_clearance_mm
        self.assertEqual(f.collision_component(c, x, 10, x, 10, -2), "lower cutter/shank envelope")
        self.assertIsNone(f.collision_component(c, x+0.001, 10, x+0.001, 10, -2))
        self.assertIsNone(f.collision_component(c, x, 10, x, 10, 12))

    def test_upper_vertical_boundary_and_short_stickout(self):
        raw = two_segment()
        raw["tool_stickout_mm"] = 11.4  # threshold 9.4 at low Z -2
        f = parse_fixture(raw)
        c = f.clamps[0]
        self.assertEqual(f.collision_component(c, 10, 7, 10, 7, -2, 1e-7), "upper collet/spindle envelope")
        self.assertIsNone(f.collision_component(c, 10, 7, 10, 7, -1.999, 1e-7))

    def test_upper_xy_boundary(self):
        raw = two_segment()
        raw["tool_stickout_mm"] = 10
        f = parse_fixture(raw)
        c = f.clamps[0]
        x = c.xmax + c.xy_margin
        self.assertEqual(f.collision_component(c, x, 7, x, 7, -2), "upper collet/spindle envelope")
        self.assertIsNone(f.collision_component(c, x+0.001, 7, x+0.001, 7, -2))

    def test_deeper_override_rechecks_upper_collision(self):
        raw = two_segment()
        raw["tool_stickout_mm"] = 12
        f = parse_fixture(raw)
        c = f.clamps[0]
        self.assertIsNone(f.collision_component(c, 10, 7, 10, 7, -2))
        self.assertEqual(f.collision_component(c, 10, 7, 10, 7, -3), "upper collet/spindle envelope")

    def test_validator_upper_collision_on_descent(self):
        raw = two_segment()
        raw["tool_stickout_mm"] = 8
        raw["clamps"][0].update(xmin=10, ymin=19, xmax=13, ymax=21)
        result = validate(GOOD, Limits(fixture=parse_fixture(raw)))
        self.assertFalse(result.passed)
        self.assertIn("upper collet/spindle", result.errors[0].message)

    def test_combined_xyz_uses_minimum_z_for_upper_envelope(self):
        raw = two_segment()
        raw["tool_stickout_mm"] = 11.4
        raw["clamps"][0].update(xmin=30, ymin=19, xmax=32, ymax=21)
        # Synthetic diagonal feed: lower envelope misses the hardware, but
        # independent min-Z and XY extrema put the upper envelope in contact.
        code = HEADER + "G1 X24 Y20 Z-2 F40" + END
        result = validate(code, Limits(fixture=parse_fixture(raw)))
        self.assertFalse(result.passed)
        self.assertIn("upper collet/spindle", result.errors[0].message)

    def test_lower_arc_collision_and_first_xy_rule(self):
        raw = two_segment()
        raw["clamps"][0].update(xmin=24, ymin=12, xmax=26, ymax=14)
        r = validate(HEADER+"G3 X30 Y20 I5 J0"+END, Limits(fixture=parse_fixture(raw)))
        self.assertFalse(r.passed)
        self.assertIn("lower cutter/shank", r.errors[0].message)
        raw = two_segment()
        raw["clamps"][1]["height_above_spoilboard_mm"] = 13
        r = validate(GOOD, Limits(fixture=parse_fixture(raw)))
        self.assertFalse(r.passed)
        self.assertIn("unknown position", r.errors[0].message)

    def test_cli_schema_model_report_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"synthetic.txt"
            p.write_text(GOOD)
            cmd = [sys.executable, str(ROOT/"tools/validate_gcode.py"), str(p), "--json", "--require-fixture"]
            result = subprocess.run(cmd+["--fixture",str(V2_PATH)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["fixture_collision_model"], "height-aware-two-segment")
            f = Path(tmp)/"incomplete.json"
            raw = two_segment()
            del raw["tool_stickout_mm"]
            f.write_text(json.dumps(raw))
            self.assertEqual(subprocess.run(cmd+["--fixture",str(f)], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
