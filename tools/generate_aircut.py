#!/usr/bin/env python3
"""Generate a separate spindle-off, elevated copy of a screened DXF2GCODE export."""
from __future__ import annotations

import argparse
import math
import os
import tempfile
from decimal import Decimal
from pathlib import Path

from fixture_geometry import load_fixture
from machine_travel import load_snapshot
from retention_tabs import load_plan
from validate_gcode import Limits, parse_line, validate
from stock_profile import DEFAULT_THICKNESS_MM, DEFAULT_OVERCUT_MM, final_z_for_stock


def number(value):
    # Fixed-point output (GRBL does not accept exponent syntax).
    out = format(Decimal(str(value)), "f")
    return out.rstrip("0").rstrip(".") if "." in out else out


def require_pass(report, label):
    if not report.passed:
        finding = report.errors[0]
        raise ValueError(f"{label} rejected at line {finding.line}: {finding.message}")


def generate(text, offset, limits, tab_plan=None, machine=None):
    if not math.isfinite(offset) or offset <= 0:
        raise ValueError("Z offset must be finite and positive")
    if limits.fixture is None:
        raise ValueError("A measured fixture is required for air-cut generation")
    if "AIR CUT ONLY" in text:
        raise ValueError("Input is already marked as an air cut")
    original = validate(text, limits, tab_plan, machine=machine)
    require_pass(original, "Original cutting file")
    lines = ["(AIR CUT ONLY - NOT A MACHINING PROGRAM)",
             f"(All explicit Z targets raised by {number(offset)} mm)",
             "(Verify setup and travel; keep spindle disabled)", "M5 S0"]
    for raw in text.splitlines():
        words, _ = parse_line(raw)
        if not words:
            continue
        block = []
        for key, value in words:
            if key == "Z":
                value = Decimal(str(value)) + Decimal(str(offset))
            elif key == "M" and value == 3:
                value = 5
            elif key == "S":
                value = 0
            block.append(key + number(value))
        lines.append(" ".join(block))
    result = "\n".join(lines) + "\n"
    screened = validate(result, limits, machine=machine, air_offset=offset)
    require_pass(screened, "Elevated air-cut file")
    if (screened.moves, screened.arc_moves) != (original.moves, original.arc_moves):
        raise ValueError("Unexpected motion-count change")
    return result, original, screened


def write_new(path, text):
    # Write in the destination directory, then publish using link (no overwrite,
    # including symlinks or hardlinks to source). Never leave a partial final file.
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", newline="\n",
                                     dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
        try:
            temp.write(text)
            temp.close()
            os.link(tmp, path)
        finally:
            tmp.unlink()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path, help="New file (never overwrites an existing path)")
    p.add_argument("--z-offset-mm", type=float, help="default: at least 1 mm above stock at permitted deepest Z")
    p.add_argument("--stock-thickness-mm", default=DEFAULT_THICKNESS_MM)
    p.add_argument("--overcut-mm", default=DEFAULT_OVERCUT_MM)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--tab-plan", type=Path)
    p.add_argument("--require-tabs", action="store_true")
    p.add_argument("--machine-snapshot", type=Path)
    p.add_argument("--require-machine", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.require_tabs and not a.tab_plan:
            raise ValueError("--require-tabs needs --tab-plan")
        if a.require_machine and not a.machine_snapshot:
            raise ValueError("--require-machine needs --machine-snapshot")
        if a.output.exists() or a.output.is_symlink():
            raise ValueError("Output already exists; choose a new file")
        fixture = load_fixture(a.fixture)
        plan = load_plan(a.tab_plan) if a.tab_plan else None
        machine = load_snapshot(a.machine_snapshot) if a.machine_snapshot else None
        final_z = final_z_for_stock(a.stock_thickness_mm, a.overcut_mm)
        offset = float(Decimal("1") - final_z) if a.z_offset_mm is None else a.z_offset_mm
        text, original, screened = generate(a.source.read_text(encoding="utf-8-sig"),
            offset, Limits(fixture=fixture,min_z=float(final_z)), plan, machine)
        write_new(a.output, text)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        p.exit(2, f"Air cut not generated: {exc}\n")
    print(f"Created {a.output} — spindle-off air cut, NOT machining approval")
    print(f"Motion blocks: {screened.moves}; arcs: {screened.arc_moves}; work bounds: {screened.bounds}")
    if screened.machine_screen:
        print(f"Machine swept bounds: {screened.machine_screen['swept_bounds_mm']}")
    else:
        print("WARNING: No machine snapshot; travel not screened")
    for label, report in (("Source", original), ("Air cut", screened)):
        for finding in report.warnings:
            print(f"WARNING ({label}): {finding.message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
