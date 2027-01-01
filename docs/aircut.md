# Offline elevated air-cut workflow

**Experimental static checks only.** The owner subsequently completed a supervised software-commanded-off air cut and first through-cut; see [trial record](results/square_20mm_test01_2026-12-29.md). These tools do not communicate with UGS or the router,
change G54, run programs, or enable/disable motors in hardware.

## Current square setup

Owner reports PR #12 merged, validator passed locally, manual paper Z-zero
OK (paper 0.10 mm); paper compensation and repeatability are to be confirmed
by the operator. The fixed probe is close to a clamp; no automated probing
is required for this test. Establish G54 Z at the **top of the workpiece**,
not at the top of paper or the backing. Check the full probe, holder and
clamp assembly physically. The 1.9 mm workpiece has 1.9 mm sacrificial
plywood underneath; the fixture screen uses the conservative 3.7 mm total
stack height. See [setup record](../config/materials/backed_square_setup_2026-12-29.md).

The proposed +3 mm translation of the original square export has these
work-coordinate targets:

| Original operation | Cutting Z (mm) | Air-cut Z (mm) |
|---|---:|---:|
| First/last retract | 12 | 15 |
| Approach/withdraw | 1 | 4 |
| Passes | -0.5, -1, -1.5, -2 | 2.5, 2, 1.5, 1 |
| Tab lift | -1.4 | 1.6 |

XY, I/J arcs, modal motions, feed words and dwell are retained numerically.
The copy is regenerated from parsed numeric words (not identical formatting
or comments); M3 is replaced by M5, all S words by S0, and an explicit M5/S0
is prefixed. Dwell is retained to preserve timing. The header labels the
result AIR CUT ONLY. No temporary coordinate offset is used.

## 1. Capture current machine coordinates

With the machine homed, idle, and stationary at an independently verified
clear location, read `?`, `$#`, `$G` in UGS. The example
[session snapshot](../config/grbl/aircut_session_2026-12-29.json)
transcribes the owner's 2026-12-29 XYZ readings:

- G54 XYZ = (26.033, 7.242, -25.876) mm
- MPos XYZ = (76.615, 56.780, -12.498) mm
- WPos XYZ = (50.582, 49.538, 13.378) mm (MPos minus G54; zero G92/TLO)
- Idle, G54, G21, G90, G17, G94, M5, M9, T0, F0, S0 reported.
- G54 fourth axis 1.018 mm and machine A 0.000 mm are not used; A-axis
  motion is outside the accepted dialect.

The source of nominal travel lengths is the recorded controller settings
(X152/Y113/Z39). **The signs and bounds [0,0,-39] to [152,113,0] are
an assumed coordinate envelope, not a measured safe range.** No inference
of safe machine limits or homing success is made by the script. The air-cut
highest work Z +15 corresponds to machine Z -10.876, lowest work Z +1 to
machine Z -24.876. The current example starting position is already above
stock; it would need another 1.622 mm of upward travel to reach +15.
Do not jog to a limit simply to test this assumption.

Copy the example JSON into a new local file; update **all** readings and
actual safe XYZ limits for the current job. Recheck after homing, moving
the tool, changing the work offset, reset, or any setup change. Use
`owner-measured` only if the actual bounds have been independently
established. The date is only documentation; freshness cannot be inferred
by software. Keep temporary copies out of Git or review before committing.

Schema 1 is strict: exact keys as in the example, date YYYY-MM-DD, units
mm, controller_state Idle, coordinate_system G54, status nominal-unverified
or owner-measured. XYZ lists contain three finite numeric values; lower <
upper per axis, starting MPos inside those limits; G92 XYZ and TLO must be
zero. The user supplies a conservative usable interval with any desired
extra travel margin already subtracted. Do not infer the endpoints from
lengths alone. Compare live readings independently before running; no file
can prove the controller remains in the recorded state.

## 2. Generate a separate file (offline)

From the repository root, after confirming the original NC and fixture
match the current setup. Substitute a **fresh** reviewed snapshot path
for the example; these paths are examples, not commands to send to GRBL:

```sh
python3 tools/generate_aircut.py \
  gcode/calibration/cubiko_square_20mm_tabs_test01.nc \
  gcode/calibration/cubiko_square_20mm_tabs_test01_aircut.nc \
  --z-offset-mm 3 --overcut-mm 0.1 \
  --fixture config/fixtures/job-measured.json \
  --tab-plan config/tabs/square_20mm_four_tabs.json --require-tabs \
  --machine-snapshot config/grbl/aircut_session_2026-12-29.json --require-machine
```

The generator requires a measured fixture and a matching source depth profile (the default or explicit stock/overcut flags). It screens the original before transforming;
if a tab plan is supplied the original must pass it. It screens the result
again with translated max Z/retract/minimum clearance; offset must leave
at least +1 mm at the profile minimum and max work Z must be <=39 mm.
That 39 mm cap is only a coarse sanity bound. Actual upper travel requires
separate review and a snapshot check. The second screen forbids M3/M4,
nonzero S, unsupported codes and motion before explicit M5. A file marked
AIR CUT ONLY cannot be regenerated. Existing output paths (including
links) are never overwritten; input remains unchanged. Output creation
uses an exclusive final link after successful writing in the destination
directory. This works on the normal Ubuntu filesystem; unsupported
filesystems fail instead of replacing a file.

Both --require options are recommended for this square. Without a
machine snapshot there is no machine travel screen, and without a tab
plan there is no automatic retention verification. Such warnings require
review. An air-path pass does not certify the original path: both must be
checked with current geometry. The generator does not alter or install
CAM configuration, and no generated NC is committed.

## 3. Independently re-screen the copy

```sh
python3 tools/validate_gcode.py \
  gcode/calibration/cubiko_square_20mm_tabs_test01_aircut.nc \
  --fixture config/fixtures/job-measured.json --require-fixture \
  --air-cut-offset-mm 3 --overcut-mm 0.1 \
  --machine-snapshot config/grbl/aircut_session_2026-12-29.json --require-machine
```

The air mode uses source-profile limits translated by the given offset; do
not add --max-z 15 or --retract 15 to the already shifted check. Do not use
the tab plan with air mode: it describes cutting depths, not air depths.
This independent screen checks clearance and allowed commands, not byte
identity with the original; regenerate rather than manually edit a copy.
The existing standard validator can also accept --machine-snapshot and
--require-machine for cutting programs. JSON includes machine_screen
with source status, starting MPos, G54, supplied bounds, swept XYZ bounds
and pass flag. Motion screening includes actual supplied start, first
vertical move, initial XY traverse, all endpoints and rounded arc extrema.
The machine interval check covers the tool reference point only; it does
not model body collisions, gantry, probe, clamp deformation, cable or
guard limits. Initial fixture clearance remains a manual check. All
checks are offline, fail on the first unsafe/unsupported block, and do
not establish GRBL fork compatibility or physical motion correctness.

## 4. Physical preflight (operator only)

Complete the [preflight checklist](../tests/preflight_checklist.md).
Confirm actual work offsets, correct installed bit and tool stick-out,
paper removed, secured stack and clamps, reachable Z+15, and clearance
from the probe, clamps, spindle assembly and full swept envelope,
including starting position and return-to-origin. Verify M5/S0, the exact screened file and stationary spindle. For hardware isolation, use only a manufacturer-supported procedure (if available); it was not established in the first trial. Software-commanded off is not a hardware interlock. Do not disassemble equipment or bypass guards. Keep the emergency stop reachable, enclosure
in place, wear appropriate protection and remain at controls. Review the
separate file in UGS. Stop if any position, motion, noise or clearance is
unexpected. For a supervised software-commanded-off air cut, retain all normal machine operating safeguards; stop immediately for unexpected spindle rotation or motion. Do not execute if normal manufacturer precautions cannot be met or any clearance is uncertain. Recheck G54 and actual spindle configuration
before any later machining. Record physical observations separately; no
physical PASS is implied by CI or this documentation.

References: [GRBL status / coordinate relation](https://github.com/gnea/grbl/blob/master/doc/markdown/interface.md),
[GRBL read-only snapshot commands](https://github.com/gnea/grbl/blob/master/doc/markdown/commands.md).
These describe upstream GRBL, not proof of the Cubiko fork's behavior.

For the new default -2.1 mm depth, the generic air-copy CLI derives +3.1 mm offset unless explicitly supplied. Historic +3 mm examples use explicit 0.1 mm overcut. For other depths pass measured stock thickness and overcut to both generator and validator. Never reduce clearance to force a pass.
