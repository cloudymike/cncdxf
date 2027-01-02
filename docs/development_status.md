# Development status and handover

Updated 2027-01-01. Shared starting point for local and cloud development;
read [AGENTS.md](../AGENTS.md) and [goals](../GOALS.md) first. GitHub master
and the linked evidence are authoritative; this is a short handoff, not
a second calibration database or machining approval.

## Baseline (owner-reported local verification)

Master after PR #41: `c3fc31ec600f16a8fe2a79ed171164bc8bc8c6cb`.
Ubuntu 26.04.1, Python 3.14.4, DXF2GCODE 20240509-2build1, Codex CLI
0.180.0; Xvfb and xauth installed. Owner confirmed local Codex verification
completed: 176 offline tests passed, 10 native tests passed, both
compensation experiment scripts completed; Git working tree and live
DXF2GCODE configuration unchanged. Python 3.12 unavailable locally
(CI covers 3.12 and 3.14). These are owner-reported results, not independently
rerun local native tests by the browser agent. No hardware interaction or
machining approval is inferred; actual permission prompts were not reported.
See [local guide](local_development.md).

## Demonstrated and unresolved

- Decorative crafts, occasional individual designs, target ±0.2 mm
  applicable finished dimensions; centered 75 × 75 mm target on 100 mm
  stock, one tool when practical. Repeatability not established.
- [Square Test 02](results/square_20mm_test02_2026-12-29.md),
  [heart Test 01](results/heart_75mm_test01_2026-12-30.md),
  [frame Tests 02](results/frame_75mm_test02_2026-12-31.md) and
  [03](results/frame_75mm_test03_2026-12-31.md) demonstrated through-cuts.
  [Lantern Test 02](results/lantern_75mm_test02_2027-01-01.md) retained all
  ten tabs and narrow webs, complete cut on four contours outside tabs,
  75.2 × 75.2 mm at tolerance boundary; moderate tab removal. Retain 0.5 mm
  legacy default and exact experimental lantern 0.7 mm plan. No causal
  claim about thickness vs changed setup.
- Current backed 1.9 mm stock: 0.2 mm overcut default, final −2.1 mm,
  1.6 mm cutter, 0.5 mm stepdown, 250/40 mm/min, 10000 RPM, +12 mm
  retract; see [material profiles](material_profiles.md).
  These are job-specific settings, not approved for other tools/materials.
- [Controlled circular-retention diagnosis](results/circular_retention_2027-01-01.md)
  reproduced the flower and butterfly failures with both overcuts. Native
  BREAKS replaces arc intervals with straight chords even on shallow passes.
  Untabbed controls passed geometry and order. Keep the candidates rejected.
  No checker relaxation or machining of rejected or untabbed loose waste.
- UGS snapshot capture is currently manual; keep machine control, zeroing,
  and physical preflight with owner. No validated NC has been promoted
  to validated storage.
- [PR #44](results/circular_pocket_2027-01-01.md) demonstrated layered
  center-out clearing in disposable native exports. Keep the single-layer
  control and five-ring 8 mm variant rejected. Six rings at 8 mm passed
  the proposed 0.64 mm maximum step. Native spindle cycling remains the default.
- [PR #45 calibration coupon](pocket_calibration.md) combines six
  original openings from 3.2 to 12 mm in a 40 mm square. The disposable
  export cleared 155 rings before the four-tab exterior. All 157 XY
  relocations were at Z +12 mm. Ordinary preparation still rejects the
  3.2 mm circle. The separate
  [coupon workflow](pocket_calibration.md#exact-coupon-review-and-preflight)
  now screens that exact job and its spindle-off copy with owner snapshots.
  [Pocket Calibration Test 01](results/pocket_40mm_test01_2027-01-01.md)
  completed with all six openings cleared and four exterior tabs intact in
  39:24. Exterior +0.20/+0.19 mm; two of 20 reliable-range opening
  readings outside ±0.2 mm; smallest hole uncertain. No default change.

## Offline job packages

New reviews use [job-prefixed NC files and an evidence directory](simple_job_workflow.md#job-layout).
Keep historical packages and result references intact. The coupon retains
the per-shape default and the existing opt-in continuous strategy.
The [offline link comparison](pocket_linking.md) screens 125 same-depth
links on the exact coupon with continuous spindle. Local +1 mm and radial
remove 2750 and 3355 mm of Z travel respectively. Both remain experimental.
No filename or static report authorizes machining.

## Next work (separate PRs)

1. Preserve the measured pocket baseline. Compare continuous
   spindle with full retract retained, then evaluate reduced local pocket linking
   clearance and verify geometry, retention, fixture and machine travel.
   Repeat the same coupon to compare time, quality and dimensions.
2. Prioritize more decorative designs: investigate generalizing pocketing
   to butterfly and flower, with explicit size and geometry checks, and an
   original larger retained circular opening using arc-preserving tabs.
   Keep rejected circular BREAKS controls rejected. Work on those geometry
   problems in parallel with baseline optimizations rather than wait for
   production automation. Continue ornament and local external DXF stretch
   goals per [license policy](../designs/external/README.md).
3. Minimize tooling changes, avoid unnecessary automation, keep profiles
   configurable. Debugging/simplifying controller snapshot capture is
   lower priority; no changes to current physical checks.

The owner decides when to start each PR and merge after both CI checks.
When handing work between sessions, report branch/PR, test commands,
results, evidence gaps and next step. Update this summary only when
milestones or priorities change; retain detailed evidence in existing
trial records.
