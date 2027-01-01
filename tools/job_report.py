"""Presentation-only summaries of existing CNC review and preflight reports.

Never edits report objects or evidence files. The nested retention check and
general validator have independent scopes; only annotate the generic warning
when the recorded nested screen actually passed.
"""
from __future__ import annotations

import json
from pathlib import Path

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


def summary(report, phase, job):
    job = Path(job)
    lines = []
    if phase == "prepare":
        passed = report.get("status") == "static_screen_passed"
        screens = [("prepare", report.get("validation", {}))]
        retention = report.get("nested_retention")
        source = report.get("source", {}).get("name")
        cam = report.get("cam", {})
        profile = cam.get("profile", {})
        prep = report.get("preparation", {}).get("after", {})
        lines.append(f"PREPARE: {source or 'DXF review'}")
        if prep.get("size_mm"):
            width, height = prep["size_mm"]
            lines.append(f"  Design: {width:g} × {height:g} mm; {prep['contours']} contours "
                         f"({prep['exteriors']} exterior, {prep['holes']} holes)")
        if cam:
            lines.append(f"  CAM: {profile['tool_diameter_mm']:g} mm cutter; stock {profile['stock_thickness_mm']} mm; "
                         f"overcut {profile['overcut_mm']} mm; final Z {cam['final_z_mm']:+g} mm; "
                         f"retract Z {cam['retract_mm']:+g} mm")
            lines.append(f"  Feeds: XY {cam['feed_xy_mm_min']} / Z {cam['feed_z_mm_min']} mm/min; "
                         f"spindle {cam['spindle_rpm']} RPM; stepdown {cam['stepdown_mm']} mm")
        if passed:
            lines.extend((f"  Review file: {job / 'UNAPPROVED_review.nc'}",
                          f"  Detailed evidence: {job / 'review.json'}"))
        else:
            lines.append("  No package published; review the errors below.")
    else:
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
        if phase == "air":
            lines.extend((f"  Air file: {job / 'air_preflight' / 'frame_aircut.nc'}",
                          f"  Detailed evidence: {job / 'start.json'}, {job / 'air_preflight' / 'screen.json'}"))
        else:
            lines.extend((f"  Review file: {job / 'UNAPPROVED_review.nc'}",
                          f"  Detailed evidence: {job / 'end.json'}, {job / 'cut_preflight.json'}"))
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
