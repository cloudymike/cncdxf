#!/usr/bin/env python3
"""Offline, exact-reference nested design preflight; never authorizes motion."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

from fixture_geometry import load_fixture
from generate_aircut import generate, write_new
from machine_travel import parse_snapshot
from job_paths import JobPaths
from job_report import summary
from nested_candidates import reference_pair
from nested_retention import load_plan, screen, depths_for_overcut
from validate_gcode import Limits

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "designs/examples/05_decorative_frame.dxf"
PLAN = ROOT / "config/tabs/05_decorative_frame_nested.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_text(value):
    return json.dumps(value, indent=2, allow_nan=False) + "\n"


def check(package, fixture_path, snapshot_path, phase):
    """Read only existing inputs; generate separate air file or re-screen cutting file.

    Hashes detect accidental changes, not malicious replacement or physical state.
    """
    package, fixture_path, snapshot_path = map(Path, (package, fixture_path, snapshot_path))
    paths = JobPaths.existing(package)
    manifest = paths.review.read_bytes()
    report = json.loads(manifest)
    if not isinstance(report, dict) or not isinstance(report.get("artifacts"), dict):
        raise ValueError("Invalid review manifest")
    if (report["schema_version"], report["status"], report["machining_approved"]) != (1, "static_screen_passed", False):
        raise ValueError("Expected a passing, unapproved review package")
    nc = paths.milling.name
    expected = {nc, "prepared_review.dxf", "fixture.json", "nested_tab_plan.json", paths.key(paths.log)}
    if not paths.legacy:
        expected.add("source.dxf")
    if report.get("machine_snapshot") is not None:
        expected.add(paths.key(paths.machine))
    if expected != report["artifacts"].keys():
        raise ValueError("Missing or unexpected review artifacts")
    artifacts = {}
    for name in expected:
        data = (package / name).read_bytes()
        if digest(data) != report["artifacts"][name]["sha256"]:
            raise ValueError(f"Review artifact hash changed: {name}")
        artifacts[name] = data
    if not paths.legacy and digest(artifacts["fixture.json"]) != report["fixture"]["sha256"]:
        raise ValueError("Fixture hash changed")
    if not paths.legacy and digest(artifacts["source.dxf"]) != report["source"]["sha256"]:
        raise ValueError("Source hash changed")
    if report.get("machine_snapshot") is not None:
        if digest(artifacts[paths.key(paths.machine)]) != report["machine_snapshot"]["sha256"]:
            raise ValueError("Preparation snapshot hash changed")
    pair = reference_pair(report["source"]["sha256"], artifacts["nested_tab_plan.json"], preflight=True)
    if pair is None:
        raise ValueError("Only the exact reference frame or lantern DXF and plan are supported")
    source, plan = pair
    if artifacts["fixture.json"] != fixture_path.read_bytes():
        raise ValueError("Current fixture differs from review; regenerate package")
    # Bind the exact supported depth profile and air offset to the reviewed manifest.
    cam = report["cam"]
    profile = cam["profile"]
    if (float(profile["stock_thickness_mm"]), profile["tool_diameter_mm"]) != (1.9, 1.6):
        raise ValueError("Expected reference nested stock/tool profile")
    depths = depths_for_overcut(profile["overcut_mm"])
    selected_plan = load_plan(plan, source)
    if selected_plan.tab_thickness_mm != 0.5 and depths[-1] != -2.1:
        raise ValueError("Experimental thicker tabs require 0.2 mm overcut")
    final_z = depths[-1]
    if cam["final_z_mm"] != final_z or cam["stepdown_mm"] != 0.5 or cam["retract_mm"] != 12:
        raise ValueError("Unexpected reviewed depth/retract profile")
    if not paths.legacy and (cam["feed_xy_mm_min"], cam["feed_z_mm_min"], cam["spindle_rpm"]) != (250, 40, 10000):
        raise ValueError("Unexpected reviewed feed or spindle parameters")
    offset = 3.0 if final_z == -2.0 else 3.1
    fixture = load_fixture(fixture_path)
    if fixture.tool_diameter_mm != 1.6 or fixture.stock_top_above_spoilboard_mm <= -final_z:
        raise ValueError("Expected 1.6 mm tool and sufficient backed stack")
    code = artifacts[nc].decode("utf-8")
    limits = Limits(fixture=fixture, min_z=final_z)
    retention = screen(code, selected_plan, overcut_mm=profile["overcut_mm"])
    if not retention["passed"]:
        raise ValueError("Nested retention failed: " + "; ".join(retention["issues"]))

    def evaluate(stage, raw):
        data = json.loads(raw)
        machine = parse_snapshot(data)
        air, original, swept = generate(code, offset, limits, machine=machine)
        result = {
            "phase": stage, "machining_approved": False, "final_z_mm": final_z, "air_offset_mm": offset,
            "warning": "Limited static screen only; operator preflight and physical checks required.",
            "cut_sha256": digest(artifacts[nc]), "fixture_sha256": digest(artifacts["fixture.json"]),
            "plan_sha256": digest(artifacts["nested_tab_plan.json"]),
            "review_sha256": digest(manifest),
            "snapshot_sha256": digest(raw), "snapshot": data,
            "retention": retention, "cut_screen": {"passed": original.passed, **asdict(original)},
            "air_sha256": digest(air.encode("ascii")), "air_screen": {"passed": swept.passed, **asdict(swept)},
        }
        if not paths.legacy:
            result["cam"] = cam
        return result, air, machine

    raw = snapshot_path.read_bytes()
    result, air, snapshot = evaluate(phase, raw)
    if phase == "cut":
        previous_bytes = paths.air_report.read_bytes()
        previous = json.loads(previous_bytes)
        if not isinstance(previous, dict) or previous["phase"] != "air" or previous["machining_approved"] is not False:
            raise ValueError("Invalid air report")
        # Legacy standalone checks could use external snapshots without copying them.
        if not paths.legacy or paths.start.exists():
            prior, _, _ = evaluate("air", paths.start.read_bytes())
            if previous_bytes != json_text(prior).encode():
                raise ValueError("Air-cut evidence does not match review or start snapshot")
        for key in ("cut_sha256", "fixture_sha256", "plan_sha256", "review_sha256"):
            if previous[key] != result[key]:
                raise ValueError(f"Air-cut evidence does not match current {key}")
        if previous["snapshot"]["g54_xyz_mm"] != list(snapshot.g54):
            raise ValueError("G54 changed since air preflight; repeat review and air cut")
        if any(abs(a-b) > 0.01 for a, b in zip(snapshot.start_work, (0, 0, 12 + offset))):
            raise ValueError(f"Expected fresh idle snapshot at air-cut end X0 Y0 Z{12 + offset:g} (±0.01 mm)")
        air_bytes = paths.air.read_bytes()
        if air_bytes != air.encode("ascii") or digest(air_bytes) != previous["air_sha256"]:
            raise ValueError("Air-cut file changed or does not match source")
        result["air_report_sha256"] = digest(previous_bytes)
    elif phase != "air":
        raise ValueError("Unknown phase")

    # Standalone --machine-snapshot can point outside the job. Preserve exact bytes.
    target = paths.start if phase == "air" else paths.end
    if not paths.legacy and target.absolute() != snapshot_path.absolute():
        with target.open("xb") as out:
            out.write(raw)
    if phase == "air":
        paths.publish_air(air, json_text(result))
    else:
        write_new(paths.cut_report, json_text(result))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--phase", choices=("air", "cut"), required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--machine-snapshot", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = check(args.package, args.fixture, args.machine_snapshot, args.phase)
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        parser.exit(1, f"FRAME PREFLIGHT REJECTED: {exc}\n")
    print(json_text(result))
    print(summary(result, args.phase, args.package, snapshot_path=args.machine_snapshot), file=sys.stderr)
    print("PASS — limited static screen, NOT machining approval")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
