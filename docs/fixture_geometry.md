# Measured four-clamp fixture geometry

The [reference photograph and corrected axis convention](workholding.md)
describe four movable clamps on the Cubiko spoilboard. The owner has recorded installed XY
footprints in the [measured schema-1 fixture](../config/fixtures/job-measured.json). This feature is an offline collision
**screen**, not a clearance certificate or a machine-control system.

## Measurement record

Use the [unmeasured fixture template](../config/fixtures/four_clamp_template.json).
Copy it to a new job-specific file; do not overwrite the template. All nulls
must be replaced with actual measurements before changing
`measurement_status` to `measured`. The checker rejects incomplete and
estimated fixtures. It cannot independently verify that entered dimensions
were actually measured.

The same G54 origin and axes as the toolpath are mandatory: X/Y zero at
the minimum-X/minimum-Y stock corner, positive X to the right, positive Y
up in the corrected schematic, Z zero at the stock top. Measure from that
origin, not a photograph or the machine's home location. Negative XY
coordinates are valid for hardware that extends outside the stock.

```text
                        +Y
                         ^
      left-high-y  +-----------+  right-high-y
                   |           |
                   |  stock    |
                   | 100 x 100 |
      left-low-y   +-----------+  right-low-y
                  (0,0) -------> +X
```

Not to scale; positions shown only for identification. Confirm actual axis
directions and installed layout. Keep the machine stopped and follow the
manufacturer's instructions for physical measurement.

For each of the four installed clamps, record:

| Field | What to measure |
|---|---|
| name | Unique label matching the actual clamp |
| xmin, xmax | Leftmost/rightmost installed extent along work X |
| ymin, ymax | Lowest/highest installed extent along work Y |
| height_above_spoilboard_mm | Highest point of the complete installed clamp/screw assembly above the common spoilboard plane |

The rectangle must enclose the **entire** clamp body, overlapping tab,
screw head, washers and other associated hardware. Use the union's maximum
measured height for the entire rectangle, not just the tab height.
This deliberately overestimates the obstacle, which can flag otherwise
clear movements. If there are additional obstructions not covered by the
four rectangles, this model is incomplete; do not rely on it.

The owner previously measured the following:

| Item | Reference value |
|---|---:|
| Maximum installed obstruction above spoilboard (H1) | 10.4 mm |
| Clamp body thickness | 4.34 mm |
| Overlapping tab thickness | 3.5 mm |
| Screw head height | 1.6 mm |
| Historical nominal plywood thickness | 1.5875 mm |
| New batch measured sample (5 boards) | 1.90 mm |
| Configured retract relative to stock top | +12 mm |

The first four are owner measurements, not a new measurement of each installed
assembly. H1 already includes the installed maximum; do not add body or screw
height to it. The fixture template intentionally does not fill in these heights
because reinstallation and clamp position can change them. See the [batch record](../config/materials/basswood_batch_2026-12-29.md). Enter the actual stock-top height for the installed job, or a documented conservative lower bound on that measurement; never substitute the sample workpiece thickness if backing is present.

Measure also the following setup-level quantities:

- `stock_top_above_spoilboard_mm`: measured vertical distance from the same
  spoilboard plane to G54 Z0, **including any backing**, or a documented
  conservative lower bound. Nominal plywood thickness is not a substitute.
  The current backed setup uses 3.7 mm for screening, based on the owner’s
  3.8 ±0.1 mm reading; see the [backing record](../config/materials/backed_square_setup_2026-12-29.md).
- `tool_diameter_mm`: actual installed cutting diameter.
- `envelope_radius_mm`: conservative maximum horizontal reach from the
  programmed tool center of the tool and relevant holder/collet/spindle
  envelope over the entire range of considered motions. Must be at least
  half the cutting diameter; a larger envelope may be necessary for the
  holder/spindle. If the relevant envelope cannot be bounded, do not claim
  fixture clearance. This simple model is not a complete spindle/gantry model.
- `xy_clearance_mm` and `z_clearance_mm`: positive independent clearance
  allowances for measurement uncertainty and setup variability. These are
  setup-specific; no unverified default is supplied.
- `fixture_id`, `measured_on`: identify the particular setup and record
  its measurement date (YYYY-MM-DD). Remeasure whenever a clamp, stock,
  backing, bit, stick-out or work-zero changes.

## Calculation

For each rectangle:

- work-coordinate obstacle top = measured installed height above spoilboard
  minus the measured (or documented lower-bound) stock-top height above spoilboard.
- horizontal rectangle expansion on each side = envelope radius + XY
  clearance allowance.
- vertical screening threshold = work-coordinate obstacle top + Z clearance
  allowance.

A swept bounding rectangle that touches or overlaps an expanded obstacle
at or below the vertical threshold is rejected. The first XY movement has
no known starting XY; it must be above **every** obstacle's vertical
threshold, not merely clear at its endpoint. The initial lift itself has
an unknown starting position and must be verified independently.

The current model is deliberately conservative: it uses rectangular swept
bounds for rapid, feed, plunge/retract and arcs, including arc extrema.
It can flag diagonals, arcs or combined XYZ moves that would actually miss
hardware. Inspect such findings rather than reducing measured margins or
ignoring warnings simply to pass. It does not prove machine travel,
spindle-body or gantry clearance, actual G54, tool stick-out, physical
position, clamping force, waste retention, or cutting safety.

## Use offline

From the repository root, once the actual measurements are available:

```sh
cp -n config/fixtures/four_clamp_template.json config/fixtures/my-new-job.json
# Edit the copy using actual measurements before setting its status to measured.
python3 tools/validate_gcode.py path/to/export.nc \
    --fixture config/fixtures/my-new-job.json --require-fixture
python3 tools/validate_gcode.py path/to/export.nc \
    --fixture config/fixtures/my-new-job.json --require-fixture --json
```

The validator reports the fixture identifier/date, and the named clamp
on a potential intersection. Missing, malformed or unmeasured fixture
input exits 2; a rejected motion exits 1; a limited static pass exits 0.
`--require-fixture` prevents accidentally using the optional no-fixture
mode or the older bare rectangle list (`--clamps`). The existing 12 mm
minimum retract and other motion limits are unchanged.

Record the actual fixture file and its hash with the NC file and setup notes
(e.g. `sha256sum config/fixtures/job-measured.json path/to/export.nc`).
The tool does not verify real-world provenance or compare against a physical
machine. The owner-reported fixture file passes schema validation; no physical clearance or cut has been validated yet.
Complete the [preflight checklist](../tests/preflight_checklist.md) before any
machine operation.

## Height-aware fixture schema (version 2)

The current [measured fixture](../config/fixtures/job-measured.json) remains
schema 1. It uses the full 10 mm radius from the tool tip
upward. Schema 2 is opt-in and has three additional required numeric
fields, all in mm. Use the separate
[height-aware template](../config/fixtures/four_clamp_height_aware_template.json)
for future setups, or the [owner-reported reference setup](../config/fixtures/job-measured-height-aware.json)
for comparison, after confirming it describes the current installation:

| Field | Reference value | Meaning |
|---|---:|---|
| schema_version | 2 | Selects the two-segment model |
| tool_shank_diameter_mm | 3.175 | 1/8-inch shank, owner confirmed |
| tool_stickout_mm | 20.0 | Tip to bottom of collet nut, owner reported |
| collet_envelope_diameter_mm | 20.0 | Owner-reported diameter (10 mm radius) |
| envelope_radius_mm | 10.0 | Upper assembly radius; must match half the collet envelope diameter |

The fields refer to the **entire installed envelope**, not just catalog
dimensions. The lower segment is conservatively modeled from the tip to
the bottom of the collet as a cylinder of radius
`max(tool_diameter_mm, tool_shank_diameter_mm) / 2`.
The upper segment begins at the bottom of the collet and extends upward
without limit at the recorded upper envelope radius. Confirm no wider
part below the collet (e.g. tool shoulder) and that the entire relevant
upper assembly is bounded by the entered radius. If not, use the full
envelope model or revise the dimensions rather than reducing the radius.
No additional vertical transitions are inferred from the cutter photo.

For each movement, each segment is checked against each expanded clamp
rectangle using the minimum tool-tip Z over that movement, plus the
segment's height offset (0 for the lower segment, stick-out for the upper).
The XY radius allowance is applied independently to each segment. The
same positive XY/Z margins apply to both. Contact at either expanded
boundary rejects the motion, including arcs and combined XYZ movements.
Independent minimum Z and XY swept bounds are deliberately conservative,
even when those extremes do not happen simultaneously. Obstacles are
modeled as extending down from their maximum top height; no clearance
under a clamp is inferred. Negative Z depths are not exempt.

The first XY rapid still requires the tip to clear **every** obstacle,
and the unknown initial lift still requires manual review. Existing work
bounds, +12 mm minimum rapid retract, feed and depth checks remain unchanged.
A schema-2 file missing any required geometry or with conflicting diameters
is rejected; no silent fallback. Schema 1 and legacy `--clamps` still use
the full envelope; old files need no changes.

### Reference setup arithmetic (not a physical validation)

Assuming the measured configuration remains installed, with stock top
3.7 mm conservative screening height above the spoilboard (3.8 ±0.1 mm
owner reading), H1 10.4 mm, 2 mm XY and Z allowances,
and proposed deepest work Z -2.0 mm:

- Clamp top relative to work zero: +6.7 mm; screening threshold +8.7 mm. At the nominal measured
  3.8 mm, the threshold would be +8.6 mm.
- At tool-tip Z -2.0, the collet bottom is +18.0 mm. Its nominal clearance
  above the conservative clamp top is 11.3 mm, or 9.3 mm beyond the Z allowance.
- The lower envelope radius is 1.5875 mm and its expanded XY margin
  is 3.5875 mm. The upper margin remains 12 mm whenever the upper
  segment's minimum Z reaches the clamp threshold.
- At the stated deepest depth, the central unobstructed vertical strip
  in this rectangular model is between X 8.0875 and 91.9125 (width
  83.825 mm) and the central horizontal strip is between Y 24.5875
  and 80.4125 (height 55.825 mm). Boundaries are excluded. These are
  calculated tool-center regions, not machine-travel limits.
- The 12 mm rapid retract leaves 3.3 mm beyond the conservative clamp-tip
  threshold in both schemas (previous unbacked setup: 1.5 mm).

Schema 1 uses 10 mm at all heights, so it remains a conservative
comparison. Do not simply replace its radius by the shank radius.
A shorter tool, changed stick-out, deeper cut, backing or another clamp
height can change which segment overlaps. Neither model proves actual
spindle/gantry, bed/screw, or stock retention clearance.

### Offline comparison

```sh
python3 tools/validate_gcode.py path/to/export.nc --fixture config/fixtures/job-measured.json --require-fixture
python3 tools/validate_gcode.py path/to/export.nc --fixture config/fixtures/job-measured-height-aware.json --require-fixture --json
```

The report identifies schema version, collision model and named component
of potential contact. The model is tested using synthetic motions and reconstructed owner-pasted
exports (see [tab validation](retention_tab_validation.md)); no physical
trial has been validated yet. Use the
[preflight checklist](../tests/preflight_checklist.md) and independently
confirm the actual installed tool geometry and margins before considering
a supervised air cut. If new backing is installed, remeasure the complete
fixture and stock-top datum; the committed reference describes the
reported backed setup only. Avoid using the current files on bare stock without
remeasuring; the earlier unbacked record is available in Git history.
