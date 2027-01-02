"""Presentation-only summaries of existing CNC review and preflight reports.

Never edits report objects or evidence files. The nested retention check and
general validator have independent scopes; only annotate the generic warning
when the recorded nested screen actually passed.
"""
from __future__ import annotations

import json
from pathlib import Path
from job_paths import JobPaths

NO_TAB_PLAN = "No retention tab plan supplied; tab presence and survival not screened."


def add_report_argument(parser):
    parser.add_argument("--json", action="store_true", help=(
        "print the full JSON report on stdout instead of the human-readable summary "
        "(does not change saved evidence or validation)"))


def _xyz(values):
    return ", ".join(f"{axis}{value:.3f}" for axis, value in zip("XYZ", values))


def _findings(screens, retention):
    # Deduplicate only identical findings; retain stage labels and line numbers.
    # The generic tab warning refers to the general validator's own check, not
    # the independently recorded nested-retention screen.
    findings = {}
    for stage, screen in screens:
        for severity in ("errors", "warnings"):
            for finding in screen.get(severity, ()):
                line, message = finding["line"], finding["message"]
                if severity == "warnings" and message == NO_TAB_PLAN and retention and retention.get("passed") is True:
                    message = ("General validator did not run its tab-plan check; separate nested retention "
                               "screen passed for the cutting program only. Verify physical tab strength and survival.")
                key = (severity, line, message)
                findings.setdefault(key, []).append(stage)
    for (severity, line, message), stages in findings.items():
        location = f", line {line}" if line else ""
        yield f"{severity[:-1].upper()} [{'/'.join(stages)}{location}]: {message}"


def _files(paths, phase, snapshot_path=None):
    yield f"  Milling file (unapproved): {paths.milling}"
    if phase == "prepare":
        yield f"  Review: {paths.review}"
        yield f"  CAM log: {paths.log}"
        for name in ("source.dxf", "prepared_review.dxf", "fixture.json", "nested_tab_plan.json"):
            if (paths.root / name).is_file():
                yield f"  Input: {paths.root / name}"
        if paths.machine.is_file():
            yield f"  Preparation snapshot: {paths.machine}"
    else:
        yield f"  Air file (spindle off): {paths.air}"
        snapshot = paths.start if phase == "air" else paths.end
        yield f"  Snapshot: {snapshot_path if paths.legacy and snapshot_path else snapshot}"
        yield f"  Preflight: {paths.air_report if phase == 'air' else paths.cut_report}"
        yield "  Verify physical setup and supervised spindle-off air cut before cutting."


def coupon_summary(review, result, phase, paths):
    path = review["path"]
    profile = review["profile"]
    lines = [
        f"{phase.upper()} POCKET COUPON: {paths.root}",
        f"  Tool {profile['tool_diameter_mm']} mm, stock {profile['stock_thickness_mm']} mm, "
        f"final Z {review['final_z_mm']:+g} mm, retract Z {review['retract_mm']:+g} mm, "
        f"stepdown {review['stepdown_mm']} mm",
        f"  XY/Z {review['xy_mm_min']}/{review['z_mm_min']} mm/min, {review['rpm']} RPM, "
        f"{review['spindle_strategy']} ({path['spindle_cycles']} spindle cycles)",
        f"  Exact path PASS, {path['rings']} rings, {path['tabs']} nominal exterior tabs",
    ]
    if "linking" in review:
        height = review["local_clearance_mm"]
        detail = f"Z {height:+g} mm" if height is not None else "at cutting depth"
        lines.append(f"  EXPERIMENTAL {review['linking']}: {path['links']} links {detail}, "
                     f"{path['transfers']} full-height transfers. Verify clearance and chip removal.")
    screens = [("cut", result["cut_screen"])]
    if phase != "prepare":
        screens.append(("air", result["air_screen"]))
        lines.append(f"  Air offset {result['air_offset_mm']:+g} mm, "
                     f"G54 offset (mm) {_xyz(result['snapshot']['g54_xyz_mm'])}")
    lines.extend(_files(paths, phase))
    lines.extend(_screen_details(screens))
    lines.extend(_findings(screens, None))
    lines.append("PASS — limited static screen only, NOT machining approval")
    return "\n".join(lines)


def summary(report, phase, job, *, snapshot_path=None):
    job = Path(job)
    lines = []
    if phase == "prepare":
        passed = report.get("status") == "static_screen_passed"
        screens = [("prepare", report.get("validation", {}))]
        retention = report.get("nested_retention")
        source = report.get("source", {}).get("name")
        cam = report.get("cam", {})
        prep = report.get("preparation", {}).get("after", {})
        lines.append(f"PREPARE: {source or 'DXF review'}")
        if prep.get("size_mm"):
            width, height = prep["size_mm"]
            lines.append(f"  Design: {width:g} × {height:g} mm; {prep['contours']} contours "
                         f"({prep['exteriors']} exterior, {prep['holes']} holes)")
        if passed:
            lines.extend(_files(JobPaths(job), phase))
        else:
            lines.append("  No package published; review the errors below.")
    else:
        cam = report.get("cam")
        screens = [("cut", report["cut_screen"]), ("air", report["air_screen"])]
        retention = report.get("retention")
        passed = all(screen.get("passed") is True for _, screen in screens) and bool(
            retention and retention.get("passed") is True)
        snap = report["snapshot"]
        lines.extend((
            f"{phase.upper()} PREFLIGHT: {job}",
            f"  Captured controller: {snap['controller_state']}, {snap['coordinate_system']}; "
            f"machine position (mm): {_xyz(snap['mpos_xyz_mm'])}",
            f"  G54 offset (mm): {_xyz(snap['g54_xyz_mm'])}",
            f"  Cutting final Z {report['final_z_mm']:+g} mm; air offset {report['air_offset_mm']:+g} mm",
        ))
        lines.extend(_files(JobPaths.existing(job), phase, snapshot_path))
    if cam:
        profile = cam["profile"]
        lines.append(f"  CAM: {profile['tool_diameter_mm']:g} mm cutter; stock {profile['stock_thickness_mm']} mm; "
                         f"overcut {profile['overcut_mm']} mm; final Z {cam['final_z_mm']:+g} mm; "
                         f"retract Z {cam['retract_mm']:+g} mm")
        lines.append(f"  Feeds: XY {cam['feed_xy_mm_min']} / Z {cam['feed_z_mm_min']} mm/min; "
                         f"spindle {cam['spindle_rpm']} RPM; stepdown {cam['stepdown_mm']} mm")
    lines.extend(_screen_details(screens))
    if retention and retention.get("passed") is True:
        contours = retention.get("contours", [])
        tabs = sum(len(c["tabs"]) for c in contours)
        lines.append(f"  Nested retention: nominal screen PASS on cutting program ({len(contours)} contours, {tabs} tabs)")
    elif retention:
        lines.append("  Nested retention: FAILED or NOT SCREENED")
        lines.extend(f"    {issue}" for issue in retention.get("issues", []))
    else:
        lines.append("  Nested retention: NOT SCREENED; plan and verify retention before any cut.")
    lines.extend(_findings(screens, retention))
    lines.append("PASS — limited static screen only; NOT machining approval" if passed else
                 "REJECTED — NOT machining approval")
    return "\n".join(lines)


def print_report(report, phase, job, *, full_json=False):
    if full_json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        print(summary(report, phase, job))


def _screen_details(screens):
    lines = []
    for stage, screen in screens:
        if screen.get("fixture_id"):
            fixture = f"; fixture {screen['fixture_id']}"
        else:
            fixture = ""
        if screen.get("bounds") is not None:
            bounds = screen["bounds"]
            lines.append(f"  {stage.capitalize()} path: {screen['moves']} motion blocks, {screen['arc_moves']} arcs; "
                         f"Z {bounds[2]:+g} to {bounds[5]:+g} mm{fixture}")
        machine = screen.get("machine_screen")
        if machine is None:
            lines.append(f"  {stage.capitalize()} machine travel: NOT SCREENED (no machine snapshot)")
        else:
            state = "PASS" if machine.get("passed") is True else "FAIL"
            lines.append(f"  {stage.capitalize()} machine travel: {state} ({machine['bounds_status']}; supplied bounds only)")
    return lines
