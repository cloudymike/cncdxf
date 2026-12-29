"""Strict measured-fixture input for offline Cubiko collision screening."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be a finite number")
    return result


def fields(obj, expected, label):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError(f"{label} must contain exactly: {', '.join(expected)}")


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{label} must be nonempty trimmed text")
    return value


@dataclass(frozen=True)
class Clamp:
    xmin: float
    ymin: float
    xmax: float
    ymax: float
    top_z: float
    xy_margin: float
    z_margin: float
    name: str | None = None

    def __post_init__(self):
        for k in ("xmin", "ymin", "xmax", "ymax", "top_z", "xy_margin", "z_margin"):
            object.__setattr__(self, k, number(getattr(self, k), k))
        if self.name is not None:
            nonempty(self.name, "Clamp name")
        if self.xmin >= self.xmax or self.ymin >= self.ymax:
            raise ValueError("Clamp rectangle must have positive width and height")
        if self.xy_margin < 0 or self.z_margin < 0:
            raise ValueError("Clamp margins must be nonnegative")
        for v in (self.xmin-self.xy_margin, self.xmax+self.xy_margin,
                  self.ymin-self.xy_margin, self.ymax+self.xy_margin,
                  self.top_z+self.z_margin):
            if not math.isfinite(v):
                raise ValueError("Expanded clamp dimensions must be finite")

    @property
    def clearance_z(self):
        return self.top_z + self.z_margin

    def intersects_swept_box(self, xmin, ymin, xmax, ymax, low_z, tolerance=0.0):
        # Inclusive contact with the expanded swept box counts as potential collision.
        return (low_z <= self.clearance_z + tolerance
                and xmin <= self.xmax + self.xy_margin + tolerance
                and xmax >= self.xmin - self.xy_margin - tolerance
                and ymin <= self.ymax + self.xy_margin + tolerance
                and ymax >= self.ymin - self.xy_margin - tolerance)


@dataclass(frozen=True)
class Fixture:
    fixture_id: str
    measured_on: str
    stock_top_above_spoilboard_mm: float
    tool_diameter_mm: float
    envelope_radius_mm: float
    xy_clearance_mm: float
    z_clearance_mm: float
    clamps: tuple[Clamp, ...]

    @property
    def minimum_clearance_z(self):
        return max(c.clearance_z for c in self.clamps)


ROOT_FIELDS = (
    "schema_version", "measurement_status", "fixture_id", "measured_on",
    "units", "coordinate_system", "stock_top_above_spoilboard_mm",
    "tool_diameter_mm", "envelope_radius_mm", "xy_clearance_mm",
    "z_clearance_mm", "clamps",
)
CLAMP_FIELDS = ("name", "xmin", "ymin", "xmax", "ymax", "height_above_spoilboard_mm")


def parse_fixture(raw):
    fields(raw, ROOT_FIELDS, "Fixture")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("Fixture schema_version must be 1")
    if raw["measurement_status"] != "measured":
        raise ValueError("Fixture must be measured; the unmeasured template is not usable")
    if raw["units"] != "mm" or raw["coordinate_system"] != "G54_stock_min_xy_top_z":
        raise ValueError("Fixture requires mm and G54_stock_min_xy_top_z")
    fid = nonempty(raw["fixture_id"], "fixture_id")
    measured = nonempty(raw["measured_on"], "measured_on")
    try:
        if date.fromisoformat(measured).isoformat() != measured:
            raise ValueError("not canonical")
    except ValueError as exc:
        raise ValueError("measured_on must be YYYY-MM-DD") from exc
    top = number(raw["stock_top_above_spoilboard_mm"], "stock top")
    diameter = number(raw["tool_diameter_mm"], "tool diameter")
    radius = number(raw["envelope_radius_mm"], "envelope radius")
    xy = number(raw["xy_clearance_mm"], "XY clearance")
    z = number(raw["z_clearance_mm"], "Z clearance")
    if not (top > 0 and diameter > 0 and radius >= diameter/2 and xy > 0 and z > 0):
        raise ValueError("Require positive stock top, bit diameter, clearances and envelope radius >= bit radius")
    if not isinstance(raw["clamps"], list) or len(raw["clamps"]) != 4:
        raise ValueError("Exactly four installed clamp/screw bounding rectangles are required")
    clamps = []
    names = set()
    rectangles = set()
    for obj in raw["clamps"]:
        fields(obj, CLAMP_FIELDS, "Clamp")
        name = nonempty(obj["name"], "clamp name")
        if name.casefold() in names:
            raise ValueError("Clamp names must be unique")
        names.add(name.casefold())
        height = number(obj["height_above_spoilboard_mm"], f"{name} height")
        if height <= 0:
            raise ValueError(f"{name} height must be positive")
        rectangle = tuple(number(obj[k], f"{name} {k}") for k in ("xmin", "ymin", "xmax", "ymax"))
        if rectangle in rectangles:
            raise ValueError("Clamp rectangles must be distinct")
        rectangles.add(rectangle)
        clamps.append(Clamp(*rectangle, top_z=height-top, xy_margin=radius+xy,
                            z_margin=z, name=name))
    return Fixture(fid, measured, top, diameter, radius, xy, z, tuple(clamps))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_fixture(path: Path) -> Fixture:
    return parse_fixture(json.loads(path.read_text(encoding="utf-8"),
                                    object_pairs_hook=unique_object))
