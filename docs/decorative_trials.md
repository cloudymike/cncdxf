# Next decorative trials — learn from real cuts early

The frame has now demonstrated a nested-cut process. Instead of building
a general CAD repair, arbitrary tab placement, pocketing or machine-control
system first, exercise the existing workflow on three progressively more
demanding drawings. All are original repository geometry; none uses a
downloaded or restricted DXF.

| Candidate | Design size (mm) | Opening retention | Outside retention | Goal |
|---|---|---|---|---|
| 07 lantern window | 75 × 75 | 3 rounded openings, 2 opposing straight tabs each | 4 straight tabs | Test 02 successful with nominal 0.7 mm tabs |
| 03 flower | 75 × 66.38 | 1 circle, 2 opposing curved tabs | 4 slanted straight tab regions | Expose curved BREAKS and concave offset problems |
| 04 butterfly | 75 × 54.20 | 4 circles, 2 opposing curved tabs each | 4 broad wing regions | Expose small holes and multiple slugs |
| 06 ornament | Ø75 | Existing 8 circular holes | Existing plan | Prior arc experiment rejected; keep as stretch goal |

The lantern is a new stylized window ornament with 46 × 17 mm upper
opening and two 20 × 26 mm lower openings; nominal minimum web between
separate contours is 8 mm. Openings have 4/5 mm radii and the outside
corners 12 mm. Its tabs use the same proposed 3.64 mm tool-center span
and -1.4 mm tab Z as the reference frame (about 2.04 mm width, nominal
0.5 mm thickness). Two tabs per inner slug are a new experiment, not
proven physical strength. Visually inspect each slug and do not cut
if retention is questionable. Curved/slanted plan regions are explicit
geometry proposals; the actual compensated path and traverses decide
whether a package can be published.

## Run the existing process

For the next physical candidate, review the original
[lantern DXF](../designs/examples/07_lantern_window.dxf) and
[plan](../config/tabs/07_lantern_window_nested.json). Use the measured,
unchanged fixture, actual tool, stock and backing only if still applicable.

```sh
mkdir -p projects/reviews
fixture=config/fixtures/job-measured-height-aware.json
job=projects/reviews/lantern_test01
python3 tools/cnc_job.py prepare designs/examples/07_lantern_window.dxf \
    --fixture "$fixture" \
    --nested-tab-plan config/tabs/07_lantern_window_nested.json \
    --output-dir "$job"
```

This uses 1.9 mm stock, 0.2 mm overcut, -2.1 mm final target,
0.5 mm stepdown (5 passes), 1.6 mm tool, 250/40 mm/min XY/Z,
10000 RPM and 12 mm retract. Exact DXF and plan bytes are required;
the plan cannot be scaled or translated. Review only; a passing
screen does not authorize movement. If rejected, record the reason
and do not try to force a pass by changing checker tolerances.

For a passing lantern review, the existing `cnc_job.py air` and
`cnc_job.py cut` phases can be used with the same fresh, pasted UGS
snapshots as the frame. See [simple workflow](simple_job_workflow.md).
For a new `lantern_test01` job, verify `lantern_test01_aircut.nc` and
`lantern_test01_milling.nc` against the reports in `evidence/`. The Test 02
example uses the `lantern_test02` prefix. Check the job path and exact file
before loading UGS. All existing checks (hashes, current G54, zero G92
and TLO, physical preflight and supervised air cut) remain unchanged.
No automatic controller actions are added. Verify all three retained
slugs, no movement or interference, arcs and cut order; stop whenever
a part or waste could become loose. Preflight is not an authorization
to machine. Record dimensions, tabs, backing, through-cut and edge
quality only after operator-observed physical results.

## Earlier failure discovery, not general automation

Run the same prepare command with the flower or butterfly DXF and
its matching `03_flower_nested.json` or `04_butterfly_nested.json`
in a fresh review directory. These remain **review-only** even if the
native static screen passes; their curved-tab results need independent
review before expanding physical preflight support. The older ornament
plan still requires explicit 0.1 mm for its historic experiment.

CI runs real DXF2GCODE with each new plan, logging
`DECORATIVE_NESTED_RESULT`. Lantern is expected to pass all existing
checks, including independent compensation/order and synthetic
air/cut preflight. For flower and butterfly a specific static rejection
is an informative experimental result only if no package is published;
a successful candidate must satisfy all the same strict geometry,
depth and nominal retention checks. Export execution errors fail CI.
No checker tolerance is loosened. The independent untabbed CAM
regression also includes the lantern. None of those tests proves
actual physical retention, surface flatness, dimensions or clearance.

After CI, prioritize the first lantern cut and inspect the actual
flower/butterfly findings. Fix the **observed** failure, if any, before
investing in generalized retention algorithms. For successful physical
trials record measured dimensions against ±0.2 mm, through-cut, tab
strength, edge quality, groove acceptability and time. Keep one tool
for the whole design where practical.

## First native trial (2027-01-01)

[CI run 53145418507](https://github.com/cloudymike/cncdxf/actions/runs/53145418507)
produced the following experimental evidence (no physical cut):

- Lantern: strict nested screen passed on all four contours, five passes each,
  all ten tabs with three deep traverses, 2.04 mm nominal width and 0.5 mm
  nominal thickness. Independent geometry showed zero box error, at most
  0.0092 mm signed offset error, and correct interior-before-exterior order.
  Its independent regression initially rejected the fifth pass because it
  expected the legacy four-pass profile. The test now explicitly requires the
  five-pass profile; all geometric thresholds are unchanged.
- Flower: rejected, `interior-1: compensated bounds mismatch`.
- Butterfly: rejected, `interior-4: compensated bounds mismatch`.

The circular-opening candidates published no package. Together with the
previous ornament result, these are concrete reasons to investigate native
circular BREAKS behavior before attempting physically cut circular waste
retention. Do not treat a rejected experiment as machining readiness.

## Experimental thicker lantern tabs (Test 02)

A separate exact plan, [07_lantern_window_nested_07mm.json](../config/tabs/07_lantern_window_nested_07mm.json),
preserves the original ten tab locations/widths and changes only nominal
remaining thickness from 0.5 to 0.7 mm (tab Z −1.2 for the fixed 1.9 mm
stock). The legacy plan/default remains byte-for-byte unchanged.
The optional numeric plan-level `tab_thickness_mm` field accepts only
0.5 and experimental 0.7; other values and types fail closed. The thicker
experiment is admitted only with this exact reference pair and 0.2 mm
overcut, not arbitrary files or translated/scaled geometry. Native BREAKS
and the independent screen use the same selected target Z; the screen
requires actual raised traversals at that depth on every deep pass.
Physical tab strength is not established in general; one successful physical trial is recorded below.

After investigating the failed retention and excessive backing penetration,
checking the tool, workholding, Z-zero repeatability and stack flatness,
prepare a new review (do not reuse Test 01 evidence):

```sh
job=projects/reviews/lantern_test02
fixture=config/fixtures/job-measured-height-aware.json
python3 tools/cnc_job.py prepare designs/examples/07_lantern_window.dxf \
    --fixture "$fixture" \
    --nested-tab-plan config/tabs/07_lantern_window_nested_07mm.json \
    --output-dir "$job"
```

Follow the same fresh snapshot/air/cut screens and operator checks.
The added nominal thickness margin is not a substitute for a resolved
Z-zero/flatness problem or physical retention verification. No software
screen approves machining. CI includes a real DXF2GCODE export and both
offline preflight phases for the new exact plan.

## Physical results (2027-01-01)

[Test 01](results/lantern_75mm_test01_2027-01-01.md) failed interior retention with nominal 0.5 mm tabs and excessive backing penetration. [Test 02](results/lantern_75mm_test02_2027-01-01.md) succeeded with nominal 0.7 mm tabs: all ten tabs intact, all webs intact, complete through-cut outside tabs, no lip, acceptable backing grooves, 75.2 × 75.2 mm (at the target tolerance boundary); moderately difficult tab removal. Actual tab dimensions, internal dimensions, time and groove depth unmeasured. Different setup and tab thickness mean the cause of improvement cannot be isolated. Retain both plans and the 0.5 mm default. Prefer the 0.7 mm exact lantern plan for a repeat trial subject to fresh preflight; avoid extrapolating to arbitrary parts. Circular-opening failures remain review-only.

## Circular openings (offline)

The [post-PR40 native integration run](https://github.com/cloudymike/cncdxf/actions/runs/53167190957)
confirmed both lantern plans pass and both circular-opening nested candidates
are rejected. The ordinary, untabbed compensated flower and butterfly tests
passed geometry and inside-before-outside checks; the nested failures were
`interior-1: compensated bounds mismatch` (flower) and
`interior-4: compensated bounds mismatch` (butterfly). The ordinary test used
0.1 mm overcut whereas the nested test used 0.2 mm, so that comparison alone was not a
controlled demonstration of a BREAKS defect.

The [paired native investigation](results/circular_retention_2027-01-01.md)
subsequently reproduced the failure at both overcuts. Native BREAKS
substitutes straight chords for portions of the compensated circles on
every pass. The X loss per side was approximately 0.305 mm for flower and
0.342 or 0.596 mm for butterfly. The bounds check correctly rejects these
paths. Keep the current tolerances and retain all waste. Untabbed controls
are for offline comparison only.
