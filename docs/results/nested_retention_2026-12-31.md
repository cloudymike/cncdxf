# Initial native nested retention results — 2026-12-31

[PR #27 initial CI run](https://github.com/cloudymike/cncdxf/actions/runs/53039884395)
(head `ce5e5d6254222dc210117729ce2b3c04aea70b59`), native Ubuntu 26.04.
Both required checks passed; this does not mean every candidate passed.

- Frame: all four passes on the interior first, then all four exterior
  passes. Both the new retention screen and independent contour geometry
  and order checker passed. Eight declared tabs (four per contour),
  16 verified deep-pass traversals, all nominal minimum widths 2.04 mm
  and nominal thicknesses 0.5 mm. Static fixture screen passed.
- Ornament: candidate **rejected** at the preceding static screen.
  Retention was not evaluated and no package published. The initial log
  did not expose the underlying static error; the integration diagnostic
  was extended for subsequent runs. Do not infer arc-retention support.

No physical cuts were performed. No physical strength, accuracy or
machine travel approval is inferred. Frame is the appropriate next
physical-test candidate after fresh review and preflight.

## Final PR #27 run

[Final CI run](https://github.com/cloudymike/cncdxf/actions/runs/53040127662),
head `5d4beeeb513e91859963ca3eb990cc325ef32072`: both required checks
passed. Frame retained all eight nominal tabs with two deep traversals each.
The ornament was rejected before retention evaluation:
`Compensated cutting bounds differ from nominal exterior by >0.04 mm`.
No ornament package was published. Investigate this separately; do not
relax tolerances simply to obtain a pass.
