"""Real DXF2GCODE 20240509 batch regression; explicitly run with native dependencies."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from batch_dxf2gcode import export_review, ReviewProfile
from fixture_geometry import load_fixture
from validate_gcode import Limits, parse_line, validate


class RealDxf2gcodeTests(unittest.TestCase):
    def export(self, relative):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "review.nc"
            log = export_review(ROOT / relative, output, review_profile=ReviewProfile("1.9","0.1",1.6))
            print(log)
            code = output.read_text()
        report = validate(code, Limits(fixture=load_fixture(
            ROOT / "config/fixtures/job-measured-height-aware.json")))
        self.assertTrue(report.passed, [(f.line, f.message) for f in report.errors])
        self.assertGreater(report.moves, 0)
        self.assertEqual(report.bounds[2], -2)
        self.assertEqual(report.bounds[5], 12)
        blocks = [parse_line(line)[0] for line in code.splitlines()]
        z = [value for words in blocks for key, value in words if key == "Z"]
        self.assertTrue(set((-0.5, -1, -1.5, -2)).issubset(z))
        for key, value in (("S", 10000), ("F", 250), ("F", 40)):
            self.assertTrue(any((key, value) in words for words in blocks))
        return report, z

    def test_original_heart_uncompensated_centerline(self):
        report, _ = self.export("designs/examples/01_heart.dxf")
        self.assertGreater(report.arc_moves, 0)
        # Automatic cutter compensation OFF: centerline follows nominal DXF.
        for actual, expected in zip(report.cutting_xy_bounds, (12.5, 15.158, 87.5, 84.842)):
            self.assertAlmostEqual(actual, expected, delta=0.015)

    def test_square_with_break_layers_uncompensated_centerline(self):
        report, z = self.export("designs/calibration/cubiko_square_20mm_tabs.dxf")
        for actual, expected in zip(report.cutting_xy_bounds, (40, 40, 60, 60)):
            self.assertAlmostEqual(actual, expected, delta=0.015)
        # The two deepest passes should each rise to the four break regions.
        # This is NOT strict retention-plan validation of the compensated path.
        self.assertEqual(z.count(-1.4), 8)


if __name__ == "__main__":
    unittest.main()
