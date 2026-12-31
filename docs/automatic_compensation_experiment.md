# Automatic cutter compensation — offline experiment

**Experimental, not a change to the machining baseline.** The original
installer and versioned profiles still leave automatic compensation OFF.
The only changed parameter in each paired export is the automatic
compensation flag in a disposable profile. Software offset remains
`done_by_machine = False` (GRBL must not receive G41/G42). The cut depth,
tool and feed defaults remain unchanged.

## Reproduce

Install the packages in [batch DXF2GCODE](batch_dxf2gcode.md). From the
repository root:

```sh
python3 -m unittest discover -s tests -v
/usr/bin/python3 tests/integration/run_compensation_experiment.py
```

The second command generates fourteen actual native DXF2GCODE exports:
seven cases with automatic compensation OFF and ON, one fresh profile
per export; all NC files stay in temporary directories and are deleted.
It prints one JSON `COMPENSATION_RESULT` per export and a compact
`COMPENSATION_SUMMARY`. The native CI job runs it after the existing
required regression tests. A successful experiment means it ran and its
OFF control geometries passed; the ON candidates may explicitly fail.
Execution errors or invalid OFF controls fail the job. **Do not use
the CI success badge as an automatic-compensation approval.**

For an individual marked review file (do not machine):

```sh
python3 tools/batch_dxf2gcode.py \
    designs/examples/01_heart.dxf gcode/calibration/heart_auto_review.nc \
    --experimental-auto-compensation
```

The explicit option does not install anything in ~/.config/dxf2gcode.
Without that option the CLI remains unchanged (OFF). Both versions
carry a mode annotation and a review-only warning; these are comments,
not spindle interlocks.

## Test matrix

| Case | Intended automatic offset |
|---|---|
| Standalone 20 mm disk (temporary subset of calibration DXF) | Outside center-path diameter 21.6 mm |
| Four-tab 20 mm square | Outside center-path width/height 21.6 mm, preserve strict four-tab plan |
| 75 mm heart | Outside center-path width 76.6 mm |
| Reversed heart | Same exterior offset despite reversed vertex direction and arc bulges |
| Three-tab heart | Same exterior offset, preserve existing strict curved tab plan |
| Frame | Outer center-path 76.6 × 76.6; inner 47.4 × 47.4 mm; inside before outside |
| Ornament | Outer center-path Ø76.6; seven Ø6.4 and one Ø4.4 internal center paths; all holes before outer |

Original DXFs are unchanged. The disk and reversed heart are temporary
derivatives of our own geometry, not downloaded third-party artwork.

## Independent checks

- First run the existing GRBL/height-aware fixture validator, without
  lowering margins or allowing new unsupported codes.
- Identify each contour by actual below-surface XY motion and spindle
  group, not by descriptive layer/shape comments. Split closed passes
  and require all four nominal cut depths; reject extra, missing or
  open contours. Match observed loops to independent CAD contour
  bounds, consuming each once. Check the order of inner/outer contours
  separately from compensation.
- Sample all planar cutting lines and arcs. Compare signed distance
  (outer positive, inner negative) to the corresponding CAD contour,
  swept bounds and reverse coverage for every pass. Use a 0.04 mm
  geometric comparison tolerance including sampling/rounding; this is
  not a physical dimensional tolerance. Samples are spaced by at most
  0.5 mm with arc sagitta at most 0.005 mm; CAD reference arcs are
  sampled with at most 0.01 mm sagitta and reverse coverage at 1 mm
  spacing. The evaluator is restricted to these original test designs;
  it is not a general exact offset proof.
- Apply the existing strict tab plans unmodified to ON square/heart
  tabbed exports. A strict-plan failure may reflect changed contour
  start, direction or segmentation; review it rather than presuming
  tabs are missing, or weakening the validator to accept it.
- Untabbed designs have no retention plan; never physically cut these
  experiments. No machine-travel snapshot or physical measurement is
  claimed.

Expected ON results are geometric targets, not fabricated observations.
Inspect the actual experiment summary independently of baseline CI.
Any outside/inside offset, ordering, fixture screen or tab failure
blocks adopting automatic compensation as the routine workflow.
Even all candidate checks passing would require a fresh physical
preflight, retention strategy and supervised air cut before a first
machining trial.

## Recorded results and follow-up

See [PR #23 actual native results](results/automatic_compensation_2026-12-30.md).
The [single-layer nested experiment](nested_contour_experiment.md)
investigates the frame and ornament wrong-side offset and outer-first
ordering without changing the machining baseline.
