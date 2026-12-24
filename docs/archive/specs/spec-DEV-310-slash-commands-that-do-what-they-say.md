# DEV-310: Slash commands do what they say, using the project graph

> **Cycle:** DEV-310  
> **Status:** ✅ Shipped  
> **Type:** story

---

## 1. Goal Contract

- Outcome: `/ag-status` opens with the Master-Plan itself, `/ag-next` always names a real next step, every other slash command only gives steps that work, and all of them can use the graph because each story is linked to its code and tests.
- Success proof: the tests listed under Evidence pass, `agtoosa plan check` exits 0 in this repository, and `agtoosa query project "which code and tests support DEV-305?"` lists files.

## Problem

Every command was run on main at `697ed8d`:

- `/ag-status` never showed the plan, only a score. `/ag-next` said "No open stories" while two stories were still in the queue.
- `agtoosa plan check` and the weekday Project Manager job failed on dependency loops that are not real: "gates DEV-033" and "Feeds DEV-226" were read as dependencies.
- The graph held 179 stories and 867 criteria, and none was linked to any code or test, so no command could answer "what does this story touch?".
- `/ag-plan`, `/agtoosa-architecture` and `/ag-build` named steps that error or check nothing (`agtoosa task "<what>"`, `agtoosa c4`, `agtoosa graph drift`, and a review run after the commit that empties the diff it reads).
- Skill descriptions that contain `: ` were not valid YAML, so a strict reader rejects the file.
- `agtoosa audit` flagged 3,678 "god nodes", tests and import lines included.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa graph build` links each story to the code files its Tasks, Evidence, Files or Work packages name, and each test file to the criteria it cites. The links are rebuilt on every build, go only to things that exist, and never make a spec own code for the drift gate.
- **AC-2**: `agtoosa status plan` opens with the Master-Plan: one row per wave and per open epic with its state, then each open story with its task count, linked code files, linked tests and criteria no test cites. `--json` returns the same under `overview`. With no graph it still shows the plan and says how to build one.
- **AC-3**: Plan health also reports dependency loops and headings that still say planned or active when nothing under them is open.
- **AC-4**: `agtoosa next` names a queued story whose spec already says done, with `agtoosa ship <DEV-id> --readiness` as the step, instead of saying nothing is open. When nothing is open, `next dry` suggests up to three most-used code units that no test reaches. Every answer names the slash command that takes the step.
- **AC-5**: Plan sync counts only real dependencies: text saying a story feeds, gates, is used by, is independent of or does not require another is not one. Loops among finished stories do not stop `plan check`, `schedule` or the digest; a loop among open stories still does. Statuses written under a `## Status` heading are read.
- **AC-6**: `agtoosa plan sync --dry-run` writes nothing.
- **AC-7**: Every `agtoosa` command named in a slash command is accepted by the real command line, checked by a test, and every generated skill file has valid frontmatter.
- **AC-8**: `/ag-status`, `/ag-next`, `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-handoff` each use the graph for their own step, and the architecture review runs before the task is committed.
- **AC-9**: `agtoosa audit` flags only this project's own code outside tests, and on a large graph only its most connected one percent.

## Decisions

- **Links are not ownership.** The drift gate still reads the spec text; the new graph links are ignored there, so this story cannot loosen the gate.
- **Closing out uses the existing ship step.** A queued story with a done spec goes to `/ag-ship`, which already lists what blocks it. Nothing is moved out of the queue automatically.
- **Not in scope:** DEV-272 and DEV-275 stay queued until they have proof or a person decides otherwise.

## 3. Tasks

- [x] **Task 1.1**: Link stories to code and tests in `agtoosa/parser/project_records.py`, `agtoosa/graph/project_graph.py`, `agtoosa/graph/store.py` and `agtoosa/parser/__init__.py`, and keep them out of ownership in `agtoosa/review/intelligence.py` (AC-1)
- [x] **Task 1.2**: Build the plan overview in `agtoosa/workflow/plan_overview.py`, and show it from `agtoosa/cli/platform_cmds.py` and `agtoosa/cli/help_cmd.py` (AC-2)
- [x] **Task 1.3**: Add the two plan health checks in `agtoosa/workflow/plan_health.py` (AC-3)
- [x] **Task 1.4**: Name the real next step in `agtoosa/workflow/next_router.py` and `agtoosa/cli/next_cmd.py` (AC-4)
- [x] **Task 1.5**: Read dependencies and statuses correctly in `agtoosa/workflow/plan_sync.py`, `agtoosa/workflow/planning.py` and `agtoosa/cli/plan_cmds.py` (AC-5, AC-6)
- [x] **Task 1.6**: Correct the slash commands in `agtoosa/workflow/workflow_skills.py` and regenerate the installed copies (AC-7, AC-8)
- [x] **Task 1.7**: Limit the audit in `agtoosa/review/socratic_audit.py` (AC-9)
- [x] **Task 1.8**: Correct the outdated Master-Plan text and update the docs

## 4. Dependencies

- DEV-278, DEV-305.

## 5. Evidence

- `tests/test_slash_commands.py` covers AC-1 to AC-9.

## Approval

- 2026-12-24: approved by Navid on a decision card in chat ("Approve and merge"). No signed record from `agtoosa spec approve` exists yet; `agtoosa ship` needs one.
- 2026-12-24: Navid chose on a second decision card to mark this spec Done without that signed record.
- 2026-12-24: approved by Navid (spec 383a4b1c2d19)
