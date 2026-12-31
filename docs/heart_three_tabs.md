# 75 mm heart: three-tab revision

**Owner-confirmed actual CAM export, air cut and physical cut on 2026-12-30.** See [Heart Test 01](results/heart_75mm_test01_2026-12-30.md) for measured results, photos and limits. Retention remains experimental for other jobs.
The owner reviewed the original heart and confirmed the compensated
untabbed export passed fixture screening on 2026-12-30. Do not machine
that untabbed export. The [original DXF](../designs/examples/01_heart.dxf)
is unchanged. Open the [new revision](../designs/examples/revisions/01_heart_3tabs.dxf)
in DXF2GCODE; the same nominal part outline and three closed rotated
BREAKS polygons are present. The polygons are not cutting contours.

| Parameter | Value (mm unless noted) |
|---|---|
| Stock / sacrificial backing | 1.9 / 1.9 |
| Nominal part | 75 × 69.684; centered X50 Y50 |
| Tool | 1.6 mm, outside CAM compensation |
| Tabs | 3, left flank, right flank, lower-left diagonal |
| Break span along each toolpath | 3.62 (nominal retained width ~2.02) |
| Radial extent across each path | 6 |
| Maximum tab cut Z / nominal thickness | -1.4 / 0.5 |
| Pass Z | -0.5, -1.0, -1.5, -2.0 |
| XY / Z feed (mm/min), RPM | 250 / 40, 10000 |
| Retract | +12 |

The third tab is deliberately off the rounded tip and notch. The
3.62 mm span includes the 1.6 mm cutter and 0.02 mm allowance for
rounded CAM coordinates. This is an experimental reduction in retention
relative to the square and is not proof of adequate strength. Use more
retention or defer the job if the arrangement is not satisfactory.

## Export and check

Inspect the revision in LibreCAD and DXF2GCODE. Verify units, original
outline, exactly three break polygons, the DXF-compatible separator
(`BREAKS! Md!-1.4 FeedZ!40 FeedXY!250`), clockwise outside software
offset (not controller G41/G42), tool, feeds and Z. Export separately as
`gcode/calibration/heart_3tabs_test01.nc`. Review the entire path
in UGS, especially the break transitions and final return. Do not run
if DXF2GCODE does not recognize the rotated polygons.

```sh
python3 tools/validate_gcode.py gcode/calibration/heart_3tabs_test01.nc \
  --fixture config/fixtures/job-measured-height-aware.json --require-fixture \
  --tab-plan config/tabs/heart_75mm_three_tabs.json --require-tabs
```

The [schema-3 plan](../config/tabs/heart_75mm_three_tabs.json) declares
the compensated reference contour from the owner-pasted untabbed
export, plus the three designed tab spans. The strict checker compares
all below-stock moves to the planned four passes, including every
entry, arc, split straight, lift, traverse, lower and final exit;
extra/reordered/missing moves fail. XY and IJ tolerance is 0.003 mm
for export rounding only; Z tolerance is 1e-7 mm. Actual tab traverse
length minus diameter and stock plus deepest Z are reported; the CLI
interval numbers for these tabs are distances along their respective
straight segment, not X or Y coordinates. Expected 48 arcs and 12 tab
traverses, of which six are raised on the last two passes. The synthetic
unit test is not a CAM export. The owner-reported actual export did pass this screen (142 moves, 48 arcs, 12 traverses). A different start, direction, split or
other CAM difference fails closed; investigate rather than changing the
plan merely to pass. This schema is not a general curved-contour
retention validator; schemas 1/2 remain unchanged for squares.

Use a fresh machine snapshot for the original file and the independently
generated air cut, require machine screening, complete the preflight,
verify actual stock/tool/fixture and supervised spindle-off air cut.
See [air cut](aircut.md), [preflight](../tests/preflight_checklist.md)
and [retention](retention_tab_validation.md). No physical approval or
unvalidated standalone G-code is included.
