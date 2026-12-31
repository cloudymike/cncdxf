# Offline retention-tab validation (schemas 1 and 2)

Status: experimental, strict programmed-path screen; **not machining
approval or proof of physical retention**. The owner supplied the text
of the 2026-12-29 DXF2GCODE square export (Py3.14.4 / PyQt5.15.11).
Relevant blocks were reconstructed exactly in structure and coordinates
as inline tests. The original local NC bytes were not accessed and no
standalone NC is committed.

## Run on the original local export

From the repository root:

```sh
python3 tools/validate_gcode.py gcode/calibration/cubiko_square_20mm_tabs_test01.nc \
    --fixture config/fixtures/job-measured.json --require-fixture \
    --tab-plan config/tabs/square_20mm_four_tabs.json --require-tabs
```

Repeat with `config/fixtures/job-measured-height-aware.json` if desired.
Add `--json` for machine-readable output. No commands are sent to
the controller and no input is rewritten. `--require-tabs` without
a plan is an input error (exit 2); a motion mismatch is exit 1. Exit 0
requires both the base screen and the supplied tab plan to pass.
If the base screen fails, the tab screen is marked not run; a pass
without a plan warns that tabs were not screened. Use
`--require-fixture` separately to require measured fixture screening.

## Explicit plans

The unchanged four-tab design uses schema 1. The proposed [two-tab square](retention_tabs_two.md) uses schema 2; it has synthetic regression coverage, not a verified CAM export or physical cut. Both retain the strict complete-path comparison.

[Square plan](../config/tabs/square_20mm_four_tabs.json):
schema 1 uses G54 stock-min XY / stock-top Z and defines stock
thickness, nominal tool diameter, nominal rectangle, strictly
descending pass depths, and four side-specific tabs. Schema 2 uses the same field names, but explicitly permits 2–32 tabs on at least two distinct rectangle sides. Multiple intervals per side are permitted if they are strictly separated (not touching or overlapping); all intervals are inside the straight side and must independently meet the nominal width and thickness thresholds. Side order is west, north, east, south; intervals are traversed in increasing coordinates on west/north and decreasing coordinates on east/south. Input ordering is normalized, not treated as travel order. `start_mm` /
`end_mm` are tangential coordinates (Y on west/east, X on north/south)
in increasing coordinate order. `max_cut_z_mm` is the deepest allowed
tab Z, a signed negative height. `min_thickness_mm` and
`min_width_mm` are thresholds for **nominal** retained dimensions.
The expected traversal is at the shallower of nominal pass Z and tab Z.
The selected fixture's tool diameter must match the plan; if the CLI
specifies stock thickness explicitly, it must match the plan. Fixture
stock-top height includes backing and is not treated as plywood thickness.
Verify actual stock/tool separately.

For the supplied square:

| Item | Value |
|---|---:|
| Nominal rectangle | X40–60, Y40–60 |
| Cutter radius | 0.8 mm |
| Tab interval on each side | 47.7–52.3 mm |
| Pass depths | -0.5, -1.0, -1.5, -2.0 mm |
| Tab Z limit | -1.4 mm |
| Minimum nominal remaining thickness | 0.5 mm |
| Minimum nominal retained width | 3.0 mm |

The plan is a declaration of the intended cut, not data inferred
from an NC file. Only change it for an intentional design revision.

## What is checked

The base validator parses modal words once, captures resolved motion
start/end positions and incremental arc centers, and checks its usual
limits and fixture bounds. The tab screen then compares **every**
below-surface motion, including vertical entries/exits, with the
expected ordered path. It requires the expected clockwise rounded
outside-offset rectangle, including quarter-circle corners, exact
planned straight-segment endpoints, every declared tab traverse on every pass (four for the reference, two for the proposed design),
and the correct lift/return Z where a pass crosses below the tab depth.
It rejects a missing or shifted tab, deeper/wider-than-planned motion,
missing pass, wrong arc, extra below-surface move and any subsequent
recut even if the generic validator would pass it.

On success, the report lists programmed span, deepest tab traversal
Z, nominal width (span minus nominal diameter), and nominal thickness
(stock plus deepest tab Z) per tab over all passes. These values are
computed from the observed matched traverses, not counted from text
or assumed from the plan. The successful regression reports 90 motion
blocks, 16 arcs, 4 passes, 16 tab traverses (8 actual lifts on the last
two passes), and four tabs each with 4.6 mm span, 3.0 mm nominal width
and 0.5 mm nominal thickness. The lift count is a feature of this
particular expected sequence; the report counts verified traverses.

## Deliberate restrictions

Neither schema is **a general geometric tab detector or material-removal simulation**. It requires one tab on each side of an axis-aligned
rectangle, clockwise travel starting at the bottom-left rounded
corner's bottom tangent, four quarter-circle offset corners, and
the exact three straight segments per side per pass as emitted by
the tested DXF2GCODE release. Schema 2 retains the same corner and entry rules: a side with no tab is exactly one straight segment; sides with tabs must split at each declared interval with the expected raises and lowers. Split/merged segments outside that sequence are rejected, even if another CAM dialect might be geometrically equivalent. It requires a single continuous sequence
of cutting passes and the final linear vertical exit at the entry point.
Reversed direction, alternate starts, split/merged segments, different
corner methods, ramps, other shapes, extra low movements and multiple
contours are not supported even if they might be safe. Unsupported
sequences fail closed. Motion coordinates are compared within 1e-7 mm
for floating-point arithmetic, not a machining tolerance; plan the
coordinates to match export precision. Generic feed/spindle limits
still apply; this checker does not require an exact feed value.

Neither the nominal width nor thickness is a measured minimum in the
physical part: runout, tool wear, flex, stock thickness, Z-zero error,
adhesion and vibration are not modeled. The width estimate assumes
straight-side perpendicular depth transitions with a nominal circular
cutter; it is not a 3D swept-volume calculation. In particular, a
passing result does not establish the strength of even one tab. Other
physical checks remain mandatory. See [preflight](../tests/preflight_checklist.md)
and [tab design](retention_tabs.md).

## Tests

```sh
python3 -m unittest discover -s tests -p 'test_retention_validation.py' -v
```

The standard-library tests cover reconstructed owner export on both
fixture schemas, missing tabs on the last pass, width/position/depth
deviations, missing passes, later recuts, misplaced arc motion, invalid
plans, fixture-tool mismatch, required-plan enforcement and preservation
of original input bytes. No machine communication or CAM GUI is used.

## Schema-2 regression

Run `python3 -m unittest discover -s tests -p 'test_configurable_tabs.py' -v`.
The suite checks the new drawing and plan, both measured fixture schemas,
the independent synthetic two-tab path (66 moves, 16 arcs, 8 traverses),
multiple intervals on one side including reverse coordinate order,
invalid plans, incorrect path/plan pairing, missing/deeper/shifted or
extra movement, and CLI input preservation. The report identifies each
tab by side and increasing start/end interval so multiple intervals on
one side cannot be combined as if they were one tab. The existing
schema-1 reference regression remains unchanged. No actual reduced-tab
physical retention strength is inferred.

## Experimental schema 3: reviewed heart only

The [three-tab heart revision](heart_three_tabs.md) adds an independent
strict profile for the specific owner-reviewed compensated heart.
It is not a generic relaxation of rectangular schemas 1 and 2. The owner-reported actual tabbed export passed and all three tabs survived the [physical heart trial](results/heart_75mm_test01_2026-12-30.md). This supports the specific setup only.
