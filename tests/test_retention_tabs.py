"""Check the dedicated ASCII DXF design, not the output of the CAM GUI."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fixture_geometry import load_fixture
from validate_gcode import Limits, validate

DRAWING = ROOT / "designs/calibration/cubiko_square_20mm_tabs.dxf"
BREAK_LAYER = "BREAKS! Md!-1.4 FeedZ!40 FeedXY!250"


def groups():
    lines = DRAWING.read_text().splitlines()
    assert len(lines) % 2 == 0
    return [(int(lines[i]), lines[i + 1].strip()) for i in range(0, len(lines), 2)]


def records(pairs, section):
    """Read group records from the known ASCII fixture (not a general DXF parser)."""
    start = pairs.index((2, section)) + 1
    end = pairs.index((0, "ENDSEC"), start)
    current = []
    for pair in pairs[start:end]:
        if pair[0] == 0 and current:
            yield current
            current = []
        current.append(pair)
    if current:
        yield current


def by_code(record, code):
    return [v for k, v in record if k == code]


def rectangle(record):
    xs = [float(v) for v in by_code(record, 10)]
    ys = [float(v) for v in by_code(record, 20)]
    return min(xs), min(ys), max(xs), max(ys)


class RetentionTabTests(unittest.TestCase):
    def test_dxf_units_layers_and_closed_rectangles(self):
        pairs = groups()
        i = pairs.index((9, "$INSUNITS"))
        self.assertEqual(pairs[i + 1], (70, "4"))  # millimeters
        layers = [by_code(r, 2)[0] for r in records(pairs, "TABLES")
                  if r[0] == (0, "LAYER")]
        self.assertIn(BREAK_LAYER, layers)
        self.assertIn("OUTSIDE", layers)
        self.assertTrue(all(not any(c in name for c in '<>/\\":;?*|=') for name in layers))
        shapes = list(records(pairs, "ENTITIES"))
        self.assertEqual(len(shapes), 5)
        for r in shapes:
            self.assertEqual(r[0], (0, "LWPOLYLINE"))
            self.assertEqual(by_code(r, 90), ["4"])
            self.assertTrue(int(by_code(r, 70)[0]) & 1)
            self.assertTrue(all(float(v) == 0 for v in by_code(r, 42)))
            x0,y0,x1,y1 = rectangle(r)
            self.assertEqual(set(zip(map(float,by_code(r,10)),map(float,by_code(r,20)))),
                             {(x0,y0),(x0,y1),(x1,y0),(x1,y1)})
        cutting = [rectangle(r) for r in shapes if by_code(r,8)==["OUTSIDE"]]
        self.assertEqual(cutting, [(40,40,60,60)])
        self.assertEqual(len([r for r in shapes if by_code(r,8)==[BREAK_LAYER]]), 4)

    def test_tab_regions_cross_nominal_and_offset_sides(self):
        rects = [rectangle(r) for r in records(groups(), "ENTITIES")
                 if by_code(r,8)==[BREAK_LAYER]]
        expected = [(47.7,37,52.3,43),(57,47.7,63,52.3),
                    (47.7,57,52.3,63),(37,47.7,43,52.3)]
        self.assertCountEqual(rects, expected)
        for offset in (0, 0.8):
            lo, hi = 40-offset, 60+offset
            for horizontal, coord in ((True,lo),(True,hi),(False,lo),(False,hi)):
                hits=[]
                for x0,y0,x1,y1 in rects:
                    if horizontal and y0<coord<y1 and lo<x0<x1<hi:
                        hits.append(x1-x0)
                    if not horizontal and x0<coord<x1 and lo<y0<y1<hi:
                        hits.append(y1-y0)
                self.assertEqual(len(hits),1)
                self.assertAlmostEqual(hits[0],4.6)
        self.assertAlmostEqual(4.6-1.6,3.0)  # ideal geometric estimate
        self.assertAlmostEqual(1.9-1.4,0.5)

    def test_installed_layer_parameter_dialect(self):
        # Match the identifier/value regex observed in the owner's installed source.
        self.assertTrue(BREAK_LAYER.startswith("BREAKS!"))
        pairs = re.findall(r"([a-zA-Z]+ *! *[\-\.0-9]+)", BREAK_LAYER)
        self.assertEqual(dict((k.strip(),float(v)) for k,v in
                              (p.split("!") for p in pairs)),
                         {"Md":-1.4,"FeedZ":40,"FeedXY":250})

    def test_synthetic_tabbed_square_fixture_screen(self):
        # Hypothetical straight-side paths, NOT a CAM export or machining file.
        blocks = ["G21 G90 G17 G40 G54 G94 M5","G0 Z12",
                  "G0 X39.2 Y39.2","S10000 M3","G4 P2","G0 Z1"]
        sides = [
            ("X47.7 Y39.2","X52.3 Y39.2","X60.8 Y39.2"),
            ("X60.8 Y47.7","X60.8 Y52.3","X60.8 Y60.8"),
            ("X52.3 Y60.8","X47.7 Y60.8","X39.2 Y60.8"),
            ("X39.2 Y52.3","X39.2 Y47.7","X39.2 Y39.2"),
        ]
        for depth in (-0.5,-1.0,-1.5,-2.0):
            blocks.append(f"G1 Z{depth} F40")
            for start,end,corner in sides:
                blocks.append(f"G1 {start} F250")
                if depth < -1.4:
                    blocks.extend(["G1 Z-1.4 F40",f"G1 {end} F250",f"G1 Z{depth} F40"])
                else:
                    blocks.append(f"G1 {end} F250")
                blocks.append(f"G1 {corner} F250")
        blocks.extend(["G0 Z12","M5","G0 X0 Y0","M2"])
        self.assertEqual(blocks.count("G1 Z-1.4 F40"),8)
        for name in ("job-measured.json","job-measured-height-aware.json"):
            with self.subTest(fixture=name):
                report = validate("\n".join(blocks), Limits(fixture=load_fixture(
                    ROOT / "config/fixtures" / name)))
                self.assertTrue(report.passed,report.errors)
                self.assertEqual(report.bounds,[0,0,-2,60.8,60.8,12])


if __name__ == "__main__":
    unittest.main()
