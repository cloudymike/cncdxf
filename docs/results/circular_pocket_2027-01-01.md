# Circular pocket feasibility, 2027-01-01

**Software study only.** No physical trial, saved NC, production strategy
or automatic selection. The [BREAKS failures](circular_retention_2027-01-01.md)
remain rejected. A perimeter without retention can release a core of nominal
diameter max(0, opening diameter − 2 × cutter diameter) for openings at least
as large as the cutter. At 3.2 mm the 1.6 mm tool just reaches the center.
Exact tangency provides no overlap margin.

## Native control — rejected for order

The [native test](../../tests/integration/test_pocket_order.py) uses
a disposable metric drawing with five synthetic
concentric circles on layer 0 at (50, 50) mm. Their radii are already
tool-center values, so automatic compensation is off. With Ubuntu
DXF2GCODE 20240509-2build1 the measured fixture and GRBL screen passed.
The exported motion finished −0.5, −1.0, −1.5, −2.0 and −2.1 mm at
radius 0.64 mm before starting radius 1.28 mm, repeating all depths for
each of 1.92, 2.56 and 3.20 mm in turn. This is a regression check on a
rejected candidate. It does not rule out other native preparations.

## Synthetic comparison — static geometry only

The [offline test](../../tests/test_circular_pocket.py) models a single
opening at (50, 50) mm per case. It uses a 1.6 mm cutter, 1.9 mm backed
batch, the five depths above, 250/40 mm/min XY/Z, 10000 RPM and +12 mm
retract. At each depth it starts at the center, feeds outward along +X
between clockwise full circles, then returns through the cleared area to
the center. Equal increments divide the final centerline radius
(opening radius − 0.8 mm) into the fewest steps up to 0.64 mm (40%).
This is a proposed maximum, without physical validation.

| Opening (mm) | Rings per depth | Nominal step (mm) | Perimeter-only core (mm) |
|---:|---:|---:|---:|
| 3.2 | 2 | 0.400 | 0 |
| 4.8 | 3 | 0.533 | 1.6 |
| 6.4 | 4 | 0.600 | 3.2 |
| 7.75329 | 5 | 0.615 | 4.553 |
| 8 | 5 | 0.640 | 4.8 |
| 10 | 7 | 0.600 | 6.8 |
| 11.62993 | 8 | 0.627 | 8.430 |
| 12 | 9 | 0.578 | 8.8 |

The two butterfly sizes are isolated diameter comparisons only. The
upper pair, 10 and 12 mm are above five tool diameters and included for
comparison. Flower at 12.775 mm exceeds the 7.5-diameter study limit.

All eight synthetic cases passed. After the standard validator and
[fixture](../../config/fixtures/job-measured-height-aware.json) screen,
a separate reader checks the actual motion blocks against a restricted
sequence. A center-cutting plunge would clear a disk of radius 0.8 mm.
A complete concentric circle of radius r sweeps radii from max(0, r − 0.8)
to r + 0.8 mm. Strict overlap with the previous disk and increasing radii
therefore extend a continuous cleared disk at each depth. Radial links
stay inside the final boundary. Checking after every ring prevents a
perimeter-first sequence from temporarily isolating a core. The reader
checks the finished radius and step with 0.000001 mm numerical allowance
for synthetic rounding. This does not predict physical accuracy or change
production tolerances. Missing rings, tangency, wrong order, displaced or
partial arcs, boundary errors, depth and approach mutations are rejected.

## Layered native comparison

The same native test builds one disposable DXF per case. Each MILL layer
contains one copy of each pre-offset ring in increasing radius order.
Setting both Md and Sd to that layer's requested negative Z makes each
circle a single pass from stock top. The five layers precede a 40 mm
square centered at (50, 50) mm on layer 0 with 0.8 mm exterior offset,
rounded tool-center corners and four straight BREAKS spans. All offsets
are in the temporary geometry. Automatic compensation stays off.

Each ring has a separate spindle group, vertical entry on the ring and
retract. This differs from the synthetic center plunge with radial links.
The first radius must be strictly less than 0.8 mm so its sweep covers
the center. The first entry of each later depth is in the previously
cleared disk. There are 10–45 pocket spindle starts per opening, plus
one for the exterior. Retain the native spindle sequence for this study.
The owner accepts extra cycle time for occasional crafts. Observe entry
and restart behavior during future calibration.

The test applies the normal GRBL and height-aware fixture screen, then
reads the spindle groups in export order. Each ring must have exactly
one closed loop at the requested depth, two vertical moves at its start
and two clockwise semicircles with opposite endpoints about the CAD
center. These properties let the test compute annular coverage directly
from exported coordinates. It checks overlap, outward progress and
boundary at every depth, allowing 0.001 mm radial error for coordinates
rounded to 0.001 mm. The study applies a separate strict 0.64 mm maximum
to actual radial increments, including the first radius.

| Opening (mm) | Rings per depth | Largest increment (mm) | Max radial error (mm) |
|---:|---:|---:|---:|
| 3.2 | 2 | 0.400222 | 0.000445 |
| 4.8 | 3 | 0.533159 | 0.000524 |
| 6.4 | 4 | 0.601041 | 0.000080 |
| 7.75329 | 5 | 0.616597 | 0.000684 |
| 8 | 5 | **0.640639** | 0.000365 |
| 8 | 6 | 0.534573 | 0.000365 |
| 10 | 7 | 0.601041 | 0.000214 |
| 11.62993 | 8 | 0.627911 | 0.000164 |
| 12 | 9 | 0.578413 | 0.000063 |

The five-ring 8 mm case is rejected for exceeding the experimental
increment after rounding. The six-ring comparison stays within the limit.
All eight diameters have a passing static candidate.
Every pocket group precedes the single exterior group. The existing
nested pass checker verifies the exterior offset and all five depths.
Each of the four tabs traverses at −1.4 mm on three deep passes, giving
nominal 2.4 mm width and 0.5 mm remaining thickness. No strength or
finished dimensions were measured.

## Multiple openings in one native export

The [multiple-opening test](../../tests/integration/test_pocket_order.py)
uses four synthetic circles inside the same 40 mm square. The 18 mm
center spacing leaves at least 7 mm between nominal openings and at
least 5 mm to the finished exterior. These are design distances only.

| Observed order at each depth | Center X, Y (mm) | Diameter (mm) | Rings | Largest increment (mm) | Absolute radial error (mm) |
|---:|---:|---:|---:|---:|---:|
| 1 | 41, 41 | 3.2 | 2 | 0.400222 | 0.000445 |
| 2 | 59, 41 | 8 | 6 | 0.534573 | 0.000365 |
| 3 | 59, 59 | 10 | 7 | 0.601041 | 0.000214 |
| 4 | 41, 59 | 12 | 9 | 0.578413 | 0.000063 |

DXF2GCODE exported 24 rings at each of −0.5, −1.0, −1.5, −2.0
and −2.1 mm. The test reconstructs the center and sweep of each ring
in sequence and restarts the coverage check for every opening at each
depth. All 120 rings passed. Only then did the five exterior passes
begin. The four nominal 2.4 × 0.5 mm tabs each had three raised traversals.

The ordinary GRBL and height-aware fixture screens passed. An additional
check matched each above-stock XY rapid to the next group's entry point,
followed by the final return to G54 X0 Y0. All 122 positioning moves
were at Z +12 mm. The initial machine position is unknown. No live
machine coordinates were read. The result covers this layout and export
only, including the native spindle stops and starts.

## Limits and next decision

The [square entry record](square_20mm_test01_2026-12-29.md) cites an
owner-reported center-cutting listing. Actual plunge capability, chip
evacuation and feed suitability for repeated pocket entry remain unverified.
The disk proof assumes a cutting center and nominal rigid tool. Confirm
the installed bit or separately investigate another entry before use.

Clearance at other placements, actual travel, repeated entry behavior,
edge quality and ±0.2 mm finished
dimensions remain unverified. Before applying the strategy to a design,
check every opening, intervening move and retained contour in that export.
Keep physical calibration separate. No UGS loading or machining approval.

Reproduce from the repository root under the [isolation guide](../local_development.md).

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_circular_pocket.py -v
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s tests/integration -p test_pocket_order.py -v
```
