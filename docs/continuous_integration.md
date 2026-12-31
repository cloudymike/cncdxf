# Continuous integration and master protection

The [CNC CI workflow](../.github/workflows/ci.yml) runs the full offline
Python unittest suite on every pull request targeting master and every push
to master, with no path filters. The stable check name is **CNC unit tests**
(workflow: CNC CI). Both Python 3.12 and 3.14 must pass in the same job;
3.14 matches Ubuntu 26.04's Python generation. The GitHub-hosted Ubuntu
26.04 runner matches the CNC computer's OS release, but not its installed
packages, hardware or live configuration. For the unit-test job, no extra
Python dependencies, Linux GUI, machine access or live settings are needed.
Actions are pinned to commit SHAs, with a read-only repository token and
checkout credentials not persisted.

Run locally from the repository root:

```sh
python3 -m unittest discover -s tests -v
```

## Enable merge protection (repository owner)

The workflow does not itself stop merges. After the workflow has run
successfully on GitHub, go to Settings → Branches → Add classic branch
protection rule (or edit the existing rule). Set branch name pattern
to `master`, then:

- Require a pull request before merging. For a solo-maintainer workflow,
  leave mandatory approvals disabled (or set required approvals to zero).
- Require status checks to pass before merging. Select **CNC unit tests**
  from GitHub Actions (the UI may show the workflow name alongside it).
- Require branches to be up to date before merging.
- Enable “Do not allow bypassing the above settings” so administrators must
  also use the pull request and pass CI.
- Leave force pushes and deletions disabled, then save the rule.

If the check is not yet listed, first confirm a successful run on the CI
pull request. GitHub requires a successful check in the past seven days
before it can be selected. Do not require a check that has never run.
If GitHub Actions is disabled, enable it in Settings → Actions → General.

See [GitHub's branch protection guide](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule).
After saving, confirm the next pull request reports the required check and
cannot merge while it is pending or failing. Do not rename the job without
coordinating the required check setting.

All further edits must be submitted in a new branch and pull request.
Only the owner decides when to merge. Passing CI checks software behavior,
not actual machining safety; preflight, fixture checks, and supervised
physical calibration remain mandatory.

## Native CAM integration job

In addition to the unchanged Python job, **DXF2GCODE integration** runs
actual batch exports with apt-installed `dxf2gcode xvfb xauth` on Ubuntu
26.04. See [batch DXF2GCODE](batch_dxf2gcode.md) for local reproduction,
test coverage and limitations. It uses temporary profiles, never live
settings or machine access. After the native job succeeds, the owner can
add **DXF2GCODE integration** as an additional required check in the
existing branch protection rule; retain **CNC unit tests**.
