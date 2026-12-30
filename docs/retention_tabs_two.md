# Proposed two-tab 20 mm calibration square

**Experimental revision, not physically tested.** The original
[four-tab DXF](../designs/calibration/cubiko_square_20mm_tabs.dxf) and
[schema-1 plan](../config/tabs/square_20mm_four_tabs.json) remain unchanged.
This design responds to the owner's observation that four nominal 3 mm
tabs are excessive for the small calibration square. It reduces retained
material by half, but does NOT establish that the reduced retention will
survive cutting.

## Design

[Two-tab DXF](../designs/calibration/cubiko_square_20mm_2tabs.dxf) and
[explicit schema-2 plan](../config/tabs/square_20mm_two_tabs.json).

| Setting | Value |
|---|---:|
| Nominal square / location | 20 × 20 mm, X40–60 / Y40–60 |
| Bit / external radius | 1.6 / 0.8 mm |
| Tabs | 2 opposing sides (west/east) |
| Tangential interval Y | 47.7–52.3 mm, each side |
| Radial break regions | X37–43 and X57–63 |
| Programmed span | 4.6 mm |
| Nominal retained width | 3.0 mm |
| Tab depth / nominal thickness | -1.4 / 0.5 mm |
| Stock / backing | 1.9 / 1.9 mm |
| Normal pass Z | -0.5, -1.0, -1.5, -2.0 mm |
| Retract / feed XY / feed Z / RPM | +12 / 250 / 40 / 10000 |

Only tab count/location changes from the reference design. The nominal
per-tab cross-section (3 × 0.5 mm) is unchanged; two nominal areas total
3 mm² versus 6 mm² for four. This does not establish strength. Two
edges without tabs facilitate caliper measurement, but the reduced
restraint could permit lifting/twisting. Remeasure stock and fixture,
verify tab retention for the exact setup and do not cut if uncertain.
Consider the original four-tab design or other appropriate retention
when establishing Z repeatability; change only one experimental variable
at a time if possible.

The DXF uses the same `OUTSIDE` and
`BREAKS! Md!-1.4 FeedZ!40 FeedXY!250` layers as the reference. Only the
north/south break rectangles are removed; no stock outline or other
cutting contour added. It was reopened/audited with ezdxf (3 modelspace
entities; no errors/fixes, mm). CI checks geometry using the standard
library. The original drawing is preserved.

## Export and offline checks

Use the existing Cubiko profile and DXF-compatible ! separator. Open the
new DXF separately, verify exactly two BREAKS regions on vertical sides
and the correct outside software compensation, start and clockwise
rounded corner path. Export a **new** file named for the new design,
e.g. `gcode/calibration/cubiko_square_20mm_2tabs_test01.nc`. Do not
overwrite the four-tab reference or reuse its plan.

Inspect actual Z path: the west/east intervals should traverse at -0.5
and -1.0 on passes 1 and 2, then -1.4 over tabs on passes 3 and 4.
North/south straight sides should run uninterrupted at normal pass Z.
Expected synthetic sequence: 66 motion blocks, 16 quarter-circle arcs,
4 passes, 8 tab traverses (4 actual raises). These numbers are based on
an expected explicit DXF2GCODE-like sequence, **not a real CAM export**.
If the actual export differs, inspect and investigate rather than
relaxing the screen or rewriting the plan just to pass.

```sh
python3 tools/validate_gcode.py \
  gcode/calibration/cubiko_square_20mm_2tabs_test01.nc \
  --fixture config/fixtures/job-measured.json --require-fixture \
  --tab-plan config/tabs/square_20mm_two_tabs.json --require-tabs
```

Use a fresh reviewed machine snapshot for travel screening. Then
independently review any generated air-cut file, follow the [air-cut
workflow](aircut.md) and [preflight](../tests/preflight_checklist.md);
do not use generic validation alone to establish retention. No actual
two-tab CAM export, air cut or machining result has been recorded. Stop
on movement of the square, insufficient retention, chatter or any
unexpected behavior. Record the result separately from the four-tab
calibration. No live settings or generated NC are committed.

## Further design variations

Schema 2 accepts multiple nonoverlapping intervals per side and a
subset of sides, subject to the strict ordered path and dimension checks
described in [retention validation](retention_tab_validation.md). The
plan is intentionally declared from the design, not reverse-engineered
from an export just to make it pass. This is still limited to a single
axis-aligned rectangular contour; it does not support arbitrary paths or
certify physical strength.
