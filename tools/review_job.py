#!/usr/bin/env python3
"""Experimental DXF -> compensated CAM -> static review package; never machining approval."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

from batch_dxf2gcode import ReviewProfile, export_review
from fixture_geometry import load_fixture
from machine_travel import load_snapshot
from prepare_dxf import read_contours, prepare, render
from stock_profile import DEFAULT_THICKNESS_MM, DEFAULT_OVERCUT_MM
from validate_gcode import Limits, validate, Finding
from nested_retention import load_plan as load_nested_plan, render_breaks, screen as screen_nested, depths_for_overcut

WARNING = ("REVIEW ONLY — NOT APPROVED FOR MACHINING. No retention tabs; "
           "plan retention of the part and all internal waste before any cut.")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def run_review(source, output, *, fixture_path, snapshot_path=None, stock=(100,100),
               envelope=(75,75), center=False, fit=False,
               profile=ReviewProfile(), timeout=60, nested_tab_plan=None):
    """Return a structured report; publish only a passing static review package.

    The directory must not exist. Invalid or failed exports remain in a
    disposable workspace. No machine connection, live config or source edits.
    """
    source, output, fixture_path = map(Path, (source, output, fixture_path))
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Refusing existing output directory: {output}")
    if not output.parent.is_dir():
        raise ValueError("Output parent directory must exist")
    if source.suffix.lower() != ".dxf" or not source.is_file():
        raise ValueError("Expected a DXF source file")
    if not 1 <= timeout <= 300:
        raise ValueError("Timeout must be 1–300 seconds")
    with tempfile.TemporaryDirectory(prefix="cubiko-review-job-") as tmp:
        work = Path(tmp)
        # Snapshot the bytes used by the pipeline; hash actual inputs.
        src = work/"source.dxf"
        shutil.copyfile(source, src)
        fixture_copy = work/"fixture.json"
        shutil.copyfile(fixture_path, fixture_copy)
        fixture = load_fixture(fixture_copy)
        machine = None
        snapshot_copy = None
        if snapshot_path is not None:
            snapshot_copy = work/"machine_snapshot.json"
            shutil.copyfile(snapshot_path, snapshot_copy)
            machine = load_snapshot(snapshot_copy)
        if abs(fixture.tool_diameter_mm-profile.tool_diameter_mm)>1e-7:
            raise ValueError("CAM tool diameter differs from measured fixture")
        if -float(profile.final_z) >= fixture.stock_top_above_spoilboard_mm:
            raise ValueError("Requested depth reaches or exceeds modeled stock/backing stack")
        ordered, prep = prepare(read_contours(src), stock=stock, envelope=envelope,
                                center=center, fit=fit)
        if not prep["after"]["fits_centered_envelope"]:
            raise ValueError("Design outside centered envelope; inspect or explicitly center/fit")
        plan = None
        plan_copy = None
        if nested_tab_plan is not None:
            if (float(profile.stock_thickness_mm),
                    profile.tool_diameter_mm, tuple(stock), tuple(envelope)) != (1.9,1.6,(100,100),(75,75)):
                raise ValueError("Nested retention requires fixed reference stock/tool/profile")
            if abs(prep["scale"]-1)>1e-9 or any(abs(v)>1e-9 for v in prep["translation_mm"]):
                raise ValueError("Nested tab plan cannot be translated or resized")
            plan_copy=work/"nested_tab_plan.json"
            shutil.copyfile(nested_tab_plan,plan_copy)
            depths_for_overcut(profile.overcut_mm)
            if float(profile.overcut_mm)==0.2:
                root=Path(__file__).resolve().parents[1]
                if (src.read_bytes()!=(root/"designs/examples/05_decorative_frame.dxf").read_bytes()
                        or plan_copy.read_bytes()!=(root/"config/tabs/05_decorative_frame_nested.json").read_bytes()):
                    raise ValueError("Experimental 0.2 mm overcut requires exact reference frame and plan")
            plan=load_nested_plan(plan_copy,src)
        prepared = work/"prepared_review.dxf"
        prepared.write_text(render_breaks(ordered,plan) if plan else render(ordered), encoding="ascii")
        nc = work/"UNAPPROVED_review.nc"
        log = export_review(prepared, nc, timeout=timeout, automatic_compensation=True,
                            review_profile=profile)
        # The annotation is not a controller interlock.
        annotation=("UNAPPROVED REVIEW - EXPERIMENTAL RETENTION - DO NOT MACHINE"
                    if plan else "UNAPPROVED REVIEW - NO RETENTION TABS - DO NOT MACHINE")
        code = f"({annotation})\n" + nc.read_text(encoding="utf-8")
        nc.write_text(code, encoding="utf-8")
        limits = Limits(xmax=stock[0], ymax=stock[1], min_z=float(profile.final_z), fixture=fixture)
        validation = validate(code, limits, machine=machine)
        # Static validation alone can accept a motion-only program or shallow cut.
        # Require a cutting path, requested final Z and nominal exterior bounds.
        if validation.passed:
            if validation.cutting_xy_bounds is None or validation.bounds is None:
                validation.errors.append(Finding(0,"No below-surface cutting path"))
            elif abs(validation.bounds[2]-float(profile.final_z))>0.001:
                validation.errors.append(Finding(0,"Program did not reach requested final Z"))
            else:
                x0,y0,x1,y1=prep["after"]["bounds_mm"]
                r=profile.tool_diameter_mm/2
                expected=(x0-r,y0-r,x1+r,y1+r)
                if any(abs(a-b)>0.04 for a,b in zip(validation.cutting_xy_bounds,expected)):
                    validation.errors.append(Finding(0,"Compensated cutting bounds differ from nominal exterior by >0.04 mm"))
        retention = None
        if plan:
            retention = screen_nested(code,plan,overcut_mm=profile.overcut_mm) if validation.passed else {
                "plan_id":plan.name,"passed":False,"issues":["Static screen failed; retention not evaluated"]}
            if not retention["passed"]:
                validation.errors.append(Finding(0,"Nested retention check failed: "+"; ".join(retention["issues"])))
        if validation.machine_screen is not None and not validation.passed:
            validation.machine_screen["passed"] = False
        report = {
            "schema_version":1, "status":"static_screen_passed" if validation.passed else "rejected",
            "machining_approved":False, "warning":(
                "REVIEW ONLY — NOT APPROVED FOR MACHINING. Experimental nominal retention only; verify physical strength and waste retention."
                if plan else WARNING),
            "source":{"name":source.name,"sha256":digest(src)},
            "fixture":{"name":fixture_path.name,"sha256":digest(fixture_copy)},
            "machine_snapshot":None if snapshot_copy is None else {
                "name":Path(snapshot_path).name,"sha256":digest(snapshot_copy)},
            "cam":{"automatic_compensation":True,"profile":asdict(profile),
                   "final_z_mm":float(profile.final_z),"retract_mm":12,
                   "stepdown_mm":0.5,"feed_xy_mm_min":250,"feed_z_mm_min":40,
                   "spindle_rpm":10000},
            "preparation":prep,
            "validation":{**asdict(validation),"passed_static_screen":validation.passed},
            "nested_retention":retention,
            "checks":{"retention":"nominal_screen_passed" if retention and retention["passed"] else ("failed" if plan else "not_screened"),
                      "per_contour_compensation_and_order":"nominal_screen_passed" if retention and retention["passed"] else ("failed_or_not_run" if plan else "not_screened"),
                      "machine_travel":"supplied_snapshot_only" if machine else "not_screened"},
            "artifacts":{}
        }
        if not validation.passed:
            return report
        log_path=work/"cam.log"
        log_path.write_text(log, encoding="utf-8")
        artifacts=[prepared,nc,fixture_copy,log_path]
        if snapshot_copy is not None:
            artifacts.append(snapshot_copy)
        if plan_copy is not None:
            artifacts.append(plan_copy)
        report["artifacts"]={p.name:{"sha256":digest(p)} for p in artifacts}
        write_json(work/"review.json",report)
        artifacts.append(work/"review.json")
        # Exclusive directory creation avoids replacing any existing package.
        output.mkdir(mode=0o700)
        created=[]
        try:
            for p in artifacts:
                candidate=output/p.name
                with candidate.open("xb") as out:
                    created.append(candidate)
                    out.write(p.read_bytes())
        except BaseException:
            # Only remove files we created, never an existing package.
            for candidate in created:
                candidate.unlink(missing_ok=True)
            output.rmdir()
            raise
        return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output-dir",required=True,type=Path,help="new review-only package directory")
    parser.add_argument("--fixture",required=True,type=Path,help="measured fixture for actual stock and tool")
    parser.add_argument("--machine-snapshot",type=Path,help="optional offline machine snapshot")
    parser.add_argument("--nested-tab-plan",type=Path,help="experimental fixed-design retention plan")
    parser.add_argument("--stock",nargs=2,type=float,default=(100,100),metavar=("WIDTH","HEIGHT"))
    parser.add_argument("--envelope",nargs=2,type=float,default=(75,75),metavar=("WIDTH","HEIGHT"))
    parser.add_argument("--center",action="store_true")
    parser.add_argument("--fit",action="store_true")
    parser.add_argument("--stock-thickness-mm",default=DEFAULT_THICKNESS_MM)
    parser.add_argument("--overcut-mm",default=DEFAULT_OVERCUT_MM)
    parser.add_argument("--tool-diameter-mm",type=float,default=1.6)
    parser.add_argument("--timeout",type=int,default=60)
    args=parser.parse_args(argv)
    try:
        profile=ReviewProfile(args.stock_thickness_mm,args.overcut_mm,args.tool_diameter_mm)
        report=run_review(args.source,args.output_dir,fixture_path=args.fixture,
                          snapshot_path=args.machine_snapshot,stock=args.stock,envelope=args.envelope,
                          center=args.center,fit=args.fit,profile=profile,timeout=args.timeout,nested_tab_plan=args.nested_tab_plan)
    except (OSError,ValueError,RuntimeError,TypeError,ArithmeticError) as exc:
        print(f"REVIEW REJECTED: {exc}",file=sys.stderr)
        return 1
    print(json.dumps(report,indent=2,allow_nan=False))
    if report["status"]!="static_screen_passed":
        print("REVIEW REJECTED — no package published",file=sys.stderr)
        return 1
    print(report["warning"],file=sys.stderr)
    return 0


if __name__=="__main__":
    sys.exit(main())
