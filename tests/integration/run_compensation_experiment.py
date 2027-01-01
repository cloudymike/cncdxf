#!/usr/bin/env python3
"""Run real OFF/ON batch comparisons; print machine-readable experimental findings."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"tests")]
from batch_dxf2gcode import export_review, ReviewProfile
from compensation_geometry import DEPTHS, RADIUS, evaluate, reference
from fixture_geometry import load_fixture
from retention_tabs import load_plan
from test_decorative_examples import parse, val
from validate_gcode import Limits, validate


def rewrite_entities(source, destination, entities):
    """Copy the repo DXF header/tables, replacing only ENTITIES in a temp file."""
    raw = source.read_text(encoding="ascii").splitlines()
    tags = [(int(raw[i]), raw[i+1]) for i in range(0,len(raw),2)]
    # The ENTITIES section may not be the second section.
    i = tags.index((2,"ENTITIES"))+1
    end = tags.index((0,"ENDSEC"), i)
    tags[i:end] = [tag for entity in entities for tag in entity]
    destination.write_text("".join(f"{k:3d}\n{v}\n" for k,v in tags), encoding="ascii")


def reversed_polyline(entity):
    """Reverse actual bulged vertices, retaining each reversed arc's bulge sign."""
    start = next(i for i,tag in enumerate(entity) if tag[0]==10)
    prefix = entity[:start]
    vertices = []
    for k,v in entity[start:]:
        if k == 10:
            vertices.append([v,None,0.0])
        elif k == 20:
            vertices[-1][1] = v
        elif k == 42:
            vertices[-1][2] = float(v)
        else:
            raise ValueError(f"Unexpected vertex tag {k}")
    result = list(prefix)
    for i in reversed(range(len(vertices))):
        x,y,_ = vertices[i]
        result.extend([(10,x),(20,y)])
        bulge = -vertices[(i-1)%len(vertices)][2]
        if bulge:
            result.append((42,str(bulge)))
    return result


def cases(work):
    designs = ROOT/"designs"
    calibration = designs/"calibration"
    examples = designs/"examples"
    disk = work/"disk.dxf"
    pattern = calibration/"cubiko_test_100mm.dxf"
    rewrite_entities(pattern,disk,[e for e in parse(pattern)
                     if e[0][1]=="CIRCLE" and val(e,8)=="OUTSIDE"])
    heart = examples/"01_heart.dxf"
    reverse = work/"heart-reversed.dxf"
    rewrite_entities(heart,reverse,[reversed_polyline(e) for e in parse(heart)])
    return [
        ("disk",disk,None),
        ("square-four-tabs",calibration/"cubiko_square_20mm_tabs.dxf","square_20mm_four_tabs.json"),
        ("heart",heart,None),
        ("heart-reversed",reverse,None),
        ("heart-three-tabs",examples/"revisions/01_heart_3tabs.dxf","heart_75mm_three_tabs.json"),
        ("frame",examples/"05_decorative_frame.dxf",None),
        ("ornament",examples/"06_ornament.dxf",None),
    ]


def findings(code, source, plan, on, limits, *, expected_depths=DEPTHS):
    screen = validate(code,limits)
    # Keep syntax/fixture screen independent from experimental geometry results.
    row = {"screen_pass":screen.passed,
           "screen_errors":[f"line {e.line}: {e.message}" for e in screen.errors],
           "geometry_pass":False,"inside_before_outside":None,
           "strict_tabs_pass":None,"strict_tabs_errors":[]}
    if not screen.passed:
        return row
    try:
        row.update(evaluate(code,reference(parse(source)),RADIUS if on else 0, expected_depths=expected_depths))
    except ValueError as exc:
        row["issues"] = [str(exc)]
    if plan and on:
        tabs = validate(code,limits,load_plan(ROOT/"config/tabs"/plan))
        row["strict_tabs_pass"] = tabs.passed
        row["strict_tabs_errors"] = [f"line {e.line}: {e.message}" for e in tabs.errors]
        if tabs.tab_screen:
            row["tab_traverses"] = tabs.tab_screen.get("verified_tab_traverses")
    return row


def main():
    limits = Limits(fixture=load_fixture(ROOT/"config/fixtures/job-measured-height-aware.json"))
    version = subprocess.check_output(["dpkg-query","-W","dxf2gcode"],text=True).strip()
    print(version,flush=True)
    results = []
    transport_failure = False
    with tempfile.TemporaryDirectory(prefix="compensation-experiment-") as tmp:
        work = Path(tmp)
        for name,source,plan in cases(work):
            for on in (False,True):
                output = work/f"{name}-{on}.nc"
                row = {"case":name,"automatic_compensation":on}
                try:
                    export_review(source,output,automatic_compensation=on,review_profile=ReviewProfile("1.9","0.1",1.6))
                    row.update(findings(output.read_text(),source,plan,on,limits))
                except (OSError,RuntimeError,ValueError) as exc:
                    row["execution_error"] = str(exc)
                    transport_failure = True
                results.append(row)
                print("COMPENSATION_RESULT "+json.dumps(row,sort_keys=True),flush=True)
    summary = [{"case":r["case"],"automatic_compensation":r["automatic_compensation"],
                **{k:r.get(k) for k in ("screen_pass","geometry_pass","inside_before_outside",
                                       "strict_tabs_pass","execution_error")}} for r in results]
    print("COMPENSATION_SUMMARY "+json.dumps(summary,sort_keys=True),flush=True)
    # Require the control geometry and successful execution. Experimental
    # ON failures are findings, not permission to machine or weaken safety.
    controls_ok = all(r.get("screen_pass") and r.get("geometry_pass")
                      for r in results if not r["automatic_compensation"])
    if transport_failure or not controls_ok or len(results)!=14:
        print("EXPERIMENT INCOMPLETE OR CONTROL FAILED",file=sys.stderr)
        return 1
    print("EXPERIMENT COMPLETED — candidate findings above; NOT machining approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
