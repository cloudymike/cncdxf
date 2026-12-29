# Experimental machining parameters

No physical cuts have yet validated these candidate settings. Values represent the previously agreed starting profile, not manufacturer-approved feeds or cutting limits. Confirm bit entry capability and physical clearances first.

| Parameter | 1.0 mm | 1.6 mm (default) | 3.0 mm |
|---|---:|---:|---:|
| Tool ID | 10 | 16 | 30 |
| Commanded spindle RPM | 10000 | 10000 | 10000 |
| XY feed (mm/min) | 150 | 250 | 350 |
| Z feed (mm/min) | 30 | 40 | 60 |
| Maximum stepdown (mm) | 0.3 | 0.5 | 0.6 |
| Provisional final Z (mm) | -1.7 | -1.7 | -1.7 |
| Required retract candidate (mm) | +12 | +12 | +12 |
| Proposed tab width (mm) | 2 | 2 | 3 |
| Proposed remaining tab material (mm) | 0.4 | 0.4 | 0.4 |

Other previously discussed starting profiles: 0.8 mm (100 XY, 20 Z, 0.2 step), 2.0 mm (300 XY, 50 Z, 0.5 step); remaining diameters have no specific feed profile yet.

The configured main defaults are 1.6 mm, 10000 RPM, 250/40 feeds, -0.5 slice, -1.7 final, 0 surface, +1 mm slow approach, +12 mm retract, scale 1.0. For nominal stock, -1.7 implies 0.1125 mm overcut; actual thickness/flatness and backing determine final Z. For 1.6 mm, anticipated depth sequence -0.5, -1.0, -1.5, -1.7; verify actual code. A tab leaving 0.4 mm material would nominally stop at -1.1875 mm (relative to stock surface), NOT at -1.3 based solely on final Z without accounting for overcut. Confirm actual tab interpretation in exported paths.

Actual chip load is not determined because flute/edge count and actual RPM are unknown. Record milling performance in the CSV; change one parameter at a time, check edge quality, vibration, heat and dimensional accuracy. Stop if workholding loosens or the bit/stock behaves unexpectedly.
