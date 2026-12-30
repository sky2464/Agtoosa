# DEV-349: Five everyday slash commands and docs that match the code

> **Cycle:** DEV-349  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- This repository installs 18 slash commands, copied into three skill folders and five command folders. Another project gets 12: seven `/ag-*` and five `/agtoosa-*`.
- `/agi-*` repeats `/ag-*` with engine rules. `agtoosa track` already prints those rules, and `/ag-next`, `/ag-plan`, `/ag-build`, `/ag-status` and `/ag-handoff` run it first. `/ag-ship` does not.
- `/agtoosa-spec` covers reading a story and checking it can ship, which `/ag-status` and `/ag-ship` also do.
- `/ag-sync` is already opt-in through `OPTIONAL_WORKFLOWS`: it is refreshed only where it is installed.
- `_remove_internal` already deletes copies that carry Agtoosa's marker and leaves files a person wrote.
- `README.md` says slash commands work only in Claude Code and OpenCode, but setup also writes them for Cursor, Copilot, Windsurf and Gemini.
- `README.md` lists `/Next` as an alias, but no file with that name is installed. The aliases work only as words in a request, through `agtoosa skill route`.
- `docs/simple-flow.md` says `/ag` runs `agtoosa track`; its text does not, and `tests/test_simple_surface.py` limits `/ag` to six terminal commands.
- `docs/how-it-works.md` says people stay in charge of merging; `/ag-ship` merges on green CI without asking (DEV-293).
- `docs/power-users.md` names four MCP tools; the server lists eight by default.
- `docs/Master-Plan.md` says version 1.0.0, `docs/Capability-Matrix.md` says 0.9.11 and the package is 0.0.6. `docs/Master-Architecture.md` says "Agtoosa2" and Python 3.14+; the package needs 3.11+.

### Asked and answered

- **Q1**: Which commands stay, which become opt-in and which go? The proposal was five everyday, six opt-in and seven removed, with the doc fixes included. — **Answer:** yes
- **Q2**: Any change to that split? — **Answer:** Also /ag-next
- **Q3**: That was read as keeping `/ag-next`, which does nearly the same as `/ag` with no request. What does `/ag` do, and is a separate command needed? — **Answer:** so it can be /ag next ?
- **Q4**: Update the story to use `/ag next` and remove `/ag-next`? — **Answer:** good - do it

### Assumptions

- The final split is five everyday, six opt-in and seven removed. `/ag next` replaces `/ag-next`.
- `/ag plan`, `/ag build`, `/ag ship` and `/ag status` are not added: those four stay separate commands.
- Only the single word `next` after `/ag` means the next step. `/ag next to the cart, add a button` is a request.
- Opt-in commands a project already has stay and are refreshed, as `/ag-sync` is today. One command removes them.
- This repository drops to the five everyday commands plus `/ag-sync`, which was turned on here on purpose.
- `/ag-ship` keeps merging on green CI. The guide changes, not the behaviour.
- Terminal commands and their aliases do not change in this story.
- A request that matches no route now goes to `/ag` instead of `/agtoosa-explore`, which a new project no longer has.

## 1. Goal Contract

- Outcome: People see five everyday slash commands, add the advanced ones only when they ask, and the guides describe the product as it is.
- Success proof: `python -m pytest tests/test_command_surface.py tests/test_docs_truth.py -q` passes, and a freshly onboarded project has exactly five slash commands.

## 2. Acceptance Criteria

- **AC-1**: Setting up a new project installs exactly `/ag`, `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-status` for every supported AI tool.
- **AC-2**: `agtoosa skill install --workflows --advanced` adds `/ag-handoff`, `/ag-sync`, `/agtoosa-explore`, `/agtoosa-review`, `/agtoosa-refactor` and `/agtoosa-architecture`. `agtoosa skill remove --advanced` removes them. Installing again without the option refreshes the ones present and adds none.
- **AC-3**: `/ag-next`, `/agtoosa-spec` and the five `/agi-*` commands are no longer offered. Running setup again deletes their old copies in every tool folder only when the file carries Agtoosa's marker; a file a person wrote stays.
- **AC-4**: In the Agtoosa repository, a request that names engine work gets the engine rules in `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-status`, including the evaluator, the open EPIC-002 work and the `docs/knowledge-coverage.md` update that `/agi-*` asked for.
- **AC-5**: `agtoosa skill route` never returns a removed command. When it picks an opt-in command that is not installed, it prints the command that installs it. `/Next`, `Naxt`, `ag-Next` and `Agtoosa Next` route to `/ag`.
- **AC-6**: The command tables in `README.md` and `docs/simple-flow.md` match the command definitions, and a test fails when they differ.
- **AC-7**: `README.md`, `docs/how-it-works.md`, `docs/power-users.md` and `docs/setup-tools.md` agree with the code on which AI tools get slash commands, what the aliases are, that `/ag-ship` merges on green CI, and the eight default MCP tools.
- **AC-8**: `docs/Master-Plan.md`, `docs/Capability-Matrix.md` and `docs/Master-Architecture.md` state no current version that differs from the package, use the name Agtoosa and say Python 3.11+. Delivered milestone sections move to `docs/archive/Master-Plan-Archive.md` with no story row lost.
- **AC-9**: `/ag next` and `/ag` with no request do the same: review the plan with `agtoosa status plan`, name the one next step from `agtoosa next dry`, and hand it to `/ag-plan`, `/ag-build` or `/ag-ship`. With nothing open they offer the code the graph suggests. `/ag` followed by any other text is a request. The installed `/ag` file for each AI tool passes on the words typed after it.

## 3. Tasks

- [x] **Task 1**: Do: move the plan review and hand-off from `/ag-next` into `/ag`, define `/ag next`, and pass typed words to the command in each tool's own format. The next task removes `/ag-next`. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/workflow/plan_overview.py`, `tests/test_command_surface.py`, `tests/test_ag_next_skill.py`. Leave alone: the six-command limit on `/ag` and its interview. Test: no words, `next`, a request that starts with "next", and the rendered file for each tool. Done when: `python -m pytest tests/test_command_surface.py tests/test_simple_surface.py -q` passes. (AC-9)
- [x] **Task 2**: Do: split the definitions into everyday and opt-in, drop the seven removed commands and delete their marked copies on setup. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_command_surface.py`, `tests/test_workflow_skills.py`, `tests/test_existing_project.py`, `tests/test_issue_sync.py`, `tests/test_agi_status_skill.py`, `tests/test_ag_next_skill.py`, `tests/test_slash_commands.py`, `tests/test_optional_signature.py`. Leave alone: files without Agtoosa's marker. Test: new project, old project with all 18, a file the person wrote. Done when: `python -m pytest tests/test_command_surface.py tests/test_workflow_skills.py tests/test_existing_project.py tests/test_issue_sync.py tests/test_optional_signature.py -q` passes. (AC-1, AC-3)
- [x] **Task 3**: Do: add `--advanced` to `skill install` and add `skill remove --advanced`. Change only: `agtoosa/cli/main.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/workflow/workflow_skills.py`, `tests/test_command_surface.py`. Leave alone: `agtoosa tracker enable`, which still adds only `/ag-sync`. Test: add, refresh, remove, a file the person wrote. Done when: `python -m pytest tests/test_command_surface.py -q` passes. (AC-2)
- [x] **Task 4**: Do: move what only `/agi-*` said into the engine rules, and make `/ag-ship` read them. Change only: `agtoosa/workflow/dogfood.py`, `agtoosa/cli/flow_cmds.py`, `agtoosa/workflow/workflow_skills.py`, `tests/test_dogfood.py`, `tests/test_command_surface.py`. Leave alone: the six-command limit on `/ag`. Test: engine and product requests, and a project that is not Agtoosa. Done when: `python -m pytest tests/test_dogfood.py tests/test_command_surface.py tests/test_simple_surface.py -q` passes. (AC-4)
- [x] **Task 5**: Do: route around removed commands and say how to install an opt-in one. Change only: `agtoosa/workflow/skill_router.py`, `agtoosa/cli/hygiene_cmds.py`, `docs/spec-gates.md`, `tests/test_skill_router.py`, `tests/test_ag_next_skill.py`. Leave alone: routes a project sets in `.agtoosa/skills.yml`. Test: each alias goes to `/ag`, "write a spec", an opt-in command that is not installed. Done when: `python -m pytest tests/test_skill_router.py tests/test_ag_next_skill.py -q` passes. (AC-5)
- [x] **Task 6**: Do: correct the user guides and test their command tables against the definitions. Change only: `README.md`, `docs/simple-flow.md`, `docs/how-it-works.md`, `docs/power-users.md`, `docs/setup-tools.md`, `tests/test_docs_truth.py`. Leave alone: translated READMEs, which name only `/ag`. Test: a changed table row fails. Done when: `python -m pytest tests/test_docs_truth.py tests/test_docs_links.py -q` passes. (AC-6, AC-7)
- [x] **Task 7**: Do: correct version, name and Python claims, and archive delivered milestones. Change only: `docs/Master-Plan.md`, `docs/archive/Master-Plan-Archive.md`, `docs/Capability-Matrix.md`, `docs/Master-Architecture.md`, `tests/test_docs_truth.py`, `tests/test_master_plan_reference.py`. Leave alone: the queue, the Delivered table and the legacy mapping. Test: story ids before and after the move are the same. Done when: `python -m pytest tests/test_docs_truth.py tests/test_master_plan_reference.py -q` and `agtoosa status plan` pass. (AC-8)

- [x] **Task 8**: Do: run setup in this repository so its checked-in commands match. Change only: `.agents/skills/`, `.claude/skills/`, `.opencode/skills/`, `.opencode/commands/`, `.cursor/commands/`, `.github/prompts/`, `.windsurf/workflows/`, `.gemini/commands/`, `CHANGELOG.md`. Leave alone: rules blocks in `AGENTS.md` and `CLAUDE.md` (TASK-001). Test: the installed files match the definitions. Done when: the whole suite and `agtoosa review --strict` pass. (AC-1, AC-3)

## 4. Dependencies

- Pull requests #292 to #300 edit some of the same command, README and plan files. Whichever merges second is updated to match. Navid asked on 2026-12-30 to build this without waiting for them.
- `main` must be green first; its Windows tests fail as of 2026-12-30 (DEV-325).

## Approval

- 2026-12-30: approved by Navid (spec ef1ec1c4acf1), recorded by an agent
- 2026-12-30: approved by Navid (spec f019d4ffd01e), recorded by an agent
- 2026-12-30: approved by Navid (spec 5d0d0fdb3be2), recorded by an agent
- 2026-12-30: approved by Navid (spec abffa34b9d35), recorded by an agent

## Amendments

- 2026-12-30: /ag next replaces /ag-next; five everyday commands (after approval; needs re-approval)
- 2026-12-30: /ag next task goes first (after approval; needs re-approval)
- 2026-12-30: file lists match the build; unmatched requests route to /ag (after approval; needs re-approval)

## Evidence

- 2026-12-30 Task 1: `python -m pytest -q tests/test_command_surface.py tests/test_simple_surface.py tests/test_ag_next_skill.py` passed (exit 0)
- 2026-12-30 Task 2: `python -m pytest -q tests/test_command_surface.py tests/test_workflow_skills.py tests/test_existing_project.py tests/test_issue_sync.py tests/test_optional_signature.py` passed (exit 0)
- 2026-12-30 Task 3: `python -m pytest -q tests/test_command_surface.py` passed (exit 0)
- 2026-12-30 Task 4: `python -m pytest -q tests/test_dogfood.py tests/test_command_surface.py tests/test_simple_surface.py` passed (exit 0)
- 2026-12-30 Task 5: `python -m pytest -q tests/test_skill_router.py tests/test_ag_next_skill.py` passed (exit 0)
- 2026-12-30 Task 6: `python -m pytest -q tests/test_docs_truth.py tests/test_docs_links.py` passed (exit 0)
- 2026-12-30 Task 7: `python -m pytest -q tests/test_docs_truth.py tests/test_master_plan_reference.py` passed (exit 0)
- 2026-12-30 Task 8: `python -m pytest -q -n auto --dist loadfile` passed (exit 0)
