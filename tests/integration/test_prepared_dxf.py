"""Native DXF2GCODE reads the new preparer's output; compare independent CAD."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"tests")]
from run_compensation_experiment import findings
from batch_dxf2gcode import export_review, ReviewProfile
from fixture_geometry import load_fixture
from prepare_dxf import main
from test_decorative_examples import EXPECTED
from validate_gcode import Limits


class PreparedNative(unittest.TestCase):
    def test_all_original_examples(self):
        limits=Limits(fixture=load_fixture(ROOT/"config/fixtures/job-measured-height-aware.json"))
        for name in EXPECTED:
            with self.subTest(design=name),tempfile.TemporaryDirectory() as tmp:
                original=ROOT/"designs/examples"/(name+".dxf")
                prepared=Path(tmp)/"prepared.dxf"
                nc=Path(tmp)/"review.nc"
                self.assertEqual(main([str(original),"--center","--output",str(prepared)]),0)
                export_review(prepared,nc,automatic_compensation=True,review_profile=ReviewProfile("1.9","0.1",1.6))
                report=findings(nc.read_text(),original,None,True,limits)
                print("PREPARED_RESULT",name,report,flush=True)
                self.assertTrue(report["screen_pass"],report)
                self.assertTrue(report["geometry_pass"],report)
                self.assertTrue(report["inside_before_outside"],report)
