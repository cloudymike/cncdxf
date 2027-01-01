"""Exact candidate admission, geometry and fail-closed publication tests."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from nested_candidates import reference_pair, REVIEW, PREFLIGHT
from nested_retention import load_plan, render_breaks, BREAK_LAYER
from prepare_dxf import read_contours, prepare
from review_job import run_review


class Candidates(unittest.TestCase):
    def test_exact_pairs_only(self):
        for name in REVIEW:
            source = ROOT / "designs/examples" / (name + ".dxf")
            plan = ROOT / "config/tabs" / (name + "_nested.json")
            data = plan.read_bytes()
            sha = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(reference_pair(sha, data), (source, plan))
            self.assertEqual(bool(reference_pair(sha, data, preflight=True)), name in PREFLIGHT)
            self.assertIsNone(reference_pair(sha, data + b"\n"))
            self.assertIsNone(reference_pair("0" * 64, data))

    def test_all_break_regions_present(self):
        for name, contours, tabs in (("03_flower", 2, 6), ("04_butterfly", 5, 12),
                                    ("07_lantern_window", 4, 10)):
            with self.subTest(name=name):
                source = ROOT / "designs/examples" / (name + ".dxf")
                plan = load_plan(ROOT / "config/tabs" / (name + "_nested.json"), source)
                ordered, report = prepare(read_contours(source))
                self.assertTrue(report["after"]["fits_centered_envelope"])
                self.assertEqual(len(plan.targets), contours)
                self.assertEqual(sum(len(t.tabs) for t in plan.targets), tabs)
                self.assertEqual(render_breaks(ordered, plan).count("  8\n" + BREAK_LAYER + "\n"), tabs)

    def test_changed_candidate_rejected_before_cam(self):
        source = ROOT / "designs/examples/07_lantern_window.dxf"
        plan = ROOT / "config/tabs/07_lantern_window_nested.json"
        fixture = ROOT / "config/fixtures/job-measured-height-aware.json"
        with tempfile.TemporaryDirectory() as tmp, patch("review_job.export_review") as cam:
            bad = Path(tmp) / "changed.json"
            bad.write_bytes(plan.read_bytes() + b"\n")
            output = Path(tmp) / "review"
            with self.assertRaisesRegex(ValueError, "exact reference design"):
                run_review(source, output, fixture_path=fixture, nested_tab_plan=bad)
            cam.assert_not_called()
            self.assertFalse(output.exists())
