#!/usr/bin/env python3
"""Native single-layer nesting regression; every NC is disposable and review-only."""
import json
import sys
import tempfile
from pathlib import Path

from run_compensation_experiment import ROOT, findings, rewrite_entities
from batch_dxf2gcode import export_review, ReviewProfile
from fixture_geometry import load_fixture
from nested_contour_preparation import prepare_entities
from test_decorative_examples import parse
from validate_gcode import Limits


def main():
    limits = Limits(fixture=load_fixture(ROOT/"config/fixtures/job-measured-height-aware.json"))
    results = []
    with tempfile.TemporaryDirectory(prefix="nested-contour-experiment-") as tmp:
        work = Path(tmp)
        for case, filename in (("frame", "05_decorative_frame.dxf"),
                               ("ornament", "06_ornament.dxf")):
            source = ROOT/"designs/examples"/filename
            for inner in (False, True):
                variant = "inner-first" if inner else "outer-first"
                row = {"case": case, "input_order": variant, "layer": "0"}
                try:
                    dxf = work/f"{case}-{variant}.dxf"
                    nc = dxf.with_suffix(".nc")
                    rewrite_entities(source, dxf, prepare_entities(parse(source), inside_first=inner))
                    export_review(dxf, nc, automatic_compensation=True, review_profile=ReviewProfile("1.9","0.1",1.6))
                    # Compare against unchanged, separately labeled CAD; not the
                    # candidate's neutral-layer data or comments in the NC.
                    row.update(findings(nc.read_text(), source, None, True, limits))
                except (OSError, RuntimeError, ValueError) as exc:
                    row["execution_error"] = str(exc)
                results.append(row)
                print("NESTING_RESULT " + json.dumps(row, sort_keys=True), flush=True)
    print("NESTING_SUMMARY " + json.dumps([
        {k: r.get(k) for k in ("case", "input_order", "screen_pass",
                               "geometry_pass", "inside_before_outside", "execution_error")}
        for r in results], sort_keys=True), flush=True)
    # Native behavior is version-dependent. Require a successful inside-first
    # input per design; the outer-first candidate is an independent diagnostic.
    ok = len(results) == 4 and all(not r.get("execution_error") and r.get("screen_pass")
                                   for r in results)
    ok = ok and all(r.get("geometry_pass") and r.get("inside_before_outside")
                    for r in results if r["input_order"] == "inner-first")
    if not ok:
        print("NESTING REGRESSION FAILED — do not adopt candidate", file=sys.stderr)
        return 1
    print("NESTING REGRESSION PASSED — offline only, NOT machining approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
