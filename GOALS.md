# Project goals and scope

Agreed with the owner, 2026-12-30. This document describes what the
project should achieve; [AGENTS.md](AGENTS.md) describes how we work.

## Purpose

Enable occasional, original decorative shapes and crafts from 2D graphics
or downloaded DXF designs using the owner's stock SainSmart Cubiko and
native Ubuntu software. The outcome is a useful wooden part, not CNC
software development for its own sake. Prefer the simplest predictable
process that produces an acceptable result.

## Agreed requirements

- Primary operation: 2D through-cutting; inside openings and outside
  contours, including curves and practical decorative detail.
- Initial stock: 100 × 100 mm basswood plywood, current sampled batch
  1.9 mm thick with suitable sacrificial backing. Initial target design
  envelope: **75 × 75 mm**, centered by its bounding box on stock.
  This is a development/physical verification target, not a certified
  machining envelope or permanent maximum. Preserve aspect ratio and
  intended physical dimensions unless the operator chooses to scale.
- Dimensional acceptance target: **±0.2 mm** for applicable finished
  measurable dimensions. Inspect after tab removal, distinguish intended
  corner rounding from error, and record repeat measurements where
  needed. This is not a machine-position tolerance or a guarantee that
  every detail is machinable. Test 02 is at the boundary for the sides;
  the diagonal discrepancy and repeatability are still unresolved. [Heart Test 01](docs/results/heart_75mm_test01_2026-12-30.md) met the target as reported (75.2 × 69.8 mm; width at limit), with all three tabs retained; repeatability and measurement uncertainty are still unquantified.
- Production: occasional individual designs, not industrial throughput.
  Good edge quality and reasonable material utilization; minor finishing
  is acceptable for crafts. Time spent making the part matters more than
  unnecessary speed or precision optimization.
- Preserve the owner's workflow: Ubuntu, LibreCAD/Inkscape, DXF2GCODE
  and UGS. Prefer one installed cutting tool per job; 1.6 mm is the
  current preferred experimental general-purpose bit. Select alternatives
  from existing tooling when detail or stock warrants it; avoid tool
  changes and repeated Z setup where practical.
- Separate machine/fixture, material/backing, tool and design/job choices.
  Changing stock size/thickness/material or cutter should not require
  rewriting programs or duplicating unrelated configuration. Recheck
  physical setup, offsets, feeds/depths, retention and machine limits.
- Minimize manual interaction with the CNC machine, not necessary
  verification. Prefer repeatable stock placement and simple Z touch-off;
  automatic probing is optional, not a prerequisite. Never automate
  live motion or offset/settings changes without explicit authorization.
- Learn the process once; provide a concise operating guide and examples
  with detailed reference/troubleshooting material available. A tool
  collection and good documentation are acceptable; semi-automation is
  desirable only after a predictable process is established.
- Treat untrusted downloaded geometry as input to inspect, not a cut-ready
  program. Verify units, contours, size, placement, accessible details,
  compensation, cutting order and retention before machining.
- Keep restricted third-party originals and derivatives local; see
  [external design policy](designs/external/README.md).

## Scope and non-goals

General-purpose 3D relief, V-carving, engraving, drilling, multi-tool
production, industrial precision, a monolithic CAM replacement and
unattended machine control are not initial requirements. Do not chase
calibration/optimization without a demonstrated practical benefit.
No arbitrary material, bit, design or work envelope is approved simply
because a previous test or static check passed.

## Acceptance criteria

For representative designs that fit the selected setup and tool, the
owner can independently prepare an input DXF (or convert other 2D design
formats), select appropriate stock/tool, preserve intended dimensions,
place the design safely, set inside/outside offsets and retention,
generate G-code without manual editing, screen/preview it, perform
physical preflight and a supervised air cut, and cut a recognizable part
with the intended dimensions within ±0.2 mm where applicable and
acceptable edge quality. A new job may use different measured stock and
tool profiles without code changes. Necessary physical checks remain
operator-controlled. A positive static report is not machining approval.

The workflow should identify infeasible details *before* a cut.
For a downloaded design, a documented simplified revision or different
single tool may be acceptable; reproduction of every original fine
feature is not mandatory. Where retaining internal or external waste
is uncertain, redesign/choose another method rather than release loose
pieces.

## Roadmap (prioritized, not rigid)

1. Current baseline: two successful owner-reported four-tab square
   through-cuts; existing validator, fixture and air-cut tools. See
   [Test 02](docs/results/square_20mm_test02_2026-12-29.md).
2. Establish practical [design guidelines](docs/design_guidelines.md).
   Add original decorative examples (heart, rounded star, flower,
   butterfly, decorative frame and ornament) up to the 75 mm envelope.
   Explicitly review geometry and cutting/retention plans; no example
   is physically validated until actually tested.
3. Progressively machine representative examples: the first [external heart contour](docs/results/heart_75mm_test01_2026-12-30.md) is physically demonstrated; internal openings remain next. The two-tab square test
   can be performed when useful; it is not a prerequisite. Establish
   safe centering and exercise the larger envelope, including the
   height-aware fixture model if its geometry is independently confirmed.
4. Simplify material and tool profile selection and write a concise
   quickstart from observed practice. Add small preparation/inspection
   tools only where they resolve actual friction.
5. Stretch goal: prepare downloaded intricate DXFs, e.g. a Halloween cat
   with open spline pairs, mixed-scale geometry, pointed fur and narrow
   eye features. Inspect original locally, normalize units, reconstruct
   contours, preserve scale, center, identify detail/retention limits,
   and choose a single-tool silhouette or simplified version if needed.
   See [external design policy and case study](designs/external/README.md).
6. Automate stable repetitive steps if beneficial. Calibrate cutter
   compensation, scale and cutting parameters if observed craft results
   justify it; do not change machining settings solely to pass a test.

A change to requirements should be agreed with the owner and recorded
here. No live configuration or machining parameter changes were made
by this document.

### Frame Test 02 milestone (2026-12-31)

Owner-reported complete nested through-cut with one 1.6 mm tool, all eight tabs intact, 75.2 × 75.2 mm exterior and 49.2 × 49.2 mm opening. See [results](docs/results/frame_75mm_test02_2026-12-31.md). The 0.2 mm overcut and improved flatness were tested together; repeatability and general designs remain unproven.

### Frame Test 03 milestone (2026-12-31)

The owner demonstrated the simplified three-command workflow through a second complete nested through-cut of the reference frame, all eight tabs intact, no bottom lip, acceptable backing grooves and 10:43 machining time. See [results](docs/results/frame_75mm_test03_2026-12-31.md). Finished dimensions were not measured; dimensional repeatability and general designs remain unproven. Prioritize more complex original decorative designs with multiple internal contours to identify geometry and retention limits early.
