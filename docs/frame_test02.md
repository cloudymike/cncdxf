# Frame Test 02 — explicit 0.2 mm overcut experiment (historical procedure)

The owner reported Frame Test 01 dimensions within ±0.2 mm and eight
intact tabs, but portions did not cut through. The three-layer stack
may be uneven; the cause is not established. This trial originally varied the overcut allowance in the fixed-reference frame profile, without changing live CAM settings. The owner also improved flatness before the trial. First check flatness, clean interfaces, measure
the actual stock/backing and re-establish top Z-zero. A larger depth is
not a substitute for secure flat stock and adequate backing.

From repository root with native CAM installed:

```sh
job=projects/reviews/frame_nested_test02
fixture=config/fixtures/job-measured-height-aware.json
mkdir -p projects/reviews
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
    --fixture "$fixture" \
    --nested-tab-plan config/tabs/05_decorative_frame_nested.json \
    --overcut-mm 0.2 --output-dir "$job"
```

Use only the exact reference frame plan, 100 mm stock, 1.9 mm cutting
stock and 1.6 mm tool; no scaling, moving or arbitrary overcut. Previous review packages and ornament restrictions remain unchanged. The owner later selected 0.2 mm as the new-job default; this historical procedure keeps the explicit value. The isolated native CAM exporter owns the toolpath;
no manual G-code modification.

| Parameter | Test 01 | Test 02 proposal |
|---|---:|---:|
| Final Z | -2.0 | -2.1 |
| Max step-down | 0.5 | 0.5 |
| Pass depths | -0.5/-1/-1.5/-2 | -0.5/-1/-1.5/-2/-2.1 |
| Tab Z / nominal thickness | -1.4 / 0.5 | -1.4 / 0.5 |
| Deep traversals per tab | 2 | 3 |
| Air offset | +3.0 | +3.1 |
| Air minimum / retract | +1 / +15 | +1 / +15.1 |

Five passes are required at the unchanged maximum 0.5 mm step-down;
the fifth is a 0.1 mm finish-depth increment, not a duplicate pass.
Do not increase step-down just to save time. Native CI requires these
exact five passes on each contour and eight retained nominal tabs.
The existing fixed air minimum +1 mm is not relaxed; +3.1 mm translation
requires independently verified reachable +15.1 mm and clearance
throughout. If unavailable, stop; do not alter offsets to force a pass.

Follow the [Frame Test 01 procedure](frame_test01.md) with the new
job path and a fresh `evidence/start.json` from the actual current homed state.
Never reuse old snapshots. Review both contours, five passes each,
and three raised traversals per tab. Use the same helper:

```sh
python3 tools/frame_test.py "$job" --phase air \
    --fixture "$fixture" --machine-snapshot "$job/evidence/start.json"
```

It derives the depth and air offset from the checked manifest and
rechecks the full native path. Air targets +2.6/+2.1/+1.6/+1.1/+1.0,
tab +1.7, approach +4.1, retract +15.1. Record all seven physical
observations as before, now at five passes and final work X0 Y0 Z15.1.
At the actual air end use fresh `evidence/end.json` and:

```sh
python3 tools/frame_test.py "$job" --phase cut \
    --fixture "$fixture" --machine-snapshot "$job/evidence/end.json"
```

Both reports remain static, not machining approval. Confirm exact
file hashes, unchanged physical setup, retention, fresh coordinates,
normal safeguards and clearances. Only owner may opt in to supervised
physical experiment. No live config or controller changes. Stop on
uncertainty or abnormal motion. After safe stop record all eight
bridges, through-cut, backing, dimensions, time and observations.
Success requires full through-cut away from tabs, acceptable backing,
intact tabs and dimensions within ±0.2 mm. After the successful physical trial, the owner selected 0.2 mm for future backed basswood jobs; this remains subject to per-job checks and is not a universal approval.
