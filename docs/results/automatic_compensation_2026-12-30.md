# Automatic compensation — PR #23 native results (2026-12-30)

Source: [PR #23 integration run](https://github.com/cloudymike/cncdxf/actions/runs/52901471196),
head `55d56f7df1299a68750f81e08dbc459f14475cab`, native Ubuntu 26.04
package `dxf2gcode 20240509-2build1`. Results are from the actual
`COMPENSATION_RESULT` / `COMPENSATION_SUMMARY` log records, not physical cuts.

All 14 exports passed the limited GRBL/fixture screen; all seven OFF
controls matched uncompensated CAD geometry. Five of seven ON candidates
passed independent compensated geometry checks.

| ON case | Observed result |
|---|---|
| 20 mm disk | PASS; center-path diameter 21.6006 mm |
| 20 mm square, four tabs | PASS; 21.6 × 21.6 mm; strict 16 tab traverses PASS |
| Heart | PASS; center bounds [11.6999, 14.3578, 88.3001, 85.6427] mm |
| Reversed heart | PASS; same outside compensation |
| Heart, three tabs | PASS; strict 12 tab traverses PASS |
| Frame | FAIL; outer correct, inner offset outward; outside first |
| Ornament | FAIL; outer correct, all holes offset outward; outside first |

Frame inside center-path bounds were [24.7,24.7,75.3,75.3] mm,
instead of [26.3,26.3,73.7,73.7] mm (50.6 instead of 47.4 mm
center-path size); maximum signed distance error 1.6074 mm.
Ornament nominal 8 mm holes had approximately 9.5972 mm center-path
diameters, not 6.4 mm; the nominal 6 mm hanging hole had approximately
7.5976 mm instead of 4.4 mm. Maximum signed distance error 1.6099 mm.
Both OFF and ON ran outside before inside for the two nested designs.
Wrong-side offset could yield holes approximately 3.2 mm oversize
with this tool; these are predicted errors, not measured parts.

**Conclusion:** do not switch the routine configuration to automatic
compensation. A successful CI experiment only indicates the comparison
ran; it does not approve all candidates. No machine, fixture, retention
configuration, or machining baseline has changed. The next investigation
is [single-layer nested compensation](../nested_contour_experiment.md).
