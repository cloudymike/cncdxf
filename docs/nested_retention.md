# Experimental native retention for nested contours

PR #26 demonstrated a repeatable review workflow; its NC was untabbed.
This experiment reuses native DXF2GCODE automatic software compensation
on a common cutting layer, adding separate non-cutting closed
`BREAKS! Md!-1.4 FeedZ!40 FeedXY!250` regions. DXF2GCODE, not our Python
code, calculates the compensated paths and raises Z over the regions.
The original DXFs and existing manual tab workflows are unchanged.

## Initial plans

The plans bind the exact SHA-256 of the repository source DXF to explicit
rectangular break windows for every contour; they are **not automatically
chosen for random imported drawings**. Coordinates are in the original
stock-min G54 work plane, and are not transferable to a scaled/moved design.

| Design | Exterior tabs | Internal waste retention |
|---|---:|---|
| 75 mm decorative frame | 4, one per straight side | 4 on the 49 mm inner opening |
| 75 mm ornament (arc experiment) | 4, cardinal positions | 2 opposing tabs on each of 8 circular holes |

The frame has nominal 3.64 mm straight programmed spans, about 2.04 mm
retained width after subtracting the 1.6 mm cutter. Two deepest passes
must raise to -1.4 mm; nominal thickness is 0.5 mm for 1.9 mm stock.
These are intentionally conservative first **proposals**, not evidence
of physical strength. Four distributed small tabs on the larger frame
and its substantial internal waste are different from the previous
20 mm square with large tabs. The ornament is a stretch experiment:
native arc breaking, short circular spans and actual waste retention
must be demonstrated independently. The checker uses the chord of a
raised arc minus the tool diameter as a conservative nominal width
proxy; it does not model the actual curved material bridge.

Fixed profile: 100 × 100 mm stock, 75 × 75 mm centered envelope,
1.9 mm stock thickness, 0.1 mm overcut, 1.6 mm tool, four depths
-0.5/-1/-1.5/-2 mm, XY/Z 250/40 mm/min, 10000 RPM, +12 mm retract.
The plan rejects a changed source, material/tool, geometry transform
or envelope; future designs need their own explicit reviewed plan.
The exact reference frame and three new [decorative trial pairs](decorative_trials.md) support the 0.2 mm review profile, five passes and three deep raised traversals per tab. See [Frame Test 02](frame_test02.md). Explicitly select 0.1 mm for legacy candidate plans. Flower and butterfly remain review-only; lantern and frame support offline air/cut preflight after a passing review.

## Generate a review package (never cut this file)

With native dependencies installed, in the repo root:

```sh
mkdir -p projects/reviews
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
    --fixture config/fixtures/job-measured-height-aware.json \
    --nested-tab-plan config/tabs/05_decorative_frame_nested.json --overcut-mm 0.1 \
    --output-dir projects/reviews/frame_nested_test01
```

The ordinary [review workflow](review_workflow.md) is unchanged when no
plan is supplied. A successful job keeps `nested_tab_plan.json` with the DXFs
and `frame_nested_test01_milling.nc`. The manifest in `evidence/review.json`
binds their hashes. The NC remains unapproved. A failed
static or retention check returns nonzero and publishes no package.
The example uses recorded fixture geometry, not current machine
measurements. Do not assume the fixture or tool still matches.

## Independent screen

After the existing GRBL, fixture and optional offline travel screens,
the new checker identifies actual spindle groups and closed below-stock
planar passes from numeric G-code, not DXF layer names or NC comments.
It requires every intended contour, inner before outer, all four
descending full-depth passes, signed sampled offset and reverse
coverage (0.04 mm comparison tolerance), and compensated bounds.
Every deep planar segment must be at the pass Z outside declared
windows or at -1.4 over the specified tab window. It rejects a deep
crossing or vertical plunge in a tab interior, unexpected raised
motion, missing/short/disconnected traversals and extra/open groups.
Both deepest passes must traverse every tab at the raised level.
Width is measured from actual raised endpoints, less cutter diameter,
with a 2 mm minimum; Z uses a tight numeric comparison. Arc samples
have <=0.001 mm sagitta and <=0.1 mm spacing; the CAD reference uses
<=0.01 mm sagitta. XY tolerance 0.006 mm handles rounded coordinates
at box boundaries. These are limited sampled geometry checks, not exact
swept-volume, holding-force or physical dimensional guarantees.

The native CI frame regression **requires** a valid retained export,
plus the existing independent geometry and cutting-order checker.
Ornament is a characterization: if the native CAM does not produce
valid arc tabs, the failure is recorded and no package is published;
a success must pass the same checks for all nine contours and 20 tabs.
Execution errors still fail the integration test. Inspect the actual CI
`NESTED_TAB_RESULT` records; target dimensions are not observations.

The package is **not machining approval**, including if all checks pass.
Before any physical frame test, review CAD/CAM path including entry and
all retention locations, fresh machine-coordinate snapshot, actual
stock/backing, fixture and workholding, preflight, supervised spindle-off
air cut, and a separate explicit decision to machine. Never free an
internal slug without adequate retention. Arc-based cuts and smaller
holes may need a different retention or waste-clearing strategy. No
live configuration, existing tab plan schemas, or defaults are changed.

Initial [recorded native results](results/nested_retention_2026-12-31.md):
frame passed; ornament was rejected without publication.

Next: [Frame Test 01](frame_test01.md), the operator-controlled physical
trial procedure with exact-file offline rechecks.
