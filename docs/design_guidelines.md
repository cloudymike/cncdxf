# Practical 2D design guidelines

Initial experimental guidelines for decorative through-cuts in the
owner's Cubiko. See [project goals](../GOALS.md). These are design
starting points, not maximum capability, manufacturing tolerances, or
permission to machine any geometry.

## Size, placement and tool selection

- Initial stock 100 × 100 mm; target intended design bounding box no
  larger than 75 × 75 mm, centered at X50,Y50 with G54 XY at stock min.
  Different stock and custom placement should be supported. Center
  based on actual geometry bounds (including curve extrema), not page
  size or drawing origin; preserve scale unless explicitly requested.
- A 75 mm square's nominal XY range is 12.5–87.5 mm. Outside compensation
  with the 1.6 mm tool gives tool-center extrema 11.7–88.3 mm.
  The model is not based on stock area percentage. Screen compensated
  cutting and all approach, retract and rapid movements in the actual
  measured fixture and refreshed machine snapshot.
- Prefer one bit per job, initially the 1.6 mm end mill. For fine
  features consider a smaller bit or simplify the design rather than
  assume arbitrary accuracy. Verify plunge capability, stick-out,
  backing and corresponding experimental feeds/depths.
- Initial minimum interior concave corner radius 2 mm where feasible
  (theoretical cutter radius 0.8 mm); holes 4 mm, slot width 3 mm,
  remaining web 5 mm. These guidelines apply to **actual** contours,
  not nominal labels alone. Tiny pointed convex details can be fragile;
  inspect and simplify if required. A cutter that fits a gap is not
  proof of access, retention or good edge quality.

## Fixture implications of the larger envelope

Reference [fixture geometry](fixture_geometry.md) and the [height-aware
fixture](../config/fixtures/job-measured-height-aware.json). With the
reported 20 mm tip-to-collet stick-out, 3.175 mm shank, 3.7 mm screening
stock stack and clamp H1 10.4 mm, the clamp top is +6.7 mm relative to
stock Z0. At -2 mm tip Z the collet bottom is +18 mm, above the clamp
top and 2 mm vertical allowance. At side extremes the nominal tool-center
gap from inward clamp X4.5/95.5 is 7.2 mm. The lower-segment screening
radius plus 2 mm XY allowance is 3.5875 mm (5.6875 with the previous
temporary 4.1 mm allowance). These are arithmetic comparisons for the
reference setup, not physical clearance certification. The full-envelope
schema-1 model may reject near-corner paths which the height-aware model
can screen; do not reduce radius or margins to force a pass. Confirm
actual installed geometry, including any wider feature below the collet,
fixture, physical travel, probe/gantry, origin, stock and workholding
before relying on either model. Supervised air cut and preflight remain
required; the 75 mm envelope has not been physically demonstrated.

## Geometry and cutting plan

1. Check drawing units, source provenance, extents, duplicate geometry,
   nonplanar entities and topology. Convert to mm when required.
2. Close or join intended contours without changing their design
   inadvertently. Keep separate inside and outside contour layers;
   never machine reference dimensions, stock outlines or annotations.
   A spline marked open can form a closed contour with a matching
   segment; yet neither endpoint coincidence nor valid DXF guarantees
   a simple, machinable loop.
3. Inspect curves, actual cutter-center access, narrow webs, tight
   concave valleys, small holes and sharp tips. Resize only after owner
   confirms intended dimensions; create a separate revised design if
   simplifying detail. Plan for internal cuts before external release.
4. Plan retention for **both the part and all loose internal waste**.
   Small openings may need another strategy (e.g. reviewed clearing)
   rather than a loose slug. Never assume free parts can be safely cut.
   Add tab regions explicitly in CAM or a separate reviewed revision.
   The current strict automated tab plan checker supports a restricted
   axis-aligned rectangular contour, not arbitrary curved/compound
   shapes. Review actual exported Z-paths manually for other contours.
5. Preview compensation, arcs, depths, clearance, tool identity,
   spindle/feeds and end position in the actual NC. Use the validator,
   fresh machine snapshot, [air-cut workflow](aircut.md) and [physical
   preflight](../tests/preflight_checklist.md). Do not bypass warnings
   or change a plan to match bad code.

Physical acceptance for applicable dimensions is ±0.2 mm after finishing
tabs, not a claim that all corners/curves meet it. Record edge/retention
observations and actual dimensions. Use the calibration analyzer with
`--tolerance-mm 0.2` for the agreed target; the existing default 0.1 mm
is the earlier stricter engineering target and remains unchanged in
this documentation-only PR. Adapt guidelines to actual results.
