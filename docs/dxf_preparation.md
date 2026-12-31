# DXF inspection and preparation (experimental)

This optional Python 3 standard-library tool makes **review DXFs, not
G-code or machining approval**. It builds on the
[successful PR #24 experiment](results/nested_compensation_2026-12-30.md).
The established manual workflow and normal compensation setting remain unchanged.

From the repository root, inspect a drawing without writing anything:

```sh
python3 tools/prepare_dxf.py designs/examples/05_decorative_frame.dxf
```

The JSON report contains contour roles, entity types, curve-aware bounds,
width/height, stock margins, center, stock and centered-envelope fit,
original/proposed geometry, explicit scale and translation. Report-only
mode may report out-of-envelope geometry with exit 0; inspect the boolean
fields. Rejected input returns nonzero and a diagnostic on stderr.

Prepare a separate drawing for review in LibreCAD/DXF2GCODE:

```sh
python3 tools/prepare_dxf.py designs/examples/05_decorative_frame.dxf \
  --center --output projects/frame_review.dxf
```

For another stock size and proportional shrink-to-fit:

```sh
python3 tools/prepare_dxf.py designs/examples/05_decorative_frame.dxf \
  --stock 100 80 --envelope 75 60 --center --fit \
  --output projects/frame_smaller_review.dxf
```

Default stock 100 × 100 mm; design envelope 75 × 75 mm centered on
stock-min XY origin. Default preserves original position and scale.
`--center` moves the **actual curve bounds** center to the stock center.
`--fit` only shrinks uniformly when necessary (no enlargement or rotation),
about the original bounds center; combine it with `--center` to position
the result. Both switches can preview the transformation without an
output. Confirm the new dimensions before accepting resized artwork;
shrinking can make features too small, and unsupported geometry after
scaling is rejected. Output is refused outside the centered envelope.
Existing output files (including source, links or previous revisions)
are never overwritten. Use a new filename. Parent directory must exist.

## Restricted first release

- ASCII R2000 (AC1015), explicit millimeter and metric header fields.
- Planar circles and ordinary closed LWPOLYLINE with straight/bulged
  segments; exactly one exterior and zero or more direct holes. Only
  neutral layer 0 or OUTSIDE/INSIDE roles agreeing with geometry.
- Sampled contour checks (0.01 mm arc sagitta) with analytic bounds
  including circular arc extrema. Reject crossings, touching or nearby
  distinct contours (0.10 mm screening threshold), contradictory
  labels, bbox/polygon containment disagreement, and nested islands.
- Reject missing/unknown units, unsupported entity types or tags,
  paper-space flags, block geometry, named blocks, disabled/frozen/locked
  used layers, tabs, nonzero elevations/extrusions, and malformed data.
  Arc radii below 2 mm, very short edges and oversized/complex inputs are
  deliberately rejected. This is not a general CAD importer or exact
  computational geometry proof; near-degenerate contours need review.
- Output is a fresh, minimal metric DXF containing only accepted
  contours, all on layer 0, with holes first. Circular geometry is
  preserved (bulges unchanged under uniform scaling); no source metadata,
  block contents, styles or machining parameters are carried across.
  The original file is untouched. Nothing is automatically healed,
  approximated into new line segments, or silently omitted from ENTITIES.
- For external DXFs, keep original and prepared files under
  `designs/external/local/` unless redistribution is authorized.
  Unsupported drawings need explicit CAD review/conversion in LibreCAD
  or Inkscape; never delete matching layers merely to get a pass.

## Testing and next steps

Offline tests cover all six original decorative examples, curve bounds,
scaling/centering, invalid topology, source preservation and overwrite
refusal. Native CI exports the prepared copies with automatic compensation
ON in disposable profiles and evaluates resulting contours against
original independent CAD geometry and fixture bounds. No NC files are
retained. The existing PR #23/#24 regressions remain enabled.

A centered design envelope is not a clamp or travel check. No tool
diameter, minimum web, feeds, fit, loose internal waste or tab survival
is certified by this tool. These DXFs have **no retention tabs**.
Before any machining, establish a retention plan for all parts/waste,
check compensated toolpaths with the fixture and current machine
snapshot, inspect in UGS, and perform preflight and supervised air cut.
Automatic compensation remains explicitly experimental; do not switch
the installed configuration as a consequence of this tool.
