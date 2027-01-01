"""Offline geometry regression for original CAM input examples.

Standard library only. Deliberately restricted to these DXF entity
types; not a general-purpose DXF importer or machining validation.
"""
import math
import json
import unittest
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "designs" / "examples"
# width, height, count of inside contours
EXPECTED = {
    "01_heart": (75, 69.684, 0),
    "02_rounded_star": (75, 71.593, 0),
    "03_flower": (75, 66.378, 1),
    "04_butterfly": (75, 54.202, 4),
    "05_decorative_frame": (75, 75, 1),
    "06_ornament": (75, 75, 8),
    "07_lantern_window": (75, 75, 3),
}


def parse(path):
    raw = path.read_text(encoding="ascii").splitlines()
    assert len(raw) % 2 == 0
    tags = [(int(raw[i]), raw[i + 1].strip()) for i in range(0, len(raw), 2)]
    sections = {}
    for i, tag in enumerate(tags):
        if tag == (0, "SECTION"):
            name = tags[i + 1][1]
            end = tags.index((0, "ENDSEC"), i)
            sections[name] = tags[i + 2:end]
    header = sections["HEADER"]
    assert header[header.index((9, "$ACADVER")) + 1] == (1, "AC1015")
    assert header[header.index((9, "$INSUNITS")) + 1] == (70, "4")
    assert header[header.index((9, "$MEASUREMENT")) + 1] == (70, "1")
    entities = []
    for code, value in sections["ENTITIES"]:
        if code == 0:
            entities.append([(code, value)])
        else:
            entities[-1].append((code, value))
    return entities


def val(tags, code, default=None):
    return next((v for c, v in tags if c == code), default)


def segments(entity):
    kind, layer = entity[0][1], val(entity, 8)
    assert layer in ("INSIDE", "OUTSIDE")
    if kind == "CIRCLE":
        x, y, r = [float(val(entity, c)) for c in (10, 20, 40)]
        assert float(val(entity, 30, "0")) == 0 and r >= 2
        return layer, [(x, y, r, 0, 2 * math.pi)]
    assert kind == "LWPOLYLINE" and int(val(entity, 70)) & 1
    assert float(val(entity, 38, "0")) == 0
    vertices = []
    for c, v in entity:
        if c == 10:
            vertices.append([float(v), None, 0.0])
        elif c in (20, 42):
            vertices[-1][1 if c == 20 else 2] = float(v)
        elif c in (40, 41, 43):
            assert float(v) == 0  # no hidden stroke width
    assert len(vertices) == int(val(entity, 90))
    segs = []
    for (ax, ay, bulge), (bx, by, _) in zip(vertices, vertices[1:] + vertices[:1]):
        chord = math.hypot(bx-ax, by-ay)
        assert chord > 0.001
        if not bulge:
            segs.append((ax, ay, bx, by))
            continue
        theta = 4 * math.atan(bulge)
        r = chord * (1 + bulge * bulge) / (4 * abs(bulge))
        assert r >= 2 - 1e-8  # deliberate rounded turns in these designs
        offset = chord * (1 - bulge * bulge) / (4 * bulge)
        cx = (ax + bx) / 2 - (by - ay) * offset / chord
        cy = (ay + by) / 2 + (bx - ax) * offset / chord
        segs.append((cx, cy, r, math.atan2(ay - cy, ax - cx), theta))
    return layer, segs


def sample(segs):
    """Polygon approximation with <= 0.01 mm arc sagitta."""
    pts = []
    for seg in segs:
        if len(seg) == 4:
            pts.append(seg[:2])
        else:
            x, y, r, start, sweep = seg
            step = 2 * math.acos(1 - 0.01 / r)
            n = max(1, math.ceil(abs(sweep) / step))
            for i in range(n):
                a = start + sweep * i / n
                pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return pts


def bounds(segs):
    pts = []
    for seg in segs:
        if len(seg) == 4:
            pts.extend((seg[:2], seg[2:]))
        else:
            x, y, r, start, sweep = seg
            angles = [start, start+sweep]
            for a in (0, math.pi/2, math.pi, 3*math.pi/2):
                if (a-start if sweep > 0 else start-a) % (2*math.pi) <= abs(sweep)+1e-10:
                    angles.append(a)
            pts.extend((x+r*math.cos(a), y+r*math.sin(a)) for a in angles)
    xs, ys = zip(*pts)
    return min(xs), min(ys), max(xs), max(ys)


def edges(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def intersects(a, b, c, d):
    # Bounding box first; orientation includes collinear contact.
    eps = 1e-8
    for k in (0, 1):
        if max(a[k], b[k]) < min(c[k], d[k])-eps or max(c[k], d[k]) < min(a[k], b[k])-eps:
            return False
    return (cross(a,b,c)*cross(a,b,d) <= eps and
            cross(c,d,a)*cross(c,d,b) <= eps)


def simple(poly):
    es = edges(poly)
    return all(not intersects(*a,*b) for i,a in enumerate(es)
               for j,b in enumerate(es[i+1:],i+1)
               if j != i+1 and not (i == 0 and j == len(es)-1))


def inside(p, poly):
    x,y=p
    return sum((a[1] > y) != (b[1] > y) and
               x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a,b in edges(poly)) % 2 == 1


def point_segment(p, a, b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


def separation(p, q):
    distance = math.inf
    for a,b in edges(p):
        for c,d in edges(q):
            if intersects(a,b,c,d):
                return 0
            distance = min(distance, point_segment(a,c,d), point_segment(b,c,d),
                           point_segment(c,a,b), point_segment(d,a,b))
    return distance


class DecorativeExamples(unittest.TestCase):
    def test_expected_files(self):
        self.assertEqual({p.stem for p in ROOT.glob("*.dxf")}, set(EXPECTED))

    def test_closed_centered_contours_with_expected_dimensions(self):
        for name,(w,h,count) in EXPECTED.items():
            with self.subTest(name=name):
                paths = [segments(e) for e in parse(ROOT / (name+".dxf"))]
                outer = [s for layer,s in paths if layer=="OUTSIDE"]
                self.assertEqual(len(outer),1)
                self.assertEqual(len(paths)-1,count)
                x0,y0,x1,y1=bounds(outer[0])
                self.assertAlmostEqual(x1-x0,w,places=2)
                self.assertAlmostEqual(y1-y0,h,places=2)
                self.assertAlmostEqual((x0+x1)/2,50,places=3)
                self.assertAlmostEqual((y0+y1)/2,50,places=3)
                self.assertGreaterEqual(min(x0,y0),12.5-0.001)
                self.assertLessEqual(max(x1,y1),87.5+0.001)
                for layer,s in paths:
                    self.assertTrue(simple(sample(s)), (name,layer))

    def test_nominal_envelope_against_reference_fixture_side_gap(self):
        """Geometric feasibility only, not a check of any exported NC."""
        fixture = json.loads((ROOT.parents[1] / "config/fixtures/job-measured-height-aware.json").read_text())
        radius = fixture["tool_diameter_mm"] / 2
        lower_radius = max(fixture["tool_diameter_mm"], fixture["tool_shank_diameter_mm"]) / 2
        allowance = 4.1  # illustrative conservative margin used in Test 02
        self.assertGreater(-2 + fixture["tool_stickout_mm"],
            max(c["height_above_spoilboard_mm"] for c in fixture["clamps"])
            - fixture["stock_top_above_spoilboard_mm"] + fixture["z_clearance_mm"])
        for name in EXPECTED:
            outer = next(s for layer,s in map(segments,parse(ROOT/(name+".dxf"))) if layer=="OUTSIDE")
            x0,_,x1,_=bounds(outer)
            for clamp in fixture["clamps"]:
                if clamp["xmax"] < 50:
                    gap=x0-radius-clamp["xmax"]
                else:
                    gap=clamp["xmin"]-(x1+radius)
                self.assertGreater(gap,lower_radius+allowance)

    def test_internal_openings_remain_separate_and_web_at_least_5_mm(self):
        for name in EXPECTED:
            with self.subTest(name=name):
                parts=[(layer,sample(s)) for layer,s in map(segments,parse(ROOT/(name+".dxf")))]
                outer=[p for layer,p in parts if layer=="OUTSIDE"][0]
                holes=[p for layer,p in parts if layer=="INSIDE"]
                for p in holes:
                    self.assertTrue(all(inside(v,outer) for v in p))
                    # Allow 0.02 mm for combined sampling error by requiring >5.02.
                    self.assertGreaterEqual(separation(p,outer),5.02)
                for p,q in combinations(holes,2):
                    self.assertFalse(inside(p[0],q) or inside(q[0],p))
                    self.assertGreaterEqual(separation(p,q),5.02)


if __name__ == "__main__":
    unittest.main()
