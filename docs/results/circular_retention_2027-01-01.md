# Circular openings and native BREAKS

Review-only diagnostic for [flower](../../designs/examples/03_flower.dxf)
and [butterfly](../../designs/examples/04_butterfly.dxf). No physical trial.
The controls omit retention for the part and waste. Keep both controls and
rejected candidates out of the machining workflow.

## Reproduction

Follow the [development isolation requirements](../local_development.md).
From the repository root run the [native regression](../../tests/integration/test_circular_retention.py)
alone or through integration discovery.

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s tests/integration -p test_circular_retention.py -v
```

Use the original [flower plan](../../config/tabs/03_flower_nested.json)
and [butterfly plan](../../config/tabs/04_butterfly_nested.json). The test
runs the normal review pipeline in a temporary directory and observes its
export in memory. No rejected job directory may survive review. An
independent geometry comparison and per-pass measurements follow the
ordinary GRBL and fixture screen. BREAKS-off exports serve as the paired
baseline for the path before splitting. They are separate runs, not a
direct capture of intermediate CAM objects.

Both designs use unscaled source geometry, automatic software compensation,
1.9 mm stock, 1.6 mm cutter, 250/40 mm/min XY/Z, 10000 RPM, +12 mm retract
and 0.5 mm stepdown. A and C request 0.1 mm overcut (−0.5, −1.0, −1.5,
−2.0 mm). B and D request 0.2 mm and add −2.1 mm. Only C and D include
the plans' BREAKS rectangles at −1.4 mm (nominal 0.5 mm remaining).

## Mechanism and prediction

In Ubuntu DXF2GCODE 20240509-2build1, under
`/usr/lib/python3/dist-packages/dxf2gcode/`:

1. `core/shape.py`, `Shape.Write_GCode`, selects the software-offset geometry
   before calling `PostPro.breaks.getNewGeos` (line 434).
2. `postpro/breaks.py`, `breakArcGeo` (lines 89–105), preserves the center
   and radius of the flanking arcs but inserts a `BreakGeo` between the two
   intersections.
3. `core/breakgeo.py`, `BreakGeo.Write_GCode` (lines 71–91), calls
   `LineGeo.Write_GCode` in **both** depth branches. Only the deeper
   branch lifts and restores Z. Thus a chord should already be visible on
   the first pass, before any lift.

Each west/east rectangle spans ±1.82 mm about the circle's center Y.
For compensated radius r = DXF radius − 0.8 mm, the intersections lie
at X = center X ± √(r² − 1.82²). The straight chord loses
r − √(r² − 1.82²) on each side. Predicted losses are 0.30471 mm for
flower, 0.34191 mm for the upper butterfly pair and 0.59605 mm for the
lower pair. All exceed the unchanged 0.04 mm per-bound geometry tolerance.

## Observations from the native exports

[GitHub Actions run 53199861969](https://github.com/cloudymike/cncdxf/actions/runs/53199861969/job/164744285647)
on Ubuntu 26.04, DXF2GCODE 20240509-2build1, diagnostic commit
`472a88b`. The following are measured software paths in mm. The ordinary
fixture screen passed in all eight cases. Independent contour geometry
passed in A/B and failed in C/D for both designs.

| Case | BREAKS | Overcut | Passes per contour | Flower review | Butterfly review |
|---|---|---:|---:|---|---|
| A | off | 0.1 | 4 | static pass | static pass |
| B | off | 0.2 | 5 | static pass | static pass |
| C | on | 0.1 | 4 | rejected, interior-1 | rejected, interior-4 |
| D | on | 0.2 | 5 | rejected, interior-1 | rejected, interior-4 |

### Tool-center bounds

Each tuple is (min X, min Y, max X, max Y), rounded to 0.0001 mm for
comparison. Observed extrema use the nested validator's sampled paths.
The table covers every pass. Bounds and arc records repeated at each
depth, and each 0.2 mm case reproduced its 0.1 mm counterpart's first
four passes including span Z. The fifth pass repeated the deep geometry.
All 126 loops closed with 0 mm endpoint gap. Rows within each design are
in observed cutting order in all four cases.

| Contour | Expected | A and B | C and D |
|---|---|---|---|
| Flower 1 | 44.4123, 44.4123, 55.5877, 55.5877 | 44.4124, 44.4124, 55.5876, 55.5876 | 44.7170, 44.4123, 55.2830, 55.5877 |
| Flower exterior | 11.7000, 16.0109, 88.3000, 83.9891 | 11.7006, 16.0108, 88.2994, 83.9892 | same as A |
| Butterfly 4 | 69.2141, 33.6504, 75.3674, 39.8037 | 69.2138, 33.6498, 75.3672, 39.8052 | 69.8100, 33.6503, 74.7710, 39.8037 |
| Butterfly 3 | 24.6326, 33.6504, 30.7859, 39.8037 | 24.6328, 33.6498, 30.7862, 39.8052 | 25.2290, 33.6503, 30.1900, 39.8037 |
| Butterfly 2 | 67.2757, 57.8795, 77.3057, 67.9094 | 67.2764, 57.8804, 77.3056, 67.9086 | 67.6180, 57.8793, 76.9640, 67.9087 |
| Butterfly 1 | 22.6943, 57.8795, 32.7243, 67.9094 | 22.6944, 57.8804, 32.7236, 67.9086 | 23.0360, 57.8793, 32.3820, 67.9087 |
| Butterfly exterior | 11.7000, 22.0996, 88.3000, 77.9007 | 11.6997, 22.0999, 88.3001, 77.9003 | same as A |

### Arcs and tab intervals

Every opening had two clockwise arcs in A/B and four clockwise arcs plus
two lines in C/D. For the flower the two original junctions were
(46.049, 46.049) and (53.951, 53.951), with center (50, 50) and radius
5.58756. In C/D these junctions remained and the flanking arcs ended or
began at the chord endpoints below. Their endpoint radii were
5.58756–5.58771. Butterfly centers reconstructed from start + I/J were
within 0.002 mm of CAD centers (X 27.70929 or 72.29071, Y 62.89444
or 36.72709). Across both conditions the upper pair had endpoint radii
5.01455–5.01551 and the lower pair 3.07591–3.07756. The regression logs
each arc's direction, center, endpoint radii and XY endpoints.

| Opening | West X | East X | West Y start → end (east reversed) | X loss per side |
|---|---:|---:|---|---:|
| Flower 1 | 44.717 | 55.283 | 48.180 → 51.820 | 0.30466 |
| Butterfly 4 | 69.810 | 74.771 | 34.907 → 38.547 | 0.59594–0.59635 |
| Butterfly 3 | 25.229 | 30.190 | 34.907 → 38.547 | 0.59594–0.59635 |
| Butterfly 2 | 67.618 | 76.964 | 61.074 → 64.714 | 0.34167–0.34226 |
| Butterfly 1 | 23.036 | 32.382 | 61.074 → 64.714 | 0.34167–0.34226 |

Each 3.640 mm line gives a nominal 2.040 mm width after subtracting
the cutter diameter. Each exterior had four straight spans. Flower plan
segments 13/7/1/19 gave nominal widths 3.109/3.300/3.109/3.300 mm,
butterfly 3/29/19/13 gave 2.847/2.847/3.325/3.325 mm. All spans ran at
pass depth on passes 1–2 and at −1.4 mm on all deeper passes (two raised
traversals per tab in C, three in D). A/B had no raised traversals.
These are nominal observations only. The retention screen stops before
certifying even the first contour's spans.

## Interpretation and next step

[The nested screen](../../tools/nested_retention.py) checks the minimum
pass Z then compares each component of the loop bounds to the offset
target in `check_pass`. On the first −0.5 mm pass the west and east
extrema already differ by more than 0.04 mm. Review reports
`Nested retention check failed: interior-1: compensated bounds mismatch`
for flower and the same message for `interior-4` for butterfly. That is
the first encountered opening. All four butterfly circles show the loss.

The exported chord endpoints reproduce the predicted X loss within
0.001 mm. The missing X extrema are directly visible in the linear
moves, independent of arc sampling. Native BREAKS processing explains
the rejection for these files. Changing overcut did not restore the
arcs. No evidence here justifies changing compensation, defaults or
validation tolerances.

Keep the candidates rejected. The measurements do not establish physical
tab strength, finished dimensions, general behavior on other shapes or
behavior in other CAM versions. In a separate experiment evaluate full
clearing for small openings with independent coverage and boundary checks.
If pursuing curved retention later, require arc-preserving traversal at
every depth and fresh checks for waste retention and clearance.
