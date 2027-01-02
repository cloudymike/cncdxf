"""CLI presentation tests; all CAM and controller input are synthetic."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from cnc_job import main
from job_report import NO_TAB_PLAN, summary
from test_cnc_job import CONSOLE
from test_nested_retention import SOURCE, PLAN, FIXTURE, synthetic
from nested_retention import EXPERIMENT_DEPTHS
from review_job import main as review_main


class JobReportTests(unittest.TestCase):
    @staticmethod
    def run_cli(args, console=""):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()) as err, patch("sys.stdin", io.StringIO(console)):
            rc = main(args)
        return rc, out.getvalue(), err.getvalue()

    def test_full_workflow_summary_and_json_preserve_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = []
            for full_json in (False, True):
                job = root / ("json" if full_json else "summary") / "frame"
                job.parent.mkdir()
                common = ["--fixture", str(FIXTURE)]
                flag = ["--json"] if full_json else []
                def cam(src, dst, **kwargs):
                    dst.write_text(synthetic(depths=EXPERIMENT_DEPTHS))
                    return "synthetic"
                with patch("review_job.export_review", side_effect=cam):
                    rc, out, err = self.run_cli(["prepare", str(SOURCE), *common, "--nested-tab-plan", str(PLAN),
                                                 "--overcut-mm", "0.2", "--output-dir", str(job), *flag])
                self.assertEqual(rc, 0, err)
                prepare = json.loads((job / "evidence/review.json").read_text())
                if full_json:
                    self.assertEqual(json.loads(out), prepare)
                else:
                    self.assertIn("PREPARE:", out)
                    self.assertIn(str(job / "frame_milling.nc"), out)
                    self.assertIn(str(job / "evidence/cam.log"), out)
                    self.assertIn("NOT SCREENED (no machine snapshot)", out)
                    self.assertIn("2 contours, 8 tabs", out)
                    self.assertIn("separate nested retention screen passed", out)
                    self.assertNotIn(NO_TAB_PLAN, out)
                    self.assertIn("NOT machining approval", out)
                for phase, console, report_path in (
                    ("air", CONSOLE, job / "evidence/air_preflight.json"),
                    ("cut", CONSOLE.replace("76,55,-14,0", "26,5,-10.9,0"), job / "evidence/cut_preflight.json"),
                ):
                    rc, out, err = self.run_cli([phase, str(job), *common, "--captured-on", "2026-12-31", *flag], console)
                    self.assertEqual(rc, 0, err)
                    report = json.loads(report_path.read_text())
                    self.assertFalse(report["machining_approved"])
                    if full_json:
                        self.assertEqual(json.loads(out), report)
                    else:
                        self.assertIn(f"{phase.upper()} PREFLIGHT:", out)
                        self.assertIn(str(report_path), out)
                        self.assertIn(str(job / "frame_aircut.nc"), out)
                        self.assertIn(str(job / "frame_milling.nc"), out)
                        self.assertIn("10000 RPM", out)
                        self.assertIn("nominal-unverified; supplied bounds only", out)
                        self.assertIn("2 contours, 8 tabs", out)
                        self.assertIn("NOT machining approval", out)
                        self.assertIn("initial", out.lower())
                        self.assertIn("spindle must remain disabled", out)
                        self.assertIn("WARN", out)
                        self.assertEqual(out.count("Machine bounds are nominal assumptions"), 1)
                        self.assertNotIn(NO_TAB_PLAN, out)
                evidence.append({str(p.relative_to(job)): p.read_bytes()
                                 for p in job.rglob("*") if p.is_file()})
            self.assertEqual(evidence[0], evidence[1])

    def test_unplanned_and_failed_retention_reports_do_not_claim_pass(self):
        warning = {"line": 0, "message": NO_TAB_PLAN}
        report = {"status": "static_screen_passed", "nested_retention": None,
                  "validation": {"warnings": [warning], "errors": []}}
        out = summary(report, "prepare", "job")
        self.assertIn(NO_TAB_PLAN, out)
        self.assertIn("Nested retention: NOT SCREENED", out)
        self.assertNotIn("nested retention screen passed", out)

        report["status"] = "rejected"
        report["nested_retention"] = {"passed": False, "issues": ["Tab missing"]}
        report["validation"]["errors"] = [{"line": 12, "message": "Unsupported command"}]
        out = summary(report, "prepare", "job")
        self.assertIn("ERROR [prepare, line 12]: Unsupported command", out)
        self.assertIn("Tab missing", out)
        self.assertIn("No package published", out)
        self.assertIn("REJECTED", out)
        self.assertIn(NO_TAB_PLAN, out)
        self.assertNotIn("PASS", out)
        self.assertNotIn("Review file:", out)

    def test_rejected_cli_preserves_exit_codes_and_never_writes(self):
        report = {"status": "rejected", "warning": "Review only", "validation": {
            "warnings": [], "errors": [{"line": 3, "message": "Bad cut"}]}}
        with tempfile.TemporaryDirectory() as tmp:
            outdir = Path(tmp) / "missing"
            for full_json in (False, True):
                args = ["prepare", "input.dxf", "--fixture", "fixture", "--output-dir", str(outdir)]
                with patch("review_job.run_review", return_value=report):
                    rc, out, err = self.run_cli(args + (["--json"] if full_json else []))
                self.assertEqual(rc, 1)
                self.assertIn("REVIEW REJECTED", err)
                self.assertFalse(outdir.exists())
                if full_json:
                    self.assertEqual(json.loads(out), report)
                else:
                    self.assertIn("Bad cut", out)
                    self.assertIn("REJECTED", out)
            rc, out, err = self.run_cli(["air", str(outdir), "--fixture", "fixture", "--json"], "")
            self.assertEqual(rc, 1)
            self.assertEqual(out, "")
            self.assertIn("JOB REJECTED", err)

    def test_standalone_review_remains_json(self):
        report = {"status": "static_screen_passed", "warning": "Review only"}
        with patch("review_job.run_review", return_value=report), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(review_main(["input.dxf", "--fixture", "fixture", "--output-dir", "out"]), 0)
        self.assertEqual(json.loads(out.getvalue()), report)
