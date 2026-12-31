"""Restricted DXF preparation experiment; never a general DXF/CAM importer."""
import math
from itertools import combinations

from test_decorative_examples import bounds, inside, sample, segments, separation, simple, val

MIN_SEPARATION = 0.10  # exceeds combined arc sampling error; not machining clearance


def relayer(entity, layer):
    return [(k, layer if k == 8 else v) for k, v in entity]


def classify(entities):
    """Return index depths for exactly one exterior and zero or more holes.

    Cross-check polygon containment with rectangular containment, since older
    native auto compensation uses per-layer bounding boxes. Reject ambiguity
    rather than guess. Original role labels, if present, must agree.
    """
    if not entities:
        raise ValueError("No contours")
    polygons, boxes = [], []
    for entity in entities:
        if val(entity, 8) not in ("0", "INSIDE", "OUTSIDE"):
            raise ValueError("Unsupported layer (including tabs or machining overrides)")
        kind = entity[0][1]
        common = {0, 5, 8, 10, 20, 100, 330}
        allowed = common | ({"CIRCLE": {30, 40}, "LWPOLYLINE": {42, 70, 90}}.get(kind, set()))
        if kind not in ("CIRCLE", "LWPOLYLINE") or any(k not in allowed for k, _ in entity):
            raise ValueError("Unsupported entity or geometry tags")
        try:
            if any(not math.isfinite(float(v)) for k, v in entity if k in (10, 20, 30, 40, 42)):
                raise ValueError("Non-finite coordinate")
            _, path = segments(relayer(entity, "OUTSIDE"))
            poly, box = sample(path), bounds(path)
            if not simple(poly) or len(poly) < 3:
                raise ValueError("Non-simple contour")
        except (AssertionError, TypeError, IndexError, ArithmeticError) as exc:
            raise ValueError("Invalid contour") from exc
        polygons.append(poly)
        boxes.append(box)
    depth = [0] * len(entities)
    for i, j in combinations(range(len(entities)), 2):
        if separation(polygons[i], polygons[j]) <= MIN_SEPARATION:
            raise ValueError("Touching, crossing or closely spaced contours")
        for child, parent in ((i, j), (j, i)):
            contained = inside(polygons[child][0], polygons[parent])
            a, b = boxes[child], boxes[parent]
            bbox_contained = b[0] <= a[0] and b[1] <= a[1] and b[2] >= a[2] and b[3] >= a[3]
            if contained != bbox_contained:
                raise ValueError("Bounding-box containment disagrees with geometry")
            depth[child] += int(contained)
    if depth.count(0) != 1 or max(depth) > 1:
        raise ValueError("Requires exactly one exterior and direct holes; islands unsupported")
    for entity, d in zip(entities, depth):
        if val(entity, 8) not in ("0", "INSIDE" if d else "OUTSIDE"):
            raise ValueError("Original role label disagrees with geometric nesting")
    return depth


def prepare_entities(entities, *, inside_first):
    """Copy entity tags, changing only layer names and contour order."""
    depth = classify(entities)
    order = sorted(range(len(entities)), key=lambda i: depth[i], reverse=inside_first)
    return [relayer(entities[i], "0") for i in order]
