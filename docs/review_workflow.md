# Optional DXF-to-review-package workflow (experimental)

This command combines the existing DXF preparer, isolated native DXF2GCODE
batch exporter and G-code validator. It **does not produce machining-approved
G-code**, send commands, or access live settings. It is an optional alternative
to using the individual tools. See [preparation restrictions](dxf_preparation.md)
and [native dependencies](batch_dxf2gcode.md). The proven manual workflow
remains unchanged.

## First review package

From the repository root, with native `dxf2gcode xvfb xauth` installed:

```sh
mkdir -p projects/reviews
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
    --fixture config/fixtures/job-measured-height-aware.json \
    --center --output-dir projects/reviews/frame_test01
```

This example uses the **recorded** reference fixture, not live measurements.
Confirm or remeasure the installed stock, backing, clamps, tool and holder
before using a fixture for your own job. The command always opts into
experimental automatic software compensation on neutral-layer DXF copies
in a disposable CAM profile. It never changes the installed default.

The output directory must be new (use a different name for a later trial).
If preparation, CAM or validation fails, no review package is published:
read the error on stderr or JSON static-screen errors on stdout. A static
pass returns 0, not machining permission. The package contains:

- `source.dxf` preserves the exact input bytes.
- `nested_tab_plan.json` preserves the exact plan when supplied.
- `prepared_review.dxf`: separate neutral-layer drawing, original preserved.
- `frame_test01_milling.nc`: actual compensated CAM export with warning comments.
  Comments are NOT a controller interlock; do not send this file for cutting.
- `evidence/review.json`: before/after geometry, parameter choices, fixture identity,
  static validation findings and SHA-256 of the actual input and artifacts.
- `fixture.json`: exact fixture bytes used.
- `evidence/cam.log`: native export diagnostics.
- `evidence/machine_snapshot.json` only if supplied.

The directory basename supplies the prefix for `<job_name>_milling.nc`
and, after supported air preflight, `<job_name>_aircut.nc`. See the
[job layout and historical packages](simple_job_workflow.md#job-layout).

The suggested `projects/reviews/` directory is gitignored, including its
unapproved NC files. Keep external designs and all their derivatives in the
ignored `designs/external/local/` directory instead; never commit restricted
artwork. No generated review package is checked in.

## Parameters and flexibility

```sh
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
    --fixture config/fixtures/job-measured-height-aware.json \
    --stock 100 100 --envelope 75 75 --center --fit \
    --stock-thickness-mm 1.9 --overcut-mm 0.1 --tool-diameter-mm 1.6 \
    --output-dir projects/reviews/frame_test02
```

| Setting | Default | Behavior |
|---|---:|---|
| Stock XY | 100 × 100 mm | Work-coordinate validator limits and preparation |
| Centered envelope | 75 × 75 mm | Design bounds; not fixture clearance |
| Center / fit | off / off | Explicit translation / shrink-only, preserving proportions |
| Stock thickness | 1.9 mm | Stock profile calculation |
| Overcut | 0.2 mm | Owner-selected default backing penetration; verify actual setup |
| Tool diameter | 1.6 mm | Tool 1 in disposable profile; must match measured fixture |
| XY / Z feed | 250 / 40 mm/min | Existing experimental baseline, not auto-optimized |
| Spindle / step-down / retract | 10000 RPM / 0.5 mm / +12 mm | Existing baseline |

Other thicknesses and allowances are explicit; the shared stock-depth
function calculates signed final Z. Tool diameter may be set to 0.8–3.0 mm,
but does **not** establish suitability of smaller bits, entry strategy, feeds,
depth or material. No automatic feeds/speeds selection. The measured fixture
must match tool diameter and reflect actual stack/holder/clamps; a requested
depth reaching the modeled stack bottom is rejected. Re-measure after
changing setup. Different materials and sizes require independent review;
the default profile is only the current basswood setup.

Optional `--machine-snapshot PATH` applies the existing offline travel
screen; this must be a fresh snapshot of the actual job. Without one,
machine travel is explicitly not screened. Even supplied nominal bounds
must be verified before physical motion.

## What is and is not checked

The workflow calls the existing conservative validator with the supplied
fixture, stock XY limits and calculated final Z. In addition, it rejects
missing cutting motion, failure to reach the final depth, and deviation of
the global cutting-tool-center bounds from nominal outside compensation
by more than 0.04 mm. Global bounds are not proof of individual contour
offsets, completeness, order, or depth on every contour. Existing independent
per-contour/order regressions run in CI on the original examples; they do
not certify arbitrary new designs. No tab plan is present and retention
of the part and all internal waste is not screened. Review all paths in CAM
and UGS, plan retention, verify current G54/travel, manually preflight and
perform supervised spindle-off air cut before any separate approved cutting
program. No physical run is part of this PR.

## Tests

```sh
python3 -m unittest discover -s tests -v
/usr/bin/python3 -m unittest discover -s tests/integration -v
```

Mocked tests cover input rejection, no overwrites, profile isolation, failure
cleanup, provenance hashes and snapshot use. Native tests exercise the
frame and ornament end-to-end against the existing independent geometry/order
checks, plus a synthetic alternate stock/tool profile. All NC/drawings
generated by tests stay temporary. Both existing required CI jobs continue
unchanged.

## Explicit experimental nested retention

The optional `--nested-tab-plan` switch is restricted to the reviewed
fixed-coordinate frame and ornament candidate plans using the reference
stock/tool profile. It adds native BREAKS regions and requires the new
per-contour retention and geometry screen. With no plan the original
untabbed behavior remains unchanged. See [nested retention](nested_retention.md)
for limitations and reproduction; all packages remain unapproved.

The 0.2 mm default nested profile is restricted to exact repository design/plan pairs (frame and [decorative trials](decorative_trials.md)); other supported legacy nested candidates require explicit 0.1 mm. See [Frame Test 02](frame_test02.md) and [material profiles](material_profiles.md).
