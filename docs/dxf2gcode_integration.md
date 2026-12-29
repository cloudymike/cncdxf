# First DXF2GCODE export regression

Status: offline static screening only. **Not machining approval.**

On 2026-12-29 the owner supplied the text of a disk-only export from
`designs/calibration/cubiko_test_100mm.dxf`. The reported header identifies
DXF2GCODE 2024-05-09, Py3.14.4, PyQt5.15.11, and `cubiko_grbl.cfg`.
The actual local file was not accessed; the pasted text was tested offline.
The validator originally rejected the first lift, `G0 Z  12.000`, because
the address/value parser required adjacent characters.

The parser now accepts spaces and tabs between the address and its numeric
value without rewriting the input file, while still rejecting split
numbers, missing values, unsupported commands and out-of-profile moves.
This is deliberately a restricted dialect, not an implementation of all
GRBL syntax; see [upstream whitespace handling](https://github.com/gnea/grbl/blob/master/grbl/protocol.c).

## Observed geometry and settings

| Item | Value |
|---|---|
| Layer / contour | OUTSIDE / nominal 20 mm disk |
| Circle center | X55 Y70 mm |
| Cutter center diameter | 21.6007 mm (rounded arc data) |
| Tool ID | 1 (intended 1.6 mm bit; verify installed tool) |
| Units / work coordinates | G21 / G54 |
| Retract and approach | +12 / +1 mm |
| Cutting depths | -0.5, -1.0, -1.5, -2.0 mm |
| XY / Z cutting feed | 250 / 40 mm/min |
| Spindle command / dwell | S10000 / G4 P2 |
| Motion blocks / arcs | 18 / 8 |
| Known swept tool-center bounds (X,Y,Z) | (0,0,-2) to (65.80035,80.80035,12) mm |

The disk path is consistent with an external 0.8 mm radial offset. Both
measured fixture schemas passed the static screen with the defaults;
the initial actual position is unknown. The return to X0 Y0 at Z12 is
included in the bounds. Bounds are not physical assembly bounds or
proof of machine travel.

## Repeat offline

From the repository root, assuming the owner's original NC is present:

```sh
python3 tools/validate_gcode.py gcode/calibration/cubiko_disk_20mm_test01.nc --fixture config/fixtures/job-measured.json --require-fixture
python3 tools/validate_gcode.py gcode/calibration/cubiko_disk_20mm_test01.nc --fixture config/fixtures/job-measured-height-aware.json --require-fixture
python3 -m unittest discover -s tests -p 'test_dxf2gcode_integration.py' -v
```

The regression reconstructs relevant blocks as inline test data. It
does not run the CAM GUI, connect to a CNC, or save a standalone machining
program. No raw export is added to the validated directory.

## Remaining physical checks

The last pass completes an uninterrupted circle at -2.0 mm. No tabs are
present. Secure the part and surrounding material using a verified
retention method before any cutting. Check that the nominal 0.1 mm
overcut enters suitable sacrificial backing; if backing is added,
remeasure the stock-top height above the spoilboard and update fixtures.
Confirm installed bit, stick-out, actual G54, travel and physical
clearances, including the initial lift and final return. Follow the
[preflight checklist](../tests/preflight_checklist.md), including
a supervised spindle-disabled air cut. Actual cutting and dimensional
results have not been recorded.
