# Frame Test 01 — first nested physical cut (pending)

This is the next experiment after the successful heart. The original
[decorative frame DXF](../designs/examples/05_decorative_frame.dxf) is
75 × 75 mm with a 49 × 49 mm rounded opening; nominal wall width 13 mm.
Native CI proved the compensated path, inside-first order and eight
nominal retention tabs, not physical machining. The ornament remains
blocked and is not part of this trial.

## 1. Prepare once, before touching the machine

From the repository root (native dependencies already installed):

```sh
mkdir -p projects/reviews
job=projects/reviews/frame_nested_test01
fixture=config/fixtures/job-measured-height-aware.json
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
    --fixture "$fixture" \
    --nested-tab-plan config/tabs/05_decorative_frame_nested.json --overcut-mm 0.1 \
    --output-dir "$job"
```

The examples use the [current job layout](simple_job_workflow.md#job-layout).
`${job##*/}` expands to the directory basename in the shell.
Use a new job directory for retries; do not overwrite previous evidence.
Check the actual stock and fixture before using the recorded fixture;
if changed, update measurements and create a new review. Open the
prepared DXF and review the NC in UGS without running it. Confirm the
opening is cut first (four passes), then the outside (four passes);
four tabs on each. Both the frame and central waste must remain held.
No tool change. Expected tool-center bounds are outer 11.7–88.3 mm
in X/Y, inner 26.3–73.7 mm in X/Y; do not confuse these with finished
dimensions (75 and 49 mm). Inspect every entry, retract and transfer.

| Parameter | Existing reference trial profile |
|---|---:|
| Stock / backing | 100 × 100 × 1.9 mm / 1.9 mm sacrificial plywood |
| End mill | 1.6 mm, previously used center-cutting two-flute |
| Tool stick-out | 20 mm (verify actual) |
| Spindle / XY / Z feeds | 10000 RPM / 250 / 40 mm/min |
| Depths | -0.5, -1.0, -1.5, -2.0 mm |
| Tabs | 4 inner + 4 outer; nominal 2.04 mm wide × 0.5 mm thick |
| Retract | +12 mm; air copy +15 mm |

These are the fixed-plan reference settings, not new recommendations
for other materials. Recheck the entire physical assembly (including
probe), clamps, actual stack, tool and entry capability. Follow the
[preflight checklist](../tests/preflight_checklist.md). Home and establish
G54 XY at stock minimum XY and Z at top of stock using the established
manual 0.1 mm paper method, compensating paper thickness; remove paper.
Ensure the stock and backing are flat and secure. No automated probing.

## 2. Fresh snapshot and air cut

With the machine idle at a physically clear position, obtain `?`, `$#`,
`$G` in UGS. Copy the JSON structure of
[the previous heart snapshot](../config/grbl/heart_test01_aircut_start_2026-12-30.json)
to `"$job/evidence/start.json"`; replace all readings/date and independently
verify actual safe travel bounds as in [air-cut instructions](aircut.md).
Do not reuse the recorded offsets or infer available travel from controller
lengths. Check G54, G21/G90/G17/G94, zero G92/TLO, M5, stationary spindle.
No file can prove the machine is homed or a snapshot is fresh.

```sh
python3 tools/frame_test.py "$job" --phase air \
    --fixture "$fixture" --machine-snapshot "$job/evidence/start.json"
```

This requires the exact frame plan and artifact hashes, re-screens
both contours' nominal retention and the source/translated air path
with the supplied machine snapshot. It publishes a separate
`"$job/${job##*/}_aircut.nc"` and `evidence/air_preflight.json` inside the
local review directory. Stop on nonzero exit; investigate all warnings.
The air copy raises every explicit Z by 3 mm, cutting-depth equivalent
ranges +2.5 to +1 mm, tab rises +1.6 mm, approach +4 mm, retract +15 mm.
It commands M5/S0; this is not hardware isolation.

Load **only** `"$job/${job##*/}_aircut.nc"` in UGS.
Before motion verify the actual tool/probe/holder/clamp clearance, first
lift, +15 mm reach, no physical obstructions and normal manufacturer
safeguards. See [physical air-cut precautions](aircut.md#4-physical-preflight-operator-only).
Remain at the controls. Record these observations, not just UGS status:

- Spindle stationary throughout; no controller errors or unexpected motion.
- Clear first vertical move and return; no probe, clamp, holder or other contact.
- Interior four passes first, exterior four passes second.
- Visible tab rises on both contours on the two deepest passes.
- No contact with stock/backing; clear above the entire path.
- Final work position approximately X0 Y0 Z15, idle, stationary spindle.
- Setup/offsets unchanged; no slipping, interference or other concerns.

If anything is uncertain, stop; do not proceed to a cut. A static pass
does not record these observations automatically.

## 3. Re-screen the *same* cutting export

After the successful observed air cut, without moving the tool, changing
offsets or setup, capture fresh `?`, `$#`, `$G` and save the populated
snapshot as `"$job/evidence/end.json"`. Reconfirm stationary spindle and G92/TLO zero.

```sh
python3 tools/frame_test.py "$job" --phase cut \
    --fixture "$fixture" --machine-snapshot "$job/evidence/end.json"
```

The helper requires unchanged G54, matching artifact and air-copy hashes,
and reported endpoint within 0.01 mm of X0 Y0 Z15. It reruns static source
and nested retention checks with the new snapshot, then writes
`evidence/cut_preflight.json` exclusively. It does **not** establish that an air
cut occurred, or that the physical setup matches the JSON. A changed
setup, uncertain clearances or failed observation requires investigation
and a new review and air cut. The fixed endpoint restriction is specific
to this test; do not change machine coordinates just to satisfy it.

Only the owner can authorize this exact physical test after completing
all checks. The original `${job##*/}_milling.nc` remains unapproved by
software, deliberately retaining that warning. If the owner explicitly
accepts the reviewed exact program for this supervised trial, load that
unchanged original (not the air file) in UGS, verify the cutter and
visualization again, and compare its SHA-256 against `evidence/cut_preflight.json`.
No script renames it to an approved file, sends code, or starts anything.
Keep the normal safeguards, stay at the controls and stop for any
unexpected motion, sound or loosening. In particular both retained pieces
must stay stationary. Review the general checklist before the run.

## 4. Record outcome before changing anything

After machine and spindle are stopped and safe, inspect the underside,
backing and all eight tabs before separating the supported pieces.
Use the [finishing guidance](finishing.md) and measure away from tab
remnants and rounded corners; record before sanding changes dimensions.
Use this record, copied into the local job directory (blank means unmeasured,
not zero). All dimensions mm. Record actual cut hash, fixture, plan and
snapshot evidence with the result; keep generated NC local.

| Measurement | Target | Acceptable interval | Actual |
|---|---:|---:|---|
| Exterior X width | 75.0 | 74.8–75.2 | |
| Exterior Y height | 75.0 | 74.8–75.2 | |
| Opening X width | 49.0 | 48.8–49.2 | |
| Opening Y height | 49.0 | 48.8–49.2 | |
| Wall widths (left/right/top/bottom) | 13.0 each | record as diagnostic | |

- Date, board/backing thickness and zero method:
- Exact NC SHA-256 / air SHA-256:
- Air-cut observations (all seven above):
- Machining completed without unexpected motion/contact:
- Inside waste retained, four inner tabs intact:
- Frame retained, four outer tabs intact:
- Complete through-cut outside tabs, no bottom lip:
- Backing grooves (depth if measured), no spoilboard damage:
- Edge quality / tab removal difficulty:
- Machining time:
- Photos, notes, dimensional acceptance (within ±0.2 mm, or investigate):

Success means all physical retention/clearance/through-cut observations
passed and the four target dimensions meet project tolerance. Record
any deviations honestly; no blanket approval of nested jobs. The next
PR can record the owner's actual measurements and photos. Do not append
invented observations to the calibration CSV.
