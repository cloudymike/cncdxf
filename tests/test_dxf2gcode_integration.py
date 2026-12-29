"""Offline regression based on owner-pasted DXF2GCODE output; not a machining file."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fixture_geometry import load_fixture
from validate_gcode import Limits, parse_line, validate


def disk_export():
    # Reconstruct only the relevant formatting and motion blocks as test data.
    # No standalone NC artifact and no claim of physical cutting approval.
    blocks = [
        "(Generated with: DXF2GCODE)", "(Used Postprocessor: cubiko_grbl.cfg)",
        "G21 (Units in millimeters)", "G90 (Absolute programming)",
        "G17 G40 G54 G94 M5", "G0 Z  12.000 ", "",
        "(*** LAYER: OUTSIDE ***)", "(Tool 1 - verify installed bit)",
        "S10000", "", "(* SHAPE Nr: 1 *)",
        "G0 X  47.363 Y  62.363", "M3", "G4 P2", "G0 Z   1.000 ",
    ]
    for depth in (-0.5, -1.0, -1.5, -2.0):
        blocks.extend([
            "F40", f"G1 Z {depth:7.3f}", "F250",
            "G2 X  62.637 Y  77.637 I   7.637 J   7.637",
            "G2 X  47.363 Y  62.363 I  -7.637 J  -7.637",
        ])
    blocks.extend(["F40", "G1 Z   1.000", "G0 Z  12.000 ",
                   "M5", "G0 X   0.000 Y   0.000", "M5 M2"])
    return "\n".join(blocks) + "\n"


class Dxf2GcodeIntegrationTests(unittest.TestCase):
    def test_padded_words_and_comments(self):
        words, comments = parse_line(
            "g\t2 X  +62.637 Y\t77.637 I   7.637 J  -7.637 F 250 (arc)")
        self.assertEqual(words, [("G", 2), ("X", 62.637), ("Y", 77.637),
                                 ("I", 7.637), ("J", -7.637), ("F", 250)])
        self.assertEqual(comments, ["arc"])
        self.assertEqual(parse_line("S  10000 M\t3 G 4 P  2")[0],
                         [("S", 10000), ("M", 3), ("G", 4), ("P", 2)])
        self.assertEqual(parse_line("G0 Z  12.000 ")[0], [("G", 0), ("Z", 12)])

    def test_reject_split_or_missing_numeric_values(self):
        for line in ("G0 Z  ", "G1 X1 2", "G1 Z - 0.500",
                     "G1 X1 .2", "G1 X  NaN", "G1 X 1?", "G1 X\tY2"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                parse_line(line)

    def test_disk_export_both_measured_fixture_models(self):
        radius = math.hypot(7.637, 7.637)
        self.assertAlmostEqual(2 * radius, 21.6, places=2)
        for schema, name in ((1, "job-measured.json"),
                             (2, "job-measured-height-aware.json")):
            with self.subTest(schema=schema):
                fixture = load_fixture(ROOT / "config/fixtures" / name)
                result = validate(disk_export(), Limits(fixture=fixture))
                self.assertTrue(result.passed, result.errors)
                self.assertEqual(result.fixture_schema_version, schema)
                self.assertEqual(result.moves, 18)
                self.assertEqual(result.arc_moves, 8)
                for actual, expected in zip(result.bounds,
                                            [0, 0, -2, 55 + radius, 70 + radius, 12]):
                    self.assertAlmostEqual(actual, expected)
                self.assertTrue(result.warnings)

    def test_padded_unsafe_or_unsupported_variants_still_fail(self):
        code = disk_export()
        for old, new in (
            ("G0 Z  12.000", "G0 Z  11.000"),
            ("G1 Z  -2.000", "G1 Z  -2.001"),
            ("G1 Z  -0.500", "G1 Z  - 0.500"),
            ("F250", "F  251"),
            ("F40", "F  41"),
            ("S10000", "S  10001"),
            ("G17 G40", "G17 G  41"),
            ("M3", "M  6"),
            ("X  62.637 Y", "X  62.637 X  62.637 Y"),
            ("I   7.637 J   7.637", "I   6.637 J   7.637"),
        ):
            with self.subTest(replacement=new):
                self.assertIn(old, code)
                result = validate(code.replace(old, new, 1))
                self.assertFalse(result.passed)


if __name__ == "__main__":
    unittest.main()
