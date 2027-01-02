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
The filenames identify the job and purpose only. **Neither file is approved
for machining.** The job directory basename determines both NC names.

## Job layout

For the example below, a complete successful sequence produces

```text
projects/reviews/frame_next/
  source.dxf
  prepared_review.dxf
  fixture.json
  nested_tab_plan.json
  frame_next_milling.nc
  frame_next_aircut.nc
  evidence/
    review.json
    cam.log
    start.json
    air_preflight.json
    end.json
    cut_preflight.json
```

Preparation saves the exact source, fixture, prepared drawing, optional
nested plan, unapproved milling file and hashed review artifacts. If supplied,
the preparation snapshot is `evidence/machine_snapshot.json`. The coupon
uses its own fixed path checks and has no separate nested plan file.
Only successful air preflight publishes the spindle-off air copy and its
report. Cut preflight rechecks the existing programs and saves a report.
The standalone frame helper also copies externally supplied snapshots
into new jobs. Keep all files together, including the log. Hash keys are
relative to the job root. Changes to filenames, bytes or the job basename
can invalidate the evidence.

Use a new, plainly named directory under an existing parent for each trial.
Avoid parent traversal, control characters, surrounding whitespace, symlinks
and names too long for the NC suffix. Do not rename, mix or migrate jobs.
Historical packages with root `review.json` retain `UNAPPROVED_review.nc`,
root snapshots and cut report, and `air_preflight/screen.json` with
`air_preflight/frame_aircut.nc` (including lantern) or
`air_preflight/pocket_aircut.nc` (schema 2 coupon). Use the original paths
for those packages. Ambiguous layouts fail closed. Older coupons without
a bound spindle strategy require a fresh review. Preserve historical records.

For full JSON on stdout, add `--json` **before running the phase**. This preserves
the previous output format for scripts and debugging; warnings and exceptions
on stderr and exit statuses are unchanged. For an already generated report,
read its saved JSON rather than repeating a command that refuses overwrites.
Standalone `review_job.py` and `cnc_job.py snapshot` still emit JSON.
`frame_test.py` retains its stdout format and prints a summary on stderr.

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
Creates `evidence/start.json` exclusively, uses local date unless `--captured-on`
is supplied, then delegates the established nested preflight. Nominal machine
bounds stay unverified. The optional standalone `snapshot OUTPUT` command
parses the same input without generating G-code.

Review the generated `frame_next_aircut.nc` and screen, verify
spindle disabled, clearances and actual travel. Perform supervised air cut
in UGS and independently confirm the seven physical observations in
[Frame Test 01](frame_test01.md) adjusted for Test 02 depth/offset.
Do not adjust coordinates or setup. Capture new `?`, `$#`, `$G` output:

```sh
python3 tools/cnc_job.py cut "$job" --fixture "$fixture"
```

Creates `evidence/end.json` and delegates existing hash, retention, end-position and
static travel checks, producing `evidence/cut_preflight.json` on success. Both
phases refuse to overwrite existing snapshots/evidence. If a phase fails,
the captured snapshot remains as evidence; inspect the rejection and use
a fresh review package for a new trial rather than silently overwriting.
The parser cannot establish freshness, homing, actual spindle isolation,
clearance or physical air-cut observations. The operator must verify these
and the exact reviewed cutting program in UGS. No command runs or approves
machining; all originals and live settings remain untouched.
