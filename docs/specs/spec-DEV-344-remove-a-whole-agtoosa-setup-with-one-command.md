# DEV-344: Remove a whole Agtoosa setup with one command

> **Cycle:** DEV-344  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** feature  
> **Type:** story

---

## Interview

No interview was held: Navid answered "yes" on 2026-12-30 to a proposal in the project chat, so this spec has no `Interview: required` line.

### Found without asking

- The proposal: "one command that lists everything onboarding added, removes it when you confirm, and keeps a backup. Onboarding would also ask before it adds hooks that can block."
- Removal existed only in pieces: `agtoosa uninstall --project` (rules blocks), `agtoosa hook uninstall` (Claude Code guard) and `agtoosa guard --uninstall-hooks` (git hooks). Nothing removed the skills, slash commands, `.mcp.json` entry, untouched context files or `.agtoosa/`.
- `agtoosa uninstall --project` leaves a file behind when setup wrote the project's name into its heading, and leaves a `CLAUDE.md` that only imports `AGENTS.md`.
- `onboard`, `setup`, `agent-init` and `autopilot` installed `pre-commit` and `pre-push` without asking.

### Assumptions

These were chosen by Claude, not by Navid, and are easy to change later.

- The command is `agtoosa offboard`, the opposite of `onboard`. `agtoosa uninstall` keeps its meaning.
- The backup goes to `~/.agtoosa/removed/`, outside the project, and is never deleted by Agtoosa.
- Without an answer, blocking hooks are not added. `post-merge` and `post-checkout` only refresh the graph, so they are added without a question.
- An agent under the Claude Code guard may list but not remove, because removal turns that guard off and moves signed approvals.
- Reports and exports that other commands write, such as `agtoosa-out/`, are not part of setup and stay.

## 1. Goal Contract

- Outcome: One command lists everything Agtoosa's setup added to a project, removes it when a person confirms and keeps a backup, and setup asks before it adds git hooks that can block a commit or push.
- Success proof: `python -m pytest tests/test_offboard.py -q` passes: a project that is onboarded and then offboarded has the same files as before.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa offboard` lists every file setup added or edited, by kind, and what it leaves alone and why. In a project without a setup it says so and changes nothing.
- **AC-2**: Nothing is removed without a yes at a terminal or `--yes`. `--dry-run`, `--json` without `--yes`, and a run without a terminal only list.
- **AC-3**: After removal the project's files are as they were before setup. The user's own text, hooks, skills, settings, MCP servers, specs and edited documents stay. Files that cannot be edited safely, and links that lead outside the project, are left and named.
- **AC-4**: Every removed or edited file is first copied to a backup folder outside the project, and the command prints how to put it back. If the backup fails, or the project changed after the list was shown, nothing is removed. An interrupted run can be finished by running it again.
- **AC-5**: The Claude Code guard lets an agent list the setup but not remove it.
- **AC-6**: `onboard`, `setup`, `agent-init` and `autopilot` ask at a terminal before they add `pre-commit` or `pre-push`. Without an answer they do not add them and say how to. `--git-hooks` adds them, `--no-git-hooks` adds none, and hooks already in place are kept. Studio and `scan --adopt` never add them.

## 3. Tasks

- [x] **Task 1**: Do: find, back up and remove the setup, and record which documents setup wrote. Change only: `agtoosa/workflow/offboard.py`, `agtoosa/workflow/intake.py`, `agtoosa/workflow/hook_guard.py`, `tests/test_offboard.py`. Leave alone: files other commands export. Test: a project with and without its own files, old setups, links, failed backups. Done when: `python -m pytest tests/test_offboard.py tests/test_hook_guard.py -q` passes. (AC-1, AC-3, AC-4, AC-5)
- [x] **Task 2**: Do: add the command, its list and its question. Change only: `agtoosa/cli/offboard_cmd.py`, `agtoosa/cli/main.py`, `agtoosa/cli/setup_cmds.py`. Leave alone: what `agtoosa uninstall` removes. Test: no answer, no terminal, `--dry-run`, `--json`. Done when: `python -m pytest tests/test_offboard.py -q` passes. (AC-1, AC-2)
- [x] **Task 3**: Do: ask before adding hooks that can block. Change only: `agtoosa/watcher/hooks.py`, `agtoosa/workflow/onboard.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/graph/server.py`, `agtoosa/graph/web/index.html`, `tests/test_onboard.py`, `tests/test_agent_rules.py`. Leave alone: `agtoosa guard --install-hooks`, which is already an explicit request. Test: yes, no, no terminal, already installed. Done when: `python -m pytest tests/test_offboard.py tests/test_onboard.py tests/test_agent_rules.py -q` passes. (AC-6)
- [x] **Task 4**: Do: document removal and the hooks question. Change only: `README.md`, `docs/power-users.md`, `docs/setup-tools.md`, `docs/architecture-map.md`. Leave alone: translated READMEs. Test: the documented commands exist. Done when: `python -m pytest tests/test_devtools.py -q` passes. (AC-1, AC-6)

## 4. Dependencies

- DEV-343 (shipped): its version question in onboarding is unchanged.

## Approval

- 2026-12-30: approved by Claude (spec d80929bb07d6), recorded by an agent
