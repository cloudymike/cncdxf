"""Strict offline screen for one clockwise rounded-offset rectangular profile.

Not a general swept-volume simulator. Fail closed on any deviation from
the explicit below-surface motion history, including later recuts.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

TOL = 1e-7
SIDES = ("west", "north", "east", "south")


@dataclass(frozen=True)
class Tab:
    side: str
    start: float
    end: float
    max_z: float
    min_thickness: float
    min_width: float


@dataclass(frozen=True)
class TabPlan:
    plan_id: str
    stock: float
    diameter: float
    rect: tuple[float, float, float, float]
    depths: tuple[float, ...]
    tabs: tuple[Tab, ...]


@dataclass(frozen=True)
class Motion:
    line: int
    mode: int
    start: tuple
    end: tuple
    ij: tuple = (0.0, 0.0)


def _keys(obj, expected):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError("Tab plan has missing or unknown fields")


def _num(v):
    if type(v) not in (int, float):
        raise ValueError("Tab plan dimensions must be finite numbers")
    try:
        value = float(v)
    except OverflowError as exc:
        raise ValueError("Tab plan dimensions must be finite numbers") from exc
    if not math.isfinite(value):
        raise ValueError("Tab plan dimensions must be finite numbers")
    return value


def parse_plan(raw):
    _keys(raw, ("schema_version", "plan_id", "coordinate_system",
                "stock_thickness_mm", "tool_diameter_mm", "rectangle_mm",
                "pass_depths_mm", "tabs"))
    if (type(raw["schema_version"]) is not int or raw["schema_version"] != 1
            or raw["coordinate_system"] != "G54_stock_min_xy_top_z"):
        raise ValueError("Unsupported tab plan schema or coordinate system")
    name = raw["plan_id"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Tab plan requires a nonempty plan ID")
    stock, diameter = (_num(raw[key]) for key in ("stock_thickness_mm", "tool_diameter_mm"))
    if not 0 < stock or not 0 < diameter:
        raise ValueError("Tab plan stock and tool diameter must be positive")
    rect = raw["rectangle_mm"]
    _keys(rect, ("xmin", "ymin", "xmax", "ymax"))
    x0,y0,x1,y1 = (_num(rect[k]) for k in ("xmin","ymin","xmax","ymax"))
    if not (x0 < x1 and y0 < y1):
        raise ValueError("Invalid tab plan rectangle")
    ds = raw["pass_depths_mm"]
    if not isinstance(ds, list) or not 1 <= len(ds) <= 100:
        raise ValueError("Tab plan needs 1–100 cutting passes")
    depths = tuple(_num(d) for d in ds)
    if not (0 > depths[0] and all(a > b for a,b in zip(depths,depths[1:]))
            and depths[-1] <= -stock + TOL):
        raise ValueError("Tab plan depths must strictly descend through the stock")
    tabs = []
    if not isinstance(raw["tabs"], list) or len(raw["tabs"]) != 4:
        raise ValueError("Schema 1 requires exactly one tab on each rectangle side")
    for item in raw["tabs"]:
        _keys(item, ("side", "start_mm", "end_mm", "max_cut_z_mm",
                     "min_thickness_mm", "min_width_mm"))
        side = item["side"]
        if side not in SIDES or any(t.side == side for t in tabs):
            raise ValueError("Tab plan contains an unknown or duplicate side")
        start,end,z,h,w = (_num(item[k]) for k in ("start_mm","end_mm",
                                                  "max_cut_z_mm","min_thickness_mm","min_width_mm"))
        lo,hi = (y0,y1) if side in ("west","east") else (x0,x1)
        if not (lo < start < end < hi and depths[-1] < z < 0
                and 0 < h <= stock and stock+z+TOL >= h
                and 0 < w <= end-start-diameter+TOL):
            raise ValueError(f"Invalid tab geometry or insufficient nominal retention on {side}")
        tabs.append(Tab(side,start,end,z,h,w))
    return TabPlan(name,stock,diameter,(x0,y0,x1,y1),depths,
                   tuple(sorted(tabs,key=lambda t: SIDES.index(t.side))))


def load_plan(path: Path):
    def unique(pairs):
        d = {}
        for k,v in pairs:
            if k in d:
                raise ValueError(f"Duplicate tab plan field: {k}")
            d[k]=v
        return d
    return parse_plan(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique))


def _expected(plan):
    """Yield expected below-surface moves: label, mode, start, end, I/J, tab."""
    x0,y0,x1,y1 = plan.rect
    r = plan.diameter/2
    start = (x0,y0-r)
    # One quarter-circle before each side, then three straight segments.
    sides = (
        ((x0-r,y0),(0,r), (x0-r,plan.tabs[0].start),
         (x0-r,plan.tabs[0].end),(x0-r,y1)),
        ((x0,y1+r),(r,0), (plan.tabs[1].start,y1+r),
         (plan.tabs[1].end,y1+r),(x1,y1+r)),
        ((x1+r,y1),(0,-r),(x1+r,plan.tabs[2].end),
         (x1+r,plan.tabs[2].start),(x1+r,y0)),
        ((x1,y0-r),(-r,0),(plan.tabs[3].end,y0-r),
         (plan.tabs[3].start,y0-r),start),
    )
    previous = None  # any known nonnegative entry Z
    for n,depth in enumerate(plan.depths,1):
        pos = start
        label = f"pass {n}"
        yield (label+" entry",1,(*pos,previous),(*pos,depth),(0,0),None)
        for t,(corner,ij,a,b,finish) in zip(plan.tabs,sides):
            prefix = label+" "+t.side
            yield (prefix+" corner",2,(*pos,depth),(*corner,depth),ij,None)
            yield (prefix+" approach",1,(*corner,depth),(*a,depth),(0,0),None)
            z = max(depth,t.max_z)
            if z > depth:
                yield (prefix+" raise",1,(*a,depth),(*a,z),(0,0),None)
            yield (prefix+" traverse",1,(*a,z),(*b,z),(0,0),t)
            if z > depth:
                yield (prefix+" lower",1,(*b,z),(*b,depth),(0,0),None)
            yield (prefix+" departure",1,(*b,depth),(*finish,depth),(0,0),None)
            pos = finish
        previous = depth
    yield ("final exit",1,(*start,previous),(*start,None),(0,0),None)


def _matches(actual, expected):
    if len(actual) != len(expected):
        return False
    return all(a is not None and (a >= 0 if e is None else abs(a-e) <= TOL)
               for a,e in zip(actual,expected))


def screen_tabs(motions, plan: TabPlan):
    """Return (report data, first error or None); inspect ALL below-surface history."""
    data = {"plan_id":plan.plan_id,"schema_version":1,"model":"strict-cw-rectangle",
            "passed":False,"pass_count":0,"verified_tab_traverses":0,"tabs":[]}
    # Include all motion with any negative Z (even a vertical plunge/recut).
    below = [m for m in motions if any(z is not None and z < 0 for z in (m.start[2],m.end[2]))]
    expected = list(_expected(plan))
    measured = {t.side:[] for t in plan.tabs}
    for index,(label,mode,start,end,ij,tab) in enumerate(expected):
        if index >= len(below):
            return data,(0,f"Retention tab plan: missing {label}")
        m = below[index]
        if not (m.mode == mode and _matches(m.start,start) and _matches(m.end,end)
                and _matches(m.ij,ij)):
            return data,(m.line,f"Retention tab plan: unexpected motion at {label}; "
                          "missing, shifted, too-deep or extra cut (strict profile)")
        if label.endswith(" entry"):
            data["pass_count"] += 1
        if tab is not None:
            span = math.hypot(m.end[0]-m.start[0],m.end[1]-m.start[1])
            deepest = min(m.start[2],m.end[2])
            measured[tab.side].append((span,deepest))
            data["verified_tab_traverses"] += 1
    if len(below) != len(expected):
        return data,(below[len(expected)].line,"Retention tab plan: extra below-surface motion after final exit")
    for tab in plan.tabs:
        span = min(a for a,b in measured[tab.side])
        deepest = min(b for a,b in measured[tab.side])
        width,thickness = span-plan.diameter,plan.stock+deepest
        if width+TOL < tab.min_width or thickness+TOL < tab.min_thickness:
            return data,(0,f"Retention tab plan: nominal retention too small on {tab.side}")
        data["tabs"].append({"side":tab.side,"programmed_span_mm":round(span,9),
                             "deepest_z_mm":round(deepest,9),
                             "nominal_width_mm":round(width,9),
                             "nominal_thickness_mm":round(thickness,9),
                             "verified_passes":len(measured[tab.side])})
    data["passed"] = True
    return data,None
