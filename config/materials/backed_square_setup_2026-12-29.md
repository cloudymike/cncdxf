# Backed square calibration setup — 2026-12-29

Owner-reported setup observations, not physical machining results.

| Item | Recorded value | Basis |
|---|---:|---|
| Upper workpiece thickness | 1.9 mm | current sample/stock |
| Sacrificial plywood underneath | 1.9 mm | owner reported |
| Total height above printed spoilboard (G54 Z0) | 3.8 ±0.1 mm | owner measured; uncertainty estimated, cause unknown |
| Fixture screening height | 3.7 mm | conservative lower bound used in both JSONs |
| Installed maximum clamp height H1 | 10.4 mm | owner confirmed unchanged, clamp top away from board |
| Clamp XY positions | unchanged | owner confirmation |
| Clamp angle | more inclined | owner observation |
| Sliding or bowing | none observed | at rest, not tested under cutting load |
| +12 mm retract | reachable | owner confirmation |
| Nominal workpiece overcut | 0.1 mm into backing | programmed -2.0 mm relative to stock top |

Both [schema 1](../fixtures/job-measured.json) and [schema 2](../fixtures/job-measured-height-aware.json)
retain the original clamp footprints, tool dimensions and 2 mm XY/Z
allowances. Only the setup identity and screening stock-top height
change. The preceding unbacked 1.9 mm fixture files are available at
master commit `00c4ec6d2f715945158fb31beb90c8f8a6fcdc20` (before this change).
The 3.7 mm value is not a new measured material thickness. It makes
clamps appear 0.1 mm higher relative to the work origin than the nominal
3.8 mm reading. This is a screening allowance, not a statistical
measurement guarantee. The clamp rectangles must still enclose all
hardware despite their altered angle.

For either schema, clamp top relative to G54 is 10.4 − 3.7 = +6.7 mm;
adding 2 mm gives +8.7 mm required screening threshold; +12 leaves
3.3 mm beyond that threshold. At nominal 3.8 mm the threshold is 8.6 mm.
Before adding backing it was 10.5 mm. Actual available upper travel
must be independently confirmed; the owner reports +12 is still reachable.

Keep machining stock thickness 1.9 mm in the installer, validator and
[tab plan](../tabs/square_20mm_four_tabs.json). Do not substitute 3.7 or
3.8 mm. Keep final -2.0 mm, tab -1.4 mm and +12 retract. No new CAM
export is required merely for the backing change if the stock reference
and cutting parameters are unchanged. Re-establish and verify G54 Z0 on
the upper plywood surface, verify actual XY zero and the physical
clamp/holder clearances. The backing must remain flat, secured and
adequate for the intended overcut. Replace when degraded.

Remaining checks: verify actual upper sheet thickness and flatness near
the cut, complete [preflight](../../tests/preflight_checklist.md), confirm
all retention and movement clearances, perform supervised spindle-disabled
air cut. No physical cutting approval, no tab strength measurement.
The change does not establish that the nominal 0.1 mm overcut is sufficient
at every point; measure actual stock and setup.
