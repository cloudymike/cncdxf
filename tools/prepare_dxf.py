#!/usr/bin/env python3
"""Inspect and prepare restricted metric, planar closed-contour DXFs for CAM review.

No CAM, toolpath generation, controller access, or live configuration changes.
"""
import argparse
from dataclasses import dataclass
from itertools import combinations
import json
import math
from pathlib import Path
import sys

SAGITTA = 0.01
SEPARATION = 0.10
MAX_POINTS = 1800  # bound quadratic sampled-geometry work
MAX_COORD = 100_000
MAX_FILE = 5_000_000
LAYERS = {"0", "INSIDE", "OUTSIDE"}
WARNING = "DXF geometry review only; no cutter, fixture, retention or machining approval."


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid numeric DXF value") from exc
    if not math.isfinite(result) or abs(result) > MAX_COORD:
        raise ValueError("Non-finite or excessive DXF value")
    return result


def one(tags, code, default=None):
    values = [v for k, v in tags if k == code]
    if len(values) > 1 or (not values and default is None):
        raise ValueError(f"Missing or duplicate group {code}")
    return values[0] if values else default


def sections(path):
    if path.stat().st_size > MAX_FILE:
        raise ValueError("DXF exceeds supported file size")
    lines = path.read_text(encoding="ascii").splitlines()
    if len(lines) % 2:
        raise ValueError("Truncated group/value pair")
    tags = [(int(lines[i]), lines[i+1].strip()) for i in range(0, len(lines), 2)]
    result = {}
    i = 0
    while i < len(tags):
        if tags[i] == (0, "EOF") and i == len(tags)-1:
            return result
        if tags[i] != (0, "SECTION") or i+1 >= len(tags) or tags[i+1][0] != 2:
            raise ValueError("Malformed DXF section")
        name = tags[i+1][1]
        if name in result or name not in {"HEADER", "CLASSES", "TABLES", "BLOCKS", "ENTITIES", "OBJECTS"}:
            raise ValueError("Duplicate or unsupported DXF section")
        end = tags.index((0, "ENDSEC"), i+2)
        if (0, "SECTION") in tags[i+2:end]:
            raise ValueError("Nested DXF section")
        result[name] = tags[i+2:end]
        i = end+1
    raise ValueError("Missing DXF EOF")


def records(tags):
    result = []
    for tag in tags:
        if tag[0] == 0:
            result.append([tag])
        elif not result:
            raise ValueError("Invalid entity record")
        else:
            result[-1].append(tag)
    return result


@dataclass(frozen=True)
class Contour:
    layer: str
    kind: str
    # circle: (x,y,r); polyline: tuples (x,y,bulge)
    data: tuple

    def moved(self, scale, dx, dy):
        if self.kind == "CIRCLE":
            x,y,r = self.data
            data = (x*scale+dx, y*scale+dy, r*scale)
        else:
            data = tuple((x*scale+dx, y*scale+dy, b) for x,y,b in self.data)
        return Contour(self.layer, self.kind, data)


def read_contours(path):
    s = sections(path)
    header = s.get("HEADER", [])
    for name, expected in (("$ACADVER", (1,"AC1015")), ("$INSUNITS", (70,"4")), ("$MEASUREMENT", (70,"1"))):
        indices = [i for i,t in enumerate(header) if t == (9,name)]
        if len(indices) != 1 or header[indices[0]+1:indices[0]+2] != [expected]:
            raise ValueError("Requires ASCII R2000 DXF with explicit millimeter/metric units")
    # Never silently drop block geometry (including paper-space geometry).
    for block in records(s.get("BLOCKS", [])):
        if block[0][1] not in ("BLOCK", "ENDBLK"):
            raise ValueError("Block geometry is unsupported")
        if block[0][1] == "BLOCK" and one(block,2) not in ("*Model_Space","*Paper_Space"):
            raise ValueError("Named blocks are unsupported")
    # A disabled/frozen/locked source layer is not permission to cut it.
    layer_states = {}
    for record in records(s.get("TABLES", [])):
        if record[0][1] == "LAYER":
            name = one(record,2)
            if name in layer_states:
                raise ValueError("Duplicate layer record")
            layer_states[name] = (int(one(record,70,"0")), int(one(record,62,"7")))
    contours = []
    for e in records(s.get("ENTITIES", [])):
        kind, layer = e[0][1], one(e,8)
        if layer not in LAYERS:
            raise ValueError(f"Unsupported layer {layer!r}; tabs/reference/overrides not imported")
        flags,color = layer_states.get(layer,(0,7))
        if flags & 7 or color <= 0:
            raise ValueError(f"Disabled, frozen or locked layer {layer!r}")
        common = {0,5,8,10,20,100,330}
        allowed = common | {"CIRCLE": {30,40}, "LWPOLYLINE": {42,70,90}}.get(kind,set())
        if kind not in ("CIRCLE","LWPOLYLINE") or any(k not in allowed for k,_ in e):
            raise ValueError(f"Unsupported entity or tags: {kind}")
        subclasses = [v for k,v in e if k==100]
        if subclasses and subclasses != ["AcDbEntity", "AcDbCircle" if kind=="CIRCLE" else "AcDbPolyline"]:
            raise ValueError("Unexpected DXF subclasses")
        if kind == "CIRCLE":
            data = tuple(number(one(e,k)) for k in (10,20,40))
            if number(one(e,30,"0")) != 0 or data[2] <= 0:
                raise ValueError("Nonplanar or nonpositive circle")
        else:
            if one(e,70) != "1":
                raise ValueError("Only closed ordinary LWPOLYLINE supported")
            # Require ordered X,Y,optional bulge triples; reject duplicates/missing values.
            vertices = [(k,number(v)) for k,v in e if k in (10,20,42)]
            if len(vertices)>MAX_POINTS*3:
                raise ValueError("Too many vertex tags")
            data = []
            while vertices:
                if len(vertices)<2 or [k for k,_ in vertices[:2]] != [10,20]:
                    raise ValueError("Invalid polyline vertex")
                x,y = vertices[0][1],vertices[1][1]
                vertices = vertices[2:]
                b = vertices.pop(0)[1] if vertices and vertices[0][0]==42 else 0.0
                data.append((x,y,b))
            if len(data) != int(one(e,90)) or len(data)<3:
                raise ValueError("Invalid vertex count")
            data = tuple(data)
        contours.append(Contour(layer,kind,data))
    if not contours or len(contours)>100:
        raise ValueError("Requires 1–100 contours")
    return contours


def geometry(c):
    """Analytic curve extrema, bounded samples; no implicit flattening in output."""
    samples, exact = [], []
    if c.kind == "CIRCLE":
        x,y,r = c.data
        spans = [(x,y,r,0,math.tau)]
    else:
        spans = []
        for (ax,ay,b),(bx,by,_) in zip(c.data,c.data[1:]+c.data[:1]):
            length = math.hypot(bx-ax,by-ay)
            if length <= 0.001:
                raise ValueError("Duplicate or very short edge")
            if not b:
                spans.append((ax,ay,bx,by))
            else:
                r = length*(1+b*b)/(4*abs(b))
                offset = length*(1-b*b)/(4*b)
                x = (ax+bx)/2-(by-ay)*offset/length
                y = (ay+by)/2+(bx-ax)*offset/length
                spans.append((x,y,r,math.atan2(ay-y,ax-x),4*math.atan(b)))
    for span in spans:
        if len(span)==4:
            samples.append(span[:2])
            exact.extend((span[:2],span[2:]))
        else:
            x,y,r,start,sweep = span
            if not all(math.isfinite(v) and abs(v)<=MAX_COORD for v in (x,y,r)) or r < 2-1e-8:
                raise ValueError("Unsupported arc radius (minimum 2 mm for this experiment)")
            n = max(3, math.ceil(abs(sweep)/(2*math.acos(1-SAGITTA/r))))
            if n+len(samples)>MAX_POINTS:
                raise ValueError("Contour sampling limit exceeded")
            def point(a):
                return x+r*math.cos(a), y+r*math.sin(a)
            samples.extend(point(start+sweep*i/n) for i in range(n))
            exact.extend((point(start),point(start+sweep)))
            for a in (0,math.pi/2,math.pi,3*math.pi/2):
                if (a-start if sweep>0 else start-a)%math.tau <= abs(sweep)+1e-10:
                    exact.append(point(a))
        if len(samples)>MAX_POINTS:
            raise ValueError("Contour sampling limit exceeded")
    xs,ys=zip(*exact)
    return (min(xs),min(ys),max(xs),max(ys)),samples


def edges(p):
    return list(zip(p,p[1:]+p[:1]))


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def intersects(a,b,c,d):
    if any(max(a[k],b[k])<min(c[k],d[k])-1e-9 or max(c[k],d[k])<min(a[k],b[k])-1e-9 for k in (0,1)):
        return False
    return cross(a,b,c)*cross(a,b,d)<=1e-10 and cross(c,d,a)*cross(c,d,b)<=1e-10


def inside(point, poly):
    x,y=point
    return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a,b in edges(poly))%2==1


def distance(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


def classify(contours):
    boxes,polys=zip(*(geometry(c) for c in contours))
    if sum(map(len,polys)) > MAX_POINTS:
        raise ValueError("Total sampling limit exceeded")
    for p in polys:
        es=edges(p)
        if (any(math.dist(a,b)<1e-8 for a,b in es)
                or abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in es))<1e-8):
            raise ValueError("Degenerate contour")
        for i,(a,b) in enumerate(es):
            for j in range(i+2,len(es)):
                if i==0 and j==len(es)-1:
                    continue
                if intersects(a,b,*es[j]):
                    raise ValueError("Self-intersecting contour")
    depths=[0]*len(contours)
    for i,j in combinations(range(len(contours)),2):
        for a,b in edges(polys[i]):
            for c,d in edges(polys[j]):
                if intersects(a,b,c,d) or min(distance(a,c,d),distance(b,c,d),
                                                distance(c,a,b),distance(d,a,b))<=SEPARATION:
                    raise ValueError("Touching, crossing or closely spaced contours")
        for child,parent in ((i,j),(j,i)):
            a,b=boxes[child],boxes[parent]
            contained=inside(polys[child][0],polys[parent])
            bbox=b[0]<=a[0] and b[1]<=a[1] and b[2]>=a[2] and b[3]>=a[3]
            if contained!=bbox:
                raise ValueError("Bounding-box nesting disagrees with polygon geometry")
            depths[child]+=int(contained)
    if depths.count(0)!=1 or max(depths)>1:
        raise ValueError("Exactly one exterior and direct holes required")
    for c,d in zip(contours,depths):
        if c.layer not in ("0","INSIDE" if d else "OUTSIDE"):
            raise ValueError("Layer label disagrees with geometry")
    return depths,boxes


def summarize(contours, stock, envelope):
    depths,boxes=classify(contours)
    x0,y0,x1,y1=boxes[depths.index(0)]
    w,h=x1-x0,y1-y0
    cx,cy=(x0+x1)/2,(y0+y1)/2
    ew,eh=envelope
    sw,sh=stock
    tol=1e-6
    return {"contours":len(contours),"exteriors":1,"holes":sum(depths),
            "contour_details":[{"role":"inside" if d else "outside","kind":c.kind,
                                "layer":c.layer,"bounds_mm":b} for c,d,b in zip(contours,depths,boxes)],
            "bounds_mm":[x0,y0,x1,y1],"size_mm":[w,h],"center_mm":[cx,cy],
            "stock_margins_mm":{"left":x0,"bottom":y0,"right":sw-x1,"top":sh-y1},
            "fits_stock":x0>=-tol and y0>=-tol and x1<=sw+tol and y1<=sh+tol,
            "fits_centered_envelope":x0>=(sw-ew)/2-tol and x1<=(sw+ew)/2+tol
                                     and y0>=(sh-eh)/2-tol and y1<=(sh+eh)/2+tol}


def prepare(contours, *, stock=(100,100), envelope=(75,75), center=False, fit=False):
    if any(not math.isfinite(v) or v<=0 or v>MAX_COORD for v in (*stock,*envelope)):
        raise ValueError("Stock and envelope dimensions must be finite and positive")
    if any(e>s for e,s in zip(envelope,stock)):
        raise ValueError("Envelope must fit inside stock")
    before=summarize(contours,stock,envelope)
    w,h=before["size_mm"]
    scale=min(1.0,envelope[0]/w,envelope[1]/h) if fit else 1.0
    cx,cy=before["center_mm"]
    # Scale about the original bounds center; centering is an independent option.
    dx,dy=((stock[0]/2 if center else cx)-scale*cx,
           (stock[1]/2 if center else cy)-scale*cy)
    transformed=[c.moved(scale,dx,dy) for c in contours]
    after=summarize(transformed,stock,envelope)
    depths,_=classify(transformed)
    ordered=[transformed[i] for i in sorted(range(len(depths)),key=lambda i:-depths[i])]
    return ordered,{"status":"review_only","warning":WARNING,"stock_mm":stock,"envelope_mm":envelope,
                    "before":before,"after":after,"scale":scale,"translation_mm":[dx,dy]}


def render(contours):
    """Fresh minimal R2000 drawing; no source metadata, blocks or overrides."""
    tags=[(0,"SECTION"),(2,"HEADER"),(9,"$ACADVER"),(1,"AC1015"),
          (9,"$INSUNITS"),(70,4),(9,"$MEASUREMENT"),(70,1),(0,"ENDSEC"),
          (0,"SECTION"),(2,"TABLES"),(0,"TABLE"),(2,"LAYER"),(70,1),
          (0,"LAYER"),(100,"AcDbSymbolTableRecord"),(100,"AcDbLayerTableRecord"),
          (2,"0"),(70,0),(62,7),(6,"CONTINUOUS"),(0,"ENDTAB"),(0,"ENDSEC"),
          (0,"SECTION"),(2,"BLOCKS"),(0,"ENDSEC"),(0,"SECTION"),(2,"ENTITIES")]
    for c in contours:
        tags.extend([(0,c.kind),(100,"AcDbEntity"),(8,"0"),
                     (100,"AcDbCircle" if c.kind=="CIRCLE" else "AcDbPolyline")])
        if c.kind=="CIRCLE":
            x,y,r=c.data
            tags.extend([(10,x),(20,y),(30,0),(40,r)])
        else:
            tags.extend([(90,len(c.data)),(70,1)])
            for x,y,b in c.data:
                tags.extend([(10,x),(20,y)])
                if b:
                    tags.append((42,b))
    tags.extend([(0,"ENDSEC"),(0,"EOF")])
    return "".join(f"{k:3d}\n{v}\n" for k,v in tags)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output",type=Path,help="new review DXF; omit for report-only")
    parser.add_argument("--stock",type=float,nargs=2,default=(100,100),metavar=("WIDTH","HEIGHT"))
    parser.add_argument("--envelope",type=float,nargs=2,default=(75,75),metavar=("WIDTH","HEIGHT"))
    parser.add_argument("--center",action="store_true",help="center bounding box on stock")
    parser.add_argument("--fit",action="store_true",help="uniformly shrink if needed; never enlarge")
    args=parser.parse_args(argv)
    try:
        if args.source.suffix.lower()!=".dxf" or (args.output and args.output.suffix.lower()!=".dxf"):
            raise ValueError("Expected .dxf filenames")
        contours=read_contours(args.source)
        ordered,report=prepare(contours,stock=args.stock,envelope=args.envelope,center=args.center,fit=args.fit)
        if args.output:
            if not report["after"]["fits_centered_envelope"]:
                raise ValueError("Prepared geometry outside centered design envelope; review placement/scale")
            contents=render(ordered)
            # Exclusive creation: refuse existing files, symlinks, source path and hard links.
            with args.output.open("x",encoding="ascii") as stream:
                stream.write(contents)
            report["output"]=str(args.output)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError,ValueError,ArithmeticError) as exc:
        print(f"DXF REVIEW REJECTED: {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
