#!/usr/bin/env python3
"""Offline, conservative screen of the Cubiko DXF2GCODE export dialect."""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

EPS = 1e-7
WORD = re.compile(r"([A-Za-z])[ \t]*([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))")
TOOL_COMMENT = re.compile(r"^\s*Tool\s+(\d+)\b", re.I)


from fixture_geometry import Clamp, Fixture, load_fixture
from stock_profile import DEFAULT_THICKNESS_MM, DEFAULT_OVERCUT_MM, final_z_for_stock
from retention_tabs import Motion, TabPlan, load_plan, screen_tabs
from spindle_strategy import STRATEGIES, check_strategy, shape_cycles
from machine_travel import MachineSnapshot, load_snapshot


@dataclass(frozen=True)
class Limits:
    xmin: float = 0.0
    xmax: float = 100.0
    ymin: float = 0.0
    ymax: float = 100.0
    min_z: float = float(final_z_for_stock())
    max_z: float = 12.0
    retract: float = 12.0
    max_rpm: float = 10000.0
    max_xy_feed: float = 250.0
    max_z_feed: float = 40.0
    startup_seconds: float = 2.0
    arc_tolerance: float = 0.005
    clamps: tuple[Clamp, ...] = ()
    fixture: Fixture | None = None
    spindle_strategy: str | None = None

    def __post_init__(self):
        if self.spindle_strategy is not None:
            check_strategy(self.spindle_strategy)
        for k, v in vars(self).items():
            if k not in ("clamps", "fixture", "spindle_strategy") and not math.isfinite(v):
                raise ValueError(f"{k} must be finite")
        if self.fixture is not None:
            if self.clamps:
                raise ValueError("Use either a measured fixture or legacy clamp rectangles")
            object.__setattr__(self, "clamps", self.fixture.clamps)
        if not (self.xmin < self.xmax and self.ymin < self.ymax
                and self.min_z < 0 < self.retract <= self.max_z
                and self.retract >= 12 and 0 < self.max_rpm <= 10000
                and 0 < self.max_xy_feed <= 2000 and 0 < self.max_z_feed <= 2000
                and self.startup_seconds >= 0 and 0 < self.arc_tolerance <= 0.01):
            raise ValueError("Invalid limits (retract >= 12, RPM <= 10000, feeds <= 2000)")


@dataclass
class Finding:
    line: int
    message: str


@dataclass
class Report:
    errors: list[Finding] = field(default_factory=list)
    warnings: list[Finding] = field(default_factory=list)
    moves: int = 0
    arc_moves: int = 0
    bounds: list[float] | None = None
    fixture_id: str | None = None
    fixture_measured_on: str | None = None
    fixture_schema_version: int | None = None
    fixture_collision_model: str | None = None
    tab_screen: dict | None = None
    machine_screen: dict | None = None
    air_cut_offset_mm: float | None = None
    cutting_xy_bounds: list[float] | None = None
    cutting_geometry: dict | None = None

    @property
    def passed(self):
        return not self.errors

    def warn(self, line, message):
        if not any(x.message == message for x in self.warnings):
            self.warnings.append(Finding(line, message))

    def include_cutting_xy(self, box):
        if self.cutting_xy_bounds is None:
            self.cutting_xy_bounds = list(box)
        else:
            a = self.cutting_xy_bounds
            self.cutting_xy_bounds = [min(a[0], box[0]), min(a[1], box[1]),
                                      max(a[2], box[2]), max(a[3], box[3])]

    def include(self, box):
        if self.bounds is None:
            self.bounds = list(box)
        else:
            self.bounds = [min(a, b) for a, b in zip(self.bounds[:3], box[:3])] + [
                max(a, b) for a, b in zip(self.bounds[3:], box[3:])]


def parse_line(raw):
    """Return numeric words and comments; accept DXF2GCODE letter/value padding.

    Still reject split numbers, missing values and unsupported tokens.
    """
    comments, code = [], []
    comment = None
    for ch in raw:
        if comment is not None:
            if ch == "(":
                raise ValueError("Nested comment")
            if ch == ")":
                comments.append("".join(comment))
                comment = None
            else:
                comment.append(ch)
        elif ch == "(":
            comment = []
        elif ch == ")":
            raise ValueError("Unmatched comment terminator")
        elif ch == ";":
            break
        else:
            code.append(ch)
    if comment is not None:
        raise ValueError("Unclosed comment")
    text = "".join(code)
    words = []
    pos = 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        match = WORD.match(text, pos)
        if not match:
            raise ValueError(f"Unsupported or malformed token near {text[pos:pos+16]!r}")
        key, value = match.group(1).upper(), float(match.group(2))
        if not math.isfinite(value):
            raise ValueError("Non-finite word")
        words.append((key, value))
        pos = match.end()
    return words, comments


def arc_box(x, y, u, v, i, j, cw, tol):
    cx, cy = x + i, y + j
    r = math.hypot(i, j)
    r_end = math.hypot(u - cx, v - cy)
    if not math.isfinite(r + r_end) or r <= EPS or abs(r - r_end) > tol:
        raise ValueError("Arc has zero radius or mismatched endpoint radius")
    a, b = math.atan2(y - cy, x - cx), math.atan2(v - cy, u - cx)
    tau = 2 * math.pi
    full = math.hypot(x - u, y - v) <= EPS
    sweep = (a - b if cw else b - a) % tau
    points = [(x, y), (u, v)]
    # Use the larger endpoint radius conservatively when rounded coordinates differ.
    r = max(r, r_end)
    for q in (0, math.pi/2, math.pi, 3*math.pi/2):
        distance = (a - q if cw else q - a) % tau
        if full or distance <= sweep + EPS:
            points.append((cx + r * math.cos(q), cy + r * math.sin(q)))
    return (min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points))


def validate(text: str, limits: Limits | None = None, tab_plan: TabPlan | None = None,
             *, machine: MachineSnapshot | None = None, air_offset: float | None = None,
             outer_profile_tool_diameter_mm: float | None = None) -> Report:
    """Fail closed on the first unsupported/unsafe block; never sends commands."""
    lim = limits or Limits()
    report = Report(air_cut_offset_mm=air_offset)
    if outer_profile_tool_diameter_mm is not None:
        if (not math.isfinite(outer_profile_tool_diameter_mm) or outer_profile_tool_diameter_mm <= 0
                or air_offset is not None):
            raise ValueError("Outside profile estimate requires a positive finite diameter and original cutting file")
        if lim.fixture and abs(lim.fixture.tool_diameter_mm - outer_profile_tool_diameter_mm) > EPS:
            raise ValueError("Outside profile estimate diameter differs from fixture")
    air_min_z = None
    if air_offset is not None:
        if (not math.isfinite(air_offset) or air_offset <= 0
                or lim.min_z + air_offset < 1.0 - EPS
                or not math.isfinite(lim.max_z + air_offset)
                or lim.max_z + air_offset > 39):
            raise ValueError("Air offset must leave at least 1 mm above stock at the minimum permitted cutting depth and keep maximum work Z <= 39 mm")
        if tab_plan is not None:
            raise ValueError("Retention tab plans apply to the original cutting file, not the air cut")
        air_min_z = lim.min_z + air_offset
        # Keep the source profile's negative min_z for Limits invariants; the
        # air-specific check below requires every programmed Z to be >= +1.
        lim = replace(lim, max_z=lim.max_z + air_offset,
                      retract=lim.retract + air_offset,
                      clamps=() if lim.fixture else lim.clamps)
        report.warn(0, "Air-cut screen only; spindle must remain disabled, and actual first lift, probe assembly, travel and clearance must be independently verified.")
    if machine is not None:
        report.machine_screen = {
            "captured_on": machine.captured_on, "bounds_status": machine.bounds_status,
            "g54_xyz_mm": list(machine.g54), "start_mpos_xyz_mm": list(machine.mpos),
            "limits_min_xyz_mm": list(machine.lower), "limits_max_xyz_mm": list(machine.upper),
            "swept_bounds_mm": list(machine.mpos + machine.mpos), "passed": False}
        report.warn(0, "Machine-coordinate checks use a supplied snapshot, not live controller state; verify fresh homed position, G54, G92/TLO and actual travel before motion.")
        if machine.bounds_status == "nominal-unverified":
            report.warn(0, "Machine bounds are nominal assumptions, not measured physical travel.")
        if air_offset is not None and machine.start_work[2] < 1.0 - EPS:
            report.errors.append(Finding(0, "Air cut starting position must already be at least 1 mm above stock"))
            return report
    report.warn(0, "Static work-coordinate checks only; verify actual G54, machine travel, stock, tool/holder, retention and air cut.")
    if not lim.clamps:
        report.warn(0, "No measured clamp footprints supplied; clamp collision screening unavailable.")
    else:
        report.warn(0, "Clamp screening uses conservative rectangular swept bounds, not a 3D holder or machine model.")
    if lim.fixture:
        report.fixture_id = lim.fixture.fixture_id
        report.fixture_measured_on = lim.fixture.measured_on
        report.fixture_schema_version = lim.fixture.schema_version
        report.fixture_collision_model = lim.fixture.collision_model
        if lim.fixture.schema_version == 2:
            report.warn(0, "Height-aware screen assumes the lower assembly is bounded by the cutter/shank radius and the upper assembly by the recorded envelope; verify stick-out, all wider components and actual tool setup.")
        report.warn(0, "Fixture dimensions are user measurements, not independently verified; remeasure after moving clamps or changing stock/tool.")
        report.warn(0, "Initial XY/Z position is unknown; the first lift and actual starting position require independent manual clearance verification.")
    tab_motions = []
    if tab_plan is not None:
        report.tab_screen = {"plan_id": tab_plan.plan_id, "passed": False, "not_run": True}
        report.warn(0, "Retention tab screen checks a restricted programmed path and nominal dimensions only; verify actual material, tool diameter and retention strength.")
        if lim.fixture and abs(lim.fixture.tool_diameter_mm - tab_plan.diameter) > EPS:
            report.errors.append(Finding(0, "Retention tab plan tool diameter differs from measured fixture"))
            return report
    else:
        report.warn(0, "No retention tab plan supplied; tab presence and survival not screened.")
    x = y = z = None
    motion = feed = speed = None
    spindle = ended = False
    explicit_spindle_stop = False
    dwell = 0.0
    modes = set()
    tool_id = None
    required = {17, 21, 54, 90, 94}
    allowed_g = required | {0, 1, 2, 3, 4, 40, 91.1}
    allowed_m = {2, 3, 5, 30}
    native_blocks = []
    for line, raw in enumerate(text.splitlines(), 1):
        try:
            words, comments = parse_line(raw)
            for comment in comments:
                m = TOOL_COMMENT.match(comment)
                if m:
                    candidate = int(m.group(1))
                    if tool_id is not None and candidate != tool_id:
                        raise ValueError("Different tool identifiers in comments; single-tool file required")
                    tool_id = candidate
            if not words:
                continue
            if lim.spindle_strategy and air_offset is None:
                native_blocks.append((line, words))
            if ended:
                raise ValueError("Commands after program end")
            g, m, w = [], [], {}
            for key, value in words:
                if key == "G":
                    if value not in allowed_g:
                        raise ValueError(f"Unsupported G{value:g}")
                    g.append(value)
                elif key == "M":
                    if value not in allowed_m:
                        raise ValueError(f"Unsupported M{value:g}")
                    m.append(value)
                elif key in "XYZIJFSP" and key not in w:
                    w[key] = value
                else:
                    raise ValueError(f"Unsupported or duplicate word {key}")
            if len(set(g)) != len(g) or len(set(m)) != len(m):
                raise ValueError("Duplicate G or M command")
            active = [v for v in g if v in (0, 1, 2, 3)]
            if len(active) > 1 or (4 in g and active):
                raise ValueError("Conflicting motion commands")
            if 3 in m and 5 in m or 2 in m and 30 in m:
                raise ValueError("Conflicting M commands")
            modes.update(g)
            if active:
                motion = active[0]
            if "F" in w:
                feed = w["F"]
                if not 0 < feed <= max(lim.max_xy_feed, lim.max_z_feed):
                    raise ValueError("Feed outside configured screening limits")
            if "S" in w:
                new_speed = w["S"]
                if not 0 <= new_speed <= lim.max_rpm:
                    raise ValueError("Spindle command outside configured range")
                if spindle and new_speed != speed:
                    raise ValueError("Speed changes with spindle running are outside this export dialect")
                speed = new_speed
            if air_offset is not None and (3 in m or w.get("S", 0) != 0):
                raise ValueError("Air-cut mode forbids spindle start and nonzero S")
            if 3 in m:
                if speed is None or speed <= 0:
                    raise ValueError("M3 without positive verified S command")
                spindle = True
                dwell = 0.0
            if 5 in m:
                explicit_spindle_stop = True
                spindle = False
                dwell = 0.0
            has_motion = any(k in w for k in "XYZIJ")
            if 4 in g:
                if has_motion or m or "P" not in w or not 0 <= w["P"] <= 60:
                    raise ValueError("G4 requires P seconds (0–60), without motion or M commands")
                if spindle:
                    dwell += w["P"]
            elif "P" in w:
                raise ValueError("P word without G4")
            if has_motion:
                if air_offset is not None and not explicit_spindle_stop:
                    raise ValueError("Air cut requires explicit M5 before motion")
                if m:
                    raise ValueError("Mixed M command and motion is outside this export dialect")
                if not required <= modes:
                    raise ValueError("Explicit G21 G90 G17 G54 G94 required before motion")
                if motion is None:
                    raise ValueError("Coordinates without an established motion mode")
                nx, ny, nz = w.get("X", x), w.get("Y", y), w.get("Z", z)
                xy = "X" in w or "Y" in w or motion in (2, 3)
                if nz is None:
                    raise ValueError("Motion before explicit Z positioning")
                if air_min_z is not None and nz < air_min_z - EPS:
                    raise ValueError("Air-cut target below shifted profile minimum clearance")
                if not lim.min_z - EPS <= nz <= lim.max_z + EPS:
                    raise ValueError(f"Z target {nz:g} outside configured work-Z range")
                if x is None or y is None:
                    if xy and (motion != 0 or nx is None or ny is None or z is None or min(z, nz) < lim.retract - EPS):
                        raise ValueError("First XY positioning must be a high rapid after an explicit Z lift")
                    if not xy and (motion != 0 or nz < lim.retract - EPS):
                        raise ValueError("Unknown XY: only a high Z rapid is permitted before XY positioning")
                lowz = min(z, nz) if z is not None else nz
                highz = max(z, nz) if z is not None else nz
                if lim.fixture and xy and (x is None or y is None):
                    if lowz <= lim.fixture.minimum_clearance_z + EPS:
                        raise ValueError("First XY rapid from unknown position does not clear every fixture obstacle")
                if motion == 0:
                    if xy and lowz < lim.retract - EPS:
                        raise ValueError("Rapid XY motion below required retract (including combined XYZ)")
                    if nz < -EPS:
                        raise ValueError("Rapid Z target below stock surface")
                else:
                    if feed is None:
                        raise ValueError("Feed motion without F")
                    if xy and feed > lim.max_xy_feed + EPS:
                        raise ValueError("XY feed exceeds screening limit")
                    if "Z" in w and feed > lim.max_z_feed + EPS:
                        raise ValueError("Z feed exceeds screening limit")
                    if lowz < -EPS:
                        if not spindle or speed is None or speed <= 0:
                            raise ValueError("Below-surface feed motion without active spindle")
                        if dwell + EPS < lim.startup_seconds:
                            raise ValueError("Insufficient programmed spindle startup dwell before cut")
                if motion in (2, 3):
                    if x is None or y is None or nx is None or ny is None or "Z" in w:
                        raise ValueError("Only planar XY arcs with known start are supported")
                    if not ("I" in w or "J" in w):
                        raise ValueError("Arc requires incremental I/J center")
                    bx, by, ex, ey = arc_box(x, y, nx, ny, w.get("I", 0), w.get("J", 0), motion == 2, lim.arc_tolerance)
                    report.arc_moves += 1
                else:
                    if "I" in w or "J" in w:
                        raise ValueError("I/J outside arc")
                    if nx is not None and ny is not None:
                        bx, by, ex, ey = min(nx,x if x is not None else nx), min(ny,y if y is not None else ny), max(nx,x if x is not None else nx), max(ny,y if y is not None else ny)
                if nx is not None and ny is not None:
                    if bx < lim.xmin - EPS or ex > lim.xmax + EPS or by < lim.ymin - EPS or ey > lim.ymax + EPS:
                        raise ValueError("XY swept bounds outside configured work-coordinate rectangle")
                    for n, clamp in enumerate(lim.clamps, 1):
                        # Arc endpoints may have rounded, slightly different radii.
                        padding = lim.arc_tolerance if motion in (2, 3) else EPS
                        if lim.fixture:
                            component = lim.fixture.collision_component(clamp, bx, by, ex, ey, lowz, padding)
                        else:
                            component = "full envelope" if clamp.intersects_swept_box(bx, by, ex, ey, lowz, padding) else None
                        if component:
                            label = f" {clamp.name}" if clamp.name is not None else f" {n}"
                            raise ValueError(f"Potential clamp{label} intersection ({component}; conservative swept rectangle)")
                    report.include((bx, by, lowz, ex, ey, highz))
                    if motion != 0 and xy and lowz < -EPS and (motion in (2, 3) or x != nx or y != ny):
                        report.include_cutting_xy((bx, by, ex, ey))
                if machine is not None:
                    sx, sy, sz = machine.start_work
                    px, py, pz = (sx if x is None else x, sy if y is None else y,
                                  sz if z is None else z)
                    tx, ty = px if nx is None else nx, py if ny is None else ny
                    if motion in (2, 3):
                        # Use the same swept arc bounds, with the rounding tolerance.
                        mx0, my0, mx1, my1 = (bx-lim.arc_tolerance, by-lim.arc_tolerance,
                                              ex+lim.arc_tolerance, ey+lim.arc_tolerance)
                    else:
                        mx0, my0, mx1, my1 = min(px,tx), min(py,ty), max(px,tx), max(py,ty)
                    box = machine.machine_box((mx0, my0, min(pz,nz),
                                               mx1, my1, max(pz,nz)))
                    old = report.machine_screen["swept_bounds_mm"]
                    report.machine_screen["swept_bounds_mm"] = [
                        min(a,b) for a,b in zip(old[:3],box[:3])] + [
                        max(a,b) for a,b in zip(old[3:],box[3:])]
                if tab_plan is not None:
                    tab_motions.append(Motion(line, motion, (x,y,z), (nx,ny,nz),
                                              (w.get("I",0),w.get("J",0))))
                x, y, z = nx, ny, nz
                report.moves += 1
            elif active and motion in (2, 3):
                raise ValueError("Arc motion without geometry")
            if 2 in m or 30 in m:
                if spindle:
                    raise ValueError("Program end with spindle still commanded on")
                if z is None or z < lim.retract - EPS:
                    raise ValueError("Program end below retract or unknown Z")
                ended = True
        except ValueError as exc:
            report.errors.append(Finding(line, str(exc)))
            return report
    if native_blocks:
        try:
            shape_cycles(native_blocks, lim.spindle_strategy)
        except ValueError as exc:
            report.errors.append(Finding(0, str(exc)))
    if not report.moves:
        report.errors.append(Finding(0, "No motion blocks found"))
    if not ended:
        report.errors.append(Finding(0, "Missing M2/M30 program end"))
    if tool_id is None:
        report.warn(0, "No recognized tool-ID comment; installed physical tool must be verified.")
    if tab_plan is not None and not report.errors:
        report.tab_screen, error = screen_tabs(tab_motions, tab_plan)
        if error is not None:
            report.errors.append(Finding(*error))
    if report.machine_screen is not None:
        report.machine_screen["passed"] = report.passed
    if report.passed and report.cutting_xy_bounds is not None:
        x0,y0,x1,y1 = report.cutting_xy_bounds
        g = {"tool_center_xy_bounds_mm": [x0,y0,x1,y1],
             "width_mm": x1-x0, "height_mm": y1-y0,
             "center_xy_mm": [(x0+x1)/2,(y0+y1)/2],
             "center_path_margins_to_configured_rectangle_mm": {
                 "left":x0-lim.xmin,"right":lim.xmax-x1,
                 "bottom":y0-lim.ymin,"top":lim.ymax-y1}}
        if outer_profile_tool_diameter_mm is not None:
            diameter = outer_profile_tool_diameter_mm
            radius = diameter/2
            g["nominal_cutter_edge_margins_to_configured_rectangle_mm"] = {
                k: v-radius for k,v in g["center_path_margins_to_configured_rectangle_mm"].items()}
            if min(x1-x0,y1-y0) <= diameter:
                report.warn(0, "Outside profile estimate unavailable: toolpath bounds too small")
            else:
                g["estimated_single_outside_part_xy_bounds_mm"] = [x0+radius,y0+radius,x1-radius,y1-radius]
                g["estimated_single_outside_part_width_height_mm"] = [x1-x0-diameter,y1-y0-diameter]
                report.warn(0, "Outside part estimate assumes one closed, correctly compensated exterior profile; not inferred or verified from G-code")
        report.cutting_geometry = g
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    for name in ("xmin", "xmax", "ymin", "ymax", "max_z", "retract", "max_rpm", "max_xy_feed", "max_z_feed", "startup_seconds", "arc_tolerance"):
        p.add_argument("--" + name.replace("_", "-"), type=float, default=getattr(Limits(), name))
    p.add_argument("--min-z", type=float, help="Explicit minimum work Z (overrides default profile)")
    p.add_argument("--stock-thickness-mm", help="Measured stock thickness for calculated minimum Z")
    p.add_argument("--overcut-mm", help="Proposed backing penetration for calculated minimum Z")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--clamps", type=Path, help="Legacy JSON list of work-coordinate clamp rectangles and margins")
    group.add_argument("--fixture", type=Path, help="Measured four-clamp fixture JSON (recommended)")
    p.add_argument("--require-fixture", action="store_true", help="Fail if a measured fixture file is not supplied")
    p.add_argument("--tab-plan", type=Path, help="Explicit schema-1 or schema-2 rectangular retention tab plan JSON")
    p.add_argument("--require-tabs", action="store_true", help="Fail if no retention tab plan is supplied")
    p.add_argument("--machine-snapshot", type=Path, help="Fresh offline machine-coordinate snapshot")
    p.add_argument("--require-machine", action="store_true", help="Fail if no machine snapshot supplied")
    p.add_argument("--spindle-strategy", choices=STRATEGIES,
                   help="Additionally require exact Cubiko batch spindle boundaries on cutting files")
    p.add_argument("--air-cut-offset-mm", type=float, help="Screen an elevated spindle-off file; limits refer to source profile")
    p.add_argument("--outer-profile-tool-diameter-mm", type=float, help="Opt-in nominal part bounds estimate; only for a single closed external compensated contour")
    p.add_argument("--json", action="store_true", help="JSON findings to stdout")
    a = p.parse_args(argv)
    try:
        options = vars(a).copy()
        path, clamp_path, as_json = options.pop("file"), options.pop("clamps"), options.pop("json")
        fixture_path, require_fixture = options.pop("fixture"), options.pop("require_fixture")
        thickness, overcut = options.pop("stock_thickness_mm"), options.pop("overcut_mm")
        tab_path, require_tabs = options.pop("tab_plan"), options.pop("require_tabs")
        machine_path, require_machine = options.pop("machine_snapshot"), options.pop("require_machine")
        air_offset = options.pop("air_cut_offset_mm")
        outside_diameter = options.pop("outer_profile_tool_diameter_mm")
        if require_machine and not machine_path:
            raise ValueError("--require-machine needs --machine-snapshot")
        machine = load_snapshot(machine_path) if machine_path else None
        if require_tabs and not tab_path:
            raise ValueError("--require-tabs needs --tab-plan")
        tab_plan = load_plan(tab_path) if tab_path else None
        if tab_plan is not None and thickness is not None and abs(float(thickness) - tab_plan.stock) > EPS:
            raise ValueError("Explicit stock thickness differs from retention tab plan")
        if options["min_z"] is not None and (thickness is not None or overcut is not None):
            raise ValueError("Use --min-z or stock thickness/overcut, not both")
        if options["min_z"] is None:
            options["min_z"] = float(final_z_for_stock(
                DEFAULT_THICKNESS_MM if thickness is None else thickness,
                DEFAULT_OVERCUT_MM if overcut is None else overcut))
        if require_fixture and not fixture_path:
            raise ValueError("--require-fixture needs --fixture with a measured file")
        if fixture_path:
            options["fixture"] = load_fixture(fixture_path)
        if clamp_path:
            raw = json.loads(clamp_path.read_text())
            if not isinstance(raw, list) or not raw:
                raise ValueError("Clamp JSON must contain a nonempty list")
            options["clamps"] = tuple(Clamp(**item) for item in raw)
        result = validate(path.read_text(encoding="utf-8-sig"), Limits(**options), tab_plan, machine=machine, air_offset=air_offset, outer_profile_tool_diameter_mm=outside_diameter)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        p.exit(2, f"Input error: {exc}\n")
    if as_json:
        from dataclasses import asdict
        print(json.dumps({**asdict(result), "passed_static_screen": result.passed}, indent=2, allow_nan=False))
    else:
        print("PASS — limited static screen, NOT machining approval" if result.passed else "FAIL — do not run")
        if result.fixture_id:
            print(f"Fixture: {result.fixture_id} (measured {result.fixture_measured_on}; schema {result.fixture_schema_version}, {result.fixture_collision_model})")
        print(f"Motion blocks: {result.moves}; arcs: {result.arc_moves}")
        if result.tab_screen is not None:
            ts = result.tab_screen
            print(f"Retention tabs: {ts['plan_id']} — " + ("PASS (nominal only)" if ts["passed"] else "NOT PASSED"))
            if ts.get("passed"):
                print(f"Verified passes: {ts['pass_count']}; tab traverses: {ts['verified_tab_traverses']}")
                for tab in ts["tabs"]:
                    print(f"  {tab['side']} {tab['start_mm']:g}–{tab['end_mm']:g}: span {tab['programmed_span_mm']:g} mm; nominal width {tab['nominal_width_mm']:g} mm; thickness {tab['nominal_thickness_mm']:g} mm")
        if result.air_cut_offset_mm is not None:
            print(f"Air cut: +{result.air_cut_offset_mm:g} mm offset; spindle-off screen")
        if result.machine_screen is not None:
            ms = result.machine_screen
            print(f"Machine travel: {ms['bounds_status']} ({ms['captured_on']}) — " +
                  ("PASS (supplied bounds only)" if ms["passed"] else "NOT PASSED"))
            print(f"Machine swept XYZ bounds (including supplied start): {ms['swept_bounds_mm']}")
        if result.bounds:
            print(f"Known swept bounds (xmin,ymin,zmin,xmax,ymax,zmax): {result.bounds}")
        if result.cutting_geometry:
            g = result.cutting_geometry
            print(f"Cutting tool-center XY bounds (xmin,ymin,xmax,ymax): {g['tool_center_xy_bounds_mm']}")
            print(f"Cutting path W/H: {g['width_mm']:.3f} / {g['height_mm']:.3f} mm; center: {g['center_xy_mm']}")
            print(f"Tool-center margins to configured rectangle: {g['center_path_margins_to_configured_rectangle_mm']}")
            if "estimated_single_outside_part_xy_bounds_mm" in g:
                print(f"Nominal cutter-edge margins to configured rectangle: {g['nominal_cutter_edge_margins_to_configured_rectangle_mm']}")
                print(f"Estimated outside part XY bounds: {g['estimated_single_outside_part_xy_bounds_mm']}")
                print(f"Estimated outside part W/H: {g['estimated_single_outside_part_width_height_mm']}")
        for label, findings in (("ERROR", result.errors), ("WARNING", result.warnings)):
            for finding in findings:
                print(f"{label} line {finding.line}: {finding.message}")
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
