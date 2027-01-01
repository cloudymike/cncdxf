# Preflight checklist — complete per job
Job / date: ______  DXF revision: ______  NC hash: ______  Bit: ______

## Setup
- [ ] Inspect machine, guards/enclosure, extraction, eye/hearing protection and stop control; follow manufacturer instructions. Keep hands clear of moving equipment.
- [ ] Confirm tool condition, secure collet and appropriate tool stick-out; verify entry capability (do not assume cross-cut bits can plunge).
- [ ] Measure plywood thickness at several points; verify flatness, sacrificial backing and secure clamps.
- [ ] Record the current four-clamp [fixture geometry](../docs/fixture_geometry.md) and tool/holder envelope; replace measurements if the setup changes. For schema 2 independently verify actual cutter/shank diameters, tip-to-collet stick-out and the entire upper/lower envelope, including any wider shoulder or hardware; if uncertain use the full-envelope model.
- [ ] Verify clamp/screw locations, H1, and actual clearance of cutter, holder and spindle; verify +12 mm reachable in current setup. Avoid clamps at all low Z heights.
- [ ] Home and check machine position; G54 min X/min Y at stock corner, Z top of stock; confirm units and directions. Soft limits disabled.
- [ ] Secure waste and cutouts (verified tabs or other appropriate retention).

## CAM and G-code
- [ ] Correct 100 mm stock, units, dimensions, contour order, offsets and bit fit; one tool only.
- [ ] Set experimental profile adjusted for measured thickness; inspect all compensated geometry and entry moves.
- [ ] Select Cubiko GRBL export, not LinuxCNC; verify actual modes, no unsupported commands or auto tool changes.
- [ ] Inspect first/last moves, spindle speed and delay, every rapid XY travel and Z retract, all cutting/plunge depths and tab raises; verify arc handling.
- [ ] Run offline validator with the current measured fixture and `--require-fixture`; investigate every finding and record fixture/NC hashes. A static pass is not physical clearance.
- [ ] For a supported rectangular tabbed job, run the explicit [retention tab plan](../docs/retention_tab_validation.md) with `--tab-plan` and `--require-tabs`; verify all tab positions, depths and retention, and record the plan hash. For other contours manually review the entire cutting history. Neither method proves physical retention strength.
- [ ] Visualize program in UGS; independently check physical envelope, travel limits and machine/work-coordinate offsets.
- [ ] Capture fresh idle MPos/G54/G92/TLO and independently established usable machine bounds; screen the source and separate elevated copy with the [air-cut tool](../docs/aircut.md). Record both hashes, snapshot, offset and physical clearance; nominal bounds alone do not establish safety.
- [ ] Confirm manual paper Z compensation, paper removed, clear first lift, probe/holder clearance and reachable elevated retract. Verify stationary spindle, M5/S0 and the screened file; record software-commanded off versus any independently established manufacturer-supported hardware isolation separately. M5/S0 is not a hardware interlock. Do not bypass guards; stop if unexpected rotation or motion occurs.
- [ ] Conduct supervised spindle-disabled air cut with verified clearance and upper travel; restore and independently check G54 and spindle configuration afterward.
- [ ] No outstanding collision or retention concerns. If any check fails, stop and investigate before machining.

## Physical test
- [ ] Start with one simple contour on scrap; remain at controls, stop if chatter, heat, movement or unexpected behavior occurs.
- [ ] With spindle stopped and machine safe, measure part/holes/slots; record results and exact G-code hash, settings, setup and observations.
- [ ] Mark validated only after recorded successful review and cut for this exact setup.

For the exact reference frame or lantern window, the [simple offline job workflow](../docs/simple_job_workflow.md) can capture pasted GRBL reports and delegate both static preflight phases. It does not authorize motion or replace this checklist.
