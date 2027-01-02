# Cubiko CNC — DXF to plywood cutouts

Baseline proposed tag: `v0.1.0` (historical software baseline; two physical four-tab trials and one decorative heart trial now recorded).
This repository documents a local Ubuntu workflow for a stock SainSmart Genmitsu Cubiko, 100 × 100 mm, nominal 1/16-inch basswood plywood and Universal Gcode Sender (UGS).

## Start here

- [Project goals and acceptance criteria](GOALS.md) — decorative crafts, ±0.2 mm and 75 mm target envelope
- [Practical design guidelines](docs/design_guidelines.md)
- [External design and license policy](designs/external/README.md)
- [Local Codex development guide](docs/local_development.md) — optional development/testing workflow
- [Development status and handover](docs/development_status.md) — current baseline and next investigations

- [Software installation, configuration and backup restoration](docs/software_setup.md)
- [Isolated DXF2GCODE batch exports and integration testing](docs/batch_dxf2gcode.md)
- [Experimental automatic compensation matrix](docs/automatic_compensation_experiment.md)
- [Experimental nested contour preparation](docs/nested_contour_experiment.md)
- [DXF inspector and preparation tool (experimental)](docs/dxf_preparation.md)
- [Optional DXF-to-review-package workflow (experimental)](docs/review_workflow.md)
- [Prepare, air and cut commands, job filenames and evidence](docs/simple_job_workflow.md#job-layout)
- [Experimental retention for nested contours](docs/nested_retention.md)
- [Frame Test 01 — review, air cut, physical test and measurements](docs/frame_test01.md) (procedure)
- [Frame Test 01 physical results — 2026-12-31](docs/results/frame_75mm_test01_2026-12-31.md) — dimensions and tabs met, through-cut incomplete
- [Frame Test 02 physical results — 2026-12-31](docs/results/frame_75mm_test02_2026-12-31.md) — complete through-cut, all eight tabs intact, dimensions at tolerance limit
- [Frame Test 03 physical results — 2026-12-31](docs/results/frame_75mm_test03_2026-12-31.md) — simplified workflow, repeat complete through-cut, dimensions not measured
- [Lantern Test 01 physical results — 2027-01-01](docs/results/lantern_75mm_test01_2027-01-01.md) — complete cut, interior retention failure, excessive backing penetration; dimensional evidence pending
- [Lantern Test 02 physical results — 2027-01-01](docs/results/lantern_75mm_test02_2027-01-01.md) — all ten tabs retained, four contours through-cut, dimensions at tolerance limit
- [Machine and controller](docs/machine.md)
- [DXF-to-G-code workflow](docs/workflow.md)
- [Workholding and coordinate convention](docs/workholding.md)
- [Tool library](docs/tool_library.md)
- [Current material batch](config/materials/basswood_batch_2026-12-29.md) — 1.9 mm sampled thickness
- [Current backed fixture setup](config/materials/backed_square_setup_2026-12-29.md) — 3.8 ±0.1 mm measured stack, 3.7 mm screening height
- [Experimental machining parameters](docs/machining_parameters.md)
- [Calibration design and plan](docs/calibration.md)
- [First physical square calibration — 2026-12-29](docs/results/square_20mm_test01_2026-12-29.md)
- [Second physical square calibration — 2026-12-29](docs/results/square_20mm_test02_2026-12-29.md)
- [First decorative heart trial — 2026-12-30](docs/results/heart_75mm_test01_2026-12-30.md)
- [Finishing thin plywood cutouts](docs/finishing.md)
- [Known issues](docs/known_issues.md)
- [Offline air-cut generation and machine-coordinate screen](docs/aircut.md)
- [Preflight checklist](tests/preflight_checklist.md) and [results CSV](tests/calibration_results.csv)
- [Change history](CHANGELOG.md)

## Status

**Verified by owner:** Ubuntu 26.04.1 LTS; DXF2GCODE 20240509; Cubiko GRBL export option and original LinuxCNC option both visible; parameters persist after restart; X11 alias works; process exit 0; active configuration retract is 12 mm.

**Offline verified:** owner-pasted disk and square exports, fixture screening, square retention-tab toolpath and local validator run; see [tab validation](docs/retention_tab_validation.md).

**Owner-confirmed physical trial:** successful supervised software-commanded-off air cut and first plywood through-cut with all four tabs retained; faint backing scratches, top width 20.10 mm and initial overall width 20.25 mm affected by bottom lip. See [trial record](docs/results/square_20mm_test01_2026-12-29.md).

**Owner-confirmed repeat trial:** Test 02 air cut and four-tab through-cut completed; bottom lip absent, all four side readings 20.2 mm, two diagonals 28.3 mm, minor fuzz or splintering. Owner considers backing penetration acceptable; depth not measured. See [Test 02 record](docs/results/square_20mm_test02_2026-12-29.md).

**Owner-confirmed decorative trial:** [Heart Test 01](docs/results/heart_75mm_test01_2026-12-30.md) completed a 75 mm centered outer contour, all three angled tabs retained and easily cut with a knife; measured 75.2 × 69.8 mm (both within ±0.2 mm as reported, width at limit). No bottom lip; minor fuzz; fairly even acceptable backing grooves. Actual NC hash and repeatability remain pending.

**Owner-confirmed simplified reference-frame workflow:** [Frame Test 03](docs/results/frame_75mm_test03_2026-12-31.md) completed preparation, air phase, cutting preflight and physical machining with both contours fully cut through outside tabs; all eight tabs intact, no bottom lip, acceptable backing grooves, 10:43. Physical through-cut outcome matches Test 02; dimensions were not measured.

**Owner-confirmed multi-opening decorative trial:** [Lantern Test 02](docs/results/lantern_75mm_test02_2027-01-01.md) completed all four contours with nominal 0.7 mm tabs; all ten survived, narrow sections intact, acceptable backing grooves, 75.2 × 75.2 mm as reported (at tolerance limit), moderately difficult tab removal. One successful trial, not a generalized retention guarantee.

**Still experimental:** dimensional repeatability, Z-zero accuracy, side/diagonal measurement consistency, dimensional compensation, two-tab retention and general cutting parameters for other parts. Local NC hashes are owner-reported; no NC promoted to validated storage. Do not extrapolate the square, heart, reference-frame or lantern trials to other jobs; complete preflight for each setup.

## Repository conventions

- `config/grbl/`: read-only snapshots of the reported controller outputs, not commands to replay.
- `config/dxf2gcode/original/`: clean 2024 defaults (capture from the owner's backup).
- `config/dxf2gcode/cubiko/`: owner-captured active profile snapshots and separately labeled proposed reference configuration. Absolute local paths may occur in snapshots; the installer generates portable paths based on the selected repository root.
- `tools/configure_cubiko_2024.py`: inspect with `--help`; default is dry-run. Deliberate software installation is a separate step, not required for existing working setups.
- `designs/`: source DXF; `projects/`: CAM project files when available.
- `gcode/`: generated files ignored by default. Only explicitly validated files with supporting test records belong under `gcode/validated/` (none yet).
- `tests/`: test records and preflight checklist.
- Keep timestamped backups local and excluded from Git. Review photos and paths before any public release. No license selected yet.

## Initial Git commit (manual)

From the existing project directory after initialization and review:

```sh
git init -b master
git status --short --untracked-files=all
git add README.md CHANGELOG.md AGENTS.md .gitignore config designs docs tools tests projects gcode
git diff --cached --stat
git diff --cached --check
# Inspect the staged list and confirm no backups or unvalidated NC files.
git commit -m "Establish Cubiko CNC software baseline"
git tag -a v0.1.0 -m "Software configuration verified; machining pending"
```

Create an empty private GitHub repository yourself, then add its actual remote URL and push when ready. Do not initialize a second repository if one already exists. See the initialization package instructions for conflict handling.
