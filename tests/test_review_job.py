"""End-to-end orchestration tests with mocked offline CAM only."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from batch_dxf2gcode import ReviewProfile, isolated_profile
from prepare_dxf import Contour, render
from review_job import digest, main, run_review


CUT = """G21 G90 G17 G40 G54 G94 M5
G0 Z12
(Tool 1 - verify installed bit)
S10000
G0 X60.8 Y50
M3
G4 P2
G0 Z1
G1 Z-2.1 F40
G2 X39.2 Y50 I-10.8 J0 F250
G2 X60.8 Y50 I10.8 J0
G0 Z12
M5
G0 X0 Y0
M5 M2
"""


class ReviewJobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.src=self.root/"input.dxf"
        self.src.write_text(render([Contour("0","CIRCLE",(50,50,10))]))
        self.fixture=self.root/"fixture-input.json"
        self.fixture.write_bytes((ROOT/"config/fixtures/job-measured-height-aware.json").read_bytes())
        self.output=self.root/"review"

    def run_job(self, **kwargs):
        return run_review(self.src,self.output,fixture_path=self.fixture,**kwargs)

    @staticmethod
    def cam(source,destination,**kwargs):
        assert source.is_file()
        assert kwargs["automatic_compensation"] is True
        destination.write_text(CUT)
        return "mock CAM"

    def test_publish_review_and_hashes(self):
        original=self.src.read_bytes()
        with patch("review_job.export_review",side_effect=self.cam) as mock:
            report=self.run_job()
            self.assertEqual(report["status"],"static_screen_passed")
            self.assertFalse(report["machining_approved"])
            self.assertEqual(report["checks"]["retention"],"not_screened")
            self.assertEqual(report["checks"]["machine_travel"],"not_screened")
            self.assertEqual(report["source"]["sha256"],digest(self.src))
            self.assertEqual(self.src.read_bytes(),original)
            self.assertIn("DO NOT MACHINE",(self.output/"review_milling.nc").read_text())
            saved=json.loads((self.output/"evidence/review.json").read_text())
            for name,item in saved["artifacts"].items():
                self.assertEqual(item["sha256"],digest(self.output/name))
            self.assertEqual(set(p.name for p in self.output.iterdir()),
                {"prepared_review.dxf","review_milling.nc","fixture.json","source.dxf","evidence"})
            with self.assertRaises(FileExistsError):
                self.run_job()
            mock.assert_called_once()

    def test_failures_do_not_publish(self):
        for code in (CUT.replace("G2 X39.2","G81 X39.2"),
                     CUT.replace("Z-2","Z-1"),
                     CUT.replace("X60.8","X62.8").replace("X39.2","X37.2").replace("10.8","12.8"),
                     "G21 G90 G17 G40 G54 G94 M5\nG0 Z12\nG0 X50 Y50\nM5 M2\n"):
            with self.subTest(code=code),patch("review_job.export_review",side_effect=
                    lambda src,dst,**kwargs: dst.write_text(code) and ""):
                report=self.run_job()
                self.assertEqual(report["status"],"rejected")
                self.assertFalse(report["validation"]["passed_static_screen"])
                self.assertFalse(self.output.exists())
        with patch("review_job.export_review",side_effect=RuntimeError("CAM failed")):
            with self.assertRaisesRegex(RuntimeError,"CAM failed"):
                self.run_job()
        self.assertFalse(self.output.exists())

    def test_input_gate_before_cam(self):
        with patch("review_job.export_review") as cam:
            with self.assertRaisesRegex(ValueError,"diameter differs"):
                self.run_job(profile=ReviewProfile(tool_diameter_mm=2.0))
            with self.assertRaisesRegex(ValueError,"stock/backing"):
                self.run_job(profile=ReviewProfile("3.7","0.1",1.6))
            self.src.write_text(render([Contour("0","CIRCLE",(200,200,10))]))
            with self.assertRaisesRegex(ValueError,"outside centered"):
                self.run_job()
            cam.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_snapshot_copied_and_screened(self):
        snapshot=ROOT/"config/grbl/heart_test01_aircut_start_2026-12-30.json"
        with patch("review_job.export_review",side_effect=self.cam):
            report=self.run_job(snapshot_path=snapshot)
        self.assertEqual(report["status"],"static_screen_passed")
        self.assertEqual(report["checks"]["machine_travel"],"supplied_snapshot_only")
        self.assertTrue(report["validation"]["machine_screen"]["passed"])
        self.assertEqual((self.output/"evidence/machine_snapshot.json").read_bytes(),snapshot.read_bytes())

    def test_profile_configuration_isolated(self):
        profile=ReviewProfile("2.2","0.1",2.0)
        env=isolated_profile(self.root/"profile",automatic_compensation=True,review_profile=profile)
        text=(Path(env["XDG_CONFIG_HOME"])/"dxf2gcode/config/config.cfg").read_text()
        self.assertIn("axis3_mill_depth = -2.3",text)
        self.assertIn("[[1]]\n        diameter = 2.0",text)
        self.assertIn("[[16]]\n        diameter = 1.6",text)
        self.assertIn("automatic_cutter_compensation = True",text)
        with self.assertRaises(ValueError):
            ReviewProfile(tool_diameter_mm=4.0)

    def test_cli_json_and_exit(self):
        args=[str(self.src),"--output-dir",str(self.output),"--fixture",str(self.fixture)]
        with patch("review_job.export_review",side_effect=self.cam),contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),0)
            self.assertEqual(json.loads(out.getvalue())["status"],"static_screen_passed")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),1)
