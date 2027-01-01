"""Experimental fixed-design native BREAKS preparation and offline retention screen.

Not a general tab planner or physical strength assessment. No G-code synthesis.
"""
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path

from prepare_dxf import read_contours, render, geometry, edges, distance, inside
from validate_gcode import parse_line

DEPTHS=(-0.5,-1.0,-1.5,-2.0)
EXPERIMENT_DEPTHS=DEPTHS+(-2.1,)


def depths_for_overcut(overcut_mm):
    """Only two explicitly reviewed profiles; no arbitrary depth expansion."""
    value=Decimal(str(overcut_mm))
    if value == Decimal("0.1"):
        return DEPTHS
    if value == Decimal("0.2"):
        return EXPERIMENT_DEPTHS
    raise ValueError("Nested retention accepts only 0.1 or experimental 0.2 mm overcut")

STOCK=1.9
DIAMETER=1.6
DEFAULT_THICKNESS=0.5
TAB_Z=-1.4  # Legacy/default constant retained for existing callers.
MIN_WIDTH=2.0
XY_TOL=0.006
GEOM_TOL=0.04
BREAK_LAYER="BREAKS! Md!-1.4 FeedZ!40 FeedXY!250"  # Legacy/default layer.
Z_TOL=1e-7


@dataclass(frozen=True)
class Tab:
    name: str
    box: tuple


@dataclass(frozen=True)
class Target:
    name: str
    role: str
    box: tuple
    polygon: list
    tabs: tuple


@dataclass(frozen=True)
class Plan:
    name: str
    targets: tuple
    tab_thickness_mm: float = DEFAULT_THICKNESS

    @property
    def tab_z(self):
        return round(self.tab_thickness_mm - STOCK, 3)

    @property
    def break_layer(self):
        return f"BREAKS! Md!{self.tab_z:g} FeedZ!40 FeedXY!250"


def load_plan(path, source):
    raw=json.loads(Path(path).read_text(encoding="utf-8"))
    required={"schema_version","plan_id","source_sha256","targets"}
    if not isinstance(raw,dict) or set(raw) not in (required, required|{"tab_thickness_mm"}) or type(raw["schema_version"]) is not int or raw["schema_version"]!=1:
        raise ValueError("Unsupported nested retention plan")
    thickness=raw.get("tab_thickness_mm", DEFAULT_THICKNESS)
    if type(thickness) not in (int,float) or thickness not in (0.5,0.7):
        raise ValueError("Nested tab thickness must be 0.5 or experimental 0.7 mm")
    if hashlib.sha256(Path(source).read_bytes()).hexdigest()!=raw["source_sha256"]:
        raise ValueError("Nested plan requires exact original DXF bytes")
    contours=read_contours(Path(source))
    targets=[]
    if len(raw["targets"])!=len(contours):
        raise ValueError("Plan must cover every contour")
    names=set()
    boxes=[]
    for c,row in zip(contours,raw["targets"]):
        if set(row)!={"name","role","tabs"} or row["role"]!=c.layer or c.layer not in ("INSIDE","OUTSIDE"):
            raise ValueError("Plan role does not match source")
        if not isinstance(row["name"],str) or not row["name"] or row["name"] in names:
            raise ValueError("Duplicate or invalid target name")
        names.add(row["name"])
        if not 2<=len(row["tabs"])<=8:
            raise ValueError("Each contour requires 2–8 explicit break regions")
        box,poly=geometry(c)
        offset=DIAMETER/2 if c.layer=="OUTSIDE" else -DIAMETER/2
        target=(box[0]-offset,box[1]-offset,box[2]+offset,box[3]+offset)
        tabs=[]
        for item in row["tabs"]:
            if set(item)!={"name","box_mm"} or not isinstance(item["name"],str) or not item["name"] or item["name"] in names:
                raise ValueError("Duplicate or invalid tab name")
            names.add(item["name"])
            b=tuple(item["box_mm"])
            if (len(b)!=4 or any(type(x) not in (float,int) or not math.isfinite(x) for x in b)
                    or not (0<=b[0]<b[2]<=100 and 0<=b[1]<b[3]<=100)):
                raise ValueError("Invalid break rectangle")
            if any(max(b[0],q[0])<=min(b[2],q[2]) and max(b[1],q[1])<=min(b[3],q[3]) for q in boxes):
                raise ValueError("Overlapping break regions")
            boxes.append(b)
            tabs.append(Tab(item["name"],b))
        targets.append(Target(row["name"],c.layer,target,poly,tuple(tabs)))
    if sum(t.role=="OUTSIDE" for t in targets)!=1:
        raise ValueError("Exactly one exterior required")
    return Plan(raw["plan_id"],tuple(targets),float(thickness))


def render_breaks(contours, plan):
    """Add explicit non-cutting native BREAKS layer to the neutral-layer drawing."""
    raw=render(contours).splitlines()
    tags=[(int(raw[i]),raw[i+1]) for i in range(0,len(raw),2)]
    i=tags.index((2,"LAYER"))
    tags[i+1]=(70,"2")
    end=tags.index((0,"ENDTAB"),i)
    tags[end:end]=[(0,"LAYER"),(100,"AcDbSymbolTableRecord"),(100,"AcDbLayerTableRecord"),
                   (2,plan.break_layer),(70,0),(62,3),(6,"CONTINUOUS")]
    end=tags.index((0,"ENDSEC"),tags.index((2,"ENTITIES")))
    for target in plan.targets:
        for tab in target.tabs:
            x0,y0,x1,y1=tab.box
            entity=[(0,"LWPOLYLINE"),(100,"AcDbEntity"),(8,plan.break_layer),
                    (100,"AcDbPolyline"),(90,4),(70,1)]
            for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)):
                entity.extend([(10,x),(20,y)])
            tags[end:end]=entity
            end+=len(entity)
    return "".join(f"{k:3d}\n{v}\n" for k,v in tags)


def in_box(p, b, margin=0):
    return b[0]-margin<=p[0]<=b[2]+margin and b[1]-margin<=p[1]<=b[3]+margin


def planar_points(a,b,mode,i,j):
    if mode==1:
        n=max(1,math.ceil(math.dist(a,b)/0.1))
        return [tuple(x+(y-x)*k/n for x,y in zip(a,b)) for k in range(n+1)]
    cx,cy=a[0]+i,a[1]+j
    r=math.hypot(i,j)
    start=math.atan2(a[1]-cy,a[0]-cx)
    end=math.atan2(b[1]-cy,b[0]-cx)
    sweep=((start-end) if mode==2 else end-start)%math.tau
    if math.dist(a,b)<1e-7:
        sweep=math.tau
    n=max(1,math.ceil(r*sweep/0.1),
          math.ceil(sweep/(2*math.acos(max(-1,1-0.001/r)))))
    direction=-1 if mode==2 else 1
    return [a]+[(cx+r*math.cos(start+direction*sweep*k/n),
                 cy+r*math.sin(start+direction*sweep*k/n)) for k in range(1,n)]+[b]


def groups(code):
    """Read actual spindle groups, closed planar passes, and all below-stock Z moves.

    Call only after the standard GRBL screen passes. Reject extra/open paths.
    """
    result=[]
    group=None
    loop=[]
    vertical=[]
    mode=None
    x=y=z=None
    for raw in code.splitlines():
        words,_=parse_line(raw)
        w={k:v for k,v in words if k not in "GM"}
        for k,v in words:
            if k=="G" and v in (0,1,2,3):
                mode=v
            elif k=="M" and v==3:
                if group is not None:
                    raise ValueError("Repeated spindle start")
                group=[]
                vertical=[]
            elif k=="M" and v==5 and group is not None:
                if loop or not group:
                    raise ValueError("Open or empty spindle group")
                result.append((group,vertical))
                group=None
        nx,ny,nz=w.get("X",x),w.get("Y",y),w.get("Z",z)
        if mode in (0,1,2,3) and any(k in w for k in "XYZIJ") and z is not None and nz is not None and min(z,nz)<0:
            if group is None or None in (x,y,nx,ny):
                raise ValueError("Below-stock motion outside known spindle group")
            if any(k in w for k in "XYIJ") and (mode in (2,3) or (x,y)!=(nx,ny)):
                if mode==0 or nz!=z:
                    raise ValueError("Unexpected nonplanar cutting")
                points=planar_points((x,y),(nx,ny),mode,w.get("I",0),w.get("J",0))
                loop.append((points,z))
                if math.dist(loop[0][0][0],points[-1])<=0.003:
                    group.append(loop)
                    loop=[]
            elif "Z" in w:
                vertical.append(((x,y),min(z,nz)))
        x,y,z=nx,ny,nz
    if group is not None or loop:
        raise ValueError("Unclosed group")
    return result


def loop_bounds(loop):
    pts=[p for points,z in loop for p in points]
    xs,ys=zip(*pts)
    return min(xs),min(ys),max(xs),max(ys)


def check_pass(loop,target,depth,tab_z=TAB_Z):
    if abs(min(z for _,z in loop)-depth)>Z_TOL:
        raise ValueError(f"{target.name}: missing requested full-depth pass")
    if any(abs(a-b)>GEOM_TOL for a,b in zip(loop_bounds(loop),target.box)):
        raise ValueError(f"{target.name}: compensated bounds mismatch")
    # Check signed cutter offset and reference coverage, not layer comments.
    es=edges(target.polygon)
    offset=DIAMETER/2 if target.role=="OUTSIDE" else -DIAMETER/2
    all_points=[p for points,_ in loop for p in points]
    for p in all_points:
        d=min(distance(p,a,b) for a,b in es)
        if abs((-d if inside(p,target.polygon) else d)-offset)>GEOM_TOL:
            raise ValueError(f"{target.name}: wrong compensated geometry")
    path_edges=[(a,b) for points,_ in loop for a,b in zip(points,points[1:]) if a!=b]
    if any(min(distance(p,a,b) for a,b in path_edges)>DIAMETER/2+GEOM_TOL for p in target.polygon):
        raise ValueError(f"{target.name}: incomplete contour coverage")
    hits={tab.name:[] for tab in target.tabs}
    deep=depth<tab_z
    for points,z in loop:
        if abs(z-depth)>Z_TOL and not (deep and abs(z-tab_z)<=Z_TOL):
            raise ValueError(f"{target.name}: unexpected planar cut Z")
        raised=deep and abs(z-tab_z)<=Z_TOL
        matches=[tab for tab in target.tabs if all(in_box(p,tab.box,XY_TOL) for p in points)]
        if raised:
            if len(matches)!=1:
                raise ValueError(f"{target.name}: unexpected raised path outside declared tab")
            hits[matches[0].name].append((points[0],points[-1]))
        elif deep:
            for a,b in zip(points,points[1:]):
                mid=tuple((x+y)/2 for x,y in zip(a,b))
                if any(in_box(p,tab.box,-XY_TOL) for tab in target.tabs for p in (a,mid,b)):
                    raise ValueError(f"{target.name}: tab cut below target Z")
    widths={}
    if deep:
        for name,parts in hits.items():
            if not parts:
                raise ValueError(f"{name}: no raised tab traversal")
            if any(math.dist(a[1],b[0])>XY_TOL for a,b in zip(parts,parts[1:])):
                raise ValueError(f"{name}: disconnected tab traverse")
            width=math.dist(parts[0][0],parts[-1][1])-DIAMETER
            if width < MIN_WIDTH-Z_TOL:
                raise ValueError(f"{name}: raised span too short")
            widths[name]=width
    return widths


def screen(code, plan, *, overcut_mm="0.1"):
    """Strict static checks of all compensated closed passes and deep tab traverses."""
    report={"plan_id":plan.name,"passed":False,"contours":[],"issues":[]}
    try:
        depths=depths_for_overcut(overcut_mm)
        observed=groups(code)
        if len(observed)!=len(plan.targets):
            raise ValueError("Missing or extra cutting contour")
        remaining=list(plan.targets)
        outer_seen=False
        for loops,vertical in observed:
            target=min(remaining,key=lambda t:sum(abs(a-b) for a,b in zip(loop_bounds(loops[0]),t.box)))
            remaining.remove(target)
            if target.role=="INSIDE" and outer_seen:
                raise ValueError("Interior cut after exterior")
            outer_seen |= target.role=="OUTSIDE"
            if len(loops)!=len(depths):
                raise ValueError(f"{target.name}: wrong pass count")
            for p,z in vertical:
                if z<plan.tab_z-Z_TOL and any(in_box(p,tab.box,-XY_TOL) for tab in target.tabs):
                    raise ValueError(f"{target.name}: vertical cut breaches tab")
            widths={tab.name:[] for tab in target.tabs}
            for loop,depth in zip(loops,depths):
                for name,width in check_pass(loop,target,depth,plan.tab_z).items():
                    widths[name].append(width)
            report["contours"].append({"name":target.name,"role":target.role,"passes":len(loops),
                "tabs":[{"name":name,"deep_traverses":len(values),
                         "min_nominal_width_mm":min(values),
                         "nominal_thickness_mm":plan.tab_thickness_mm}
                        for name,values in widths.items()]})
        report["passed"]=True
    except (ValueError,ArithmeticError) as exc:
        report["issues"].append(str(exc))
    return report
