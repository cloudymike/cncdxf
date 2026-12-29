# Measured four-clamp fixture geometry

The [reference photograph and corrected axis convention](workholding.md)
describe four movable clamps on the Cubiko spoilboard. Their installed XY
footprints are not yet measured. This feature is an offline collision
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
because reinstallation and clamp position can change them. See the [batch record](../config/materials/basswood_batch_2026-12-29.md). Enter the actual stock top height for the installed job, not the sample value if backing or stock thickness differs.

Measure also the following setup-level quantities:

- `stock_top_above_spoilboard_mm`: actual vertical distance from the same
  spoilboard plane to G54 Z0, **including any backing**. Nominal plywood
  thickness is not a substitute.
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
  minus measured stock-top height above spoilboard.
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
cp config/fixtures/four_clamp_template.json config/fixtures/job-measured.json
# Edit the copy using actual measurements before setting its status to measured.
python3 tools/validate_gcode.py path/to/export.nc \
    --fixture config/fixtures/job-measured.json --require-fixture
python3 tools/validate_gcode.py path/to/export.nc \
    --fixture config/fixtures/job-measured.json --require-fixture --json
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
machine. No actual measured fixture or physical cut has been validated yet.
Complete the [preflight checklist](../tests/preflight_checklist.md) before any
machine operation.
