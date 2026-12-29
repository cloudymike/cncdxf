#!/usr/bin/env python3
"""Analyze recorded Cubiko calibration measurements without changing the CSV."""
from __future__ import annotations
import argparse
import csv
import json
import re
import statistics
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ("test_id,date,material,thickness_mm,tool_id,diameter_mm,rpm_commanded,"
          "feed_xy_mm_min,feed_z_mm_min,stepdown_mm,final_z_mm,retract_mm,feature,"
          "nominal_dimension_mm,measured_dimension_mm,error_mm,edge_quality,burning,"
          "tearout,chatter,tab_width_mm,tab_remaining_mm,gcode_path,gcode_sha256,"
          "result,notes").split(",")
PROFILE = ("material", "thickness_mm", "tool_id", "diameter_mm", "rpm_commanded",
           "feed_xy_mm_min", "feed_z_mm_min", "stepdown_mm", "final_z_mm",
           "retract_mm", "tab_width_mm", "tab_remaining_mm")
FLAGS = ("burning", "tearout", "chatter")
RESULTS = {"pass", "fail", "aborted", "pending"}
GOOD_EDGE = {"good", "excellent", "clean"}
HASH = re.compile(r"[0-9a-fA-F]{64}\Z")


class DataError(ValueError):
    pass


def number(value, field, optional=False):
    if not value and optional:
        return None
    try:
        if len(value) > 40 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", value):
            raise InvalidOperation
        v = Decimal(value)
        if not v.is_finite() or abs(v) > Decimal("1000000"):
            raise InvalidOperation
        return v
    except (InvalidOperation, ValueError):
        raise DataError(f"{field}: expected finite numeric value") from None


def flag(value, field):
    v = value.casefold()
    if v in {"", "unknown", "n/a"}:
        return "unknown"
    if v in {"yes", "true", "1", "y"}:
        return "yes"
    if v in {"no", "false", "0", "n"}:
        return "no"
    raise DataError(f"{field}: expected yes, no or unknown")


def parse_row(raw):
    if None in raw or any(v is None for v in raw.values()):
        raise DataError("incorrect number of CSV columns")
    r = {k: v.strip() for k, v in raw.items()}
    for k in ("test_id", "date", "material", "tool_id", "feature", "result"):
        if not r[k]:
            raise DataError(f"{k}: required")
    try:
        if date.fromisoformat(r["date"]).isoformat() != r["date"]:
            raise ValueError
    except ValueError:
        raise DataError("date: use YYYY-MM-DD") from None
    if not re.fullmatch(r"[0-9]{1,8}", r["tool_id"]):
        raise DataError("tool_id: expected nonnegative integer")
    r["tool_id"] = int(r["tool_id"])
    for k in ("thickness_mm", "diameter_mm", "rpm_commanded", "feed_xy_mm_min",
              "feed_z_mm_min", "stepdown_mm", "final_z_mm", "retract_mm"):
        r[k] = number(r[k], k)
    for k in ("thickness_mm", "diameter_mm", "rpm_commanded", "feed_xy_mm_min",
              "feed_z_mm_min", "stepdown_mm", "retract_mm"):
        if r[k] <= 0:
            raise DataError(f"{k}: must be positive")
    if r["final_z_mm"] >= 0:
        raise DataError("final_z_mm: expected signed negative work Z")
    for k in ("tab_width_mm", "tab_remaining_mm", "nominal_dimension_mm",
              "measured_dimension_mm"):
        r[k] = number(r[k], k, optional=True)
        if r[k] is not None and (r[k] < 0 or (k in ("nominal_dimension_mm", "measured_dimension_mm") and r[k] == 0)):
            raise DataError(f"{k}: invalid nonpositive dimension")
    if r["tab_remaining_mm"] is not None and r["tab_remaining_mm"] > r["thickness_mm"]:
        raise DataError("tab_remaining_mm exceeds stock thickness")
    if (r["tab_width_mm"] is None) != (r["tab_remaining_mm"] is None):
        raise DataError("supply both tab dimensions, or leave both blank")
    if r["measured_dimension_mm"] is not None and r["nominal_dimension_mm"] is None:
        raise DataError("measurement has no nominal dimension")
    r["result"] = r["result"].casefold()
    if r["result"] not in RESULTS:
        raise DataError("result: use pass, fail, aborted or pending")
    if r["result"] == "pass" and (r["nominal_dimension_mm"] is None or r["measured_dimension_mm"] is None):
        raise DataError("pass requires nominal and measured dimensions")
    n, m = r["nominal_dimension_mm"], r["measured_dimension_mm"]
    calculated = m - n if n is not None and m is not None else None
    supplied = number(r["error_mm"], "error_mm", optional=True)
    if supplied is not None and (calculated is None or abs(supplied - calculated) > Decimal("0.0005")):
        raise DataError("error_mm disagrees with measured minus nominal (0.0005 mm rounding tolerance)")
    r["error_mm"] = calculated
    for k in FLAGS:
        r[k] = flag(r[k], k)
    if r["gcode_sha256"] and not HASH.fullmatch(r["gcode_sha256"]):
        raise DataError("gcode_sha256: expected 64 hexadecimal characters")
    if r["gcode_sha256"] and not r["gcode_path"]:
        raise DataError("gcode_sha256 supplied without gcode_path")
    r["gcode_sha256"] = r["gcode_sha256"].lower()
    for k in ("material", "feature", "edge_quality"):
        r[k] = r[k].casefold()
    return r


def profile_key(r):
    return tuple(r[key] for key in PROFILE)


def read_csv(path):
    rows, errors = [], []
    seen, identities = set(), {}
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, strict=True)
            if not reader.fieldnames:
                raise DataError("missing CSV header")
            if len(set(reader.fieldnames)) != len(reader.fieldnames) or set(reader.fieldnames) != set(FIELDS):
                raise DataError("CSV header does not match calibration_results.csv schema")
            for raw in reader:
                try:
                    r = parse_row(raw)
                    identity = (profile_key(r), r["date"], r["gcode_path"], r["gcode_sha256"])
                    if r["test_id"] in identities and identities[r["test_id"]] != identity:
                        raise DataError("same test_id has conflicting setup, date or G-code provenance")
                    key = tuple(r[f] for f in FIELDS if f != "notes")
                    if key in seen:
                        raise DataError("duplicate observation (notes do not distinguish measurements)")
                    identities[r["test_id"]] = identity
                    seen.add(key)
                    rows.append(r)
                except DataError as exc:
                    errors.append(f"CSV line {reader.line_num}: {exc}")
    except csv.Error as exc:
        raise DataError(f"Malformed CSV: {exc}") from None
    if errors:
        raise DataError("\n".join(errors))
    return rows


def serialize(v):
    return float(v) if isinstance(v, Decimal) else v


def summarize(rows, tolerance):
    errors = [r["error_mm"] for r in rows if r["error_mm"] is not None]
    evidence = {
        "missing_measurements": sum(r["error_mm"] is None for r in rows),
        "nonpass_rows": sum(r["result"] != "pass" for r in rows),
        "outside_tolerance": sum(abs(x) > tolerance for x in errors),
        "adverse_flags": sum(any(r[k] == "yes" for k in FLAGS) for r in rows),
        "unknown_flags": sum(any(r[k] == "unknown" for k in FLAGS) for r in rows),
        "edge_not_confirmed_good": sum(r["edge_quality"] not in GOOD_EDGE for r in rows),
        "missing_provenance": sum(not (r["gcode_path"] and r["gcode_sha256"]) for r in rows),
    }
    return {
        "observations": len(rows),
        "distinct_tests": len({r["test_id"] for r in rows}),
        "measured_count": len(errors),
        "results": {result: sum(r["result"] == result for r in rows) for result in sorted(RESULTS)},
        "mean_signed_error_mm": serialize(statistics.mean(errors)) if errors else None,
        "mean_absolute_error_mm": serialize(statistics.mean(abs(x) for x in errors)) if errors else None,
        "max_absolute_error_mm": serialize(max(abs(x) for x in errors)) if errors else None,
        "within_tolerance": sum(abs(x) <= tolerance for x in errors),
        **evidence,
        "evidence_complete_and_clean": not any(evidence.values()),
    }


def analyze(rows, tolerance=Decimal("0.1"), min_tests=3):
    tolerance = number(str(tolerance), "tolerance_mm")
    if not tolerance.is_finite() or not Decimal("0.0001") <= tolerance <= 10 or not isinstance(min_tests, int) or min_tests < 2:
        raise DataError("Require 0.0001 <= tolerance <= 10 mm and at least two distinct tests")
    grouped = defaultdict(list)
    for r in rows:
        grouped[profile_key(r)].append(r)
    profiles = []
    for index, (key, rr) in enumerate(sorted(grouped.items(), key=lambda kv: str(kv[0])), 1):
        features = defaultdict(list)
        for r in rr:
            features[(r["feature"], r["nominal_dimension_mm"])].append(r)
        feature_reports = []
        for (feature, nominal), records in sorted(features.items(), key=lambda kv: str(kv[0])):
            s = summarize(records, tolerance)
            s.update(feature=feature, nominal_dimension_mm=serialize(nominal))
            feature_reports.append(s)
        s = summarize(rr, tolerance)
        reasons = []
        for label, count in (
            ("non-pass observations", s["nonpass_rows"]),
            ("observations outside tolerance", s["outside_tolerance"]),
            ("missing measurements", s["missing_measurements"]),
            ("observations with adverse flags", s["adverse_flags"]),
            ("observations with unknown flags", s["unknown_flags"]),
            ("observations without confirmed good edges", s["edge_not_confirmed_good"]),
            ("observations without recorded G-code provenance", s["missing_provenance"]),
        ):
            if count:
                reasons.append(f"{label}: {count}")
        if (rr[0]["rpm_commanded"] > 10000 or rr[0]["feed_xy_mm_min"] > 2000
                or rr[0]["feed_z_mm_min"] > 2000 or rr[0]["retract_mm"] < 12):
            reasons.append("profile outside project controller/retract screening limits")
        if rr[0]["tab_width_mm"] is None:
            reasons.append("tab dimensions not recorded (record 0/0 if not used)")
        if any(f["distinct_tests"] < min_tests for f in feature_reports):
            reasons.append(f"fewer than {min_tests} distinct test IDs for one or more comparable features")
        status = "candidate for human review" if not reasons else "further evidence required"
        profiles.append({"id": f"P{index}", "settings": {k: serialize(v) for k, v in zip(PROFILE, key)},
                         "summary": s, "features": feature_reports, "status": status, "reasons": reasons})
    return {"observations": len(rows), "distinct_tests": len({r["test_id"] for r in rows}),
            "tolerance_mm": float(tolerance), "min_distinct_tests_per_feature": min_tests,
            "profiles": profiles,
            "notice": "Descriptive analysis only. Recorded hash format is checked, not file identity. No profile is automatically validated or recommended for machine execution."}


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|").replace("\n", " ").replace("\r", " ").replace(chr(96), "'")


def fmt(v):
    if v is None:
        return "—"
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else esc(v)


def markdown(report):
    lines = ["# Cubiko calibration analysis", "", report["notice"], "",
             f"Observations: {report['observations']}; distinct tests: {report['distinct_tests']}.",
             f"Dimensional tolerance: ±{fmt(report['tolerance_mm'])} mm; minimum distinct tests per comparable feature: {report['min_distinct_tests_per_feature']}.", ""]
    if not report["profiles"]:
        return "\n".join(lines + ["No calibration observations recorded. No candidates or measured machining parameters.", ""])
    lines += ["| Profile | Tool (mm) | RPM | XY / Z feed | Stepdown | Observations | Tests | Mean absolute error (mm) | Max absolute error (mm) | Status |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for p in report["profiles"]:
        c, s = p["settings"], p["summary"]
        lines.append("| " + " | ".join(map(fmt, (p["id"], c["diameter_mm"], c["rpm_commanded"],
                     f"{fmt(c['feed_xy_mm_min'])} / {fmt(c['feed_z_mm_min'])}", c["stepdown_mm"],
                     s["observations"], s["distinct_tests"], s["mean_absolute_error_mm"],
                     s["max_absolute_error_mm"], p["status"]))) + " |")
    for p in report["profiles"]:
        lines += ["", f"## {p['id']} — {p['status']}", "",
                  "; ".join(f"{k}: {fmt(v)}" for k,v in p["settings"].items()), "",
                  "| Feature | Nominal (mm) | Tests | Measured / rows | Within tol. | Mean signed error (mm) | Max absolute error (mm) | Non-pass rows |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for f in p["features"]:
            lines.append("| " + " | ".join(map(fmt, (f["feature"], f["nominal_dimension_mm"], f["distinct_tests"],
                         f"{f['measured_count']} / {f['observations']}", f["within_tolerance"],
                         f["mean_signed_error_mm"], f["max_absolute_error_mm"], f["nonpass_rows"]))) + " |")
        if p["reasons"]:
            lines += ["", "Evidence gaps:"] + ["- " + esc(x) for x in p["reasons"]]
        else:
            lines += ["", "All recorded feature groups meet the selected review criteria. A human must verify the source records and setup before any decision."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv_file", type=Path, nargs="?", default=Path(__file__).resolve().parents[1]/"tests/calibration_results.csv")
    p.add_argument("--tolerance-mm", default="0.1")
    p.add_argument("--min-tests", type=int, default=3)
    p.add_argument("--format", choices=("markdown", "json"), default="markdown")
    a = p.parse_args(argv)
    try:
        result = analyze(read_csv(a.csv_file), a.tolerance_mm, a.min_tests)
    except (DataError, OSError, InvalidOperation, UnicodeError) as exc:
        p.exit(2, f"Input error: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False) if a.format == "json" else markdown(result), end="\n" if a.format == "json" else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
