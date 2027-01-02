"""Native concentric pocket investigation. Disposable review geometry only."""
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from run_compensation_experiment import ROOT
from batch_dxf2gcode import ReviewProfile, export_review
from fixture_geometry import load_fixture
from prepare_dxf import read_contours
from pocket_coupon import OUTER, PLAN, drawing
import nested_retention as nr
from validate_gcode import Limits, parse_line, validate

LIMITS = Limits(fixture=load_fixture(ROOT / "config/fixtures/job-measured-height-aware.json"),
                min_z=-2.1)
CENTER = (50, 50)


def export(pockets, layered):
    with tempfile.TemporaryDirectory() as tmp:
        dxf = Path(tmp) / "rings.dxf"
        nc = dxf.with_suffix(".nc")
        dxf.write_text(drawing(pockets, layered))
        export_review(dxf, nc, automatic_compensation=False,
                      review_profile=ReviewProfile("1.9", "0.2", 1.6))
        code = nc.read_text()
    report = validate(code, LIMITS)
    if not report.passed:
        raise ValueError(report.errors)
    return code


class PocketOrder(unittest.TestCase):
    def test_native_concentric_control(self):
        radii = [0.64, 1.28, 1.92, 2.56, 3.20]
        observed = []
        for loops, _ in nr.groups(export([(CENTER, radii)], False)):
            for loop in loops:
                distances = [math.dist(p, CENTER) for points, z in loop for p in points]
                self.assertLess(max(distances) - min(distances), 0.005)
                observed.append((round(max(distances), 2), min(z for _, z in loop)))
        self.assertEqual(observed, [(r, z) for r in radii for z in nr.EXPERIMENT_DEPTHS])
        self.assertNotEqual(observed, [(r, z) for z in nr.EXPERIMENT_DEPTHS for r in radii])

    def check_ring(self, group, arcs, depth, center, expected):
        loops, vertical = group
        self.assertEqual(len(loops), 1)
        loop = loops[0]
        self.assertEqual(len(loop), 2)
        start = loop[0][0][0]
        self.assertEqual(vertical, [(start, depth), (start, depth)])
        self.assertEqual(loop[-1][0][-1], start)
        radius = math.dist(start, center)
        self.assertAlmostEqual(radius, expected, delta=0.001)
        for points, z in loop:
            self.assertEqual(z, depth)
            a, b, mode, i, j = arcs[id(points)]
            self.assertEqual(mode, 2)
            # Two opposite, concentric clockwise semicircles prove full coverage
            # without interpolating a sampled polygon or trusting layer names.
            self.assertLess(math.dist((a[0]+i, a[1]+j), center), 1e-9)
            self.assertLess(math.dist((a[0]+2*i, a[1]+2*j), b), 1e-9)
        return radius

    def check_exterior(self, group):
        loops, vertical = group
        for p, z in vertical:
            if z < PLAN.tab_z:
                self.assertFalse(any(nr.in_box(p, tab.box, -nr.XY_TOL) for tab in OUTER.tabs))
        for loop, depth in zip(loops, nr.EXPERIMENT_DEPTHS, strict=True):
            widths = nr.check_pass(loop, OUTER, depth)
            if depth < PLAN.tab_z:
                self.assertEqual(widths, {tab.name: 2.4 for tab in OUTER.tabs})

    def test_layered(self):
        for diameter, count in ((3.2, 2), (4.8, 3), (6.4, 4), (7.75329, 5),
                                (8, 5), (8, 6), (10, 7), (11.62993, 8), (12, 9)):
            with self.subTest(diameter=diameter, rings=count):
                self.check_layered([(CENTER, diameter, count)])

    def test_multiple_openings(self):
        self.check_layered([((41, 41), 3.2, 2), ((59, 41), 8, 6),
                            ((59, 59), 10, 7), ((41, 59), 12, 9)])

    def test_calibration_coupon(self):
        # The temporary drawing replaces the nominal circles with centerlines.
        *holes, outline = read_contours(ROOT / "designs/calibration/pocket_40mm_v1.dxf")
        self.assertEqual(outline.data, tuple((x, y, 0) for x, y in OUTER.polygon))
        counts = {3.2: 2, 4.8: 3, 6.4: 4, 8: 6, 10: 7, 12: 9}
        cases = []
        for hole in holes:
            self.assertEqual(hole.kind, "CIRCLE")
            x, y, radius = hole.data
            cases.append(((x, y), 2 * radius, counts[2 * radius]))
        self.assertCountEqual([d for _, d, _ in cases], counts.keys())
        self.check_layered(cases)

    def check_transfers(self, code, groups):
        """Require every noncutting XY relocation at full retract."""
        mode = z = None
        transfers = []
        x = y = None
        for line in code.splitlines():
            words, _ = parse_line(line)
            for key, value in words:
                if key == "G" and value in (0, 1, 2, 3):
                    mode = value
            axes = dict(words)
            x, y = axes.get("X", x), axes.get("Y", y)
            end = axes.get("Z", z)
            if any(k in axes for k in "XYIJ") and min(z, end) >= 0:
                self.assertEqual((mode, z, end), (0, 12, 12))
                transfers.append((x, y))
            z = end
        starts = [loops[0][0][0][0] for loops, _ in groups]
        self.assertEqual(transfers, starts + [(0, 0)])  # final return to G54 origin

    def check_layered(self, cases):
        pockets = []
        for center, diameter, count in cases:
            finish = (diameter - nr.DIAMETER) / 2
            pockets.append((center, [finish * i / count for i in range(1, count+1)]))
        code = export(pockets, True)
        arcs = {}
        sample = nr.planar_points

        def trace(*args):
            points = sample(*args)
            arcs[id(points)] = args
            return points

        with patch.object(nr, "planar_points", trace):
            groups = nr.groups(code)
        self.assertEqual(len(groups), 5 * sum(count for _, _, count in cases) + 1)
        self.check_transfers(code, groups)
        rings = iter(groups[:-1])
        for z in (-0.5, -1.0, -1.5, -2.0, -2.1):
            for (center, diameter, count), (_, radii) in zip(cases, pockets, strict=True):
                covered = previous = 0
                steps = []
                for expected in radii:
                    radius = self.check_ring(next(rings), arcs, z, center, expected)
                    self.assertGreater(radius, previous)
                    # First annulus must include center strictly. Subsequent
                    # annuli must overlap the disk already swept at this Z.
                    self.assertLess(radius - nr.DIAMETER/2, covered)
                    covered = radius + nr.DIAMETER/2
                    steps.append(radius - previous)
                    previous = radius
                error = abs(covered - diameter/2)
                self.assertLessEqual(error, 0.001)
                # The five-ring 8 mm case exceeds the proposed cap after rounding.
                if (diameter, count) == (8, 5):
                    self.assertGreater(max(steps), 0.64)
                    self.assertAlmostEqual(max(steps), 0.640639, delta=0.000001)
                else:
                    self.assertLessEqual(max(steps), 0.64)
                print("Layered pocket (center, Z, diameter, rings, max step, radial error)",
                      center, z, diameter, count, round(max(steps), 6), round(error, 6))
        self.check_exterior(groups[-1])

    def test_coupon_preflight(self):
        import json
        import pocket_coupon as coupon
        baseline = None
        for strategy, starts, mode, height in (
                ("per_shape", 156, "full", None), ("continuous", 1, "full", None),
                ("continuous", 1, "local", 1.0), ("continuous", 1, "radial", None)):
            with self.subTest(strategy=strategy, mode=mode), tempfile.TemporaryDirectory() as tmp:
                job = Path(tmp) / "coupon"
                if baseline is None:
                    coupon.prepare(job)
                else:
                    coupon.prepare(job, strategy, mode, height)
                blocks = [parse_line(line)[0] for line in (job / f"{job.name}_milling.nc").read_text().splitlines()]
                self.assertEqual(blocks.count([("M", 3)]), starts)
                self.assertEqual(blocks.count([("G", 4), ("P", 2)]), starts)
                trajectory = [w for w in blocks if w and w not in
                              ([("M", 3)], [("M", 5)], [("G", 4), ("P", 2)])]
                if baseline is None:
                    baseline = trajectory
                if mode == "full":
                    self.assertEqual(trajectory, baseline)
                else:
                    def arcs(path):
                        return [w for w in path if w[0] == ("G", 2)]
                    self.assertEqual(arcs(trajectory), arcs(baseline))
                    self.assertEqual(trajectory[trajectory.index([("G", 0), ("X", 30), ("Y", 29.2)]):],
                                     baseline[baseline.index([("G", 0), ("X", 30), ("Y", 29.2)]):])

                manifest = json.loads((job / "evidence/review.json").read_text())
                self.assertEqual(manifest["spindle_strategy"], strategy)
                self.assertEqual(manifest["path"]["spindle_cycles"], starts)
                self.assertEqual(manifest["path"]["rings"], 155)
                self.assertEqual(manifest["path"]["transfers"], 157 if mode == "full" else 32)
                snapshot = dict(schema_version=1, captured_on="2027-01-01", units="mm",
                                controller_state="Idle", coordinate_system="G54",
                                bounds_status="nominal-unverified", g54_xyz_mm=[26, 5, -26],
                                mpos_xyz_mm=[76, 55, -14], g92_xyz_mm=[0, 0, 0],
                                tool_length_offset_mm=0, machine_min_xyz_mm=[0, 0, -39],
                                machine_max_xyz_mm=[152, 113, 0])
                (job / "evidence/start.json").write_text(json.dumps(snapshot))
                coupon.check(job, "air")
                air = (job / f"{job.name}_aircut.nc").read_text()
                self.assertTrue(air.splitlines()[3] == "M5 S0")
                self.assertFalse(any(k == "M" and v == 3 or k == "S" and v != 0
                                     for line in air.splitlines() for k, v in parse_line(line)[0]))
                lifted = [w for line in air.splitlines() if (w := parse_line(line)[0])]
                self.assertEqual(len(lifted), len(trajectory) + 1 + starts * 3)
                for source, copy in zip((w for w in blocks if w), lifted[1:], strict=True):
                    expected = [(k, round(v+3.1, 3) if k == "Z" else 0 if k == "S"
                                 else 5 if (k, v) == ("M", 3) else v) for k, v in source]
                    self.assertEqual(copy, expected)
                snapshot["mpos_xyz_mm"] = [26, 5, -10.9]
                (job / "evidence/end.json").write_text(json.dumps(snapshot))
                coupon.check(job, "cut")
                final = json.loads((job / "evidence/cut_preflight.json").read_text())
                self.assertFalse(final["machining_approved"])
                self.assertTrue(final["air_screen"]["passed"])
                self.assertEqual(final["cut_sha256"], manifest["sha256"][f"{job.name}_milling.nc"])
