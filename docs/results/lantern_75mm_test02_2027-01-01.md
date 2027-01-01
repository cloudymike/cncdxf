# Lantern Test 02 — successful multi-opening physical trial (2027-01-01)

**Owner-reported success on this individual job:** all six interior tabs and
four exterior tabs survived, all narrow sections intact, through-cut complete
on all four contours outside intentional tabs, bottom lip absent, visible
backing grooves acceptable, minor fuzz or splintering, and moderately
difficult tab removal. Both exterior dimensions measured 75.2 mm, at the
+0.2 mm target limit. Internal dimensions, actual tab thickness, machining
time and backing groove depth were not measured/reported. Measurement
uncertainty was not quantified. No photographs, local NC hashes or detailed
JSON were supplied for this trial.

| Feature | Nominal | Owner observation |
|---|---|---|
| Exterior X | 75 mm | 75.2 mm (+0.2 mm) |
| Exterior Y | 75 mm | 75.2 mm (+0.2 mm) |
| Upper opening | 46 × 17 mm | Not measured |
| Lower openings | 20 × 26 mm each | Not measured |
| Interior retention | 6 tabs, two per opening | All six intact |
| Exterior retention | 4 tabs | All four intact |
| Narrow sections | Intact | All intact |
| Through-cut | All four contours outside tabs | Complete |
| Bottom lip | Absent | Absent |
| Sacrificial backing | Adequate remaining thickness | Visible grooves, acceptable to owner |
| Edge quality | Minor cleanup acceptable | Minor fuzz or splintering |
| Tab removal | Practical | Moderately difficult |
| Machining time / groove depth | — | Not measured |

## Program and offline evidence

Job: `projects/reviews/lantern_test02` (local, ignored), source
[07_lantern_window.dxf](../../designs/examples/07_lantern_window.dxf),
[0.7 mm plan](../../config/tabs/07_lantern_window_nested_07mm.json) and
[height-aware fixture](../../config/fixtures/job-measured-height-aware.json).
The owner ran the simplified prepare, air and cut preflight; all reported
limited static PASS, including nominal nested retention and (air/cut only)
nominal-unverified machine travel. Owner reported successful physical air cut;
the individual seven observations were not separately reported. These reports
do not authorize machining or measure actual travel or retention strength.

| Program parameter | Programmed value |
|---|---|
| Stock / cutter | 1.9 / 1.6 mm |
| Overcut / final Z / stepdown | 0.2 / −2.1 / 0.5 mm |
| Feed XY / Z; spindle | 250 / 40 mm/min; 10000 RPM |
| Retract / air offset | +12 / +3.1 mm |
| Cut and air motion blocks / arcs | 358 / 80 each |
| Nominal tab width × thickness | 2.04 × 0.7 mm (plan, physical dimensions unmeasured) |
| Air Z range | +1 to +15.1 mm |

The concise report verifies nominal retention, but does not print each tab
dimension; the nominal thickness follows from the selected exact 0.7 mm
plan and passing screen, not from a direct physical measurement. No hashes,
full snapshots or unvalidated NC files are reconstructed or committed.

Reported controller summaries (historical, never reuse for new motion):
- Start Idle, G54 MPos [77.621, 56.626, −15.995] mm.
- End Idle, G54 MPos [27.621, 6.626, −11.293] mm.
- Unchanged G54 [27.621, 6.626, −26.393] mm.
- End work position [0, 0, +15.1] mm.

## Comparison with Test 01

[Test 01](lantern_75mm_test01_2027-01-01.md) used nominal 0.5 mm tabs;
one or more interior tabs failed, narrow material sections were damaged, and
backing penetration was excessive. Test 02 had no reported retention failure,
damaged section or excessive backing penetration. The G54 Z offset was
0.092 mm higher than Test 01, but physical stock/backing seating and Z-zero
error are not independently known. The change to 0.7 mm tabs and new setup
are confounded; neither is established as the sole cause of improvement.

Retain the 0.5 mm legacy default and 0.7 mm exact experimental lantern
plan. Thicker tabs are a useful candidate for complex designs, not a general
strength or permission claim; moderately difficult removal is a trade-off.
No new cutter compensation, machine calibration or cutting parameters are
justified by this single trial. Prior exterior measurements suggest a
positive size offset but do not establish its cause, repeatability or
sub-tolerance accuracy.

Next: investigate the actual circular-opening CAM rejections for flower and
butterfly in review-only mode before considering additional physical trials.
