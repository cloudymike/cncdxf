# Calibration analysis

This offline Python 3.10+ standard-library tool reads the existing [calibration CSV](../tests/calibration_results.csv), checks input and produces a descriptive report. It does not edit the CSV, configure CAM, optimize by inventing feeds, or send commands to the machine.

```sh
python3 tools/analyze_calibration.py
python3 tools/analyze_calibration.py tests/calibration_results.csv --format json
python3 tools/analyze_calibration.py --tolerance-mm 0.1 --min-tests 3
python3 -m unittest discover -s tests -p 'test_analyze_calibration.py' -v
```

Default output is Markdown to stdout; JSON is available for subsequent charts or analysis. Save a report using shell redirection to a new report file (never the CSV). Exit 0 means report generated, including the valid empty-data case; exit 2 means input/schema error. The initial release had no physical observations; two trials now record provisional measurements. See [Test 01](results/square_20mm_test01_2026-12-29.md) and [Test 02](results/square_20mm_test02_2026-12-29.md). Test 02 has six measurements under one test ID; feature-specific precision and unresolved diagonal/side consistency matter more than a profile-wide mean.

## Recording conventions
- One row per feature dimension observation, with a unique physical test ID for each workpiece/run. Multiple features in one test use the same ID and identical date, settings, G-code path and hash. Use distinct descriptive feature names, e.g. square X vs square Y. Repeated readings are allowed if different; exact duplicate observations excluding notes are rejected; if equal readings are independently meaningful, distinguish the measurement location in the feature name and use the same convention in each repeat run.
- Date YYYY-MM-DD; material, tool ID, cutting diameter, measured stock thickness, spindle command, XY/Z feed, positive stepdown, signed negative final Z and positive retract are required. Numeric dimensions in mm, feeds in mm/min, RPM as command. This version uses exact measured thickness grouping, not rounding into bins. Keep measured values, do not falsify thickness to create groups.
- Use the existing 26 column names. Blank nominal/measured fields are allowed for failed, aborted or pending records; a pass requires both. Measured without nominal is invalid. A supplied signed error must agree with measured minus nominal to 0.0005 mm; leave blank to calculate.
- Enter result as pass, fail, aborted or pending. Record failed tests too; do not remove inconvenient data. For burning, tearout and chatter use yes/no/unknown; blank is unknown. Edge quality is free text; good, clean or excellent are the positive labels used for review criteria.
- Record tab width and remaining material together (0/0 if no tabs used; both blank if unknown). Record actual G-code path and SHA-256 where available. The script checks hash syntax only; it does not verify file bytes or establish that the recorded code was executed. Use `sha256sum path/to/file.nc` on the actual file and retain the file and setup notes.
- No invented data: unit tests construct synthetic rows only in temporary directories; the real CSV contains only actual owner-reported observations.

## Analysis conventions
- Group exact material (case insensitive), stock thickness, tool ID/diameter, commanded RPM, XY/Z feeds, stepdown, final Z, retract and tab settings. Within each, group by normalized feature name and nominal dimension. Profiles are displayed side by side, not mixed into one average across different settings.
- Report counts, distinct test IDs, signed mean error, mean absolute error, maximum absolute error, and observations within inclusive tolerance. Missing measurements are counted and excluded from numeric summaries; measured failures are included. Profile-wide means weight each measurement equally; feature breakdowns are more meaningful for comparing like with like.
- Default tolerance ±0.1 mm is the historical stricter engineering target, not proven accuracy. The owner-agreed craft target is now ±0.2 mm: use `--tolerance-mm 0.2` (see [goals](../GOALS.md)); the default is unchanged here. Change it only for a meaningful design requirement. Decimal arithmetic handles the inclusive tolerance boundary. Acceptable CLI range is 0.0001 to 10 mm.
- Default minimum three independent test IDs per comparable feature is a provisional review threshold, not a statistical guarantee (CLI minimum two). Multiple rows from one physical run cannot satisfy the repeat count.
- A profile becomes a **candidate for human review** only when all rows are marked pass, measured, within tolerance, all adverse flags explicitly absent, edges positively identified, G-code metadata recorded, tab settings recorded, within project controller/retract screening limits, and each observed comparable feature has enough distinct tests. Otherwise the report identifies evidence gaps. Profiles are not ranked as safe, nor automatically validated; the author must check the source records, independence, representativeness, actual tool/stock/fixture setup and preflight evidence. A profile cannot be extrapolated to untested features.
- After reviewing evidence, choose the next one-factor experiment manually. The program has no physical-cut validation and does not change feeds or depths automatically.

See [experimental parameters](machining_parameters.md), [calibration design](calibration.md) and [preflight checklist](../tests/preflight_checklist.md).
