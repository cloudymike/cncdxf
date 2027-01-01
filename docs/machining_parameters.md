# Experimental machining parameters

Values are experimental, not manufacturer-approved feeds or cutting limits. The 1.6 mm profile (10000 RPM, 250/40 mm/min, 0.5 mm step, -2.1 mm default final, +12 mm retract) is the preferred experimental baseline for this backed 1.9 mm batch following the successful Frame Test 02 and two owner-reported four-tab through-cuts and one successful [three-tab heart](results/heart_75mm_test01_2026-12-30.md). See [Test 01](results/square_20mm_test01_2026-12-29.md) and [Test 02](results/square_20mm_test02_2026-12-29.md). The heart measurements met ±0.2 mm as reported (width at limit); repeatability, other tooling, two-tab squares and other shapes remain unverified. Confirm bit entry and physical clearances for each run.

| Parameter | 1.0 mm | 1.6 mm (default) | 3.0 mm |
|---|---:|---:|---:|
| Tool ID | 10 | 16 | 30 |
| Commanded spindle RPM | 10000 | 10000 | 10000 |
| XY feed (mm/min) | 150 | 250 | 350 |
| Z feed (mm/min) | 30 | 40 | 60 |
| Maximum stepdown (mm) | 0.3 | 0.5 | 0.6 |
| Provisional final Z (mm) | -2.0 | -2.1 | -2.0 |
| Required retract candidate (mm) | +12 | +12 | +12 |
| Proposed tab width (mm) | 2 | 2 | 3 |
| Proposed remaining tab material (mm) | 0.4 | 0.4 | 0.4 |

Other previously discussed starting profiles: 0.8 mm (100 XY, 20 Z, 0.2 step), 2.0 mm (300 XY, 50 Z, 0.5 step); remaining diameters have no specific feed profile yet.

The owner sampled five boards from the new 100-board batch; all measured
1.9 mm. See the [material batch record](../config/materials/basswood_batch_2026-12-29.md).
The proposed repository defaults are 1.6 mm, 10000 RPM, 250/40 feeds,
-0.5 slice, -2.1 final, 0 surface, +1 mm slow approach, +12 mm retract,
scale 1.0. The preserved historical configuration capture has -1.7 mm;
the owner-reported four-tab NC uses -2.0 mm and Tool 1 (1.6 mm), not
the prospective tool-table identifier in the table above. Preserve
actual exported tool parameters and verify the installed bit.

For actual 1.9 mm stock, -2.1 implies the owner-selected 0.2 mm overcut into suitable
sacrificial backing; actual thickness, flatness and backing determine
final Z. Confirm the backing and hardware clearance before applying a
through-cut profile. Anticipated sequence for the 1.6 mm bit: -0.5,
-1.0, -1.5, -2.0, -2.1; verify actual code. A tab leaving 0.4 mm material
would stop at -1.5 mm, based on actual stock thickness, not final cut Z.
Confirm actual tab interpretation and retention in exported paths.

To calculate a different provisional final Z for another measured batch,
supply `--stock-thickness-mm` and `--overcut-mm` to the installer
and validator. Defaults are 1.9 and 0.2 mm; the calculated depth rounds
outward to the export precision of 0.001 mm. The calculator rejects a
depth plus 12 mm retract exceeding the reported 39 mm Z stroke, which
is a theoretical limit only. Do not treat this arithmetic as proof of
physical travel or clearance. The validator also retains explicit
`--min-z` for other reviewed jobs. Backing is not included in stock
thickness for this cut-depth calculation; it is included in the
fixture stock-top measurement.

Actual chip load is not determined because flute/edge count and actual RPM are unknown. Record milling performance in the CSV; change one parameter at a time, check edge quality, vibration, heat and dimensional accuracy. Stop if workholding loosens or the bit/stock behaves unexpectedly.
