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
import review_job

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

    def test_help_lists_all_commands_and_no_side_effects(self):
        for args, expected in (
            (["--help"], ["{prepare,air,cut,snapshot}", "COMMAND --help"]),
            (["prepare", "--help"], ["--stock", "--envelope", "--center", "--fit",
                "--profile", "--stock-thickness-mm", "--overcut-mm", "--tool-diameter-mm",
                "--fixture", "--output-dir", "--machine-snapshot", "--nested-tab-plan",
                "--timeout", "1.9 mm", "0.2 mm", "1.6 mm", "100 x 100 mm",
                "75 x 75 mm", "explicit flags override", "python3 tools/cnc_job.py prepare"]),
            (["air", "--help"], ["--fixture", "--console", "--captured-on", "reference frame"]),
            (["cut", "--help"], ["--fixture", "--console", "--captured-on", "reference frame"]),
            (["snapshot", "--help"], ["--console", "--captured-on", "no overwrite"]),
        ):
            with self.subTest(args=args), patch("review_job.run_review") as run, \
                    patch("cnc_job.capture") as capture, contextlib.redirect_stdout(io.StringIO()) as out:
                with self.assertRaises(SystemExit) as exit:
                    main(args)
                self.assertEqual(exit.exception.code, 0)
                for item in expected:
                    self.assertIn(item, " ".join(out.getvalue().split()))
                run.assert_not_called()
                capture.assert_not_called()

    def test_bad_arguments_rejected_before_reading_or_writing(self):
        common = ["input.dxf", "--output-dir", "out", "--fixture", "fixture"]
        for args, expected in (
            ([], "{prepare,air,cut,snapshot}"),
            (["unknown"], "invalid choice"),
            (["prepare", "input.dxf"], "--output-dir"),
            (["prepare", *common, "--overcut-mm"], "expected one argument"),
            (["prepare", *common, "--stock", "100"], "expected 2 arguments"),
            (["prepare", *common, "--tool-diameter-mm", "oops"], "invalid float value"),
            (["prepare", *common, "--wrong-option"], "unrecognized arguments"),
            (["air", "job"], "--fixture"),
            (["cut", "job"], "--fixture"),
            (["snapshot"], "JSON"),
        ):
            with self.subTest(args=args), patch("review_job.run_review") as run, \
                    patch("cnc_job.capture") as capture, contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as exit:
                    main(args)
                self.assertEqual(exit.exception.code, 2)
                self.assertIn(expected, err.getvalue())
                run.assert_not_called()
                capture.assert_not_called()

    def test_prepare_and_standalone_share_arguments_and_profile_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)/"profile.json"
            profile.write_text(json.dumps(dict(schema_version=1, stock_thickness_mm="2.0",
                                               overcut_mm="0.1", tool_diameter_mm=2.0)))
            args = ["input.dxf", "--profile", str(profile), "--overcut-mm", "0.2",
                    "--output-dir", "out", "--fixture", "fixture", "--stock", "90", "80",
                    "--envelope", "70", "60", "--center", "--fit", "--timeout", "42",
                    "--machine-snapshot", "machine.json", "--nested-tab-plan", "plan.json"]
            with patch("review_job.run_review", return_value={"status":"static_screen_passed", "warning":"review only"}) as run, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["prepare", *args]), 0)
                first = run.call_args
                self.assertEqual(review_job.main(args), 0)
                self.assertEqual(first, run.call_args)
                self.assertEqual(first.args, (Path("input.dxf"), Path("out")))
                self.assertEqual(first.kwargs, dict(fixture_path=Path("fixture"),
                    snapshot_path=Path("machine.json"), stock=[90,80], envelope=[70,60],
                    center=True, fit=True, timeout=42, nested_tab_plan=Path("plan.json"),
                    profile=ReviewProfile("2.0", "0.2", 2.0)))

    def test_prepare_default_arguments_unchanged(self):
        with patch("review_job.run_review", return_value={"status":"static_screen_passed", "warning":"review only"}) as run, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["prepare", "input.dxf", "--output-dir", "out", "--fixture", "fixture"]), 0)
            self.assertEqual(run.call_args.kwargs, dict(fixture_path=Path("fixture"),
                snapshot_path=None, stock=(100,100), envelope=(75,75), center=False, fit=False,
                profile=ReviewProfile(), timeout=60, nested_tab_plan=None))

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
            report=json.loads((job/"evidence/cut_preflight.json").read_text())
            self.assertFalse(report["machining_approved"])
            self.assertTrue(report["cut_screen"]["passed"])
            self.assertEqual(report["air_offset_mm"],3.1)
