"""Restricted preparation CLI and geometry, no live config or external artwork."""
import contextlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from prepare_dxf import Contour, classify, main, prepare, read_contours, render
from test_decorative_examples import ROOT, EXPECTED


class Preparation(unittest.TestCase):
    def test_original_examples(self):
        for name,(width,height,holes) in EXPECTED.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                original=ROOT/(name+".dxf")
                data=original.read_bytes()
                path=Path(tmp)/"prepared.dxf"
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main([str(original),"--output",str(path)]),0)
                report=json.loads(out.getvalue())
                self.assertEqual(report["after"]["holes"],holes)
                self.assertAlmostEqual(report["after"]["size_mm"][0],width,places=2)
                self.assertAlmostEqual(report["after"]["size_mm"][1],height,places=2)
                self.assertEqual(report["scale"],1)
                self.assertTrue(report["after"]["fits_centered_envelope"])
                self.assertEqual(original.read_bytes(),data)
                neutral=read_contours(path)
                depths,_=classify(neutral)
                self.assertEqual(depths,[1]*holes+[0])
                self.assertTrue(all(c.layer=="0" for c in neutral))
                original_contours=read_contours(original)
                self.assertEqual([(c.kind,c.data) for c in neutral],
                    [(c.kind,c.data) for c in original_contours[1:]+original_contours[:1]])

    def test_report_center_and_shrink_independent(self):
        c=Contour("0","CIRCLE",(100,200,50))
        _,r=prepare([c])
        self.assertFalse(r["after"]["fits_stock"])
        self.assertFalse(r["after"]["fits_centered_envelope"])
        prepared,r=prepare([c],stock=(120,80),envelope=(80,60),center=True,fit=True)
        self.assertEqual(r["scale"],0.6)
        self.assertEqual(prepared[0].data,(60,40,30))
        self.assertTrue(r["after"]["fits_centered_envelope"])
        _,r=prepare([c],fit=True)
        self.assertEqual(r["after"]["center_mm"],[100,200])
        _,r=prepare([Contour("0","CIRCLE",(50,50,5))],fit=True,center=True)
        self.assertEqual(r["scale"],1)

    def test_bulge_scaling_and_exact_arc_extrema(self):
        c=Contour("0","LWPOLYLINE",((0,0,1),(20,0,0),(20,20,0),(0,20,0)))
        out,r=prepare([c],stock=(100,100),envelope=(15,15),center=True,fit=True)
        self.assertEqual(r["scale"],0.5)
        self.assertAlmostEqual(r["after"]["size_mm"][1],15)
        self.assertEqual(out[0].data[0][2],1)

    def test_fail_closed(self):
        outer=Contour("0","CIRCLE",(50,50,30))
        for other in (Contour("0","CIRCLE",(77,50,3)), # touch
                      Contour("0","CIRCLE",(80,50,3)), # intersect
                      Contour("0","CIRCLE",(95,95,3)), # independent exterior
                      Contour("OUTSIDE","CIRCLE",(50,50,3))):
            with self.subTest(other=other),self.assertRaises(ValueError):
                classify([outer,other])
        with self.assertRaises(ValueError):
            classify([outer,Contour("0","CIRCLE",(50,50,10)),Contour("0","CIRCLE",(50,50,3))])
        with self.assertRaises(ValueError):
            prepare([outer],stock=(float("nan"),100))
        with self.assertRaises(ValueError):
            prepare([outer],envelope=(101,75))

    def test_bad_input_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"input.dxf"
            dst=Path(tmp)/"output.dxf"
            good=render([Contour("0","CIRCLE",(50,50,10))])
            src.write_text(good)
            dst.write_text("existing")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(src),"--output",str(dst)]),1)
                self.assertEqual(main([str(src),"--output",str(src)]),1)
            self.assertEqual(dst.read_text(),"existing")
            self.assertEqual(src.read_text(),good)
            dst.unlink()
            for broken in (good.replace(" 70\n4\n"," 70\n1\n",1),
                           good.replace("CIRCLE","LINE"),
                           good.replace("  8\n0\n","  8\nBREAKS\n"),
                           good.replace(" 40\n10\n"," 40\nnan\n"),
                           good.replace(" 30\n0\n"," 30\n1\n"),
                           good.replace("  0\nEOF\n",""),
                           good.replace(" 10\n50\n"," 10\n50\n 10\n50\n")):
                src.write_text(broken)
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main([str(src),"--output",str(dst)]),1,broken)
                self.assertFalse(dst.exists())
            src.write_text(render([Contour("0","CIRCLE",(200,200,10))]))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(src),"--output",str(dst)]),1)
            self.assertFalse(dst.exists())
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([str(src),"--center","--fit"]),0)
            self.assertTrue(json.loads(out.getvalue())["after"]["fits_centered_envelope"])
            self.assertFalse(dst.exists())
