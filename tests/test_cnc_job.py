"""Pasted-console and orchestration tests; no serial port or live machine."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nested_retention import SOURCE, PLAN, FIXTURE, synthetic
from batch_dxf2gcode import ReviewProfile
from nested_retention import EXPERIMENT_DEPTHS
from cnc_job import main, snapshot_from_console

CONSOLE = """ >>> ?
<Idle|MPos:76,55,-14,0|Bf:35,254|FS:0,0>
ok
>>> $#
[G54:26,5,-26,1.018]
[G92:0,0,0,0]
[TLO:0]
ok
>>> $G
[GC:G0 G54 G17 G21 G90 G94 M5 M9 T0 F40 S10000]
ok
"""


class JobTests(unittest.TestCase):
    def test_snapshot_and_invalid_inputs(self):
        result = snapshot_from_console(CONSOLE,"2026-12-31")
        self.assertEqual(result["g54_xyz_mm"],[26,5,-26])
        self.assertEqual(result["mpos_xyz_mm"],[76,55,-14])
        self.assertEqual(result["bounds_status"],"nominal-unverified")
        for bad in (CONSOLE.replace("Idle","Run"),CONSOLE.replace("MPos","WPos"),
                    CONSOLE.replace("FS:0,0","FS:0,1000"),CONSOLE.replace("G92:0,0,0,0","G92:0,0,0,1"),
                    CONSOLE.replace("TLO:0","TLO:1"),CONSOLE.replace("G21","G20"),
                    CONSOLE.replace("M5","M3"),CONSOLE.replace("G90","G90 G91"),
                    CONSOLE.replace("[G92:0,0,0,0]",""),CONSOLE+"\n[G54:26,5,-26,1.018]",
                    CONSOLE+"\nerror:9",CONSOLE.replace("76,55,-14,0","200,55,-14,0")):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                snapshot_from_console(bad,"2026-12-31")

    def test_snapshot_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"snapshot.json"
            args=["snapshot",str(p),"--captured-on","2026-12-31"]
            with patch("sys.stdin",io.StringIO(CONSOLE)),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args),0)
            original=p.read_bytes()
            with patch("sys.stdin",io.StringIO(CONSOLE)),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args),1)
            self.assertEqual(p.read_bytes(),original)

    def test_prepare_forwarding(self):
        args=["input.dxf","--profile","my.json","--output-dir","out","--fixture","fixture"]
        with patch("cnc_job.review_job.main",return_value=1) as prepare:
            self.assertEqual(main(["prepare",*args]),1)
            prepare.assert_called_once_with(args)

    def test_full_frame_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            job=root/"review"
            def cam(src,dst,**kwargs):
                dst.write_text(synthetic(depths=EXPERIMENT_DEPTHS))
                return "synthetic"
            common=["--fixture",str(FIXTURE)]
            with patch("review_job.export_review",side_effect=cam),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["prepare",str(SOURCE),*common,"--nested-tab-plan",str(PLAN),"--overcut-mm","0.2","--output-dir",str(job)]),0)
            with patch("sys.stdin",io.StringIO(CONSOLE)),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["air",str(job),*common,"--captured-on","2026-12-31"]),0)
            with patch("sys.stdin",io.StringIO(CONSOLE.replace("76,55,-14,0","26,5,-10.9,0"))),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["cut",str(job),*common,"--captured-on","2026-12-31"]),0)
            report=json.loads((job/"cut_preflight.json").read_text())
            self.assertFalse(report["machining_approved"])
            self.assertTrue(report["cut_screen"]["passed"])
            self.assertEqual(report["air_offset_mm"],3.1)
