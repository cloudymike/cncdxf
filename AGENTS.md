# CNC repository instructions

## Scope
Maintain the owner's original CNC cutout workflow using native Ubuntu tools (LibreCAD, Inkscape, DXF2GCODE, UGS). Keep geometry, configuration, scripts and experimental evidence traceable. Never treat generated CNC code as approved simply because it parses or appears in UGS. Follow [GOALS.md](GOALS.md): decorative crafts, ±0.2 mm applicable dimensions, initial centered 75 mm design envelope on 100 mm stock, one tool where practical, configurable stock/tool and simple predictable workflow before automation.

## Machine and safety constraints
- Stock Genmitsu Cubiko; configured travel X/Y/Z = 152/113/39 mm; spindle mapping 0–10000 RPM. These are controller settings, not measured usable envelopes.
- GRBL firmware reports V44.20250807. Hard limits and homing enabled; soft limits disabled. Do not change firmware or GRBL settings without explicit owner authorization.
- G54, G21, G90, G17, G94, Z zero at stock top, XY zero at stock min X/min Y. Check actual machine coordinates.
- Stock nominal 100 × 100 × 1.5875 mm basswood plywood; current owner-reported sample 1.9 mm (5 of 100). Owner-selected default depth -2.1 mm (0.2 mm overcut) for this backed batch only, subject to backing and preflight; do not assume all pieces match. See [batch record](config/materials/basswood_batch_2026-12-29.md). Current backed setup: 1.9 mm stock + 1.9 mm sacrificial plywood, owner measured total 3.8 ±0.1 mm; fixture screening uses conservative 3.7 mm, not the stock cutting thickness. H1 10.4 mm and XY footprints owner-confirmed unchanged, +12 mm retract owner-confirmed reachable; owner-confirmed two four-tab square air cuts and through-cuts; Test 02 bottom lip absent, backing penetration acceptable to owner but not quantified, dimensional calibration pending; no general path clearance or tab strength certification. Owner-confirmed [Heart Test 01](docs/results/heart_75mm_test01_2026-12-30.md): 75.2 × 69.8 mm, all three nominal 2.02 × 0.5 mm tabs intact and easily removed with a knife, no bottom lip, acceptable fairly even backing grooves; one demonstrated decorative contour, not general certification. See [first trial](docs/results/square_20mm_test01_2026-12-29.md) and [second trial](docs/results/square_20mm_test02_2026-12-29.md). See [backing record](config/materials/backed_square_setup_2026-12-29.md). Do not revert to 5/8 mm. Keep all cutting and low-height approach paths clear of clamps, screws and holder.
- One physical bit per export. No unattended spindle or machine operation; never silently send G-code, jog, home, or change live settings. Require preflight, reviewed toolpaths and supervised air cut before physical cutting.
- Software cutter offsets (not controller G41/G42), no M6, G64 or coolant commands. Negative cutting depths. Review generated code for first Z move, all movements, arc correctness, spindle timing and end behavior.
- Confirm bit plunge capability or plan an appropriate entry; retain all loose parts/waste. Do not assume a tab exists until the exported Z path proves it.

## Editing conventions
- Use mm, mm/min, RPM, explicit signed Z and durable relative links.
- Keep restricted third-party originals and digital derivatives in the ignored `designs/external/local/` directory. Verify redistribution rights before committing any external file; use original synthetic geometry in tests. See [policy](designs/external/README.md).
- Preserve user DXFs and photos; create a new revision for design changes. Do not add reference geometry to cutting layers.
- Label facts as owner-verified, controller-reported, measured, proposed, or physically validated. Record actual tests in tests/calibration_results.csv; no invented results.
- Preserve original postprocessor; derived Cubiko installer must enforce config 9.12 / postprocessor 8.1 and 12 mm retract.
- Keep live installs separate from repository initialization. Do not overwrite user files silently; use previews, backups and explicit authorization.
- Do not commit backups, application state, secrets or unvalidated G-code. Do not automatically commit, tag, push, or publish.
- Run Python offline tests after script edits. Tests must use temporary mock configuration directories, never the live CNC machine.

## Development and review
- Start each new change from current master on a new feature or fix branch; submit a new pull request, never commit directly to master.
- Run the complete offline unit suite before opening the pull request. The required GitHub Actions check is named CNC unit tests; both Python versions must pass.
- Do not merge pull requests automatically; the repository owner reviews and decides when to merge. See [continuous integration](docs/continuous_integration.md).

## Local and cloud collaboration
- Read [development status](docs/development_status.md) and [local development guide](docs/local_development.md) before new work. Confirm the current master, branch and clean worktree; coordinate changes across sessions or use separate worktrees.
- Agent development is offline with respect to CNC hardware: physically disconnect USB or power off the CNC before local agent testing. Never access controller devices (including serial/USB), send commands through UGS, probe/jog/home, or install/modify live DXF2GCODE settings as part of development. Use the existing disposable HOME/XDG profiles and virtual display; no sudo or broad permission escalation. Operator-only physical workflow is unchanged.
- On local Codex use workspace-write plus manual approval, inspect individual requests and do not grant full access. For native integration use the repository's documented temporary profiles; if sandbox limits prevent it, report the blocker or ask the owner to run the documented tests. Do not bypass safeguards.
- Run the full offline suite and applicable native tests before requesting review; report commands, versions, outcomes, known rejected candidates and any unavailable tests. Both existing required CI checks (CNC unit tests and DXF2GCODE integration) must pass before owner merge. Never relax checks to obtain a pass or present static results as machining approval.
- Respect explicit authorization for commits, pushes and PRs, confined to the intended branch. Do not expose credentials, account/session identifiers, user config or generated review NC. Keep handoff evidence in the PR; update development status on meaningful changes, not every session.
