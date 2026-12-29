# Machine and controller

Stock SainSmart Genmitsu Cubiko, stock spindle, 1/8-inch tool shanks, UGS controller software (version not recorded). Owner supplied controller outputs; see [GRBL snapshots](../config/grbl/README.md).

| Parameter | Controller-reported value |
|---|---|
| Firmware | V44.20250807 |
| X / Y / Z configured travel | 152 / 113 / 39 mm |
| Max axis feeds | 2000 mm/min each |
| Acceleration | 50 mm/s² each |
| X/Y/Z steps per mm | 800 |
| Max/min spindle command | 10000 / 0 RPM |
| Junction deviation / arc tolerance | 0.010 / 0.002 mm |
| Hard / soft limits | enabled / disabled |
| Homing | enabled; direction mask 3 |
| Homing seek/feed | 200 / 50 mm/min |
| Pull-off / debounce | 1 mm / 250 ms |
| Laser mode | disabled |

The configured 800 steps/mm implies a theoretical command increment of 0.00125 mm, not machining accuracy. Actual usable travel, spindle RPM, runout, backlash and accuracy remain unmeasured. Target ±0.1 mm for early dimensional evaluation, not a claimed tolerance.

Machine coordinates and G54 stock coordinates are different. Home per the machine instructions, check direction and establish stock origin; do not rely on soft limits (disabled). No GRBL controller modifications are part of this project. The fourth-axis and probe-specific settings are recorded but not used in this workflow.

Material: historical nominal 1/16-inch basswood plywood, 100 × 100 mm; current owner-reported sample 1.9 mm (five of 100 boards). See [batch record](../config/materials/basswood_batch_2026-12-29.md); verify each job independently.
