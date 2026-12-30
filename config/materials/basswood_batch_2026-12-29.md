# Basswood batch — 2026-12-29

Batch ID: basswood-2026-12-29 (project-assigned reference).

## Owner-reported material measurements

| Property | Value |
|---|---|
| Material | Basswood plywood |
| Nominal panel size | 100 × 100 mm |
| Historical nominal thickness | 1/16 inch (1.5875 mm) |
| Batch quantity | 100 boards |
| Sample count | 5 boards |
| Sample readings | 1.9, 1.9, 1.9, 1.9, 1.9 mm |
| Sample minimum / maximum / mean | 1.9 / 1.9 / 1.9 mm |
| Measurement date | 2026-12-29 |
| Status | Owner-reported sample; no physical cutting validation |

The owner reported that all five sampled boards measured 1.9 mm. Measurement
method, locations and instrument uncertainty were not supplied. Do not infer
that all 100 boards are identical. Check actual thickness and flatness for
each job and record the actual stock thickness in the calibration CSV.
No cutting observations have been added.

## Proposed working profile

Working thickness 1.9 mm, proposed 0.1 mm overcut into verified suitable
sacrificial backing, final work Z -2.0 mm. For the default 1.6 mm bit the
maximum stepdown remains 0.5 mm, feeds remain 250/40 mm/min and commanded
spindle speed remains 10000 RPM. Tab target remaining material 0.4 mm
implies Z -1.5 mm, if the actual thickness is 1.9 mm. The +12 mm retract
is unchanged; remeasure installed clamp heights and actual stock-top datum.
These are experimental settings, not a manufacturer specification or
machining approval. See [machining parameters](../../docs/machining_parameters.md)
and [fixture measurement procedure](../../docs/fixture_geometry.md).

## Current backed square setup

See the [backing measurement record](backed_square_setup_2026-12-29.md).
The 1.9 mm upper workpiece thickness and final -2.0 mm remain unchanged.
The dedicated square tab plan supersedes the earlier generic 0.4 mm
proposal for that test: nominal 0.5 mm retention at Z -1.4 mm.
