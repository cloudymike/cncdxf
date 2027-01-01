"""Actual owner-pasted compensated heart coordinates (not a runnable NC file)."""
import math
from pathlib import Path
import unittest
from validate_gcode import validate, Limits
from fixture_geometry import load_fixture

ROOT=Path(__file__).resolve().parents[1]
# First pass transcribed from 2026-12-30 DXF2GCODE export; printed precision.
PROFILE="""G2 X20.771 Y43.191 I2.839 J2.738
G1 X12.116 Y60.500
G2 X11.874 Y63.424 I3.528 J1.764
G1 X15.376 Y74.805
G2 X16.901 Y76.888 I3.770 J-1.160
G1 X28.533 Y84.941
G2 X31.552 Y85.566 I2.245 J-3.243
G1 X39.546 Y83.967
G2 X41.928 Y82.466 I-.774 J-3.868
G1 X48.125 Y74.203
G3 X51.875 Y74.203 I1.875 J1.407
G1 X58.072 Y82.466
G2 X60.454 Y83.967 I3.155 J-2.367
G1 X68.448 Y85.566
G2 X71.467 Y84.941 I.774 J-3.868
G1 X83.099 Y76.888
G2 X84.624 Y74.805 I-2.245 J-3.243
G1 X88.126 Y63.424
G2 X87.884 Y60.500 I-3.770 J-1.160
G1 X79.229 Y43.191
G2 X78.541 Y42.218 I-3.528 J1.764
G1 X52.839 Y15.564
G2 X47.161 Y15.564 I-2.839 J2.738
G1 X21.459 Y42.218"""
HEAD="G21 G90 G17 G40 G54 G94 M5\nG0 Z12\n(Tool 1)\nS10000\nG0 X21.459 Y42.218\nM3\nG4 P2\nG0 Z1\n"
TAIL="G1 Z1 F40\nG0 Z12\nM5\nG0 X0 Y0\nM5 M2\n"
HEART=HEAD+''.join(f'G1 Z{z} F40\nF250\n'+PROFILE+'\n' for z in (-.5,-1,-1.5,-2))+TAIL


class GeometryTests(unittest.TestCase):
    def test_actual_heart_arc_extrema_and_return(self):
        lim=Limits(fixture=load_fixture(ROOT/'config/fixtures/job-measured-height-aware.json'))
        r=validate(HEART,lim,outer_profile_tool_diameter_mm=1.6)
        self.assertTrue(r.passed,r.errors)
        self.assertEqual((r.moves,r.arc_moves),(106,48))
        g=r.cutting_geometry
        self.assertEqual(r.bounds[:2],[0,0])
        for actual,want in zip(g['tool_center_xy_bounds_mm'],[11.69957,14.35782,88.30043,85.64268]):
            self.assertAlmostEqual(actual,want,places=3)
        for actual,want in zip(g['center_xy_mm'],[50,50]):
            self.assertAlmostEqual(actual,want,places=3)
        for actual,want in zip(g['estimated_single_outside_part_width_height_mm'],[75,69.684]):
            self.assertAlmostEqual(actual,want,places=2)
        self.assertGreater(g['center_path_margins_to_configured_rectangle_mm']['bottom'],14.3)

    def test_default_does_not_guess_finished_part(self):
        r=validate(HEART)
        self.assertTrue(r.passed,r.errors)
        self.assertNotIn('estimated_single_outside_part_xy_bounds_mm',r.cutting_geometry)

    def test_air_and_plunge_only_no_geometry(self):
        src=HEAD.replace('M3','M5').replace('S10000','S0').replace('Z12','Z15').replace('Z1\n','Z4\n')
        src+='G1 Z1 F40\nG1 X40 Y40 F250\nG0 Z15\nM5 M2\n'
        r=validate(src,Limits(min_z=-2.0),air_offset=3)
        self.assertTrue(r.passed,r.errors)
        self.assertIsNone(r.cutting_geometry)
        r=validate(HEAD+'G1 Z-1 F40\n'+TAIL)
        self.assertTrue(r.passed,r.errors)
        self.assertIsNone(r.cutting_geometry)

    def test_full_circle_and_clearance_feed_excluded(self):
        src=HEAD+'G1 X40 Y40 F250\nG1 Z-1 F40\nG2 X40 Y40 I5 J0 F250\n'+TAIL
        r=validate(src)
        self.assertTrue(r.passed,r.errors)
        self.assertEqual(r.cutting_xy_bounds,[40,35,50,45])

    def test_failure_no_complete_geometry_and_invalid_estimates(self):
        bad=HEART.replace('M5 M2','M5')
        self.assertIsNone(validate(bad).cutting_geometry)
        for diameter in (0,-1,math.inf,math.nan):
            with self.assertRaises(ValueError): validate(HEART,outer_profile_tool_diameter_mm=diameter)
        with self.assertRaises(ValueError):
            validate(HEART, Limits(fixture=load_fixture(ROOT/'config/fixtures/job-measured-height-aware.json')),
                     outer_profile_tool_diameter_mm=3)
