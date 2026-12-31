"""Strict opt-in profile for the reviewed 75 mm heart; not arbitrary contours."""
from dataclasses import dataclass
import math

XY_TOL = 0.003  # CAM coordinate rounding only; never applied to cutting Z
Z_TOL = 1e-7


@dataclass(frozen=True)
class HeartPlan:
    plan_id: str
    stock: float
    diameter: float
    start: tuple
    segments: tuple
    tabs: tuple
    depths: tuple
    max_z: float
    min_width: float
    min_thickness: float
    schema_version: int = 3


def parse_heart(raw):
    # Restricted schema: the user-reviewed heart dimensions and four-pass profile.
    from retention_tabs import _keys, _num
    _keys(raw, ("schema_version", "plan_id", "coordinate_system",
                "stock_thickness_mm", "tool_diameter_mm", "pass_depths_mm",
                "start_xy_mm", "segments", "tabs", "max_cut_z_mm",
                "min_thickness_mm", "min_width_mm"))
    if (raw["plan_id"] != "cubiko-heart-75mm-three-tabs" or
            raw["coordinate_system"] != "G54_stock_min_xy_top_z"):
        raise ValueError("Schema 3 supports only the reviewed heart profile")
    stock, diameter, z, w, h = (_num(raw[k]) for k in (
        "stock_thickness_mm", "tool_diameter_mm", "max_cut_z_mm",
        "min_width_mm", "min_thickness_mm"))
    if (stock, diameter, z, w, h) != (1.9, 1.6, -1.4, 2.0, 0.5):
        raise ValueError("Heart plan requires the proposed stock/tool/tab dimensions")
    depths = tuple(map(_num, raw["pass_depths_mm"]))
    if depths != (-.5, -1, -1.5, -2):
        raise ValueError("Heart plan requires the four reviewed passes")
    start = tuple(map(_num, raw["start_xy_mm"]))
    if len(start) != 2 or not isinstance(raw["segments"], list) or len(raw["segments"]) != 24:
        raise ValueError("Heart plan requires 24 reviewed segments")
    segments = []
    a = start
    for n, row in enumerate(raw["segments"]):
        if not isinstance(row, list) or len(row) not in (3, 5):
            raise ValueError("Invalid heart segment")
        mode, *values = row
        if type(mode) is not int or mode != (1 if n % 2 else (3 if n == 10 else 2)):
            raise ValueError("Invalid heart segment mode")
        if len(values) != (2 if mode == 1 else 4):
            raise ValueError("Invalid heart segment fields")
        p = tuple(map(_num, values))
        b = p[:2]
        if not (0 <= b[0] <= 100 and 0 <= b[1] <= 100 and math.dist(a,b) > .01):
            raise ValueError("Invalid heart segment geometry")
        if mode != 1:
            i,j = p[2:]
            if math.hypot(i,j) < 2 or abs(math.hypot(i,j)-math.hypot(b[0]-a[0]-i,b[1]-a[1]-j)) > .005:
                raise ValueError("Invalid heart arc")
        segments.append((mode, a, b, p[2:] or (0.,0.)))
        a = b
    if a != start:
        raise ValueError("Heart profile must close")
    if not isinstance(raw["tabs"], list) or len(raw["tabs"]) != 3:
        raise ValueError("Heart plan requires three tabs")
    tabs = []
    for item in raw["tabs"]:
        _keys(item, ("segment", "name", "center_fraction", "span_mm"))
        idx = item["segment"]
        if type(idx) is not int or idx not in (1,19,23) or any(t[0] == idx for t in tabs):
            raise ValueError("Heart tabs must occupy distinct reviewed flanks")
        if not isinstance(item["name"], str) or not item["name"]:
            raise ValueError("Heart tab requires name")
        f,s = _num(item["center_fraction"]), _num(item["span_mm"])
        _,a,b,_ = segments[idx]
        l = math.dist(a,b)
        if not (s >= diameter+w+2*XY_TOL and s/2+2 < f*l < l-s/2-2):
            raise ValueError("Heart tab too narrow or close to a corner")
        tabs.append((idx,item["name"],f,s))
    return HeartPlan(raw["plan_id"],stock,diameter,start,tuple(segments),
                     tuple(sorted(tabs)),depths,z,w,h)


def _point(a,b,f):
    return tuple(x+f*(y-x) for x,y in zip(a,b))


def expected(plan):
    """Yield complete ordered below-stock sequence from trusted design plan."""
    last_z = None
    for depth in plan.depths:
        yield (1,plan.start,plan.start,last_z,depth,(0,0),None)
        for idx,(mode,a,b,ij) in enumerate(plan.segments):
            t = next((t for t in plan.tabs if t[0]==idx),None)
            if t is None:
                yield (mode,a,b,depth,depth,ij,None)
                continue
            _,_,f,span = t
            half = span/(2*math.dist(a,b))
            u,v = _point(a,b,f-half),_point(a,b,f+half)
            raised = max(depth,plan.max_z)
            yield (1,a,u,depth,depth,(0,0),None)
            if raised > depth:
                yield (1,u,u,depth,raised,(0,0),None)
            yield (1,u,v,raised,raised,(0,0),t)
            if raised > depth:
                yield (1,v,v,raised,depth,(0,0),None)
            yield (1,v,b,depth,depth,(0,0),None)
        last_z = depth
    yield (1,plan.start,plan.start,last_z,None,(0,0),None)


def screen_heart(motions, plan):
    report = dict(plan_id=plan.plan_id,schema_version=3,model="strict-reviewed-heart",
                  passed=False,pass_count=0,verified_tab_traverses=0,tabs=[])
    below = [m for m in motions if any(z is not None and z<0 for z in (m.start[2],m.end[2]))]
    want = list(expected(plan))
    if len(below)!=len(want):
        return report,(0,"Heart retention sequence count differs (missing or extra below-stock motion)")
    observed = {t:[] for t in plan.tabs}
    def zmatch(actual,target):
        return actual is not None and (actual>=0 if target is None else abs(actual-target)<=Z_TOL)
    for m,(mode,a,b,za,zb,ij,t) in zip(below,want):
        if (m.mode!=mode or any(v is None for v in m.start[:2]+m.end[:2])
                or math.dist(m.start[:2],a)>XY_TOL or math.dist(m.end[:2],b)>XY_TOL
                or math.dist(m.ij,ij)>XY_TOL or not zmatch(m.start[2],za)
                or not zmatch(m.end[2],zb)):
            return report,(m.line,"Heart retention profile mismatch (geometry, depth or order)")
        if t:
            observed[t].append((math.dist(m.start[:2],m.end[:2]),min(m.start[2],m.end[2])))
    for t,items in observed.items():
        span = min(s for s,z in items)
        deepest = min(z for s,z in items)
        width,thickness = span-plan.diameter,plan.stock+deepest
        if width+Z_TOL<plan.min_width or thickness+Z_TOL<plan.min_thickness:
            return report,(0,"Heart nominal retention below plan")
        idx,name,f,s=t
        length=math.dist(*plan.segments[idx][1:3])
        report["tabs"].append(dict(side=name,start_mm=f*length-s/2,end_mm=f*length+s/2,
            programmed_span_mm=span,deepest_z_mm=deepest,nominal_width_mm=width,
            nominal_thickness_mm=thickness,verified_passes=len(items)))
    report.update(passed=True,pass_count=len(plan.depths),
                  verified_tab_traverses=sum(map(len,observed.values())))
    return report,None
