"""Real native CAM via the simplified offline CLI, synthetic console only."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"tests")]
from cnc_job import main
from test_cnc_job import CONSOLE
from frame_test import SOURCE, PLAN

FIXTURE = ROOT/"config/fixtures/job-measured-height-aware.json"


class NativeSimpleJob(unittest.TestCase):
    def test_complete_offline_frame_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/"review"
            common=["--fixture",str(FIXTURE)]
            def run(args, console=""):
                with patch("sys.stdin",io.StringIO(console)),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()) as errors:
                    rc=main(args)
                self.assertEqual(rc,0,errors.getvalue())
            run(["prepare",str(SOURCE),*common,"--nested-tab-plan",str(PLAN),
                 "--overcut-mm","0.2","--output-dir",str(job)])
            run(["air",str(job),*common,"--captured-on","2026-12-31"],CONSOLE)
            run(["cut",str(job),*common,"--captured-on","2026-12-31"],
                CONSOLE.replace("76,55,-14,0","26,5,-10.9,0"))
            report=json.loads((job/"evidence/cut_preflight.json").read_text())
            self.assertFalse(report["machining_approved"])
            self.assertTrue(report["cut_screen"]["passed"])
            self.assertTrue(report["air_screen"]["passed"])
            self.assertEqual(report["air_offset_mm"],3.1)
            print("SIMPLE_JOB_NATIVE prepare + pasted snapshot + air/cut static PASS",flush=True)
