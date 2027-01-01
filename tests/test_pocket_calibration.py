"""Pin finished coupon geometry independently of the disposable CAM drawing."""
from itertools import combinations
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from prepare_dxf import prepare, read_contours


class PocketCalibration(unittest.TestCase):
    def test_nominal_layout(self):
        contours = read_contours(ROOT / "designs/calibration/pocket_40mm_v1.dxf")
        # Ordinary contour preparation must still reject the 1.6 mm radius.
        with self.assertRaisesRegex(ValueError, "minimum 2 mm"):
            prepare(contours)
        # Check the supported subset too. All six are checked analytically below.
        _, report = prepare(contours[1:])
        layout = report["before"]
        self.assertTrue(layout["fits_centered_envelope"])
        self.assertEqual(layout["bounds_mm"], [30, 30, 70, 70])
        self.assertEqual(layout["holes"], 5)
        *holes, outline = contours
        self.assertEqual(outline.data, ((30, 30, 0), (70, 30, 0),
                                        (70, 70, 0), (30, 70, 0)))
        circles = [hole.data for hole in holes]
        self.assertEqual(circles, [(37, 41, 1.6), (50, 41, 5), (63, 41, 4),
                                   (63, 59, 2.4), (50, 59, 6), (37, 59, 3.2)])
        web = min(math.dist(a[:2], b[:2]) - a[2] - b[2]
                  for a, b in combinations(circles, 2))
        edge = min(min(x - 30, 70 - x, y - 30, 70 - y) - r
                   for x, y, r in circles)
        self.assertAlmostEqual(web, 3.8)
        self.assertAlmostEqual(edge, 3.0)
