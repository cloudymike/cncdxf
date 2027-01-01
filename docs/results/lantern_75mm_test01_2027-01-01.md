# Lantern Test 01 — retention failure (2027-01-01)

**Owner-reported physical machining trial failed retention.** Complete
through-cut on all four contours outside intended tabs, no bottom lip,
minor fuzz/splintering, excessive backing penetration, one or more interior
tabs failed, narrow sections damaged/broken. Exterior tabs not inspected.
No finished dimensions, machining duration, groove depth, or tab removal
results measured/reported. Do not promote this job to validated G-code.

| Feature | Nominal | Observed |
|---|---|---|
| Exterior X/Y | 75 mm each | Not measured |
| Upper opening | 46 × 17 mm | Not measured |
| Lower openings | 20 × 26 mm each | Not measured |
| Interior retention | Six tabs, two per opening | One or more failed; count/location unknown |
| Exterior retention | Four tabs | Not inspected |
| Through-cut | All four contours outside tabs | Complete |
| Bottom lip | Absent | Absent |
| Backing | Sacrificial plywood | Excessive penetration (depth not measured) |
| Edge quality | Minor cleanup acceptable | Minor fuzz or splintering |
| Narrow sections | Intact | Damaged or broken |
| Machining time / tab removal | — | Not measured / not attempted |

## Offline evidence supplied by owner

Job: `projects/reviews/lantern_test01` (local, ignored).
Source: [lantern DXF](../../designs/examples/07_lantern_window.dxf);
[nested plan](../../config/tabs/07_lantern_window_nested.json);
[height-aware fixture](../../config/fixtures/job-measured-height-aware.json).
The preparation, air and cutting preflights all reported a limited static
PASS. The owner reported the air cut completed successfully; individual
physical observations were not separately reported. Nominal retention and
travel checks are not machining approval. Neither actual usable travel nor
physical tab strength is established by these tests.

| Program setting | Value |
|---|---|
| Stock / cutter | 1.9 mm / 1.6 mm |
| Overcut / final Z / stepdown | 0.2 / −2.1 / 0.5 mm |
| Retract / air offset | +12 / +3.1 mm |
| Feed XY / Z; spindle | 250 / 40 mm/min; 10000 RPM |
| Cut and air motion blocks / arcs | 358 / 80 |
| Tabs (nominal dimensions) | 10 total; 2.04 × 0.5 mm |
| Air Z range | +1 to +15.1 mm |

Controller summary captured Idle, G54:
- Start MPos [75.791, 53.993, −14.930] mm; G54 [25.791, 3.992, −26.485].
- Post-air MPos [25.791, 3.993, −11.385] mm; G54 unchanged.
- End work position [0, 0.001, 15.100] mm.
- Both screens nominal-unverified travel PASS, fixture static PASS.
- Detailed JSON, NC and hashes were not provided with these concise reports;
  no digests or controller snapshots are reconstructed or invented.

## Interpretation and next trial

Owner suspects Z-zero was deeper than usual, supported by deeper-than-usual
backing groove. This is a plausible hypothesis, not a measured error or
confirmed cause. Stock/backing flatness, physical retention strength,
tool condition and loose waste are also potential contributors.
Inspect the damaged part, cutter, clamps, backing and specific failed tabs;
resolve setup or movement issues before a new trial. Do not rerun the failed
program or use the previous snapshots.

Proposed experimental Test 02: nominal tab thickness 0.7 mm (tab Z −1.2 mm
for 1.9 mm stock), with the same locations and widths, six interior and four
exterior tabs. Keep 0.2 mm overcut and other programmed settings subject to
fresh setup checks. This adds nominal thickness margin but is not proof of
retention strength and cannot replace accurate Z zero or flatness checks.
Use a fresh review job, generation, static validation, operator preflight
and supervised air cut. Record actual retention, narrow sections, backing
depth/acceptability, dimensions and finishing. Prior 0.5 mm tab successes
remain historical, not invalidated or generalized to this lantern.
