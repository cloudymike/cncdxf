# Experimental nested contour preparation

Status: offline research only. Do not machine these untabbed exports.
See the [recorded PR #23 results](results/automatic_compensation_2026-12-30.md).

## Hypothesis

The [older Debian source (20170925-4), automaticCutterCompensation](https://sources.debian.org/src/dxf2gcode/20170925-4/dxf2gcode.py/#L1704)
evaluates bounding-box nesting within each layer and reverses its computed
export order. That would explain why separate OUTSIDE and INSIDE layers
were each treated as exterior contours in the native 20240509 experiment.
The older source is evidence for the hypothesis, not proof of identical
behavior in our installed version.

Instead of writing custom compensated G-code or changing the original
CAD, prepare a temporary DXF whose cutting contours all belong to neutral
layer 0. Compare both input orders (outer first vs holes first) using
the native auto compensation switch in a disposable profile. The original
separately labeled DXF remains the independent reference. This tests
whether native CAM calculates the correct offset *and* cuts holes before
the exterior, not just whether the output is valid GRBL.

## Scope and restrictions

The helper lives under tests, not in the normal job preparation CLI.
It deliberately supports only the repository's simple planar closed
LWPOLYLINE (including rounded bulges) and CIRCLE examples with a single
exterior and direct holes. It identifies nesting from independently
sampled polygons, checks that the bounding-box containment agrees, and
rejects ambiguous contact, closely spaced boundaries, crossings, islands,
multiple exteriors, contradictory labels, unsupported tags/entities
and nonstandard layers (including tabs and machining overrides).
The 0.10 mm classification separation guard is for geometric sampling
only, not a safe minimum web, retention width or machining clearance.
This is not an arbitrary downloaded-DXF importer or geometry healing tool.

Only entity layer tags and ordering are changed in a temporary copy;
no vertices, bulges or circle centers/radii are changed. There is no
new G-code generator, spindle control, live profile change or default
compensation change. The original DXFs remain untouched.

## Reproduce

Install the native CAM dependencies in [batch DXF2GCODE](batch_dxf2gcode.md).
From the project root:

```sh
python3 -m unittest discover -s tests -v
/usr/bin/python3 tests/integration/run_nested_contour_experiment.py
```

Native CI runs this after the PR #23 comparison. Four exports are
generated (frame and ornament, each in both source orders). All must
execute and pass the existing fixture/GRBL screen. For each design the
inside-first candidate must also pass independent per-contour geometry
and execution-order checks; the outer-first variant separately characterizes
whether native ordering depends on input order. The exact G-code remains
temporary and is deleted.

| Case | Center-path target (1.6 mm bit) |
|---|---|
| Frame | 47.4 mm inner square before 76.6 mm outer square |
| Ornament | Seven Ø6.4 mm and one Ø4.4 mm hole before Ø76.6 mm exterior |

Inspect `NESTING_RESULT` and `NESTING_SUMMARY` in the actual CI logs;
targets are not claimed results until the native test runs. Do not
weaken checks to obtain a pass. The normal workflow remains manual
compensation selection with explicit retention and preflight. Neither
CI nor correct nesting establishes real workholding, collision
clearance, physical accuracy, tab strength or approval to cut.
