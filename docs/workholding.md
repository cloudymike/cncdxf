# Workholding and zero reference

![Owner photograph of clamped plywood](images/clamped-plywood.jpeg)

Owner uses four movable clamps mounted to a 3D-printed spoilboard with threaded mounting holes. The corrected machine-coordinate view has clamps along left/right edges (earlier schematic needed -90° rotation). Confirm actual axis directions by controlled jogging at a safe height.

```text
                  +Y
                   ^
      clamp -> +------------+ <- clamp
               |   stock    |
               | nominal    |
               | 100 × 100  |
      clamp -> +------------+ <- clamp
               (0,0) ---------> +X
```
Not to scale. XY zero is stock min X/min Y; G54 Z zero is plywood top.

| Measurement | Value | Status |
|---|---:|---|
| Stock width/length | 100 × 100 mm | owner specified |
| Historical nominal thickness | 1.5875 mm | nominal |
| New batch sampled thickness | 1.90 mm | owner reported, 5 of 100 boards |
| Clamp body | 4.34 mm | measured |
| Overlapping tab thickness | 3.5 mm | measured |
| Screw head protrusion | 1.6 mm | measured |
| H1 maximum installed obstruction from spoilboard | 10.4 mm | measured, authoritative |
| Total backed stack height | 3.8 ±0.1 mm | owner-reported measurement |
| Conservative screening stack height | 3.7 mm | derived lower bound |
| Configured rapid retract Z | +12 mm | owner confirmed reachable in backed setup |

Do not add clamp thickness or screw height on top of H1: H1 is the total installed maximum. The owner confirmed the same H1 and XY footprints after installing the 1.9 mm sacrificial backing, with clamps leaning more and no sliding/bowing observed. Using the conservative stack height 3.7 mm, obstruction relative to Z0 = 10.4 - 3.7 = 6.7 mm; +12 yields 5.3 mm nominal screened tool-tip clearance, or 3.3 mm remaining after the 2 mm Z allowance. The unbacked setup had 1.5 mm remaining. See the [backing record](../config/materials/backed_square_setup_2026-12-29.md). These are static calculations, not physical clearance or retention verification. Remeasure H1 for future setups. This supersedes prior 5/8/10 mm suggestions. Measure actual stock thickness and verify available upward travel, spindle/collet envelope, tool stick-out and every travel segment physically. The configured 39 mm Z stroke does not guarantee +12 is reachable.

Proposed design envelope 10–90 mm on both axes is not a verified clamp exclusion zone. Check cutter offsets, entry paths, rapid paths, clamp/screw footprints and collet radius. Prefer routing away from clamps rather than crossing them. Never jog down above hardware. The 1 mm approach height is only for already clear cut locations, not clamp crossing.

Verify flatness and security with spindle off. Retain both finished pieces and internal waste. The plastic spoilboard may melt or be damaged by overcut; use a suitable sacrificial backing if needed, avoid screws and holes, and measure final depth after stock/backing are installed. Recalculate Z clearance and check upper travel if backing changes stock height.

Owner-reported coordinates are recorded in [schema 1](../config/fixtures/job-measured.json), with a separate [schema 2 height-aware reference](../config/fixtures/job-measured-height-aware.json) using the confirmed 3.175 mm shank, 20 mm stick-out and 20 mm upper envelope diameter. The actual setup may change; use the [fixture geometry template and measurement procedure](fixture_geometry.md) to record current measurements. Templates contain no assumed XY coordinates and are rejected until measured.
