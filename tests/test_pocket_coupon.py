"""Synthetic motion and snapshots only. Never open a controller or live profile."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pocket_coupon as coupon
from batch_dxf2gcode import continuous_export


def synthetic():
    lines = ["G21", "G90", "G17 G40 G54 G94 M5", "G0 Z12", "S10000"]
    leave = ["F40", "G1 Z1", "G0 Z12", "M5"]
    first = True
    for z in (-.5, -1, -1.5, -2, -2.1):
        for (x, y), radii in coupon.layout():
            for r in radii:
                lines.extend([f"G0 X{x+r:.3f} Y{y}", "M3", "G4 P2", "G0 Z1"])
                if first:
                    lines.append("F40")
                    first = False
                lines.extend([f"G1 Z{z}", "F250", f"G2 X{x-r:.3f} Y{y} I-{r:.3f} J0",
                              f"G2 X{x+r:.3f} Y{y} I{r:.3f} J0", *leave])
    lines.extend(["G0 X30 Y29.2", "M3", "G4 P2", "G0 Z1"])
    for z in (-.5, -1, -1.5, -2, -2.1):
        if z != -.5:
            lines.append("F40")
        lines.extend([f"G1 Z{z}", "F250"])
        for arc, axis, edge, sign in [
                ("X29.2 Y30 I0 J0.8", "Y", 29.2, 1),
                ("X30 Y70.8 I0.8 J0", "X", 70.8, 1),
                ("X70.8 Y70 I0 J-0.8", "Y", 70.8, -1),
                ("X70 Y29.2 I-0.8 J0", "X", 29.2, -1)]:
            lines.append("G2 " + arc)
            for offset in (-2, 2, 20):
                if z < -1.4 and offset != -2:
                    lines.extend(["F40", f"G1 Z{-1.4 if offset == 2 else z}", "F250"])
                v = 50 + sign * offset
                x, y = (v, edge) if axis == "X" else (edge, v)
                lines.append(f"G1 X{x} Y{y}")
    return "\n".join(lines + leave + ["G0 X0 Y0", "M5 M2", ""])


class CouponTests(unittest.TestCase):
    def test_path_mutations(self):
        code = synthetic()
        pockets = coupon.layout()
        result = coupon.screen_path(code, pockets)
        self.assertEqual(len(result["layers"]), 30)
        for old, new in [("G0 Z12", "G0 Z11"), ("S10000", "S9000"), ("M3", ""),
                         ("G4 P2", "G4 P1"), ("F40", "F39"), ("F250", "F240"),
                         ("G1 Z-0.5", "G1 Z-1"), ("G2 ", "G3 "), ("I-0.400", "I-0.401"),
                         ("X37.400", "X37.800"), ("G1 Z-1.4", "G1 Z-1.5"),
                         ("G1 X29.2 Y52", "G1 X29.2 Y53"), ("G0 X0 Y0", "G0 X1 Y0"),
                         ("M5 M2", "M2"), ("M5 M2", "M5 M2\nM3")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                coupon.screen_path(code.replace(old, new, 1), pockets)

    def test_continuous_spindle(self):
        original = synthetic()
        code = continuous_export(original, coupon.PROFILE)
        self.assertEqual(code.count("\nM3\n"), 1)
        self.assertEqual(code.count("G4 P2"), 1)
        self.assertTrue(code.endswith("G0 Z12\nM5\nG0 X0 Y0\nM5 M2\n"))
        pockets = coupon.layout()
        self.assertEqual(coupon.screen_path(code, pockets, "continuous")["spindle_cycles"], 1)
        with self.assertRaises(ValueError):
            coupon.screen_path(code, pockets)
        limits = coupon.Limits(spindle_strategy="continuous")
        self.assertTrue(coupon.validate(code, limits).passed)
        self.assertFalse(coupon.validate(original, limits).passed)
        for old, new in [("M3", ""), ("G4 P2", "G4 P1"), ("G4 P2", "G4 P2\nM3\nG4 P2"),
                         ("G0 Z12\nG0 X", "G0 Z12\nM5\nG0 X"),
                         ("G0 Z12\nG0 X", "G0 Z11\nG0 X"),
                         ("G0 Z12\nM5", "M5\nG0 Z12"), ("M5\nG0 X0", "G0 X0"),
                         ("M5 M2", "M2"), ("F250", "S9000\nF250"), ("F40", "M6\nF40")]:
            bad = code.replace(old, new, 1)
            with self.subTest(old=old, new=new):
                self.assertNotEqual(code, bad)
                self.assertFalse(coupon.validate(bad, limits).passed)
                with self.assertRaises(ValueError):
                    coupon.screen_path(bad, pockets, "continuous")

    def test_unexpected_native_boundaries_rejected_before_conversion(self):
        code = synthetic()
        for old, new in [("M5\nG0 X", "G0 X"), ("M5\nG0 X", "M5\nM5\nG0 X"),
                         ("M5\nG0 X", "M5\nS10000\nG0 X"), ("G4 P2", "G4 P1"),
                         ("G0 Z12\nM5", "G0 Z11\nM5"), ("M5 M2", "M2")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                continuous_export(code.replace(old, new, 1), coupon.PROFILE)
        with self.assertRaises(ValueError):
            coupon.Limits(spindle_strategy="auto")

    def test_strategy_bound_to_review(self):
        job = self.package()
        path = job / "evidence/review.json"
        for strategy in ("continuous", "unknown", None):
            path.write_text(json.dumps(dict(json.loads(path.read_text()), spindle_strategy=strategy)))
            with self.subTest(strategy=strategy), self.assertRaises(ValueError):
                coupon.check(job, "air")

    def package(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        job = Path(tmp.name) / "review"

        def export(src, dst, **kwargs):
            self.assertFalse(kwargs["automatic_compensation"])
            dst.write_text(synthetic())
            return "mock log"

        with patch.object(coupon, "export_review", export):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                coupon.main(["prepare", str(job)])
            self.assertIn(str(job / "review_milling.nc"), out.getvalue())
            self.assertIn("155 rings", out.getvalue())
            self.assertIn("NOT machining approval", out.getvalue())
        return job

    def test_review_binding(self):
        job = self.package()
        with self.assertRaises(FileExistsError):
            coupon.prepare(job)
        for name in ("source.dxf", "fixture.json", "prepared_review.dxf", f"{job.name}_milling.nc", "evidence/cam.log", "evidence/review.json"):
            path = job / name
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(name=name), self.assertRaises(ValueError):
                coupon.check(job, "air")
            path.write_bytes(original)
        self.assertFalse((job / "evidence/air_preflight.json").exists())

    def test_air_and_cut_binding(self):
        job = self.package()
        snapshot = dict(schema_version=1, captured_on="2027-01-01", units="mm",
                        controller_state="Idle", coordinate_system="G54",
                        bounds_status="nominal-unverified", g54_xyz_mm=[26, 5, -26],
                        mpos_xyz_mm=[76, 55, -14], g92_xyz_mm=[0, 0, 0],
                        tool_length_offset_mm=0, machine_min_xyz_mm=[0, 0, -39],
                        machine_max_xyz_mm=[152, 113, 0])
        start = job / "evidence/start.json"
        start.write_text(json.dumps(snapshot))
        with self.assertRaises(FileNotFoundError):
            coupon.check(job, "cut")
        start.write_text(json.dumps(dict(snapshot, g54_xyz_mm=[26, 5, -14])))
        with self.assertRaises(ValueError):
            coupon.check(job, "air")
        start.write_text(json.dumps(snapshot))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            coupon.main(["air", str(job)])
        self.assertIn(str(job / "review_aircut.nc"), out.getvalue())
        self.assertIn("WARNING", out.getvalue())
        air = job / "review_aircut.nc"
        self.assertNotIn("M3", air.read_text())
        self.assertIn("G0 Z15.1", air.read_text())
        self.assertIn("G1 Z1\n", air.read_text())
        for path in (air, job / "evidence/air_preflight.json", start):
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "Changed air"):
                coupon.check(job, "cut")
            path.write_bytes(original)
        end = job / "evidence/end.json"
        end.write_text(json.dumps(snapshot))
        with self.assertRaisesRegex(ValueError, "air end"):
            coupon.check(job, "cut")
        end.write_text(json.dumps(dict(snapshot, g54_xyz_mm=[27, 5, -26], mpos_xyz_mm=[27, 5, -10.9])))
        with self.assertRaisesRegex(ValueError, "G54"):
            coupon.check(job, "cut")
        self.assertFalse((job / "evidence/cut_preflight.json").exists())
        end.write_text(json.dumps(dict(snapshot, mpos_xyz_mm=[26, 5, -10.9])))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            coupon.main(["cut", str(job)])
        self.assertIn(str(job / "evidence/cut_preflight.json"), out.getvalue())
        self.assertIn("NOT machining approval", out.getvalue())
        with self.assertRaises(FileExistsError):
            coupon.check(job, "cut")

    def test_legacy_strategy_bound_package(self):
        job = self.package()
        evidence = job / "evidence"
        data = json.loads((evidence / "review.json").read_bytes())
        hashes = data["sha256"]
        del hashes["evidence/cam.log"]
        hashes["UNAPPROVED_review.nc"] = hashes.pop("review_milling.nc")
        (job / "review_milling.nc").rename(job / "UNAPPROVED_review.nc")
        (evidence / "cam.log").unlink()
        (evidence / "review.json").unlink()
        evidence.rmdir()
        (job / "review.json").write_text(coupon.json_text(data))
        from cnc_job import snapshot_from_console
        from test_cnc_job import CONSOLE
        snapshot = snapshot_from_console(CONSOLE, "2027-01-01")
        (job / "start.json").write_text(json.dumps(snapshot))
        coupon.check(job, "air")
        self.assertTrue((job / "air_preflight/pocket_aircut.nc").is_file())
        snapshot["mpos_xyz_mm"] = [26, 5, -10.9]
        (job / "end.json").write_text(json.dumps(snapshot))
        coupon.check(job, "cut")
        self.assertFalse(json.loads((job / "cut_preflight.json").read_bytes())["machining_approved"])
        self.assertFalse(evidence.exists())

    def test_export_failure_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(coupon, "export_review", side_effect=RuntimeError):
            job = Path(tmp) / "failed"
            with self.assertRaises(RuntimeError):
                coupon.prepare(job)
            self.assertFalse(job.exists())


class PocketLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = continuous_export(synthetic(), coupon.PROFILE)
        cls.radial = coupon.linked_export(cls.source, "radial")
        cls.local = coupon.linked_export(cls.source, "local", 1)

    def test_transitions_and_coverage(self):
        for mode, clearance, code in (("radial", None, self.radial), ("local", 1, self.local)):
            path = coupon.screen_path(code, coupon.layout(), "continuous", mode, clearance)
            self.assertEqual((path["rings"], path["transfers"], path["tabs"]), (155, 32, 4))
            self.assertEqual(code.count("G0 Z12\n"), 32)
            for old, new in (
                    ("G1 X37.8 Y41.0", "G0 X37.8 Y41.0"),
                    ("G1 X37.8 Y41.0", "G1 X37.8 Y41.0 Z-1"),
                    ("G1 X37.8 Y41.0", "G1 X37.4 Y41.0"),
                    ("G1 X37.8 Y41.0", "G1 X38.1 Y41.0"),
                    ("G1 X37.8 Y41.0", "G1 X50.6 Y41.0"),
                    ("G2 X36.600", "G2 X36.610"),
                    ("G0 Z12\nG0 X50.600", "G1 Z1\nG1 X50.600"),
                    ("G0 Z12\nG0 X37.400 Y41.0\nG0 Z1\nG1 Z-1\n",
                     "G1 X37.400 Y41.0\nG1 Z-1\n"),
                    ("G1 Z-1.4", "G1 Z-1.5"),
                    ("G0 Z12\nM5", "G1 Z1\nM5")):
                bad = code.replace(old, new, 1)
                with self.subTest(mode=mode, old=old, new=new):
                    self.assertNotEqual(code, bad)
                    with self.assertRaises(ValueError):
                        coupon.screen_path(bad, coupon.layout(), "continuous", mode, clearance)

    def test_reject_nonradial_even_with_valid_circles(self):
        # Rotate the entire second ring by 180 degrees, retaining coverage.
        original = ("G0 X37.800 Y41.0\nG0 Z1\nG1 Z-0.5\nF250\n"
                    "G2 X36.200 Y41.0 I-0.800 J0\nG2 X37.800 Y41.0 I0.800 J0")
        opposite = ("G0 X36.200 Y41.0\nG0 Z1\nG1 Z-0.5\nF250\n"
                    "G2 X37.800 Y41.0 I0.800 J0\nG2 X36.200 Y41.0 I-0.800 J0")
        rotated = self.source.replace(original, opposite, 1)
        coupon.screen_path(rotated, coupon.layout(), "continuous")
        with self.assertRaisesRegex(ValueError, "radial"):
            coupon.linked_export(rotated, "radial")

    def test_clearance_and_feed(self):
        for height in (None, False, -1, 0, .9, 1.0001, 12, float("nan"), float("inf")):
            with self.subTest(height=height), self.assertRaises(ValueError):
                coupon.linked_export(self.source, "local", height)
        for args in (("per_shape", "local", 1), ("continuous", "radial", 1),
                     ("continuous", "unknown", None)):
            with self.assertRaises(ValueError):
                coupon.check_linking(*args)
        custom = coupon.linked_export(self.source, "local", 1.25)
        self.assertEqual(custom.count("G1 Z1.25\n"), 125)
        for old, new in (("G1 Z1.25", "G1 Z0"), ("G1 Z1.25", "G1 Z1"),
                         ("F40\nG1 Z-0.5\nF250\nG2 X36.200", "F40\nG1 Z-1\nF250\nG2 X36.200")):
            bad = custom.replace(old, new, 1)
            self.assertNotEqual(custom, bad)
            with self.assertRaises(ValueError):
                coupon.screen_path(bad, coupon.layout(), "continuous", "local", 1.25)
        with self.assertRaises(ValueError):
            coupon.screen_path(self.radial.replace("F40\nG1 X", "F250\nG1 X", 1),
                               coupon.layout(), "continuous", "radial")

    def test_linked_artifact_binding(self):
        def export(src, dst, **kwargs):
            dst.write_text(self.source)
            return "mock"

        with tempfile.TemporaryDirectory() as tmp, patch.object(coupon, "export_review", export):
            job = Path(tmp) / "test"
            manifest = coupon.prepare(job, "continuous", "local", 1)
            self.assertEqual(manifest["path"]["links"], 125)
            review = job / "evidence/review.json"
            for change in (dict(linking="full"), dict(local_clearance_mm=2), dict(schema_version=2)):
                review.write_text(coupon.json_text(dict(manifest, **change)))
                with self.assertRaises(ValueError):
                    coupon.check(job, "air")
            review.write_text(coupon.json_text(manifest))
            (job / "test_milling.nc").write_text(self.radial)
            with self.assertRaises(ValueError):
                coupon.check(job, "air")

    def test_comparison(self):
        from compare_pocket_links import compare
        rows = compare(synthetic())
        for mode, motions, saved in (("local", 950, 2750), ("radial", 700, 3355)):
            self.assertEqual(rows[mode]["values"]["motions"], motions)
            self.assertEqual(rows[mode]["delta_from_baseline"]["vertical_mm"], -saved)
            self.assertEqual(rows[mode]["delta_from_baseline"]["arcs"], 0)
            self.assertLess(rows[mode]["values"]["estimated_s"], rows["continuous"]["values"]["estimated_s"])
        self.assertEqual(rows["continuous"]["delta_from_baseline"]["estimated_s"], -310)
