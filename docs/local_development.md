# Local Codex development quick reference

Use local Codex for native CAM debugging and iterative software tests; use the
browser conversation for project planning and independent review. GitHub master,
not the history of either chat, is the shared baseline. See
[AGENTS.md](../AGENTS.md), [development status](development_status.md) and
[project goals](../GOALS.md). This is optional developer tooling, not another
required step in the machining workflow.

## 1. Set up once (Ubuntu)

The owner already has the native dependencies. On a new computer, follow
[software setup](software_setup.md) and [native batch setup](batch_dxf2gcode.md).
Install Codex as your normal user using the official
[CLI guide](https://learn.chatgpt.com/docs/cli):

```sh
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

This is a persistent user-level installation. If the command is not found,
check `~/.local/bin/codex --version`. If that works, add the following once to
`~/.bashrc` (Bash), then reload it with `source ~/.bashrc`:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

Open a fresh terminal and confirm `codex --version`. Sign in with ChatGPT as
the normal user on first launch if requested. Do not use sudo with Codex or
install multiple copies to fix a PATH issue. Local command execution still
uses OpenAI-hosted inference and the applicable account allowance; it is
not an offline model.

## 2. Start and work on a single task

Physically disconnect the CNC USB connection or power the machine off before
agent development/testing. Do not give the development agent access to the
controller or live CAM configuration. Keep UGS and machine operation manual.

```sh
cd ~/cncdxf
git status --short --branch
git log -1 --oneline
codex --no-daemon --sandbox workspace-write --ask-for-approval on-request
```

Start from a clean, up-to-date master when beginning a new task (if not clean,
stop and review; never discard another session's changes). Pull with
`git pull --ff-only` on master when the owner has merged the previous PR.
Create a new branch for each authorized change. The owner may create it
manually or authorize the agent to do so.

The foreground `--no-daemon` launch worked on this computer with CLI 0.180.0
after an initial interactive session appeared idle. It is a workaround, not
a diagnosed server fault. In Codex use `/status` to confirm directory,
AGENTS.md, account/usage and permissions; use `/permissions` to select
**Ask for approval** if it shows **Approve for me** or full access.
Inspect individual requests before granting them. Do not approve general
shell, sudo, unrestricted device or out-of-workspace permissions. If native
CAM needs an exception for an isolated virtual display, inspect the exact
command, destination, disposable HOME/XDG setup and hardware isolation first;
prefer to run the documented native tests manually if uncertain.
A sandbox is not a hardware interlock.

Give Codex the specific task, scope, acceptance criteria and permission for
branch/PR operations. Keep related work in one session. Use `/` for available
commands; `/model` to choose reasoning appropriate to difficulty,
`/status` for usage, `/review` to review changes, and `/help` for help.
In a regular terminal, `codex resume --last` resumes the latest saved project
session; do not resume an unrelated task. Review the current branch first.

## 3. Reproduce CI locally, offline

From repository root (no live CNC or configuration installs):

```sh
python3 --version
dpkg-query -W dxf2gcode xvfb xauth
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s tests/integration -v
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 tests/integration/run_compensation_experiment.py
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 tests/integration/run_nested_contour_experiment.py
git status --short
```

Use the system Python for native apt-installed PyQt/CAM dependencies.
Use the repo's isolated batch wrapper, not the interactive GUI alias or
live installer. See [batch](batch_dxf2gcode.md) and
[CI](continuous_integration.md); the [workflow](../.github/workflows/ci.yml)
is authoritative. CI runs the offline suite on Python 3.12 and 3.14,
and the native suite plus both experiment scripts on Ubuntu 26.04.
Python 3.12 is not required on the owner's local machine. Do not claim
a test ran if a dependency/permission prevented it; report exact failures
and retain fail-closed behavior. A known, asserted experimental rejection
can be a successful regression, not evidence that a toolpath is acceptable.

## 4. Review and hand off

- Before any changes, read AGENTS.md and development_status.md, inspect Git
  status and confirm intended base/branch. Never edit the same checkout
  concurrently; use separate worktrees or coordinate separate sessions.
- Before opening a PR, run the complete offline suite and applicable native
  tests; review the diff and run `git diff --check`. Check for secrets,
  personal session/account identifiers, backups, private CAM/sender state
  and generated NC/review artifacts; never publish them.
- Commit/push only the intended branch and open a PR when explicitly
  authorized. Do not commit directly to master, merge, force-push or change
  branch protection. Owner reviews and merges after both required CI checks
  (**CNC unit tests**, **DXF2GCODE integration**) pass.
- Handoff through the PR: include base/head, changed files, exact test
  commands and outcomes (including rejections or skipped tests), limitations,
  any deviation from the request and the next bounded step. Update
  development_status.md when priorities or demonstrated capabilities change;
  don't duplicate detailed trial records. Keep owner physical observations
  distinct from simulated or static results.
- After owner merge, pull master before starting the next change.
  Never load experimental NC in UGS based on software results; all physical
  setup, fresh snapshots, preflight and supervised air/cut checks remain
  owner-controlled under the existing workflow.

## 5. Troubleshoot a silent session

A reconnect message with no active turn does not by itself establish an
installation or login problem. First test model communication:

```sh
codex exec --sandbox read-only "Reply with exactly: Hello from Codex. Do not run any commands."
```

If interactive execution appears idle, try the foreground launch above.
For terminal display issues, add `--no-alt-screen`. Do not delete session
files, disable sandboxing, or reset authentication as the first step.
If a test cannot run, capture the exact error (redact secrets/session IDs)
and report it. The owner observed a successful non-interactive greeting and
interactive reply in foreground mode; the original cause remains unknown.

Official references: [CLI](https://learn.chatgpt.com/docs/cli),
[command reference](https://learn.chatgpt.com/docs/cli/reference),
[sandboxing](https://learn.chatgpt.com/docs/sandboxing?surface=cli).
