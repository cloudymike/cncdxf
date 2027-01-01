# Simple offline job workflow

One entry point, same existing CAM and validator; no live CNC connection.
All four commands appear in the main help; each has detailed options,
units, defaults and examples:

```sh
python3 tools/cnc_job.py --help
python3 tools/cnc_job.py prepare --help
python3 tools/cnc_job.py air --help
python3 tools/cnc_job.py cut --help
python3 tools/cnc_job.py snapshot --help
```

`prepare` shares its options and implementation with `review_job.py`.
A profile can supply stock thickness, overcut and cutter diameter; explicit
flags override individual fields (see [material profiles](material_profiles.md)).
`--fit` only scales down, while `--center` translates independently.

## Terminal output and detailed evidence

The `prepare`, `air` and `cut` commands now display a human-readable summary
by default: tool/depth, paths, nominal validation status, fixture/travel status,
retention status, errors and warnings. Identical findings shared by the cutting
and air screen are listed once with both stage names. No validation is skipped.
The original detailed JSON is still saved in the same files:

- `review.json`: preparation report.
- `start.json` and `air_preflight/screen.json`: pre-air snapshot and preflight.
- `end.json` and `cut_preflight.json`: post-air snapshot and final preflight.

For full JSON on stdout, add `--json` **before running the phase**. This preserves
the previous output format for scripts and debugging; warnings and exceptions
on stderr and exit statuses are unchanged. For an already generated report,
read its saved JSON rather than repeating a command that refuses overwrites.
The standalone `review_job.py`, `frame_test.py` and `cnc_job.py snapshot` output
formats remain unchanged.

Nested retention is a separate nominal cutting-program check. When that
check passed, the summary clarifies the general validator's "No retention tab
plan supplied" warning: its own tab-plan check did not run, but the independent
nested screen did. The full JSON retains the original warning. For unplanned or
failed retention, no passing claim is made. Neither check proves real-world
retention strength or tab survival. A summary PASS is never machining approval.

## Job preparation

Preparation remains review-only for arbitrary supported DXFs. **Air/cut preflight is currently restricted
to the exact reference frame or lantern window and matching plan**. See [decorative trials](decorative_trials.md). Other designs use their individual
review procedures until retention support is validated. The
[exact pocket coupon](pocket_calibration.md#exact-coupon-review-and-preflight)
has a separate tool and only shares the snapshot command here.

From repository root, native dependencies installed:

```sh
job=projects/reviews/frame_next
fixture=config/fixtures/job-measured-height-aware.json
mkdir -p projects/reviews
python3 tools/cnc_job.py prepare designs/examples/05_decorative_frame.dxf \
  --fixture "$fixture" --nested-tab-plan config/tabs/05_decorative_frame_nested.json \
  --overcut-mm 0.2 --output-dir "$job"
```

Verify the measured fixture and actual job, home, set G54, verify material,
tool/holder, clamp and starting clearance. In UGS issue `?`, `$#`, `$G`.
Paste the **fresh complete output** into this command, finish stdin with Ctrl+D:

```sh
python3 tools/cnc_job.py air "$job" --fixture "$fixture"
```

Or use `--console /path/to/copied-console.txt`. Never paste commands
into the shell itself. It requires a single Idle MPos status with FS:0,0,
G54, zero G92/TLO and supported modal state; ambiguous reports are rejected.
Creates `start.json` exclusively, uses local date unless `--captured-on`
is supplied, then delegates the established nested preflight. Nominal machine
bounds stay unverified. The optional standalone `snapshot OUTPUT` command
parses the same input without generating G-code.

Review the generated `air_preflight/frame_aircut.nc` and screen, verify
spindle disabled, clearances and actual travel. Perform supervised air cut
in UGS and independently confirm the seven physical observations in
[Frame Test 01](frame_test01.md) adjusted for Test 02 depth/offset.
Do not adjust coordinates or setup. Capture new `?`, `$#`, `$G` output:

```sh
python3 tools/cnc_job.py cut "$job" --fixture "$fixture"
```

Creates `end.json` and delegates existing hash, retention, end-position and
static travel checks, producing `cut_preflight.json` on success. Both
phases refuse to overwrite existing snapshots/evidence. If a phase fails,
the captured snapshot remains as evidence; inspect the rejection and use
a fresh review package for a new trial rather than silently overwriting.
The parser cannot establish freshness, homing, actual spindle isolation,
clearance or physical air-cut observations. The operator must verify these
and the exact reviewed cutting program in UGS. No command runs or approves
machining; all originals and live settings remain untouched.
