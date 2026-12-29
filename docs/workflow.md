# DXF to G-code workflow

1. Create or inspect metric DXF in LibreCAD (Inkscape optional for artwork). Check dimensions, scale, closed curves, units, duplicates and tiny features. No decorative or stock-outline geometry on machining layers.
2. Import into DXF2GCODE. Confirm the displayed bounds, scale 1.0 and actual origin. Disable unsuitable shapes. Choose one bit and set feeds/depths from the provisional profile, after measurements.
3. Set internal offsets toward waste and external offsets away from finished parts. The INSIDE/OUTSIDE names are organizational labels, not automatic compensation rules. Select direction/compensation explicitly and inspect the offset path. Standard GRBL does not perform G41/G42 tool radius offsets; CAM setting done_by_machine=False is required.
4. Set inside contours first, then outside contours; retain parts and internal waste. Automatic route optimization off. Confirm tab handling in this version using a test export; do not assume a UI feature or tabs are automatically present.
5. Export as G-CODE for Cubiko GRBL (*.nc). Keep generated program separate from source. Review program header, initial motion, Z lift before XY, G54, G21/G90/G17/G94 modes, spindle command and dwell, actual depth sequence, tab raises, offset bounds, arc endpoints, all rapid and approach moves, program end/park move. No M6, G64, G41/G42, or coolant. A single tool file must not contain differing tool selections.
6. Load in UGS and inspect visualization. Verify actual machine coordinates with homing and set G54 origin at stock min X/min Y, Z at top. Use an independently verified elevated, spindle-disabled dry-run setup with enough upper travel; do not simply add an arbitrary Z offset or assume the program won't start spindle. Restore and recheck original work offsets after a dry run. Follow the machine's operating instructions and stay at the controls.
7. Only after a satisfactory supervised air cut and all [preflight checks](../tests/preflight_checklist.md), cut a small initial contour on secured scrap. Stop on any problem. Then measure, record, compare and progress incrementally.

## Postprocessor design (installed; code unverified)
Expected template: metric, absolute, XY plane; G17 G40 G54 G94 M5 header; per-tool S command and tool comment, no M6; per contour M3 then G4 P2 (verify dwell timing), M5 at contour end; G2/G3 incremental I/J arcs; M5 M2 ending. 3 decimal precision. The application itself may generate return-to-origin moves from axis1/2_start_end: inspect rather than assume none. Keep LinuxCNC as reference only and do not use it for Cubiko machining.

Do not mark a file validated until both review and supervised physical tests for its exact setup are recorded; recheck when setup changes.
