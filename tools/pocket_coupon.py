"""Exact pocket_40mm_v1 only. Offline screens, never machining approval."""
import argparse
from dataclasses import asdict
import json
import math
from pathlib import Path
import tempfile

from batch_dxf2gcode import ReviewProfile, export_review
from fixture_geometry import load_fixture
from frame_test import ROOT, digest, json_text
from job_paths import JobPaths
from job_report import coupon_summary
from generate_aircut import generate, require_pass, write_new
from machine_travel import parse_snapshot
import nested_retention as nr
from prepare_dxf import read_contours
from spindle_strategy import STRATEGIES, check_strategy
from validate_gcode import Limits, parse_line, validate

SOURCE = ROOT / "designs/calibration/pocket_40mm_v1.dxf"
FIXTURE = ROOT / "config/fixtures/job-measured-height-aware.json"
SOURCE_SHA = "3d33e0df3fa2fcda7547c6868b3c6baa80f33a8d8e34995de81eca1a7e2c6f75"
FIXTURE_SHA = "84fc2b689d1e86254147ee2f8f31e41019296d717cef0e57099ca2fb4e6e5f3d"
PROFILE = ReviewProfile("1.9", "0.2", 1.6)
OFFSET = 3.1
COUNTS = (2, 7, 6, 3, 9, 4)
OUTER = nr.Target("square", "OUTSIDE", (29.2, 29.2, 70.8, 70.8),
                  [(30, 30), (70, 30), (70, 70), (30, 70)], (
                      nr.Tab("south", (48, 28, 52, 31)),
                      nr.Tab("east", (69, 48, 72, 52)),
                      nr.Tab("north", (48, 69, 52, 72)),
                      nr.Tab("west", (28, 48, 31, 52))))
PLAN = nr.Plan("pocket-control", (OUTER,))


def drawing(pockets, layered):
    """Pre-offset centerlines. Only the straight exterior spans get BREAKS."""
    raw = nr.render_breaks([], PLAN).splitlines()
    tags = [(int(raw[i]), raw[i+1]) for i in range(0, len(raw), 2)]
    layers = [f"MILL! Md!{z} Sd!{z}" for z in nr.EXPERIMENT_DEPTHS] if layered else ["0"]
    entities = []
    for layer in layers:
        for (x, y), radii in pockets:
            for radius in radii:
                entities.extend([(0, "CIRCLE"), (100, "AcDbEntity"), (8, layer),
                                 (100, "AcDbCircle"), (10, x), (20, y), (30, 0), (40, radius)])
    if layered:
        index = tags.index((2, "LAYER")) + 1
        tags[index] = (70, 2 + len(layers))
        records = []
        for name in layers:
            records.extend([(0, "LAYER"), (100, "AcDbSymbolTableRecord"),
                            (100, "AcDbLayerTableRecord"), (2, name), (70, 0),
                            (62, 3), (6, "CONTINUOUS")])
        tags[index+1:index+1] = records
        entities.extend([(0, "LWPOLYLINE"), (100, "AcDbEntity"), (8, "0"),
                         (100, "AcDbPolyline"), (90, 8), (70, 1)])
        # Tangent quarter circles around the four nominal square corners.
        vertices = [(30, 29.2), (70, 29.2), (70.8, 30), (70.8, 70),
                    (70, 70.8), (30, 70.8), (29.2, 70), (29.2, 30)]
        for index, (x, y) in enumerate(vertices):
            entities.extend([(10, x), (20, y), (42, math.tan(math.pi/8) if index % 2 else 0)])
    start = tags.index((2, "ENTITIES")) + 1
    tags[start:start] = entities
    return "".join(f"{k:3d}\n{v}\n" for k, v in tags)


def layout():
    if digest(SOURCE.read_bytes()) != SOURCE_SHA or digest(FIXTURE.read_bytes()) != FIXTURE_SHA:
        raise ValueError("Expected exact coupon v1 and measured backed fixture")
    *holes, outline = read_contours(SOURCE)
    if outline.data != tuple((x, y, 0) for x, y in OUTER.polygon):
        raise ValueError("Unexpected exterior")
    pockets = []
    for hole, count in zip(holes, COUNTS, strict=True):
        x, y, radius = hole.data
        finish = radius - PROFILE.tool_diameter_mm / 2
        pockets.append(((x, y), [finish * i / count for i in range(1, count + 1)]))
    return pockets


class Blocks:
    """Consume every executable block of this particular native export in order."""
    def __init__(self, code, spindle_strategy):
        check_strategy(spindle_strategy)
        self.per_shape = spindle_strategy == 'per_shape'
        self.starts = 0
        self.blocks = ((n, words) for n, line in enumerate(code.splitlines(), 1)
                       if (words := parse_line(line)[0]))

    def take(self, keys, *expected):
        n, words = next(self.blocks, (None, []))
        values = tuple(v for k, v in words)
        if ''.join(k for k, v in words) != keys or values[:len(expected)] != expected:
            raise ValueError(f"Unexpected coupon block at {n or 'EOF'}, expected {keys} {expected}")
        self.line = n
        return values[len(expected):]

    def entry(self, first=False):
        start = self.take("GXY", 0)
        if first or self.per_shape:
            self.take("M", 3)
            self.take("GP", 4, 2)
            self.starts += 1
        self.take("GZ", 0, 1)
        if first:  # F40 remains modal after each subsequent retract.
            self.take("F", 40)
        return start

    def leave(self, final=False):
        self.take("F", 40)
        self.take("GZ", 1, 1)
        self.take("GZ", 0, 12)
        if final or self.per_shape:
            self.take("M", 5)

    def ring(self, center, depth, expected, previous, first, last, mode, clearance, spans):
        if previous and mode != "full":
            self.take("F", 40)
            if mode == "local":
                self.take("GZ", 1, clearance)
                self.take("F", 250)
            start = self.take("GXY", 1)
            if mode == "local":
                self.take("F", 40)
                self.take("GZ", 1, depth)
            self.take("F", 250)
        else:
            start = self.entry(first)
            self.take("GZ", 1, depth)
            self.take("F", 250)
            if previous and spans is not None:
                spans.append((self.arc_end, self.line, start, depth))

        radius = math.dist(start, center)
        if abs(radius - expected) > 0.001 or not 0 < radius - previous <= 0.64:
            raise ValueError("Wrong ring radius, order or radial step")
        if previous and mode != "full":
            # Require the same outward ray. The disk at the old endpoint
            # was swept by the closed ring. Only the next annulus is new.
            u, v = (a - b for a, b in zip(self.endpoint, center))
            x, y = (a - b for a, b in zip(start, center))
            if (abs(u*y - v*x) > 1e-9 or u*x + v*y <= 0
                    or math.dist(self.endpoint, start) > 0.64):
                raise ValueError("Expected short outward radial link")
        a = start
        for _ in range(2):
            x, y, i, j = self.take("GXYIJ", 2)
            if (math.dist((a[0]+i, a[1]+j), center) > 1e-9 or
                    math.dist((a[0]+2*i, a[1]+2*j), (x, y)) > 1e-9):
                raise ValueError("Expected concentric clockwise semicircle")
            a = x, y
        if a != start:
            raise ValueError("Open ring")
        self.arc_end = self.line
        self.endpoint = start
        if last or mode == "full":
            self.leave()
        return radius

    def exterior(self):
        if self.entry() != (30, 29.2):
            raise ValueError("Wrong exterior start")
        # Clockwise quarter-circle, then three straight spans per side.
        sides = [((29.2, 30, 0, .8), (29.2, 48), (29.2, 52), (29.2, 70)),
                 ((30, 70.8, .8, 0), (48, 70.8), (52, 70.8), (70, 70.8)),
                 ((70.8, 70, 0, -.8), (70.8, 52), (70.8, 48), (70.8, 30)),
                 ((70, 29.2, -.8, 0), (52, 29.2), (48, 29.2), (30, 29.2))]
        for index, depth in enumerate(nr.EXPERIMENT_DEPTHS):
            if index:
                self.take("F", 40)
            self.take("GZ", 1, depth)
            self.take("F", 250)
            for arc, before, after, end in sides:
                self.take("GXYIJ", 2, *arc)
                self.take("GXY", 1, *before)
                if depth < -1.4:
                    self.take("F", 40)
                    self.take("GZ", 1, -1.4)
                    self.take("F", 250)
                self.take("GXY", 1, *after)
                if depth < -1.4:
                    self.take("F", 40)
                    self.take("GZ", 1, depth)
                    self.take("F", 250)
                self.take("GXY", 1, *end)
        self.leave(final=True)


def check_linking(strategy, mode, clearance):
    if mode not in ("full", "local", "radial") or (mode != "full" and strategy != "continuous"):
        raise ValueError("Experimental links require continuous spindle")
    if mode == "local":
        if (type(clearance) not in (int, float) or not 1 <= clearance < 12
                or round(clearance, 3) != clearance):
            raise ValueError("Specify verified local clearance in mm, +1 to +11.999 at 0.001 resolution")
    elif clearance is not None:
        raise ValueError("Clearance applies only to local links")


def screen_path(code, pockets, spindle_strategy="per_shape", mode="full", clearance=None, *, spans=None):
    check_linking(spindle_strategy, mode, clearance)
    if mode != "full" and pockets != layout():
        raise ValueError("Linking requires the exact pinned coupon layout")
    if nr.EXPERIMENT_DEPTHS != (-0.5, -1.0, -1.5, -2.0, -2.1):
        raise ValueError("Unexpected coupon depth plan")
    blocks = Blocks(code, spindle_strategy)
    blocks.take("G", 21)
    blocks.take("G", 90)
    blocks.take("GGGGM", 17, 40, 54, 94, 5)
    blocks.take("GZ", 0, 12)
    blocks.take("S", 10000)
    rings = 0
    results = []
    for depth in nr.EXPERIMENT_DEPTHS:
        for center, radii in pockets:
            previous = largest = 0
            for index, expected in enumerate(radii):
                radius = blocks.ring(center, depth, expected, previous, rings == 0,
                                     index == len(radii)-1, mode, clearance, spans)
                # The 0.64 mm limit includes the first radius, strictly
                # inside the 0.8 mm tool radius, so no unswept core remains.
                largest = max(largest, radius - previous)
                previous = radius
                rings += 1
            results.append(dict(center_mm=center, z_mm=depth, rings=len(radii),
                                max_step_mm=largest, radial_error_mm=previous-radii[-1]))
    blocks.exterior()
    blocks.take("GXY", 0, 0, 0)
    blocks.take("MM", 5, 2)
    if next(blocks.blocks, None) or rings != 155:
        raise ValueError("Unexpected coupon length")
    transfers = rings + 2 if mode == "full" else len(results) + 2
    return dict(rings=rings, layers=results, transfers=transfers, spindle_cycles=blocks.starts,
                exterior_passes=5, tabs=4, tab_z_mm=-1.4, nominal_tab_width_mm=2.4)


def inputs(pockets):
    return {"source.dxf": SOURCE.read_bytes(), "fixture.json": FIXTURE.read_bytes(),
            "prepared_review.dxf": drawing(pockets, True).encode()}


def linked_export(code, mode, clearance=None):
    """Replace only complete inter-ring boundaries of a screened continuous export."""
    check_linking("continuous", mode, clearance)
    pockets = layout()
    limits = Limits(fixture=load_fixture(FIXTURE), min_z=-2.1, spindle_strategy="continuous")
    require_pass(validate(code, limits), "Continuous source")
    spans = []
    screen_path(code, pockets, "continuous", spans=spans)
    if mode == "full":
        return code
    if len(spans) != 125:
        raise ValueError("Unexpected number of inter-ring boundaries")
    lines = code.splitlines(keepends=True)
    for begin, end, (x, y), depth in reversed(spans):
        link = ["F40"]
        if mode == "local":
            link.extend([f"G1 Z{clearance}", "F250"])
        link.append(f"G1 X{x} Y{y}")
        if mode == "local":
            link.extend(["F40", f"G1 Z{depth}"])
        link.append("F250")
        lines[begin:end] = [line + "\n" for line in link]
    result = "".join(lines)
    screen_path(result, pockets, "continuous", mode, clearance)
    require_pass(validate(result, limits), "Linked coupon")
    return result


def review(paths, artifacts, pockets, spindle_strategy, mode="full", clearance=None):
    code = artifacts[paths.milling.name].decode("utf-8")
    limits = Limits(fixture=load_fixture(FIXTURE), min_z=-2.1, spindle_strategy=spindle_strategy)
    report = validate(code, limits)
    require_pass(report, "Coupon")
    result = dict(schema_version=2, spindle_strategy=spindle_strategy, job="pocket_40mm_v1", machining_approved=False,
                  profile=asdict(PROFILE), final_z_mm=-2.1, stepdown_mm=0.5, retract_mm=12,
                  rpm=10000, xy_mm_min=250, z_mm_min=40, dwell_seconds=2,
                  automatic_compensation=False, path=screen_path(code, pockets, spindle_strategy, mode, clearance),
                  sha256={name: digest(data) for name, data in artifacts.items()},
                  cut_screen=dict(passed=True, **asdict(report)))
    if mode != "full":
        result.update(schema_version=3, linking=mode, local_clearance_mm=clearance)
        result["path"]["links"] = 155 - len(result["path"]["layers"])
    return json_text(result), code, limits


def prepare(job, spindle_strategy="per_shape", mode="full", clearance=None):
    check_linking(spindle_strategy, mode, clearance)
    check_strategy(spindle_strategy)
    paths = JobPaths.new(job)
    pockets = layout()
    files = inputs(pockets)
    with tempfile.TemporaryDirectory() as tmp:
        dxf = Path(tmp) / "prepared_review.dxf"
        dxf.write_bytes(files[dxf.name])
        nc = Path(tmp) / paths.milling.name
        log = export_review(dxf, nc, automatic_compensation=False, review_profile=PROFILE,
                            spindle_strategy=spindle_strategy)
        files[nc.name] = nc.read_bytes()
        if mode != "full":
            files[nc.name] = linked_export(files[nc.name].decode(), mode, clearance).encode()
        files[paths.key(paths.log)] = log.encode()
    manifest, _, _ = review(paths, files, pockets, spindle_strategy, mode, clearance)
    files[paths.key(paths.review)] = manifest.encode()
    paths.publish(files)
    return json.loads(manifest)


def evidence(phase, manifest, code, limits, raw):
    data = json.loads(raw)
    snapshot = parse_snapshot(data)
    air, cut, swept = generate(code, OFFSET, limits, machine=snapshot)
    result = dict(phase=phase, machining_approved=False, review_sha256=digest(manifest.encode()),
                  cut_sha256=digest(code.encode()), air_sha256=digest(air.encode()),
                  air_offset_mm=OFFSET, snapshot=data, snapshot_sha256=digest(raw),
                  cut_screen=dict(passed=True, **asdict(cut)),
                  air_screen=dict(passed=True, **asdict(swept)))
    return result, air, snapshot


def check(job, phase):
    paths = JobPaths.existing(job, coupon=True)
    saved = paths.review.read_bytes()
    data = json.loads(saved)
    if not isinstance(data, dict):
        raise ValueError("Invalid coupon manifest")
    strategy = data.get("spindle_strategy")
    check_strategy(strategy)
    pockets = layout()
    files = inputs(pockets)
    for name, expected in files.items():
        if (job / name).read_bytes() != expected:
            raise ValueError(f"Changed {name}")
    files[paths.milling.name] = paths.milling.read_bytes()
    if not paths.legacy:
        files[paths.key(paths.log)] = paths.log.read_bytes()
    manifest, code, limits = review(paths, files, pockets, strategy,
                                    data.get("linking", "full"), data.get("local_clearance_mm"))
    if saved != manifest.encode():
        raise ValueError("Review or artifact hash changed")
    start = paths.start.read_bytes()
    prior, air, before = evidence("air", manifest, code, limits, start)
    if phase == "air":
        paths.publish_air(air, json_text(prior))
        return data, prior
    elif phase == "cut":
        if (paths.air.read_bytes() != air.encode() or
                paths.air_report.read_bytes() != json_text(prior).encode()):
            raise ValueError("Changed air copy, report or start snapshot")
        end = paths.end.read_bytes()
        final, regenerated, after = evidence("cut", manifest, code, limits, end)
        if before.g54 != after.g54 or regenerated != air:
            raise ValueError("Changed G54 or air program")
        if any(abs(a-b) > 0.01 for a, b in zip(after.start_work, (0, 0, 15.1))):
            raise ValueError("Expected air end X0 Y0 Z+15.1 mm")
        final["air_report_sha256"] = digest(json_text(prior).encode())
        write_new(paths.cut_report, json_text(final))
        return data, final
    else:
        raise ValueError("Unknown phase")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "air", "cut"))
    parser.add_argument("job", type=Path, help="local review directory (new for prepare)")
    parser.add_argument("--spindle-strategy", choices=STRATEGIES, help="prepare only (default per_shape)")
    parser.add_argument("--linking", choices=("full", "local", "radial"), help="experimental, prepare only")
    parser.add_argument("--local-clearance-mm", type=float, help="explicit local height above stock, e.g. 1")
    args = parser.parse_args(argv)
    if args.phase != "prepare" and (args.spindle_strategy or args.linking or args.local_clearance_mm is not None):
        parser.error("air and cut use the strategy bound to review.json")
    try:
        if args.phase == "prepare":
            data = result = prepare(args.job, args.spindle_strategy or "per_shape",
                                    args.linking or "full", args.local_clearance_mm)
        else:
            data, result = check(args.job, args.phase)
        print(coupon_summary(data, result, args.phase, JobPaths.existing(args.job, coupon=True)))
    except (OSError, RuntimeError, ValueError, TypeError, ArithmeticError) as exc:
        parser.exit(1, f"COUPON REJECTED: {exc}\n")
    print("NOT machining approval. Verify repeated plunge capability, clearance and retention.")


if __name__ == "__main__":
    main()
