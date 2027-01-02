# Experimental links for pocket_40mm_v1

Offline comparison only. No machining approval. The [Test 01 record](results/pocket_40mm_test01_2027-01-01.md)
reports **39:24 measured** with per-shape spindle cycles and full retracts,
some chip accumulation and no burning. No linked run has been measured.

## Reproduction

Use [local isolation](local_development.md). The first command compares four
variants of one disposable native export and screens their elevated copies.
The other commands illustrate separate review packages for this exact coupon.
Use a fresh ignored job directory for each. Keep the original
[coupon workflow and owner checklist](pocket_calibration.md#exact-coupon-review-and-preflight).

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 tools/compare_pocket_links.py
python3 tools/pocket_coupon.py prepare projects/reviews/pocket_local_v1 --spindle-strategy continuous --linking local --local-clearance-mm 1
python3 tools/pocket_coupon.py prepare projects/reviews/pocket_radial_v1 --spindle-strategy continuous --linking radial
```

Default remains per_shape with full retract. Both options require explicit
continuous spindle. Only prepare takes these options. Linked schema 3 binds
the mode, clearance, path and artifact hashes. Unlinked schema 2 stays intact.
Air and cut rebuild the review from the stored files, check the exact path
and use the same snapshot, travel, fixture and air integrity checks. The air
copy disables the spindle and shifts all Z by +3.1 mm, including local lifts
(+4.1 mm for the example). Confirm +15.1 mm reach separately. The native
regression compares every shifted block and exercises both phases with mock
snapshots. The CAM log covers the source export before linking.

## What changes

Five layers each have 31 rings in six pockets, hence 5 × (31 − 6) = 125
inter-ring transitions. Each original transition feeds up to +1 mm,
rapids to +12 mm and across, rapids down to +1 mm and feeds to depth.
The round trips total 3355 mm of Z, including 2750 mm rapid and 605 mm feed.
Both experiments keep 32 full-height XY moves at +12 mm (30 pocket entries
including layer changes, exterior entry and final return), one startup dwell
and the final stop. The exterior with 0.8 mm software offset, five passes
and four nominal 2.4 × 0.5 mm tabs is unchanged.

- **Local** feeds up and down at 40 mm/min and across at 250 mm/min.
  Specify +1.000 to +11.999 mm at 0.001 mm resolution. The exact path
  requires that height throughout each link. The measured fixture screen
  checks the swept move and vertical legs. The owner must independently
  verify a positive margin above actual stock variation, chips and obstacles
  throughout, including holder clearance. Reject uncertain clearance.
  Raising this setting does not raise the standard +1 mm entry approaches.
- **Radial** feeds outward at 40 mm/min without changing Z, then resumes
  at 250 mm/min. This proposed lower feed is untested for chip load or heat.
  The cutter engages new material. It is not a traverse through empty space.

The converter first screens the continuous export and identifies intervals
between verified rings. The output reader independently requires the exact
entry, feed changes, link and two closed concentric clockwise semicircles
per ring. Only successive starts on the same outward ray are supported.
Native starts were aligned at −135°. No optimizer is applied across pockets,
layers, tabs, arbitrary slots or waste.

With nominal cutter radius 0.8 mm the first radius ≤0.64 mm covers the
center. After each closed ring of radius r the cleared disk reaches r+0.8.
For next radius R the straight outward link has length R−r ≤0.64 mm
(native maximum 0.601041 mm). Its swept disk stays within R+0.8 and its
center stays inside the cleared disk. New engagement lies only in the
outer band of thickness ≤R−r, inside the next ring sweep. That ring overlaps
the previous disk and completes the next disk before any further link.
The original 0.001 mm coordinate-derived radius allowance remains. This
argument assumes a rigid center-cutting bit, full previous cuts, intact
stock and clear chips. It cannot establish cutting forces, actual diameter,
deflection, debris clearance, plunge suitability or resistance to lifting.

## Programmed estimates

Disposable DXF2GCODE 20240509-2build1, Python 3.14.4. All variants retain
330 arcs. Cutting XY includes all below-surface lines and arcs including
tab tops, excludes Z, and counts new radial cuts. Times are seconds.

| Strategy | Motions (rapid) | Cycles | Z mm | Cutting XY mm | Feed s | Dwell s | Rapid s | Total s | Saved vs baseline s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 1200 (470) | 156 | 4199.6 | 2848.33 | 1835.00 | 312 | 118.79 | 2265.79 | 0 |
| Continuous full | 1200 (470) | 1 | 4199.6 | 2848.33 | 1835.00 | 2 | 118.79 | 1955.79 | 310.00 |
| Continuous local +1 | 950 (95) | 1 | 1449.6 | 2848.33 | 1851.99 | 2 | 34.79 | 1888.78 | 377.01 |
| Continuous radial | 700 (95) | 1 | 844.6 | 2919.11 | 1033.67 | 2 | 34.79 | 1070.46 | 1195.33 |

The model sums distance at modal feed, programmed dwells and ideal rapid
time using the longest moving axis at [2000 mm/min](../config/grbl/settings.txt).
Unknown initial lift and first XY distances are omitted. Counts include
both moves. Acceleration, blending, sender delays and real spindle response
are omitted. The baseline model is about 98 s short of Test 01. Compare
model to model only. Relative to continuous full, local saves about 67 s
because it replaces mostly rapid travel. Radial saves about 885 s even
with 70.78 mm of additional cutting XY.

## Proposed owner comparison

First evaluate continuous full separately. Only after its review and
successful trial, compare local and then separately consider radial on
fresh matched backed 1.9 mm coupons with the same 40 mm design, 1.6 mm
tool, settings and fixture. Keep each trial conditional on independent
clearance, tool and engagement review, fresh snapshots, exact preflight
and a supervised spindle-off air trial. Stop for packed chips, heat,
rubbing, chatter, loose material, lifting or unexpected motion. Inspect
only after shutdown. Use the [trial checklist](pocket_calibration.md#owner-trial-checklist)
for elapsed time, chips, burning, edge quality, breakthrough, backing,
all four tabs and repeated X/Y readings before sanding. Compare individual
errors against ±0.2 mm and flag uncertain small bores. Record only actual
results. No inference to other designs or change to defaults.
