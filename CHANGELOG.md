# Change log

## Unreleased — first decorative heart trial
- Record owner-confirmed actual tabbed CAM export, full static checks, air cut (4:12) and machining (4:13); three tabs intact, easy knife removal, no bottom lip, minor fuzz and fairly even acceptable backing grooves.
- Record 75.2 × 69.8 mm reported measurements, within ±0.2 mm target (width at limit); no NC hash or repeatability claim. Add two machine snapshots and three metadata-stripped photographic evidence copies.
- Document manual finishing and update demonstrated baseline without changing live settings, CAM, fixture or GRBL configuration.

## Unreleased — project goals and external design policy
- Agree decorative crafts, occasional designs, ±0.2 mm accuracy, 75 mm centered envelope target, flexible material/tool selection and predictable workflow before automation.
- Establish experimental design guidelines and local-only third-party design policy; document downloaded DXF stretch case without distributing geometry.
- No live or machining settings changed.

## Unreleased — second physical calibration
- Record successful owner-reported Test 02 air cut and four-tab through-cut; no bottom lip, all four sides 20.2 mm and both diagonals 28.3 mm.
- Record nonzero G92 before final manual recalibration, valid pre-/post-air snapshots, static validation and unchanged machining settings.
- Owner judges backing grooves acceptable; penetration depth unmeasured. Diagonal/side discrepancy and apparent cutter diameter are hypotheses to investigate, not changes to CAM or GRBL.
- Append six pending observations under one physical test ID; actual NC hash not supplied. Next experiment: independently reviewed two-tab design.

## Unreleased — first physical calibration
- Record owner-confirmed software-commanded-off air cut and four-tab through-cut, including photographic review copies.
- Record initial overall width 20.25 mm and top width 20.10 mm with bottom lip; dimensional accuracy remains pending and cause unproven.
- Faint backing scratches confirmed, actual depth not measured; no profile or firmware changes.

## Unreleased — offline air-cut and travel screen
- Generate separate elevated spindle-off copies after original and derived static validation; refuse overwrite.
- Add optional machine-coordinate travel screening using explicitly supplied XYZ bounds and a session snapshot, including the start and swept arcs. Nominal bounds remain unverified.
- Document the owner-reported paper setup and GRBL snapshot; no physical air cut or machining result recorded.

## Unreleased — material batch update
- Owner measured five boards from a new 100-board batch; all reported 1.9 mm. Recorded sample data separately from physical calibration results.
- Proposed final Z -2.0 mm (0.1 mm overcut into suitable backing); retain +12 mm retract and default feeds/stepdown.
- Shared configurable stock-depth calculation and CLI options for installer/validator; preserve historical owner-captured configuration and add a labeled proposed reference.
- No live installation or physical machining performed.

## Unreleased — repository baseline preparation
- Prepared repository documentation, owner-reported GRBL snapshots, calibration log and preflight checklist.
- Revised configuration installer to set retract to +12 mm and derive project paths from repository location; defaults to preview.
- Imported original user photographs and current saved calibration DXF.
- No physical machining tests performed.

## 2026-12-28 — proposed v0.1.0
- Ubuntu migrated from 24.04 to 26.04.1 LTS (resolute); DXF2GCODE from 20191025-2 to 20240509-2build1, Inkscape to 1.4.3-0ubuntu2; LibreCAD unchanged.
- Clean DXF2GCODE configuration regenerated (9.12 / 8.1); old configuration caused startup failure.
- Added Cubiko GRBL postprocessor, ten-diameter tool table and prospective basswood defaults.
- Owner verified export option, original LinuxCNC option, parameter persistence, X11 alias and exit status 0.
- Corrected clamp view by -90 degrees; confirmed maximum installed clamp height H1 = 10.4 mm from spoilboard (supersedes 7 mm and earlier calculated estimates).
- Owner confirmed active config axis3_retract = 12.0. Physical Z clearance remains pending.

## Planned milestones
- v0.2.0: physical setup and workholding verified.
- v0.3.0: CAM / GRBL export reviewed and validated.
- v0.4.0: supervised air cut successful.
- v0.5.0: first successful plywood calibration.
- v1.0.0: documented repeatable cutting workflow with measured results.
