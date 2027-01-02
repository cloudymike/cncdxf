# Circular pocket calibration coupon v1

**Review only; one owner-reported physical trial completed. No general machining approval.** The [original metric
DXF](../designs/calibration/pocket_40mm_v1.dxf) contains finished outlines
on layer 0. Direct perimeter export could release loose cores and the part.
Do **not** send this drawing through the ordinary contour workflow.
The [simple workflow](simple_job_workflow.md) does not handle this coupon; use the separate exact-coupon preflight below.
Ordinary `prepare_dxf.prepare` rejects A because its 1.6 mm radius
is below the 2 mm minimum. The layout regression asserts that rejection,
checks B–F and the square through ordinary preparation, and checks all
six analytically. The separate native experiment reads nominal entities,
generates temporary review geometry and discards its NC.

## Pocket Calibration Test 01

Owner-reported on 2027-01-01. The 1.6 mm cutter cleared all six pockets
in the successful 39:24 coupon run. All four exterior tabs stayed intact.
The job used 155 rings, 156 starts with 2 s dwells and full +12 mm
retractions. See the [physical record](results/pocket_40mm_test01_2027-01-01.md)
for dimensions, hashes, minor fuzz, chip buildup and measurement limits.
The [experimental linking comparison](pocket_linking.md) keeps this baseline
and requires a separate opt-in for reduced retracts.

The proposed continuous comparison removes 155 dwells, or 310 s (5:10)
of programmed waiting. Actual elapsed time, heat, chip evacuation and
finish remain unmeasured in continuous mode. Keep `per_shape` as default.
For Test 02 change only spindle timing, repeat the checklist below with
fresh evidence and compare elapsed time, clearance of each pocket, tab
survival, edge quality, dimensions and signs of heat.

## Layout and comparison

The 40 × 40 mm square spans X and Y 30–70 mm on 100 × 100 mm stock.
View from above with +Y up. Identify holes by position before removing
the coupon. Dimensions below are in mm. The last column is the predicted
loose core diameter for a single untabbed perimeter with a 1.6 mm tool.

| ID in export order | X | Y | Finished Ø | Rings per depth | Largest exported step | Perimeter core |
|---|---:|---:|---:|---:|---:|---:|
| A | 37 | 41 | 3.2 | 2 | 0.400222 | 0 |
| B | 50 | 41 | 10 | 7 | 0.601041 | 6.8 |
| C | 63 | 41 | 8 | 6 | 0.534573 | 4.8 |
| D | 63 | 59 | 4.8 | 3 | 0.533159 | 1.6 |
| E | 50 | 59 | 12 | 9 | 0.578413 | 8.8 |
| F | 37 | 59 | 6.4 | 4 | 0.601041 | 3.2 |

The narrowest finished web is 3.8 mm (E–F). C leaves 3.0 mm to the
right edge. The [layout test](../tests/test_pocket_calibration.py)
checks both distances. General web strength and resistance to lifting remain unknown.

A, C, D and F cover the initial range through five tool diameters.
A perimeter at A only touches the center. Pocket all six for positive
overlap. B and E compare the extra work of 35 and 45 ring starts with
the retention problem of contouring. An untabbed core is unacceptable.
For the [previous BREAKS geometry](results/circular_retention_2027-01-01.md)
with half-span 1.82 mm, predicted chord loss is
`r − sqrt(r² − 1.82²)` for tool-center radius `r = Ø/2 − 0.8`.
B and E lose 0.415 and 0.329 mm per side. Even a separate 20 mm opening
would lose 0.182 mm, above the 0.04 mm geometry limit. These are
calculations only. Omit the larger retained circle until an arc-preserving
method proves geometry and slug retention. Keep the square as a straight
tab comparison. Do not cut comparison controls.

## Reproduce the disposable export

Follow the [local isolation guide](local_development.md) and run from root.

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -p test_pocket_calibration.py -v
/usr/bin/python3 -m unittest discover -s tests/integration -p test_pocket_order.py -k coupon -v
```

The [native regression](../tests/integration/test_pocket_order.py) reads
the circles and verifies the outline against the [PR #44 square](results/circular_pocket_2027-01-01.md).
It substitutes pre-offset tool centers with automatic compensation off.
At each depth the first ring covers the center and successive clockwise
rings overlap, increasing to the finished radius less 0.8 mm. Native
entry is vertical on each ring. Keep separate depth layers and the
0.64 mm maximum radial increment. The single-layer
sequence and five-ring 8 mm variant remain rejected.

Observed with DXF2GCODE 20240509-2build1 on the disposable profile for
1.9 mm stock, 1.6 mm tool, 250/40 mm/min XY/Z and 10000 RPM:

- 31 rings in A–F order at each of Z −0.5, −1.0, −1.5, −2.0 and −2.1 mm.
  All 155 closed rings passed coverage and boundary checks. Largest
  absolute **finished radius** error was 0.000524 mm in the rounded NC.
  This describes coordinates only.
- One exterior group followed, with tool-center bounds 29.2–70.8 mm
  in X and Y. Four mid-side tabs each traversed at Z −1.4 mm on the
  last three passes, nominally 2.4 mm wide × 0.5 mm remaining.
- All 157 XY positioning moves including return to G54 X0 Y0 were at
  Z +12 mm. The GRBL and [measured fixture](../config/fixtures/job-measured-height-aware.json)
  screens passed using 3.7 mm conservative stack height. Initial machine
  position, travel and actual clearance remain unknown.

## Exact coupon review and preflight

Use the [separate offline tool](../tools/pocket_coupon.py) only for this
revision, the measured backed fixture above and the fixed profile above.
The source and fixture are pinned by SHA-256. No automatic pocket selection,
controller access or change to ordinary preparation. Follow the
[local isolation guide](local_development.md) for development. Only the
owner captures live readings and decides whether to proceed between phases.

From the repository root, choose a new ignored directory for each review.

```sh
mkdir -p projects/reviews
job=projects/reviews/pocket_40mm_v1_next
python3 tools/pocket_coupon.py prepare "$job"
```

For a separate continuous comparison, use a new directory and select
the strategy **only at prepare**. Use the chosen job for all later phases.

```sh
job=projects/reviews/pocket_40mm_v1_next_continuous
python3 tools/pocket_coupon.py prepare "$job" --spindle-strategy continuous
```

Schema 2 binds `spindle_strategy` to the review and its hashes. Recreate
older reviews in a new directory. Air and cut recheck that choice against
the NC. Never edit a prior manifest or reuse a prior air trial.

The shell expression `${job##*/}` gives the directory basename. See the
[shared layout and legacy paths](simple_job_workflow.md#job-layout).
The console shows the exact paths, strategy, static checks and warnings.
Keep the hashed `evidence/cam.log` with the job.
Inspect `evidence/review.json`, both DXFs, `fixture.json` and `"$job/${job##*/}_milling.nc"`.
The report binds the inputs, generated centerlines and actual export. Its
`path` section checks every executable block including the tabs independently
of the general validator (which still warns about no generic tab plan).
Expect 156 starts for `per_shape` or one for `continuous`, always with
a 2 s startup dwell and vertical entries at 40 mm/min. In continuous mode
the spindle runs across all intermediate +12 mm transfers and stops after
the final +12 mm retract before returning to work X0 Y0. Review
[spindle timing](batch_dxf2gcode.md#experimental-spindle-timing).
Verify the operator checklist below before proceeding.

For the owner only, capture a fresh complete stationary UGS report as
described in the [snapshot instructions](simple_job_workflow.md). Paste
it to the snapshot command and finish with Ctrl+D. Keep snapshots local.

```sh
python3 tools/cnc_job.py snapshot "$job/evidence/start.json"
python3 tools/pocket_coupon.py air "$job"
```

Inspect `evidence/air_preflight.json` and `"$job/${job##*/}_aircut.nc"`.
The copy commands M5 and S0 and raises all Z targets by +3.1 mm.
It retains the selected timing dwells with the spindle disabled. Check
the lowest Z +1.0 mm and **independently verify Z +15.1 mm is reachable**.
The owner's +12 mm confirmation alone is insufficient. Stop if uncertain.

Only after a successful supervised spindle-off air trial and unchanged
setup, capture new readings at the return position and screen again.

```sh
python3 tools/cnc_job.py snapshot "$job/evidence/end.json"
python3 tools/pocket_coupon.py cut "$job"
```

Inspect `evidence/cut_preflight.json`. This phase regenerates the air file and
prior report, checks unchanged G54 and X0 Y0 Z+15.1 mm within 0.01 mm,
and screens both programs from the new snapshot. It writes only a report.
Match the exact files and hashes before any owner decision. Outputs are
exclusive. After a failure, changed setup or stale snapshot, stop and
start a fresh review in a new directory. Hashes detect accidental changes.
Software cannot verify freshness, actual travel, tool capability or a
physical air trial. No phase grants machining approval.

## Owner trial checklist

1. **Hold here** until the exact export and its spindle-off air copy
   pass the separate screens above. Bind the DXF revision,
   tool, profile, fixture, NC hash and reports. Repeat the checks above
   on that file. Review first lift, approaches, every arc and transfer,
   all entries, spindle speed and startup dwells, retracts, stop and end.
   A changed export requires fresh review.
2. Confirm the installed cutter supports repeated vertical entry into
   this material, including flute reach and chip removal. If uncertain,
   defer the trial. Recheck stock thickness and flatness, backing and
   clamp security. Z −2.1 mm assumes this backed 1.9 mm batch with
   0.2 mm overcut. Verify stickout, screws, holder and probe clearance.
3. Owner verifies G21 G90 G17 G94, G54 XY at stock minimum and Z at
   stock top, fresh stationary coordinates and full travel for both
   files including the initial lift. Follow [air review](aircut.md)
   principles with independently checked heights. Perform a supervised
   spindle-off air cut and verify return and unchanged setup before
   deciding on any supervised cutting trial.
4. Stop for a failed restart, packed chips, rubbing, burning, chatter,
   lifting, web or tab damage, loose waste or unexpected motion. Record
   the affected feature and stage. Inspect only after safe shutdown.
5. Photograph both faces and backing before cleanup. Record elapsed
   machine time separately from tab removal and cleanup time. Inspect
   all four tabs, webs, complete breakthrough, backing grooves, residual
   cores, bottom lip, fuzz, tearout and edge quality per hole.
6. After removing tabs, measure square X/Y away from tab scars and
   each opening across X/Y twice before sanding. Record instrument,
   resolution and raw readings. Use suitable pin gauges to bracket small
   bores if internal jaws cannot seat. Record bounds or unmeasurable
   dimensions explicitly. Pins alone cannot establish roundness.
   Report signed error (measured minus nominal) and spread. Flag any
   applicable reading outside ±0.2 mm or uncertain at the boundary.
   One coupon cannot establish repeatability.
7. Add actual observations only to [calibration results](../tests/calibration_results.csv)
   with a linked trial record. Keep failures and missing values explicit.
   Compare quality and cleanup across sizes before expanding the range
   or proposing any default change.

## Physical baseline

[Pocket Calibration Test 01](results/pocket_40mm_test01_2027-01-01.md)
cleared all six holes with four exterior tabs intact in 39:24.
Individual opening readings were not uniformly within ±0.2 mm.
Keep the original strategy as a measured comparison, with no defaults
changed. Continuous spindle, local linking and a larger retained circular
opening are separate experiments. Do not machine rejected circular BREAKS
controls.
