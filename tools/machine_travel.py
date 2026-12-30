"""Offline machine-coordinate travel screening; never query a controller."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path


def vector(value, name):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{name} must contain three numeric XYZ values")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
        raise ValueError(f"{name} must contain finite numeric XYZ values")
    return tuple(float(v) for v in value)


@dataclass(frozen=True)
class MachineSnapshot:
    captured_on: str
    bounds_status: str
    g54: tuple[float, float, float]
    mpos: tuple[float, float, float]
    lower: tuple[float, float, float]
    upper: tuple[float, float, float]

    @property
    def start_work(self):
        return tuple(m - o for m, o in zip(self.mpos, self.g54))

    def machine_box(self, box):
        result = [v + self.g54[i % 3] for i, v in enumerate(box)]
        if not all(math.isfinite(v) for v in result):
            raise ValueError("Non-finite machine-coordinate bounds")
        for i, axis in enumerate("XYZ"):
            if result[i] < self.lower[i] or result[i + 3] > self.upper[i]:
                raise ValueError(
                    f"Machine {axis} swept range {result[i]:.6f} to "
                    f"{result[i+3]:.6f} outside supplied limits "
                    f"{self.lower[i]:g} to {self.upper[i]:g}")
        return result


def parse_snapshot(data):
    fields = {"schema_version", "captured_on", "units", "controller_state",
              "coordinate_system", "bounds_status", "g54_xyz_mm", "mpos_xyz_mm",
              "g92_xyz_mm", "tool_length_offset_mm", "machine_min_xyz_mm",
              "machine_max_xyz_mm"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("Machine snapshot requires exactly the documented schema-1 fields")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported machine snapshot schema")
    captured = data["captured_on"]
    if not isinstance(captured, str) or date.fromisoformat(captured).isoformat() != captured:
        raise ValueError("captured_on must be YYYY-MM-DD")
    if (data["units"], data["controller_state"], data["coordinate_system"]) != ("mm", "Idle", "G54"):
        raise ValueError("Snapshot requires idle controller, mm and G54")
    if data["bounds_status"] not in ("nominal-unverified", "owner-measured"):
        raise ValueError("Invalid machine bounds_status")
    if any(vector(data["g92_xyz_mm"], "g92_xyz_mm")):
        raise ValueError("Nonzero G92 is outside the supported setup")
    tlo = data["tool_length_offset_mm"]
    if type(tlo) not in (int, float) or not math.isfinite(tlo) or tlo != 0:
        raise ValueError("Tool length offset must be zero")
    g54 = vector(data["g54_xyz_mm"], "g54_xyz_mm")
    mpos = vector(data["mpos_xyz_mm"], "mpos_xyz_mm")
    lower = vector(data["machine_min_xyz_mm"], "machine_min_xyz_mm")
    upper = vector(data["machine_max_xyz_mm"], "machine_max_xyz_mm")
    if any(lo >= hi for lo, hi in zip(lower, upper)):
        raise ValueError("Machine minimum must be strictly below maximum on each axis")
    if any(not lo <= p <= hi for lo, p, hi in zip(lower, mpos, upper)):
        raise ValueError("Snapshot starting machine position outside supplied limits")
    if any(not math.isfinite(m - o) for m, o in zip(mpos, g54)):
        raise ValueError("Non-finite starting work coordinates")
    return MachineSnapshot(captured, data["bounds_status"], g54, mpos, lower, upper)


def load_snapshot(path: Path):
    return parse_snapshot(json.loads(path.read_text(encoding="utf-8")))
