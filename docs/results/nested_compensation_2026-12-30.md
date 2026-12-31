# PR #24 native nested compensation results — 2026-12-30

Actual [Ubuntu 26.04 integration run](https://github.com/cloudymike/cncdxf/actions/runs/52904957755)
with native DXF2GCODE 20240509-2build1 (head
`14fefa2d1573aac666c19604e15e535900a10114`). Both input orders of the
frame and ornament passed the existing fixture screen, independent
offset geometry and interior-before-exterior order checks. The frame
inner center path was 47.4 mm, exterior 76.6 mm; ornament center-path
diameters about 6.3984, 4.401 and 76.599 mm. Worst signed offset error
0.0106 mm. This confirms common-layer behavior for these examples,
not all DXFs. No physical cuts or retention claims. Source:
`NESTING_RESULT` and `NESTING_SUMMARY` in the native job log.
