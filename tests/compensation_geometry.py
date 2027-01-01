"""Independent, restricted contour geometry checks for the experiment.

The fixture screen is separate. This module does not infer machinability
or support arbitrary G-code/DXF. Only known line/circular arc contours.
"""
from dataclasses import dataclass
import math

from test_decorative_examples import (
    bounds, edges, inside, point_segment, sample, segments, val,
)
from validate_gcode import parse_line

TOL = 0.04  # mm: intentionally tighter than finished-part tolerance
RADIUS = 0.8
DEPTHS = (-0.5, -1.0, -1.5, -2.0)


@dataclass
class Contour:
    layer: str
    box: tuple
    polygon: list


@dataclass
class Loop:
    points: list
    depths: list

    @property
    def box(self):
        xs, ys = zip(*self.points)
        return min(xs), min(ys), max(xs), max(ys)


def reference(entities):
    """Each actual CAD contour is its own independent reference."""
    return [Contour(layer, bounds(segs), sample(segs))
            for layer, segs in map(segments, (e for e in entities
                                             if val(e, 8) in ("INSIDE", "OUTSIDE")))]


def interpolate(a, b, step=0.5):
    n = max(1, math.ceil(math.dist(a, b) / step))
    return [(a[0] + (b[0]-a[0])*k/n, a[1] + (b[1]-a[1])*k/n)
            for k in range(1, n+1)]


def motion_points(a, b, mode, i, j):
    if mode == 1:
        return interpolate(a, b)
    cx, cy = a[0]+i, a[1]+j
    r = math.hypot(i, j)
    start = math.atan2(a[1]-cy, a[0]-cx)
    end = math.atan2(b[1]-cy, b[0]-cx)
    sweep = ((start-end) if mode == 2 else (end-start)) % math.tau
    if math.dist(a, b) < 1e-7:
        sweep = math.tau
    n = max(1, math.ceil(r*sweep/0.5),
            math.ceil(sweep/(2*math.acos(max(-1, 1-0.005/r)))))
    d = -1 if mode == 2 else 1
    return [(cx+r*math.cos(start+d*sweep*k/n),
             cy+r*math.sin(start+d*sweep*k/n))
            for k in range(1,n)] + [b]


def cutting_contours(code):
    """Read a previously validator-accepted export as spindle groups/closed loops.

    Do not trust NC SHAPE or LAYER comments to identify inside/outside.
    Identify actual loop closure and group boundaries; reject extra/open paths.
    """
    contours = []
    group = None
    loop = None
    mode = None
    x = y = z = None
    for raw in code.splitlines():
        words, _ = parse_line(raw)
        w = {k:v for k,v in words if k not in "GM"}
        for k,v in words:
            if k == "G" and v in (0,1,2,3):
                mode = v
            elif k == "M" and v == 3:
                if group is not None:
                    raise ValueError("Repeated spindle start within contour")
                group = []
            elif k == "M" and v == 5 and group is not None:
                if loop is not None or not group:
                    raise ValueError("Empty or open cutting contour")
                contours.append(group)
                group = None
        nx, ny, nz = w.get("X",x), w.get("Y",y), w.get("Z",z)
        if (mode in (1,2,3) and any(k in w for k in "XYIJ")
                and z is not None and nz is not None and min(z,nz) < 0):
            if group is None or None in (x,y,nx,ny) or z != nz:
                raise ValueError("Unexpected cutting motion outside planar contour")
            a,b = (x,y),(nx,ny)
            if mode == 1 and a == b:
                x,y,z=nx,ny,nz
                continue
            if loop is None:
                loop = Loop([a], [])
            loop.points.extend(motion_points(a,b,mode,w.get("I",0),w.get("J",0)))
            loop.depths.append(z)
            if math.dist(loop.points[0], b) <= 0.005:
                group.append(loop)
                loop = None
        x,y,z = nx,ny,nz
    if group is not None or loop is not None:
        raise ValueError("Unclosed spindle group at end of export")
    return contours


def target_box(ref, offset):
    x0,y0,x1,y1=ref.box
    d=offset if ref.layer == "OUTSIDE" else -offset
    return x0-d,y0-d,x1+d,y1+d


def nearest_distance(p, es):
    return min(point_segment(p,a,b) for a,b in es)


def compare_loop(loop, ref, offset):
    """Signed distance, extent and independent reverse coverage on sampled paths."""
    es = list(edges(ref.polygon))
    expected = offset if ref.layer == "OUTSIDE" else -offset
    max_error = 0.0
    for p in loop.points:
        d = nearest_distance(p, es)
        d = -d if inside(p, ref.polygon) else d
        max_error = max(max_error, abs(d-expected))
    box_error = max(abs(x-y) for x,y in zip(loop.box,target_box(ref,offset)))
    # For smooth contours and the convex exterior square used here, an
    # ideal offset stays within the cutter radius of all source points.
    path_edges = list(zip(loop.points, loop.points[1:]))
    reverse = max(nearest_distance(p, path_edges)
                  for a,b in es for p in [a]+interpolate(a,b,1.0))
    return max_error,box_error,reverse


def evaluate(code, refs, offset, *, expected_depths=DEPTHS):
    """Identify contour correspondence, then evaluate every pass, not global bounds."""
    groups = cutting_contours(code)
    issues = []
    if len(groups) != len(refs):
        issues.append(f"Contour count {len(groups)} != {len(refs)}")
    remaining = set(range(len(refs)))
    rows = []
    outside_seen = False
    order_ok = True
    for loops in groups:
        if not remaining:
            break
        # Match nearest nominal box (offset shifts a side by at most 0.8).
        index = min(remaining, key=lambda j: sum(abs(a-b) for a,b in
                    zip(loops[0].box, refs[j].box)))
        remaining.remove(index)
        ref = refs[index]
        if ref.layer == "INSIDE" and outside_seen:
            order_ok = False
        outside_seen |= ref.layer == "OUTSIDE"
        depths = [min(loop.depths) for loop in loops]
        errors = [compare_loop(loop,ref,offset) for loop in loops]
        signed, box, coverage = map(max, zip(*errors))
        ok = (len(depths) == len(expected_depths)
              and all(abs(a-b)<1e-6 for a,b in zip(depths,expected_depths))
              and signed <= TOL and box <= TOL and coverage <= offset+TOL)
        if not ok:
            issues.append(f"Contour {index+1} ({ref.layer}) geometry/depth differs")
        rows.append({"cad_contour":index+1,"layer":ref.layer,
                     "observed_box_mm":[round(v,4) for v in loops[0].box],
                     "expected_box_mm":[round(v,4) for v in target_box(ref,offset)],
                     "pass_depths_mm":depths,
                     "max_signed_offset_error_mm":round(signed,4),
                     "max_box_error_mm":round(box,4),
                     "max_reverse_coverage_mm":round(coverage,4),
                     "geometry_pass":ok})
    if remaining:
        issues.append(f"Missing CAD contours: {sorted(i+1 for i in remaining)}")
    return {"geometry_pass":not issues, "issues":issues,
            "inside_before_outside":order_ok if len(groups)==len(refs) else None,
            "contours":rows}
