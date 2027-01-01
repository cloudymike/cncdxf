"""Controlled review-only A/B/C/D comparison. Never retain exported NC."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import nested_retention as nr
import review_job
from batch_dxf2gcode import ReviewProfile, export_review
from fixture_geometry import load_fixture
from run_compensation_experiment import findings
from validate_gcode import Limits

FIXTURE = ROOT / "config/fixtures/job-measured-height-aware.json"
CASES = (("A", False, "0.1"), ("B", False, "0.2"),
         ("C", True, "0.1"), ("D", True, "0.2"))


def measure(code, plan):
    """Attach original arc parameters to the production sampler's closed passes."""
    segments = {}
    sample = nr.planar_points

    def trace(a, b, mode, i, j):
        points = sample(a, b, mode, i, j)
        arc = None
        if mode in (2, 3):
            center = (a[0] + i, a[1] + j)
            arc = dict(direction="CW" if mode == 2 else "CCW", center=center,
                       radii=[math.dist(p, center) for p in (a, b)], start=a, end=b)
        segments[id(points)] = arc
        return points

    with patch.object(nr, "planar_points", trace):
        groups = nr.groups(code)
    remaining = list(plan.targets)
    rows = []
    for loops, _ in groups:
        box = nr.loop_bounds(loops[0])
        target = min(remaining, key=lambda t: math.dist(t.box, box))
        remaining.remove(target)
        passes = []
        for loop in loops:
            depth = min(z for _, z in loop)
            arcs, spans = [], []
            for points, z in loop:
                arc = segments[id(points)]
                if arc:
                    arcs.append(arc)
                for tab in target.tabs:
                    if all(nr.in_box(p, tab.box, nr.XY_TOL) for p in points):
                        spans.append(dict(tab=tab.name, line=arc is None, z=z,
                                          start=points[0], end=points[-1],
                                          width=math.dist(points[0], points[-1]) - nr.DIAMETER))
            raised = sum(z > depth for _, z in loop)
            if raised != sum(span["z"] > depth for span in spans):
                raise AssertionError("Raised motion outside measured tab spans")
            passes.append(dict(depth=depth, bounds=nr.loop_bounds(loop),
                               closure=math.dist(loop[0][0][0], loop[-1][0][-1]),
                               arcs=arcs, spans=spans))
        rows.append(dict(name=target.name, expected=target.box, passes=passes,
                         tabs=[tab.name for tab in target.tabs]))
    return rows


def experiment(name, enabled, overcut):
    source = ROOT / "designs/examples" / (name + ".dxf")
    tabs = ROOT / "config/tabs" / (name + "_nested.json")
    plan = nr.load_plan(tabs, source)
    profile = ReviewProfile("1.9", overcut, 1.6)
    code = None

    # Observe the real export in memory before run_review discards rejected jobs.
    def capture(src, dst, **kwargs):
        nonlocal code
        log = export_review(src, dst, **kwargs)
        code = dst.read_text()
        return log

    with tempfile.TemporaryDirectory() as tmp, patch.object(review_job, "export_review", capture):
        job = Path(tmp) / "review"
        report = review_job.run_review(source, job, fixture_path=FIXTURE, profile=profile,
                                       nested_tab_plan=tabs if enabled else None)
        if report["machining_approved"] or (report["status"] == "rejected" and job.exists()):
            raise AssertionError("Review-only boundary violated")
        limits = Limits(fixture=load_fixture(FIXTURE), min_z=float(profile.final_z))
        check = findings(code, source, None, True, limits,
                         expected_depths=nr.depths_for_overcut(overcut))
        if not check["screen_pass"]:
            raise AssertionError(check["screen_errors"])
        return report["status"], report["validation"]["errors"], check, measure(code, plan)


class CircularRetention(unittest.TestCase):
    def test_matrix(self):
        for name, first in (("03_flower", "interior-1"), ("04_butterfly", "interior-4")):
            baseline = {}
            for case, enabled, overcut in CASES:
                with self.subTest(design=name, case=case):
                    status, errors, check, rows = experiment(name, enabled, overcut)
                    print("CIRCULAR", name, case, status, errors, flush=True)
                    for row in rows:
                        print("CONTOUR", row["name"], row["expected"])
                        for index, p in enumerate(row["passes"]):
                            # Print repeated arc geometry once, retain every span and Z.
                            print("MEASURED", json.dumps(p if index == 0 else
                                  {k: v for k, v in p.items() if k != "arcs"}))
                    if overcut == "0.1":
                        baseline[enabled] = rows
                    else:
                        self.assertEqual(baseline[enabled],
                                         [dict(r, passes=r["passes"][:-1]) for r in rows])
                    self.assertTrue(check["inside_before_outside"])
                    self.assertEqual(check["geometry_pass"], not enabled)
                    self.assertEqual(status, "rejected" if enabled else "static_screen_passed")
                    if enabled:
                        self.assertEqual([e["message"] for e in errors], [
                            f"Nested retention check failed: {first}: compensated bounds mismatch"])
                    self.assertEqual(rows[0]["name"], first)
                    self.assertEqual(rows[-1]["name"], "exterior")
                    for row in rows:
                        self.check_passes(row, enabled, nr.depths_for_overcut(overcut))

    def check_passes(self, row, enabled, depths):
        self.assertEqual(tuple(p["depth"] for p in row["passes"]), depths)
        x0, y0, x1, y1 = row["expected"]
        center = ((x0 + x1) / 2, (y0 + y1) / 2)
        radius = (x1 - x0) / 2
        for p in row["passes"]:
            self.assertLessEqual(p["closure"], 0.003)
            self.assertEqual(p["arcs"], row["passes"][0]["arcs"])
            self.assertEqual(p["bounds"], row["passes"][0]["bounds"])
            self.assertCountEqual([s["tab"] for s in p["spans"]], row["tabs"] if enabled else [])
            for span in p["spans"]:
                self.assertTrue(span["line"])
                self.assertGreaterEqual(span["width"], nr.MIN_WIDTH)
                self.assertEqual(span["z"], max(p["depth"], nr.TAB_Z))
            error = max(abs(a - b) for a, b in zip(p["bounds"], row["expected"]))
            if row["name"] == "exterior" or not enabled:
                self.assertLessEqual(error, nr.GEOM_TOL)
            if row["name"] != "exterior":
                self.assertEqual(len(p["arcs"]), 4 if enabled else 2)
                for arc in p["arcs"]:
                    self.assertEqual(arc["direction"], "CW")
                    self.assertLess(math.dist(arc["center"], center), 0.003)
                    for r in arc["radii"]:
                        self.assertAlmostEqual(r, radius, delta=0.003)
                if enabled:
                    # Two 3.64 mm vertical chords, even before any Z lift.
                    dx = math.sqrt(radius**2 - 1.82**2)
                    self.assertGreater(error, nr.GEOM_TOL)
                    for bound, sign in zip(p["bounds"][::2], (-1, 1)):
                        self.assertAlmostEqual(bound, center[0] + sign * dx, delta=0.003)
                    self.assertEqual(len(p["spans"]), 2)
                    for span in p["spans"]:
                        self.assertAlmostEqual(span["width"], 2.04, delta=0.002)
                        for point in (span["start"], span["end"]):
                            self.assertAlmostEqual(abs(point[1] - center[1]), 1.82, delta=0.002)


if __name__ == "__main__":
    unittest.main()
