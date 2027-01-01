# Offline Cubiko G-code screen
First review release; experimental, not a CNC safety system. No machine connection, no program modification, no live settings changes. Commands are examples for offline review only.

## Run
From the repository root with Python 3.10+ (standard library only):

```sh
python3 tools/validate_gcode.py gcode/calibration/test.nc
python3 tools/validate_gcode.py gcode/calibration/test.nc --json
python3 -m unittest discover -s tests -p 'test_validate_gcode.py' -v
```

Exit 0 = limited static screen passed (warnings still require review); exit 1 = rejected program, first finding reported; exit 2 = invalid configuration/file. The scanner stops at the first rejected block rather than guessing subsequent modal state. No file is ever rewritten. JSON report includes errors, warnings, count of screened motion/arc blocks, and known swept bounds in order xmin,ymin,zmin,xmax,ymax,zmax.

## Default screening envelope, not a certified setup
| Input | Default |
|---|---:|
| Work X/Y rectangle | 0–100 mm each |
| Z range | -2.1 to +12 mm |
| Minimum rapid XY height | +12 mm |
| Maximum spindle command | 10000 RPM |
| XY feed / Z feed limits | 250 / 40 mm/min |
| Required programmed startup dwell before below-surface feed | 2 s |
| Arc endpoint radius mismatch tolerance | 0.005 mm |

These are the repository's experimental 1.6 mm profile for the owner-reported 1.9 mm batch and a nominal stock-coordinate envelope, **not measured travel or safe operating limits**. The original clamp H1 = 10.4 mm above spoilboard and actual plywood thickness do not establish tool/holder clearance. Defaults deliberately flag out-of-profile feed/depth/height and any XY rapid below +12—even if that rapid might in fact be physically unobstructed. Inspect all flags rather than modifying settings simply to make a file pass. The arc radius check is a screening threshold, not a reproduction of the controller's numerical acceptance test.

Use explicit options after setup verification, e.g. `--max-xy-feed`, `--max-z-feed`, `--min-z`, `--max-z`, `--xmin`, `--xmax`, `--ymin`, `--ymax`. The validator refuses to reduce retract below 12 mm or exceed the configured controller RPM/axis feed limits. Limits refer to G54 with Z zero at plywood top; actual work offsets, machine coordinate limits, tool length offsets, stock, part/waste retention, stepdown and spindle speed under load cannot be established from this file alone.

For a different measured stock thickness, use
`--stock-thickness-mm 1.9 --overcut-mm 0.2` (shown with current defaults).
The computed minimum Z uses the same depth calculation as the installer,
rounded outward to 0.001 mm. Alternatively, specify `--min-z` explicitly;
do not combine these options. Stock thickness here excludes backing.
The fixture schema independently uses the total stock-top height above
the spoilboard, including backing. See [machining parameters](machining_parameters.md).

## Accepted subset and checks
- Numeric compact or space-separated G-code words, including spaces/tabs between an address letter and its numeric value (e.g. `Z  12.000`), and parenthesized/semicolon comments; split numeric values are rejected; unparsed text, duplicate words, unsupported commands and conflicting modes are rejected.
- Requires explicit G21, G90, G17, G54 and G94 before motion, and a high Z move before first XY positioning. G40 and optional G91.1 (incremental arc centers) recognized. Only G0, G1, G2, G3 and G4 motions/dwell are supported. No inch/incremental coordinates, G53/G92, tool offsets, canned cycles, probing, R arcs or helical arcs. Unsupported forms fail closed; they are not necessarily unsupported by every GRBL controller.
- Tracks modal motion, feed, spindle command, dwell and position. Feed/rapid paths are screened against bounds; XY arcs use I/J and include quadrant extrema or full circles. Rounded radii are checked.
- Rejects rapid XY below retract, rapid target below stock top, below-surface feed without commanded spindle and adequate dwell, and feed/RPM outside the profile. Combined XYZ is checked conservatively: Z feed limit applies to any feed block containing Z. M3, M5 and M2/M30 only; no M6, coolant or controller cutter compensation G41/G42. A recognized second tool-ID comment conflicts; actual bit identity is never inferred or verified by the script.
- Requires spindle stopped, high retract and M2/M30 before end. No motion after end. G4 accepts P in seconds (0–60) as a deliberately restricted export dialect. Do not interpret a programmed dwell as evidence of measured spindle speed.
- Initial actual position is unknown. Bounds only include known work XY after initial positioning. This does not prove the first physical Z move is possible or that a tool offset is clear.

## Clamp checks (optional for offline analysis)
For job-specific use, prefer the measured four-clamp fixture schema. See
[fixture geometry and measurement instructions](fixture_geometry.md).

```sh
python3 tools/validate_gcode.py path/to/export.nc --fixture config/fixtures/job-measured.json --require-fixture
```

Schema 1 uses the full envelope at all heights. Schema 2 is opt-in via the separate [height-aware measured fixture](../config/fixtures/job-measured-height-aware.json) and checks lower cutter/shank and upper collet/spindle envelopes at their respective minimum swept heights. Both retain conservative rectangular swept bounds; see the [height-aware schema notes](fixture_geometry.md#height-aware-fixture-schema-version-2). The unmeasured template is deliberately rejected. The new schema converts
installed heights from the spoilboard datum, expands footprints by the
measured tool/holder envelope and clearance allowances, and identifies
the affected clamp by name. The first unknown-XY rapid must clear all
fixture heights. The initial lift and actual starting position still
require independent physical verification. The legacy option below
does not establish a complete four-clamp measurement record.

### Legacy rectangle list
Supply a JSON array via `--clamps path/to/measured_clamps.json`. Each object requires numeric fields `xmin`, `ymin`, `xmax`, `ymax`, `top_z`, `xy_margin`, `z_margin` in mm relative to actual G54. Measure all four installed clamp/screw footprints; use the maximum height in each rectangle. Margins must cover actual cutter/holder envelope and desired clearance, not just radius of nominal bit. The owner-reported four-clamp coordinates are recorded in the measured fixture files; remeasure whenever the actual installation changes.

The scanner rejects overlap of a conservative axis-aligned swept rectangle with an expanded obstacle where minimum Z is at/below its top plus margin. This may give false positives for diagonals/arcs. It cannot prove clearance of a spindle body or gantry. With no file it explicitly reports clamp screening unavailable.

## Before cutting
Use [the preflight checklist](../tests/preflight_checklist.md), inspect actual export in UGS, establish G54 and confirm bit entry, tabs and all motion clearances, then perform an independently verified supervised spindle-disabled air cut. The first owner-pasted DXF2GCODE export was screened offline; see [integration regression](dxf2gcode_integration.md). No physical test or machining approval has been recorded. Tests include reconstructed export blocks and synthetic rejected commands and geometry designed to expose failures. A static PASS is not permission to run the router.

For comparison of the restricted syntax with upstream GRBL modal handling, see [upstream parser](https://github.com/gnea/grbl/blob/master/grbl/gcode.c). This is a reference, not proof of the Cubiko vendor fork's behavior.

## Optional retention-tab screen

Add `--tab-plan config/tabs/square_20mm_four_tabs.json --require-tabs` to
the existing validator command for the dedicated square. The generic
screen remains unchanged in scope, with an explicit warning when tabs
are not screened. Schema 1 is a strict rectangular path check, not a
general tab detector. See [retention tab validation](retention_tab_validation.md)
for supported geometry, failure behavior, JSON output and limitations.

## Optional machine-coordinate and air-cut screens

Use `--machine-snapshot path/to/current.json --require-machine` to
translate the swept path into supplied machine-coordinate bounds, including
the reported starting position and first lift. Bounds status is printed
and included in JSON; nominal bounds are not verified physical limits.
Use `--air-cut-offset-mm 3.1` for the default depth (or `--air-cut-offset-mm 3 --overcut-mm 0.1` for legacy examples) to screen a separately generated spindle-off
copy, with the cutting profile translated by +3 mm. Do not use a cutting
tab plan with that mode. See [air-cut workflow](aircut.md) for the schema,
generation command, independent validation and manual preflight.

## Cutting geometry report

In addition to the unchanged known swept XYZ bounds (includes return
to X0 Y0) and optional machine-coordinate bounds, a passing original
cutting program reports the cutting tool-center XY bounds, width, height,
bounding-box center and margins to the configured XY rectangle
(default X/Y 0–100 mm). These are informational; they do not alter any
screening rule. The margins are distances from the **tool center** to
the configured rectangle, not clearances to clamps or actual measured
stock. The user must check the rectangle matches the stock. XY feed
blocks with any portion below stock are included conservatively in full;
planar arcs include swept cardinal extrema, not just endpoints. Rapids,
above-stock feed moves, and vertical-only plunges/retracts are excluded.
There is no complete cutting geometry report for a failed screen or
spindle-off elevated air cut (the low-level partial bounds field can
contain only the moves processed before failure).

Example with the owner-reviewed compensated untabbed heart, **review
only, not a runnable job**:

```sh
python3 tools/validate_gcode.py gcode/calibration/heart_compensated_review.nc \
  --fixture config/fixtures/job-measured-height-aware.json --require-fixture \
  --outer-profile-tool-diameter-mm 1.6
```

Expected cutting tool-center X11.700–88.300, Y14.358–85.643,
width 76.600, height 71.285, center near (50,50). The whole-program
minimum X/Y is still zero because of the return. With the explicit
outside profile option the nominal finished-part box is inset by the
radius on each side (75.0 × 69.685 mm). This estimate is only meaningful
if the operator has independently verified a single closed exterior
contour, correct outside compensation, and a matching tool diameter.
The same explicit diameter also reports nominal cutter-edge margins
(tool-center margins minus radius), not fixture clearance.
The validator cannot infer compensation, part-vs-hole topology, cutter
deflection, or dimensional accuracy from G-code. Omit the option for
complex, open, mixed or unverified paths. The option rejects nonpositive
or nonfinite diameters, air cuts and mismatch with supplied fixture.
JSON adds `cutting_xy_bounds` and `cutting_geometry` (null when not
available); existing keys and exit status semantics remain unchanged.
