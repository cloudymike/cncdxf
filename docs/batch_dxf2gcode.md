# Isolated DXF2GCODE batch exports (review only)

This is test infrastructure, not a new machining workflow. The owner has
physically demonstrated manually compensated square and heart cuts. The default batch implementation intentionally **does not enable automatic cutter
compensation**; it cannot replace manual compensation, strict tab-plan
validation, air cuts and physical preflight. Never send these review exports
to UGS for cutting. No machine, serial port or live settings are accessed.

## Native Linux dependencies

On Ubuntu 26.04, install the same native CAM package as the CNC computer:

```sh
sudo apt update
sudo apt install dxf2gcode xvfb xauth
dpkg-query -W dxf2gcode xvfb xauth
```

The owner-reported target is DXF2GCODE 20240509-2build1 (schemas 9.12 and
8.1). The Ubuntu package documents `--quiet --export FILE INPUT`:
<https://manpages.ubuntu.com/manpages/stonking/man1/dxf2gcode.1.html>.
The script invokes it via `xvfb-run -a` with Qt xcb; no newer command-line
postprocessor/profile selection option is assumed.

## Local offline review export

From the repository root:

```sh
python3 tools/batch_dxf2gcode.py \
    designs/examples/01_heart.dxf \
    gcode/calibration/heart_batch_review.nc

python3 tools/validate_gcode.py gcode/calibration/heart_batch_review.nc \
    --fixture config/fixtures/job-measured-height-aware.json \
    --require-fixture
```

The output directory must exist; a preexisting output is never overwritten.
Use a new filename for each trial. The wrapper stages a copy of the DXF and
creates a disposable HOME and XDG configuration/cache/data/runtime tree.
It uses the original repo templates and the existing installer's
version-checked pure transformation, not the live install command.
Only the Cubiko GRBL postprocessor is present (some older batch versions
select the first postprocessor regardless of extension). The export must
identify that postprocessor in its header. Missing dependencies, timeout,
nonzero exit, missing output or wrong provenance are errors. Native CAM
logs are printed. Temporary files are cleaned up after each invocation.
The source and destination are not installed as CAM profiles.

This baseline uses the existing proposed 1.9 mm stock + 0.2 mm overcut
profile: 1.6 mm default tool, 10000 RPM, 250/40 mm/min, -0.5 mm slice,
-2.1 mm final, +12 mm retract, software compensation capability enabled
but automatic compensation OFF; no route optimization requested.
Parameterized DXF layers can change settings, so independently review each
actual export. A review annotation is added; it is a comment, not an
interlock. No machining approval is inferred from successful generation
or validator PASS. Output paths and timestamps can differ from GUI exports.

## Tests

```sh
python3 -m unittest discover -s tests -v
/usr/bin/python3 -m unittest discover -s tests/integration -v
```

The first command runs mocked wrapper tests plus the existing offline
suite. The second deliberately requires the actual native dependencies
and fails rather than silently skipping them. It exports the original
heart and four-tab square, tests the exact Cubiko dialect with the
existing validator and measured height-aware fixture, confirms depth,
retract, feed/spindle words, compares the uncompensated cutting bounds
to the DXF, and checks the square's eight -1.4 mm tab lifts on two deep
passes. The strict compensated square plan is intentionally not passed
to this baseline test: its tool-center path is different. This does not
prove tab strength, tool/stock dimensions, actual travel or physical
clearance. Generated NC files exist only temporarily in tests.

GitHub Actions runs the separate **DXF2GCODE integration** job on Ubuntu
26.04 with apt-installed packages, reporting their versions. Package
updates may expose behavior changes, which should be reviewed before
changing expectations. The required existing **CNC unit tests** job
remains unchanged; after successful real exports the owner may choose
to make the integration job required as well.

## Next experiment

A separate change can compare compensation OFF/ON for disk, square,
heart, nested frame and ornament, checking inside/outside offsets,
order, direction and strict retention. Do not loosen the validator to
accept unexpected paths. The [experimental compensation option and paired native test matrix](automatic_compensation_experiment.md) change only disposable profiles, never the live configuration. The native GUI remains
available for selecting compensation sides, order and unusual designs.

## Optional combined review workflow

See [review workflow](review_workflow.md) for the new optional orchestration
command. Its explicit stock-depth and tool-diameter parameters affect only
the disposable profile, not the baseline standalone CLI or live settings.

For new jobs use the [reusable material profiles](material_profiles.md) and override stock thickness, overcut or tool diameter explicitly when needed. Historical compensation geometry CI pins the earlier 0.1 mm profile to preserve its four-pass baseline.

## Experimental spindle timing

The batch CLI accepts `--spindle-strategy per_shape` (default) or
`--spindle-strategy continuous`. The Python keyword is `spindle_strategy`
on `export_review`. This is a job choice, independent of material or tool.
The live installer, ordinary job workflow and native postprocessor stay
unchanged. Other contour checkers that use M3/M5 to identify shapes still
require per_shape.

Continuous export screens the disposable native output first. It accepts
only the single-speed Cubiko sequence with S10000, a Z +12 mm lift,
high XY positioning, M3, G4 P2 and Z +1 mm approach. It drops only the
intermediate standalone M5 and subsequent M3 and G4 P2 around each
verified transfer. A different stop, tool change, extra speed command
or unrecognized sequence fails closed. The final M5 remains after the
last Z +12 mm retract and before the return to X0 Y0. The initial M5
and terminal M5 M2 remain. No pocket linking or transfer changes.

Use the same `--spindle-strategy` on `tools/validate_gcode.py` for the
additional batch sequence check on a cutting file. Omitting it keeps
the general dialect screen. Air copies always use the spindle-off checks.
For the [exact coupon](pocket_calibration.md#exact-coupon-review-and-preflight),
use its dedicated preparation and preflight throughout. Spinning during
transfers requires independent review of every clearance and the full
running time. No general clearance, thermal or restart behavior is proven.
