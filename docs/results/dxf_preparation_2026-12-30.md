# PR #25 native DXF preparation results — 2026-12-30

Actual [CI run](https://github.com/cloudymike/cncdxf/actions/runs/52910512064)
(head `6226fb568c45ae2734d12123f108404b81ad8926`).
DXF2GCODE 20240509-2build1 on Ubuntu 26.04 passed fixture, compensated
geometry and interior-first order checks for all six original prepared
decorative examples. Maximum signed offset errors (mm): heart 0.0096,
rounded star 0.0093, flower 0.0094, butterfly 0.0116, frame 0.0094,
ornament 0.0106. These are calculated toolpath comparisons, not physical
accuracy, and the untabbed examples are not approved for cutting.
Both required checks succeeded (128 offline tests per Python version).
