# DEV-268: Align agtoosa next with DEV-225 tributary and approval scope

> **Cycle:** DEV-268  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** medium  
> **Type:** story

---

## 1. Problem Statement

The DEV-225 spec promises tributary routing for `fix`, `test` and `docs`, and says invoking `next` counts as approval at a phase gate. The current `next_router` and `next_cmd` implement none of the tributary routing, and this repo replaced next-as-approval with a signed CLI approval record with the approver defaulting to git `user.name` or the OS user. The spec and the implementation disagree, and the renamed `/ag-*` and `/agi-*` skill docs must use the new naming rather than legacy `/agtoosa-*` slash commands.

## 2. Goal Contract

- Outcome: `agtoosa next` implements the DEV-225 tributary routing and blocked-review behavior, or the DEV-225 spec lists the tributaries as out of scope with a reason, while the docs record the signed approval decision and the `/ag-*` / `/agi-*` names consistently.
- Success proof: tests cover `next dry`, `next pick`, tributary `fix`/`test`/`docs` routing and blocked-review routing against the real queue format; docs and DEV-225 spec agree with the code.

## 3. Acceptance Criteria

- **AC-1**: `agtoosa next fix`, `agtoosa next test` and `agtoosa next docs` route to the documented tributary phase, or the DEV-225 spec scope lists each tributary as out of scope with a reason.
- **AC-2**: A blocked review returns phase `fix` and never returns phase `ship`.
- **AC-3**: `agtoosa next dry` exits 0 and changes no tracked file content.
- **AC-4**: `agtoosa next dry` prints the selected story id and phase for a workspace with three stories at different phases.
- **AC-5**: The current flow documentation and the DEV-225 spec record that signed approval via `agtoosa spec approve` (approver from git `user.name` or the OS user) replaces the legacy next sequential approval contract, while deploy and maintenance remain human-only.
- **AC-6**: The workflow skill docs contain no legacy `/agtoosa-*` slash command names and list the matching `agtoosa next` and `agtoosa track` commands for `/ag-*` and `/agi-*`.
- **AC-7**: `agtoosa next pick` lists backlog candidates with story id, wave and has-spec flag.

## 4. Tasks

- [x] **Task 1.1**: Add tributary argument parsing for `fix`, `test` and `docs` in the CLI parser and `next_cmd`. — _Requirements: AC-1_
- [x] **Task 1.2**: Implement tributary decisions in `next_router` and keep blocked review on `fix`. — _Requirements: AC-1, AC-2_
- [x] **Task 1.3**: Add tests for dry-run no-write, story/phase selection, blocked review and every tributary. — _Requirements: AC-2, AC-3, AC-4_
- [x] **Task 1.4**: Update `docs/simple-flow.md` and the DEV-225 spec with the approval divergence. — _Requirements: AC-5_
- [x] **Task 1.5**: Check the skill docs for legacy `/agtoosa-*` names and replace them with the `/ag-*` and `/agi-*` mapping. — _Requirements: AC-6_
- [x] **Task 1.6**: Add or update `next pick` tests for the wave and has-spec fields. — _Requirements: AC-7_
- [x] **Task 1.7**: Run the next-router, workflow-skill and spec tests. — _Requirements: AC-2, AC-4, AC-7_

## 5. Dependencies

DEV-262 records the legacy command rename map. DEV-267 aligns the Master-Plan queue format the router reads.

## 6. Legacy design notes

Legacy `/agtoosa-next` (AgToosa-legacy `AgToosa_Next.md`) has tributary intents `fix`, `test` and `docs` and a sequential approval contract. In this repo the slash commands are `/ag-*` product skills and `/agi-*` engine-track skills, and spec approval is a signed CLI record written by `agtoosa spec approve` (approver defaults to git `user.name` or the OS user), so the approval difference is a deliberate decision that the docs must state, while the tributary routing remains part of the DEV-225 scope unless the spec explicitly waives it.

## Approval

- 2026-12-18: approved by Navid (spec 3036d6a42930)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -m pytest tests/test_next_router.py -q` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -m pytest tests/test_next_router.py -q` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -m pytest tests/test_next_router.py -q` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -c "from pathlib import Path; f=Path(\"docs/simple-flow.md\").read_text(); s=next(Path(\"docs/specs\").glob(\"spec-DEV-225-*.md\")).read_text(); assert \"sequential approval contract\" in f and \"signed approval\" in f and \"human-only\" in f or \"stay with a person\" in f; assert \"sequential approval contract\" in s and \"agtoosa spec approve\" in s and \"human-only\" in s"` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -c "from pathlib import Path; from agtoosa.workflow import workflow_skills as ws; bodies={w.name:w.body for w in ws.WORKFLOWS}; assert \"/agtoosa-\" not in \"\".join(bodies.values()); assert \"agtoosa next\" in bodies[\"ag\"] and \"agtoosa track\" in bodies[\"ag\"] and \"agtoosa next\" in bodies[\"agi\"] and \"agtoosa track\" in bodies[\"agi\"]; files=[p for d in (\".opencode/skills\",\".agents/skills\",\".claude/skills\") for p in Path(d).glob(\"*/SKILL.md\") if p.parent.name.startswith((\"ag-\",\"agi\")) or p.parent.name in (\"ag\",\"agi\")]; assert files and not any(\"/agtoosa-\" in p.read_text() for p in files)"` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_next_router.py -q` passed (exit 0)
- 2026-12-18 Task 1.7: `.venv/bin/python -m pytest tests/test_next_router.py tests/test_workflow_skills.py tests/test_spec_authoring.py tests/test_spec_format.py -q` passed (exit 0)
