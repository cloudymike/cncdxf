# Original decorative DXF examples

Seven original, geometric decorative designs for the owner's occasional
craft cutouts. **Original untabbed examples are geometry-checked, not machining-approved.** The separate three-tab heart revision has one [owner-confirmed physical test](../../docs/results/heart_75mm_test01_2026-12-30.md). They deliberately increase complexity from simple outlines
to multiple openings. These are independent original drawings, not
tracings or derivatives of downloaded artwork.

![Preview of seven decorative examples](preview.svg)

The preview shows 100 × 100 mm stock for scale; the stock rectangle and
labels are **not in the DXF machining geometry**. Brown is the intended
outside outline and blue is an intended inside opening. The preview is
sampled from actual circular-arc and line geometry; use the DXF for
accurate dimensions.

## Files and dimensions

All DXFs are AutoCAD 2000 (AC1015), millimeter modelspace geometry in
the XY plane, centered by outer extents at X50,Y50 (within 0.001 mm),
within a 75 × 75 mm target design envelope (not a proven safe machining
envelope). The longest extent is 75 mm; the other dimension follows
the original proportions. No annotations, stock outline, splines,
overlapping duplicate contours or tab geometry are included. The
rounded polygons use closed LWPOLYLINEs with exact circular bulges and
straight segments; circles are CIRCLE entities.

| Drawing | Nominal W × H (mm) | Inside openings | Smallest arc radius (mm) | Minimum separation between separate contours (approx. mm) |
|---|---:|---|---:|---:|
| [01 Heart](01_heart.dxf) | 75 × 69.68 | None | 3.14 | — |
| [02 Rounded star](02_rounded_star.dxf) | 75 × 71.59 | None | 2.70 | — |
| [03 Flower](03_flower.dxf) | 75 × 66.38 | One Ø12.77 | 5.32 | 21.64 |
| [04 Butterfly](04_butterfly.dxf) | 75 × 54.20 | Two Ø11.63 + two Ø7.75 | 2.91 | 6.76 |
| [05 Decorative frame](05_decorative_frame.dxf) | 75 × 75 | 49 × 49 mm with R4 corners | 4.00 | 13.00 |
| [06 Ornament](06_ornament.dxf) | Ø75 | Seven Ø8 + one Ø6 hanging hole | 3.00 | 5.49 |
| [07 Lantern window](07_lantern_window.dxf) | 75 × 75 | 46 × 17 and two 20 × 26 rounded rectangles | 4.00 | 8.00 |

Dimensions are rounded from analytic geometry; inter-contour separation
uses sampled arc chords with at most 0.01 mm sagitta (about 0.02 mm
combined sampling uncertainty). It is not the minimum thickness across
every possible self-neck or a strength prediction. The rounded polygon
shapes are stylized, avoiding deliberately tiny acute interior features.
All closed path boundaries were screened for sampled self-intersection,
separation and containment. The narrowest inter-contour web in this set
is the ornament's hanging-hole-to-outside gap (~5.5 mm).

## Intent and order of experiments

Preferred initial tool is one 1.6 mm end mill for a complete design.
The existing 1.9 mm basswood/backing profile is experimental; it has
been owner-tested on small four-tab squares, not these examples.

| Drawing | Learning objective | Retention and cut-order considerations (review required) |
|---|---|---|
| Heart | First practical 75 mm outline: arcs, lines, concave transition | Outside only; consider several widely spaced tabs on broad sides, avoiding the tip and notch. |
| Rounded star | Rounded convex/concave turns, offset handling | Outside only; retain on robust side regions away from points and valleys. |
| Flower | First inside opening, curved outline | Internal opening before outline; retain its slug or use a reviewed clearing strategy; then retain the outer part. |
| Butterfly | Multiple inner holes and concave waist | Inner openings before perimeter; retain each slug or use reviewed clearing. Keep perimeter retention on broad wings, avoid narrow waist. |
| Frame | Exercises close to all four corners of the target envelope | Inner 49 mm slug requires positive retention; cut inside first, then retain frame across robust sides. |
| Ornament | True circles, eight holes and hanging-hole web | Review individual internal openings and retention/clearing; cut holes before outside circle. Keep perimeter retention away from the hanging hole. |

These are **not tabbed CAM designs**. No number, size or geometry of
tabs is specified as validated for these shapes. Plan actual part and
waste retention before generating or running a through-cut. Small
holes may be better made by a separately reviewed clearing operation
rather than releasing loose slugs; don't assume DXF2GCODE provides a
safe pocketing strategy. If retention isn't satisfactory, defer the
example or make a separate revised design. The existing strict
[retention validator](../../docs/retention_tab_validation.md) is
restricted to axis-aligned rectangular plans; it cannot prove retention
for these curved or compound examples. Manually review every intended
tab and actual Z path.

## Prepare and verify a job

1. Choose a file, inspect unit scale and intended dimensions before CAM.
   If another stock size is used, deliberately place/rescale a separate
   revision. The source is centered on **nominal** 100 mm stock.
2. Open in DXF2GCODE, verify how bulged polylines and circles are imported
   (actual CAM import/export has **not** been verified for these files).
   `INSIDE` and `OUTSIDE` identify intent only, not automatic compensation.
   Confirm internal offset for openings and external offset for the
   outline, and cutting order in CAM; confirm direction and arc geometry.
3. Select the one appropriate bit, measured stock/backing, feeds, depth,
   safe retract and retention strategy. Use a separate project/revision
   for reviewed tab geometry. Don't assume the CAD alone is a runnable job.
4. Export a new NC file, inspect actual paths, compensation, tab heights,
   cutting order, first/last moves and spindle timing in UGS. Use the
   [validator](../../docs/gcode_validation.md) with an actual fixture,
   current machine snapshot and relevant limits. Do not use the square
   tab plan for unrelated paths; manually review retention where the
   automated plan checker doesn't support the geometry. Do not treat a
   generic static pass as evidence of retention.
5. Follow [air-cut workflow](../../docs/aircut.md) and
   [physical preflight](../../tests/preflight_checklist.md). Record
   physical test evidence, actual file checksum and finished measurements
   separately. Stop if restraint, clearance or tool behavior is uncertain.

## Geometry and fixture checks performed

Local ezdxf 1.4.5 read/re-audit: each file opened, zero audit errors/fixes.
The offline standard-library regression parses the actual committed
DXFs (not a copy of expected vertices), verifies expected units/types,
one closed outer and expected inside contour count, analytic extent and
centering, no sampled self-intersections, internal containment and
inter-contour separation greater than 5.02 mm to allow sampling error.
All included arc radii are at least 2 mm. No general DXF repair or
machinability checker is introduced by this test.

The larger envelope was reviewed against the existing reference
height-aware fixture. For a 75 mm outside outline, 0.8 mm cutter-radius
compensation gives tool-center extremal X 11.7–88.3 mm. Inward clamp
X limits are 4.5 and 95.5; nominal side gap 7.2 mm. The modeled lower
shank radius 1.5875 mm plus the illustrative 4.1 mm XY allowance from
Test 02 is 5.6875 mm (additional modeled gap 1.5125 mm). With 20 mm
stick-out and -2 mm tip depth, the collet bottom is +18 mm versus
clamp-screen threshold +8.7 mm. This calculation assumes the exact
reference setup; it is not checking actual NC, tabs, approach, traverse,
holder/probe geometry or machine travel. The full-envelope model may
reject the near-corner path of the frame; never reduce margins merely to
pass. Reconfirm actual job geometry and use the
[fixture documentation](../../docs/fixture_geometry.md) before
considering movement.

Run the example regression offline:

```sh
python3 -m unittest discover -s tests -p test_decorative_examples.py -v
```

No new runtime dependency, generated NC, machine settings or physical
validation claim is included. The owner-agreed dimensional target is
±0.2 mm for applicable finished measurements; this has been demonstrated as reported for one three-tab heart revision only, not the remaining examples.

## Next decorative trials

[Three-opening lantern, flower and butterfly experiments](../../docs/decorative_trials.md) add exact, separate experimental retention plans. These test multiple retained internal slugs and curved tab traverses without changing original DXFs. Native CAM screening and physical trials remain distinct.

## Experimental revisions

- [Heart with three tabs](revisions/01_heart_3tabs.dxf):
  [design, plan and export procedure](../../docs/heart_three_tabs.md).
  The owner-reviewed untabbed contour is preserved; actual tabbed CAM
  export, supervised air cut and physical machining passed on 2026-12-30; see [results](../../docs/results/heart_75mm_test01_2026-12-30.md).
