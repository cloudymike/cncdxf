#!/usr/bin/env python3
"""Offline job front end: prepare review, parse pasted GRBL state, screen air/cut.
Never connects to a machine or authorizes motion. Final phases support only
the existing exact reference-frame retention workflow.
"""
from __future__ import annotations

import argparse
from datetime import date
import json
import math
from pathlib import Path
import re
import sys

import frame_test
import review_job
from generate_aircut import write_new
from machine_travel import parse_snapshot

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"


def one(lines, pattern, label):
    matches = [m for line in lines if (m := re.fullmatch(pattern, line))]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {label} report")
    return matches[0]


def coordinates(value, label):
    items = value.split(",")
    if len(items) not in (3, 4) or any(not re.fullmatch(NUMBER, item) for item in items):
        raise ValueError(f"Invalid {label} coordinates")
    values = [float(item) for item in items]
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"Non-finite {label} coordinates")
    return values


def snapshot_from_console(console, captured_on):
    """Require a single coherent pasted Idle status, G54/G92/TLO and $G.
    No reliance on guessed missing state. Fourth axis is not used by the
    supported XYZ programs; nonzero G92 on any axis is refused.
    """
    lines = [line.strip() for line in console.splitlines() if line.strip()]
    if any(re.search(r"(?i)(?:^|\s)(?:alarm|error):", line) for line in lines):
        raise ValueError("Controller error/alarm in pasted report")
    status = one(lines, r"<([^<>]+)>", "status").group(1).split("|")
    if status[0] != "Idle":
        raise ValueError("Controller must be Idle")
    fields = {}
    for part in status[1:]:
        key, sep, value = part.partition(":")
        if not sep or key in fields:
            raise ValueError("Malformed or duplicate status field")
        fields[key] = value
    if "MPos" not in fields or "FS" not in fields:
        raise ValueError("Status must include MPos and FS")
    fs = fields["FS"].split(",")
    if len(fs) != 2 or any(not re.fullmatch(NUMBER, v) or float(v) != 0 for v in fs):
        raise ValueError("Reported feed and spindle speed must both be zero")
    mpos = coordinates(fields["MPos"], "MPos")
    g54 = coordinates(one(lines, r"\[G54:([^\]]+)\]", "G54").group(1), "G54")
    g92 = coordinates(one(lines, r"\[G92:([^\]]+)\]", "G92").group(1), "G92")
    if any(g92) or len({len(mpos), len(g54), len(g92)}) != 1:
        raise ValueError("G92 must be zero on every axis and coordinate counts must match")
    tlo = float(one(lines, rf"\[TLO:({NUMBER})\]", "TLO").group(1))
    modal = one(lines, r"\[GC:([^\]]+)\]", "modal $G").group(1).split()
    required = {"G54", "G17", "G21", "G90", "G94", "M5"}
    if not required <= set(modal) or len(modal) != len(set(modal)):
        raise ValueError("Expected G54 G17 G21 G90 G94 M5 modal state")
    # Reject unsupported/conflicting modal words rather than assume they are harmless.
    permitted = required | {"G0","G1","G2","G3","G40","G49","G91.1","M9"}
    if any(word not in permitted and not re.fullmatch(rf"[TFS]{NUMBER}", word) for word in modal):
        raise ValueError("Unexpected modal state")
    for group in ({"G0","G1","G2","G3"},):
        if len(group & set(modal)) != 1:
            raise ValueError("Expected exactly one motion mode")
    for letter in "TFS":
        if sum(word.startswith(letter) for word in modal) > 1:
            raise ValueError("Duplicate modal word")
    result = dict(schema_version=1, captured_on=captured_on, units="mm",
                  controller_state="Idle", coordinate_system="G54",
                  bounds_status="nominal-unverified", g54_xyz_mm=g54[:3],
                  mpos_xyz_mm=mpos[:3], g92_xyz_mm=g92[:3],
                  tool_length_offset_mm=tlo, machine_min_xyz_mm=[0,0,-39],
                  machine_max_xyz_mm=[152,113,0])
    parse_snapshot(result)
    return result


def read_console(path):
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def capture(console, destination, captured_on):
    snapshot = snapshot_from_console(console, captured_on)
    write_new(destination, json.dumps(snapshot, indent=2, allow_nan=False)+"\n")
    return snapshot


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Delegate all existing preparation arguments, including future profile
    # options, directly to the reviewed CLI instead of reimplementing CAM.
    if argv and argv[0] == "prepare":
        return review_job.main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__, epilog=
        "prepare: delegates to review_job (cnc_job.py prepare --help)")
    sub = parser.add_subparsers(dest="phase", required=True)
    snap = sub.add_parser("snapshot", help="parse pasted console to new snapshot")
    snap.add_argument("output", type=Path)
    for phase in ("air", "cut"):
        p = sub.add_parser(phase, help=f"capture fresh snapshot and run frame {phase} preflight")
        p.add_argument("job", type=Path)
        p.add_argument("--fixture", required=True, type=Path)
    for p in sub.choices.values():
        p.add_argument("--console", default="-", help="pasted UGS output file or stdin (-)")
        p.add_argument("--captured-on", default=date.today().isoformat(), help="local date YYYY-MM-DD")
    args = parser.parse_args(argv)
    try:
        if args.phase == "snapshot":
            output = args.output
        else:
            output = args.job / ("start.json" if args.phase == "air" else "end.json")
            if not args.job.is_dir():
                raise ValueError("Expected an existing reviewed job directory")
        snapshot = capture(read_console(args.console), output, args.captured_on)
        if args.phase == "snapshot":
            result = snapshot
        else:
            result = frame_test.check(args.job, args.fixture, output, args.phase)
        print(json.dumps(result, indent=2, allow_nan=False))
        print("Offline only — NOT machining approval", file=sys.stderr)
        return 0
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        print(f"JOB REJECTED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
