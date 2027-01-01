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

## Next work (separate PRs; numbers are planned, not reserved)

1. **#44 — experimental circular pocket milling.** The [study](results/circular_pocket_2027-01-01.md)
   compares eight opening sizes with one 1.6 mm tool. A single native
   layer cuts each ring through all depths and remains rejected. Separate
   depth layers demonstrated center-out clearing before a four-tab square
   in disposable exports. The 8 mm five-ring case exceeded the proposed
   40% step (0.64 mm) after rounding. Six rings passed the same check.
   Up to 8 mm is the initial study range, with larger comparisons through
   12 mm. A four-opening export cleared all 120 rings before the retained
   exterior. All 122 XY positioning moves were at Z +12 mm. Retain native
   spindle cycling. Verify entry capability and observe cutting quality
   during calibration. Recheck order, clearance and retention per export.
   No production defaults, automatic selection or machining approval.
2. **#45 — pocket calibration design and procedure.** Compare several
   original circular openings (3.2–12 mm pocket candidates, 10/12 mm
   strategy comparisons and larger retained contour only if feasible).
   Review fixture, spacing, tool, slug retention and applicable
   validation before any physical trials. Record dimensions, edge quality,
   time and cleanup effort; no invented measurements.
3. Then prioritize more decorative designs, ornament and local external
   DXF stretch goal per [license policy](../designs/external/README.md).
   Minimize tooling changes, avoid unnecessary automation, keep profiles
   configurable. Debugging/simplifying controller snapshot capture is
   lower priority; no changes to current physical checks.

The owner decides when to start each PR and merge after both CI checks.
When handing work between sessions, report branch/PR, test commands,
results, evidence gaps and next step. Update this summary only when
milestones or priorities change; retain detailed evidence in existing
trial records.
