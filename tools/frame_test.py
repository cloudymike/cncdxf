#!/usr/bin/env python3
"""Offline, exact-reference nested design preflight; never authorizes motion."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from fixture_geometry import load_fixture
from generate_aircut import generate, write_new, require_pass
from machine_travel import load_snapshot
from nested_candidates import reference_pair
from nested_retention import load_plan, screen, depths_for_overcut
from validate_gcode import Limits, validate

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "designs/examples/05_decorative_frame.dxf"
PLAN = ROOT / "config/tabs/05_decorative_frame_nested.json"
NC = "UNAPPROVED_review.nc"
AIR = "frame_aircut.nc"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(value):
    return json.dumps(value, indent=2, allow_nan=False) + "\n"


def check(package, fixture_path, snapshot_path, phase):
    """Read only existing inputs; generate separate air file or re-screen cutting file.

    Hashes detect accidental changes, not malicious replacement or physical state.
    """
    package, fixture_path, snapshot_path = map(Path, (package, fixture_path, snapshot_path))
    report = read_json(package / "review.json")
    if (report["schema_version"], report["status"], report["machining_approved"]) != (1, "static_screen_passed", False):
        raise ValueError("Expected a passing, unapproved review package")
    expected = {NC, "prepared_review.dxf", "fixture.json", "nested_tab_plan.json", "cam.log"}
    if not expected <= report["artifacts"].keys():
        raise ValueError("Missing required review artifacts")
    # Only read known filenames; never follow arbitrary manifest paths.
    artifacts = {}
    for name in expected | ({"machine_snapshot.json"} if "machine_snapshot.json" in report["artifacts"] else set()):
        data = (package / name).read_bytes()
        if digest(data) != report["artifacts"][name]["sha256"]:
            raise ValueError(f"Review artifact hash changed: {name}")
        artifacts[name] = data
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
    offset = 3.0 if final_z == -2.0 else 3.1
    fixture = load_fixture(fixture_path)
    if fixture.tool_diameter_mm != 1.6 or fixture.stock_top_above_spoilboard_mm <= -final_z:
        raise ValueError("Expected 1.6 mm tool and sufficient backed stack")
    snapshot = load_snapshot(snapshot_path)
    snapshot_bytes = snapshot_path.read_bytes()
    code = artifacts[NC].decode("utf-8")
    limits = Limits(fixture=fixture, min_z=final_z)
    retention = screen(code, selected_plan, overcut_mm=profile["overcut_mm"])
    if not retention["passed"]:
        raise ValueError("Nested retention failed: " + "; ".join(retention["issues"]))
    original = validate(code, limits, machine=snapshot)
    require_pass(original, "Original cutting file")
    result = {
        "phase": phase, "machining_approved": False, "final_z_mm": final_z, "air_offset_mm": offset,
        "warning": "Limited static screen only; operator preflight and physical checks required.",
        "cut_sha256": digest(artifacts[NC]), "fixture_sha256": digest(artifacts["fixture.json"]),
        "plan_sha256": digest(artifacts["nested_tab_plan.json"]),
        "review_sha256": digest((package / "review.json").read_bytes()),
        "snapshot_sha256": digest(snapshot_bytes), "snapshot": read_json(snapshot_path),
        "retention": retention, "cut_screen": {"passed": original.passed, **asdict(original)},
    }
    if phase == "air":
        air, _, swept = generate(code, offset, limits, machine=snapshot)
        result.update(air_sha256=digest(air.encode("ascii")), air_screen={"passed": swept.passed, **asdict(swept)})
        # Exclusive directory and publication; a fresh package is required for another air trial.
        evidence = package / "air_preflight"
        evidence.mkdir()
        created = []
        try:
            for name, data in ((AIR, air), ("screen.json", json_text(result))):
                write_new(evidence / name, data)
                created.append(evidence / name)
        except BaseException:
            for path in created:
                path.unlink()
            evidence.rmdir()
            raise
    elif phase == "cut":
        evidence = package / "air_preflight"
        previous = read_json(evidence / "screen.json")
        for key in ("cut_sha256", "fixture_sha256", "plan_sha256", "review_sha256"):
            if previous[key] != result[key]:
                raise ValueError(f"Air-cut evidence does not match current {key}")
        if previous["snapshot"]["g54_xyz_mm"] != list(snapshot.g54):
            raise ValueError("G54 changed since air preflight; repeat review and air cut")
        if any(abs(a-b) > 0.01 for a, b in zip(snapshot.start_work, (0, 0, 12 + offset))):
            raise ValueError(f"Expected fresh idle snapshot at air-cut end X0 Y0 Z{12 + offset:g} (±0.01 mm)")
        # Independently regenerate the exact air copy and prove correspondence.
        air, _, swept = generate(code, offset, limits, machine=snapshot)
        air_bytes = (evidence / AIR).read_bytes()
        if air_bytes != air.encode("ascii") or digest(air_bytes) != previous["air_sha256"]:
            raise ValueError("Air-cut file changed or does not match source")
        result.update(air_sha256=digest(air_bytes), air_screen={"passed": swept.passed, **asdict(swept)})
        write_new(package / "cut_preflight.json", json_text(result))
    else:
        raise ValueError("Unknown phase")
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
    print("PASS — limited static screen, NOT machining approval")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
