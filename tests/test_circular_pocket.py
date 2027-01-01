"""Synthetic motion study only. No job export or machining approval."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fixture_geometry import load_fixture
from nested_retention import EXPERIMENT_DEPTHS
from validate_gcode import Limits, parse_line, validate

FIXTURE = load_fixture(ROOT / "config/fixtures/job-measured-height-aware.json")
LIMITS = Limits(fixture=FIXTURE, min_z=-2.1)
TOOL_RADIUS = FIXTURE.tool_diameter_mm / 2
STEP = 0.4 * FIXTURE.tool_diameter_mm
CASES = (3.2, 4.8, 6.4, 7.75329, 8, 10, 11.62993, 12)


def candidate(diameter):
    """Equalize radial increments to avoid a very small final step."""
    if not 3.2 <= diameter <= 12:
        raise ValueError("Outside study")
    finish = diameter / 2 - TOOL_RADIUS
    count = math.ceil(round(finish / STEP, 10))
    lines = ["G21 G90 G17 G40 G54 G94 M5", "(Tool 16)", "S10000",
             "G0 Z12", "G0 X50 Y50", "M3", "G4 P2", "G0 Z1"]
    for depth in EXPERIMENT_DEPTHS:
        lines.append(f"G1 Z{depth} F40")
        for index in range(1, count + 1):
            radius = round(finish * index / count, 6)
            lines.extend([f"G1 X{50 + radius:.6f} F250", f"G2 I-{radius:.6f}"])
        lines.append("G1 X50 F250")
    return "\n".join(lines + ["G0 Z12", "M5 M2"])


def screen(code, diameter):
    """Prove coverage for a restricted grammar of complete concentric circles."""
    if not 3.2 <= diameter <= 12:
        raise ValueError("Outside study")
    report = validate(code, LIMITS)
    if not report.passed:
        raise ValueError(report.errors)
    # Restrict all non-cutting blocks too. No outside motion or extra groups.
    blocks = iter(code.splitlines())

    def expect(line):
        if next(blocks, None) != line:
            raise ValueError(f"Expected {line}")

    for line in ("G21 G90 G17 G40 G54 G94 M5", "(Tool 16)", "S10000",
                 "G0 Z12", "G0 X50 Y50", "M3", "G4 P2", "G0 Z1"):
        expect(line)
    counts = []
    for depth in (-0.5, -1.0, -1.5, -2.0, -2.1):
        expect(f"G1 Z{depth} F40")
        # The center plunge sweeps a disk. Each subsequent complete
        # circle adds an annulus. Never rely on a radial link for coverage.
        covered = TOOL_RADIUS
        previous = 0
        count = 0
        while True:
            line = next(blocks, "")
            if line == "G1 X50 F250":
                break
            words, _ = parse_line(line)
            if (len(words) != 3 or words[0] != ("G", 1)
                    or words[1][0] != "X" or words[2] != ("F", 250)):
                raise ValueError("Expected radial link")
            radius = words[1][1] - 50
            arc, _ = parse_line(next(blocks, ""))
            if (len(arc) != 2 or arc[0] != ("G", 2) or arc[1][0] != "I"
                    or abs(arc[1][1] + radius) > 1e-9):
                raise ValueError("Expected concentric full circle")
            if radius <= previous or radius - TOOL_RADIUS >= covered - 1e-9:
                raise ValueError("Reversed or disconnected sweep")
            if radius - previous > STEP + 0.000001:
                raise ValueError("Excessive stepover")
            covered = radius + TOOL_RADIUS
            previous = radius
            count += 1
        if abs(covered - diameter / 2) > 0.000001:
            raise ValueError("Wrong finished boundary")
        counts.append(count)
    expect("G0 Z12")
    expect("M5 M2")
    if next(blocks, None) is not None:
        raise ValueError("Extra motion")
    return counts


class CircularPocket(unittest.TestCase):
    def test_study(self):
        for diameter, rings in zip(CASES, (2, 3, 4, 5, 5, 7, 8, 9), strict=True):
            with self.subTest(diameter=diameter):
                self.assertEqual(screen(candidate(diameter), diameter), [rings] * 5)

    def test_scope(self):
        for diameter in (1.5, 3.199, 12.77532, math.nan, math.inf):
            with self.assertRaises(ValueError):
                candidate(diameter)

    def test_reject_mutations(self):
        code = candidate(8)
        first = "G1 X50.640000 F250\nG2 I-0.640000\n"
        second = "G1 X51.280000 F250\nG2 I-1.280000\n"
        last = "G1 X53.200000 F250\nG2 I-3.200000\n"
        for old, new in (
            (first, ""), (first + second, ""), (first + second, second + first),
            (last, ""), (last, last.replace("200000", "210000")),
            ("G2 I-0.640000", "G2 I-0.630000"),
            ("G2 I-0.640000", "G2 X49.36 I-0.640000"),
            ("G1 Z-2.1", "G1 Z-2.0"), ("G1 X50 F250", "G1 X51 F250"),
            ("G0 Z12", "G0 Z8"), ("G4 P2", "G4 P0"),
            ("G0 X50 Y50", "G0 X4 Y10"), ("M5 M2", "M5 M2\nG0 X20"),
        ):
            with self.subTest(old=old, new=new):
                mutated = code.replace(old, new, 1)
                self.assertNotEqual(mutated, code)
                with self.assertRaises(ValueError):
                    screen(mutated, 8)

    def test_tangency_is_not_overlap(self):
        code = candidate(8)
        start = code.index("G1 X50.640000")
        end = code.index("G1 X51.920000")
        tangent = code[:start] + "G1 X51.6 F250\nG2 I-1.6\n" + code[end:]
        with self.assertRaisesRegex(ValueError, "disconnected"):
            screen(tangent, 8)

    def test_single_outer_ring_exceeds_step(self):
        for diameter in CASES:
            with self.subTest(diameter=diameter):
                code = candidate(diameter)
                links = [line for line in code.splitlines() if line.startswith("G1 X")]
                outer = links[links.index("G1 X50 F250") - 1]
                perimeter = code[:code.index(links[0])] + code[code.index(outer):]
                with self.assertRaises(ValueError):
                    screen(perimeter, diameter)
