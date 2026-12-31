"""Proposal only: synthetic tabbed sequence based on reviewed untabbed coordinates."""
import copy
import json
import math
from pathlib import Path
import unittest
from test_decorative_examples import parse, val, segments, sample, inside, edges, intersects

from heart_retention import expected
from retention_tabs import load_plan, parse_plan
from validate_gcode import Limits, validate
from fixture_geometry import load_fixture

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'config/tabs/heart_75mm_three_tabs.json'
DRAW=ROOT/'designs/examples'


def synthetic(plan):
    lines=['G21 G90 G17 G40 G54 G94 M5','G0 Z12','(Tool 1)','S10000',
           'G0 X21.459 Y42.218','M3','G4 P2','G0 Z1']
    for mode,a,b,za,zb,ij,t in expected(plan):
        if a==b:
            lines.append(f'G1 Z{1 if zb is None else zb:g} F40')
        elif mode==1:
            lines.append(f'G1 X{b[0]:.3f} Y{b[1]:.3f} F250')
        else:
            lines.append(f'G{mode} X{b[0]:.3f} Y{b[1]:.3f} I{ij[0]:.3f} J{ij[1]:.3f} F250')
    return '\n'.join(lines+['G0 Z12','M5','G0 X0 Y0','M5 M2'])+'\n'


class HeartTests(unittest.TestCase):
    def setUp(self):
        self.plan=load_plan(PLAN)
        self.source=synthetic(self.plan)
        self.limits=Limits(fixture=load_fixture(ROOT/'config/fixtures/job-measured-height-aware.json'))

    def test_dxf_geometry_unchanged_and_breaks(self):
        original=parse(DRAW/'01_heart.dxf')
        revised=parse(DRAW/'revisions/01_heart_3tabs.dxf')
        self.assertEqual(len(revised),4)
        self.assertEqual(segments(original[0]),segments(revised[0]))
        contour=sample(segments(original[0])[1])
        for e,t in zip(revised[1:],self.plan.tabs):
            self.assertEqual(val(e,8),'BREAKS! Md!-1.4 FeedZ!40 FeedXY!250')
            self.assertEqual(val(e,90),'4')
            self.assertTrue(int(val(e,70))&1)
            points=list(zip([float(v) for c,v in e if c==10],
                            [float(v) for c,v in e if c==20]))
            self.assertAlmostEqual(math.dist(points[0],points[1]),t[3])
            self.assertAlmostEqual(math.dist(points[1],points[2]),6)
            idx,_,f,span=t
            _,a,b,_=self.plan.segments[idx]
            center=tuple(x+f*(y-x) for x,y in zip(a,b))
            self.assertTrue(inside(center,points))
            # Only two boundary crossings of the nominal closed outline.
            self.assertEqual(sum(intersects(*ab,*cd) for ab in edges(contour)
                                 for cd in edges(points)),2)
            # The compensated path must also intersect just this declared segment.
            hits=[i for i,(mode,a,b,_) in enumerate(self.plan.segments)
                  if mode==1 and any(intersects(a,b,*cd) for cd in edges(points))]
            self.assertEqual(hits,[idx])

    def test_full_sequence_and_dimensions(self):
        result=validate(self.source,self.limits,self.plan)
        self.assertTrue(result.passed,result.errors)
        self.assertEqual(result.arc_moves,48)
        self.assertEqual(result.tab_screen['verified_tab_traverses'],12)
        self.assertEqual(result.tab_screen['pass_count'],4)
        for t in result.tab_screen['tabs']:
            self.assertGreaterEqual(t['nominal_width_mm'],2)
            self.assertAlmostEqual(t['nominal_thickness_mm'],.5)

    def test_missing_deep_shifted_and_extra_moves_rejected(self):
        for src in (self.source.replace('G1 Z-1.4 F40','G1 Z-1.5 F40',1),
                    self.source.replace('G1 Z-1.4 F40\n','',1),
                    self.source.replace('G1 X12.116 Y60.500','G1 X12.216 Y60.500',1),
                    self.source.replace('G1 Z1 F40\nG0 Z12','G1 Z-2 F40\nG1 Z1 F40\nG0 Z12',1)):
            with self.subTest(source=src[:40]):
                self.assertFalse(validate(src,self.limits,self.plan).passed)

    def test_wrong_tab_plan_rejected(self):
        raw=json.loads(PLAN.read_text())
        for key,value in [('tool_diameter_mm',3),('tabs',raw['tabs'][:2]),('max_cut_z_mm',-1.5)]:
            changed=copy.deepcopy(raw); changed[key]=value
            with self.assertRaises(ValueError): parse_plan(changed)
