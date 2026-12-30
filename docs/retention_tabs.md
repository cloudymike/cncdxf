# Experimental retention-tab calibration square

Status: owner-pasted CAM export reviewed offline on 2026-12-29; first physical trial retained all four tabs. See [trial record](results/square_20mm_test01_2026-12-29.md). Quantitative retention strength and repeatability remain open.

## Why a separate square?

[Dedicated 20 mm square](../designs/calibration/cubiko_square_20mm_tabs.dxf)
uses the original square's nominal dimensions, but is translated to
X40–60, Y40–60 (center X50 Y50) on the 100 mm stock. This keeps the
test away from the measured clamp footprints; the original 13-entity
calibration drawing is untouched. The four rectangular tab regions are
instructions, not ordinary cutouts. No stock outline is included.

| Setting | Proposed (1.9 mm batch only) |
|---|---:|
| Bit diameter | 1.6 mm (tool 1 alias; verify installed bit) |
| External cutter offset | 0.8 mm |
| Tab count | 4, one per straight side |
| Tab region tangential span | 4.6 mm |
| Tab region radial span | 6.0 mm |
| Nominal retained tangential width | about 3.0 mm (4.6 − 1.6) |
| Tab surface Z | -1.4 mm |
| Nominal remaining thickness | 0.5 mm (1.9 − 1.4) |
| Full cut | -2.0 mm, four 0.5 mm passes |
| Feed XY / Z | 250 / 40 mm/min |
| Retract / spindle | +12 mm / 10000 RPM |

The width estimate assumes a nominal tool diameter and perpendicular
entry/exit; actual runout, positioning, material and CAM behavior matter.
The tab strength has not been established. Use verified retention and
sacrificial backing, and remeasure the fixture if the setup changes.

## DXF layer syntax

The owner-provided 20240509 source identifies break layers by the prefix
`BREAKS` followed by the configured `id_float_separator`. A colon is
not accepted in modern DXF layer names by ezdxf. This project now defaults
to the DXF-compatible exclamation mark. The dedicated drawing contains:

```text
OUTSIDE
BREAKS! Md!-1.4 FeedZ!40 FeedXY!250
```

The break layer's four closed rectangles intersect their corresponding
nominal and externally compensated straight sides exactly twice:
X47.7–52.3 at bottom/top (Y37–43 and Y57–63) and Y47.7–52.3 at
left/right (X37–43 and X57–63). They do not cross corners. Select an
entry away from the tab regions; a tab spanning a CAM segment boundary
may not be recognized.

See the original [LayerControl wiki](https://sourceforge.net/p/dxf2gcode/wiki/LayerControl/)
for break semantics. The installed implementation checks individual line
or arc segments, not the contour as a whole.

## Preview and explicitly install the separator

From the repository root:

```sh
python3 tools/configure_cubiko_2024.py
```

Review the entire diff; for an otherwise up-to-date installation the
intended new change is `id_float_separator = !`. The installer also enforces
the established Cubiko profile and may show other changes. Close
DXF2GCODE before deliberately applying; preserve any customized tools.
When satisfied, run:

```sh
python3 tools/configure_cubiko_2024.py --apply
grep id_float_separator ~/.config/dxf2gcode/config/config.cfg
```

Expected: `id_float_separator = !`. The installer backs up the profile;
it does not overwrite the original LinuxCNC postprocessor. Old
parameterized layer names using colons will no longer be recognized;
migrate copies or deliberately preview/apply with
`--layer-separator ':'` for legacy drawings. That legacy setting will
not recognize this dedicated BREAKS layer. Plain OUTSIDE/INSIDE layers
are unaffected. Do not mix separator conventions in one job.

## Offline export review (not a machining instruction)

1. Open the dedicated square DXF in DXF2GCODE. Verify millimeters, one
   square and four enabled BREAKS regions. If the break layer is treated
   as ordinary milling geometry, stop and correct the profile.
2. Verify tool 1 = 1.6 mm, outside software compensation, 0.5 mm
   stepdown, final -2.0 mm, +12 mm retract, and tab settings as above.
   Do not use GRBL controller compensation. Keep the start away from
   the break regions; inspect the compensated path.
3. Export using the Cubiko GRBL postprocessor to a **new** local file,
   e.g. `gcode/calibration/cubiko_square_20mm_tabs_test01.nc`. Do not
   export any rectangular BREAKS region as a separate cut.
4. Inspect the full NC, especially all four sides on each pass. Expected:

   | Pass | Normal Z | Z over each of four regions |
   |---|---:|---:|
   | 1 | -0.5 | -0.5 |
   | 2 | -1.0 | -1.0 |
   | 3 | -1.5 | -1.4 |
   | 4 | -2.0 | -1.4 |

   Require four actual raise/traverse/lower sequences on each of passes
   3 and 4, at the intended XY positions, with the correct feeds.
   If a tab is absent, at the wrong Z, skipped at a segment boundary,
   or cut on a later pass, do not run. Inspect the programmed entry,
   corner geometry, complete depth history, initial lift and final return.
5. Screen the original NC unchanged with both fixture schemas:

   ```sh
   python3 tools/validate_gcode.py gcode/calibration/cubiko_square_20mm_tabs_test01.nc --fixture config/fixtures/job-measured.json --require-fixture
   python3 tools/validate_gcode.py gcode/calibration/cubiko_square_20mm_tabs_test01.nc --fixture config/fixtures/job-measured-height-aware.json --require-fixture
   ```

   For programmed tab verification add the explicit [retention tab plan](retention_tab_validation.md).
   Generic validation without the plan does not check tabs. Even a successful
   plan screen does not prove physical retention. Review the actual NC before proceeding to the physical
   [preflight checklist](../tests/preflight_checklist.md) and independently
   verified supervised spindle-disabled air cut.

## Known circular-tab limitation

The owner supplied source from the installed 20240509 package:
`postpro/breaks.py` splits an arc, but inserts a straight `BreakGeo`
between intersection points; `core/breakgeo.py` inherits `LineGeo`
and traverses that line at every depth, raising only when appropriate.
This locally alters the circular path even on shallow passes. For a
10.8 mm cutter-center radius with a 4.6 mm chord, the theoretical
inward deviation is 10.8 − sqrt(10.8² − 2.3²) ≈ 0.248 mm.
This is why the first tab trial uses straight sides. Do not treat a
tabbed circular path from this implementation as a precise circular
calibration reference.

## Tests and evidence

The saved AutoCAD 2000 ASCII DXF was reopened and audited with ezdxf
(5 modelspace entities, 0 errors and 0 fixes). The standard-library
suite checks its units, permitted layer names, closed geometry, two
intersections per side on nominal and ideal compensated paths, the
parameter syntax, and a synthetic straight-side tab sequence against
both measured fixtures. These tests do not execute DXF2GCODE or certify
the actual CAM output. No new dependency on ezdxf for CI.

```sh
python3 -m unittest discover -s tests -p 'test_retention_tabs.py' -v
```

## Owner-pasted export

The 2026-12-29 square export uses the expected rounded clockwise offset,
four passes, 16 corner arcs and four tab traverses on every pass. It was
reviewed offline and reconstructed as inline regression blocks; see
[automated retention tab validation](retention_tab_validation.md). The separate trial record describes owner-confirmed physical observations; no standalone NC artifact is claimed.
