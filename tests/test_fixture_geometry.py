"""Synthetic fixture measurements, not real machine data or runnable G-code."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fixture_geometry import Clamp, load_fixture, parse_fixture
from validate_gcode import Limits, validate
from test_validate_gcode import GOOD, HEADER, END


def synthetic():
    return {
        "schema_version": 1, "measurement_status": "measured",
        "fixture_id": "synthetic-only", "measured_on": "2026-01-01",
        "units": "mm", "coordinate_system": "G54_stock_min_xy_top_z",
        "stock_top_above_spoilboard_mm": 2.0, "tool_diameter_mm": 1.6,
        "envelope_radius_mm": 2.0, "xy_clearance_mm": 0.5, "z_clearance_mm": 1.0,
        "clamps": [
            dict(name=name, xmin=x, ymin=y, xmax=x+5, ymax=y+5,
                 height_above_spoilboard_mm=10.4)
            for name, x, y in (("A", -2, 5), ("B", -2, 80),
                               ("C", 97, 5), ("D", 97, 80))
        ],
    }


class FixtureTests(unittest.TestCase):
    def test_conversion_and_margin(self):
        f = parse_fixture(synthetic())
        c = f.clamps[0]
        self.assertAlmostEqual(c.top_z, 8.4)
        self.assertAlmostEqual(c.xy_margin, 2.5)
        self.assertAlmostEqual(f.minimum_clearance_z, 9.4)
        self.assertEqual(c.xmin, -2)
        self.assertEqual(c.name, "A")

    def test_backing_included_in_datum(self):
        s = synthetic()
        s["stock_top_above_spoilboard_mm"] = 3.0
        self.assertAlmostEqual(parse_fixture(s).clamps[0].top_z, 7.4)

    def test_template_rejected(self):
        with self.assertRaisesRegex(ValueError, "unmeasured"):
            load_fixture(ROOT / "config/fixtures/four_clamp_template.json")

    def test_metadata_and_wrong_datum_rejected(self):
        for k, v in (("schema_version", True), ("schema_version", 2),
                     ("units", "inch"), ("coordinate_system", "machine"),
                     ("measured_on", "20260101"), ("fixture_id", ""),
                     ("measurement_status", "estimated")):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                s = synthetic()
                s[k] = v
                parse_fixture(s)

    def test_numeric_validation(self):
        for k, v in (("tool_diameter_mm", True), ("tool_diameter_mm", "1.6"),
                     ("envelope_radius_mm", 0.79), ("xy_clearance_mm", 0),
                     ("z_clearance_mm", -1), ("stock_top_above_spoilboard_mm", None),
                     ("envelope_radius_mm", float("inf")), ("z_clearance_mm", float("nan")),
                     ("tool_diameter_mm", 10**400)):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                s = synthetic()
                s[k] = v
                parse_fixture(s)

    def test_missing_or_extra_fields(self):
        for k in ("stock_top_above_spoilboard_mm", "clamps"):
            s = synthetic()
            del s[k]
            with self.assertRaises(ValueError):
                parse_fixture(s)
        s = synthetic()
        s["unexpected"] = 0
        with self.assertRaises(ValueError):
            parse_fixture(s)

    def test_incomplete_or_duplicate_clamps(self):
        cases = []
        s = synthetic(); s["clamps"].pop(); cases.append(s)
        s = synthetic(); s["clamps"][1]["name"] = "a"; cases.append(s)
        s = synthetic(); s["clamps"][1] = dict(s["clamps"][0], name="E"); cases.append(s)
        s = synthetic(); s["clamps"][1]["xmax"] = -3; cases.append(s)
        s = synthetic(); s["clamps"][1]["height_above_spoilboard_mm"] = None; cases.append(s)
        s = synthetic(); s["clamps"][1]["ymin"] = False; cases.append(s)
        for i, s in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                parse_fixture(s)

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "duplicate.json"
            p.write_text('{"schema_version":1,"schema_version":1}')
            with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
                load_fixture(p)

    def test_boundary_contact_and_vertical_clearance(self):
        c = Clamp(10, 10, 20, 20, 8, 2, 1)
        self.assertTrue(c.intersects_swept_box(0, 0, 8, 8, 9))
        self.assertFalse(c.intersects_swept_box(0, 0, 7.9, 8, 9))
        self.assertFalse(c.intersects_swept_box(10, 10, 20, 20, 9.1))

    def test_fixture_safe_path_and_identity(self):
        f = parse_fixture(synthetic())
        r = validate(GOOD, Limits(fixture=f))
        self.assertTrue(r.passed, r.errors)
        self.assertEqual(r.fixture_id, "synthetic-only")
        self.assertTrue(any("Initial XY/Z" in w.message for w in r.warnings))

    def test_named_collision_on_plunge_and_feed(self):
        s = synthetic()
        s["clamps"][0].update(xmin=19, ymin=19, xmax=21, ymax=21)
        r = validate(GOOD, Limits(fixture=parse_fixture(s)))
        self.assertFalse(r.passed)
        self.assertIn("Potential clamp A", r.errors[0].message)
        s["clamps"][0].update(xmin=26, ymin=19, xmax=29, ymax=21)
        r = validate(GOOD, Limits(fixture=parse_fixture(s)))
        self.assertFalse(r.passed)
        self.assertIn("Potential clamp A", r.errors[0].message)

    def test_arc_intersection_even_when_endpoints_clear(self):
        s = synthetic()
        s["clamps"][0].update(xmin=24, ymin=12, xmax=26, ymax=14)
        r = validate(HEADER + "G3 X30 Y20 I5 J0" + END,
                     Limits(fixture=parse_fixture(s)))
        self.assertFalse(r.passed)
        self.assertIn("Potential clamp A", r.errors[0].message)

    def test_first_unknown_xy_cannot_assume_clearance(self):
        s = synthetic()
        s["clamps"][1]["height_above_spoilboard_mm"] = 13
        r = validate(GOOD, Limits(fixture=parse_fixture(s)))
        self.assertFalse(r.passed)
        self.assertIn("unknown position", r.errors[0].message)

    def test_cli_required_measured_fixture_and_legacy_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "synthetic.txt"
            p.write_text(GOOD)
            f = Path(tmp) / "fixture.json"
            f.write_text(json.dumps(synthetic()))
            cmd = [sys.executable, str(ROOT/"tools/validate_gcode.py"), str(p), "--json"]
            def run(*args):
                return subprocess.run(cmd+list(args), capture_output=True, text=True)
            self.assertEqual(run("--require-fixture").returncode, 2)
            self.assertEqual(run("--fixture", str(ROOT/"config/fixtures/four_clamp_template.json")).returncode, 2)
            self.assertEqual(run("--fixture", str(f), "--clamps", str(f)).returncode, 2)
            out = run("--fixture", str(f), "--require-fixture")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout)["fixture_id"], "synthetic-only")
            s = synthetic()
            s["clamps"][0].update(xmin=19,ymin=19,xmax=21,ymax=21)
            f.write_text(json.dumps(s))
            out = run("--fixture", str(f), "--require-fixture")
            self.assertEqual(out.returncode, 1)
            self.assertIn("Potential clamp A", json.loads(out.stdout)["errors"][0]["message"])

if __name__ == "__main__":
    unittest.main()
