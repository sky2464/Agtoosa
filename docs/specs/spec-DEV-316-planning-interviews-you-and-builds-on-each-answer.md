# DEV-316: Planning interviews you and builds on each answer

> **Cycle:** DEV-316  
> **Status:** Build-ready  
> **Type:** story

---

## Interview

### Found without asking

- Legacy source: AgToosa-legacy at commit `3f0ea7a`, the Smart Interview Protocol and the Plan-Mode Spec Interview Contract.
- DEV-227 has the interview in its title and scope but in none of its criteria, so it was closed without one.
- A builder receives only the task's line and the criteria it names, not the rest of the spec.

### Asked and answered

- **Q1**: Should /ag-plan interview you before every full spec? — **Answer:** Yes, every full spec.
- **Correction from the person**: the legacy interview was smart, and each question was built on top of the last answers.
- **Q2**: Should project setup and small tasks get the smart interview too? — **Answer:** Yes, all three.
- **Q3**: Should a small task always get at least one question? — **Answer:** Only if unclear. Even when it is clear, do the prompt engineering, and retune all specs so tasks cause no confusion.
- **Q4**: Should a clear small task wait for your OK after it is rewritten? — **Answer:** Show it and go.

- **Q5**: Should a full spec wait for your yes in chat before building starts? — **Answer:** Show it and go.
- The person confirmed this spec in chat on 2026-12-24.

### Assumptions accepted

The person was shown these and confirmed the spec.

- Approval is refused, not just warned about, when a new full spec has no interview record. The person was told and did not object.
- The legacy limits stay: 2 to 8 questions for a full spec, up to 3 for a small task, 12 or 2 for setup.
- Specs written before this story are not affected.

## 1. Goal Contract

- Outcome: Before anything is planned, the assistant researches first and then interviews the person, with each question built on the last answer, and turns every request into a precise work order.
- Success proof: `tests/test_workflow_skills.py` and `tests/test_spec_gates.py` pass, and Navid runs `/ag-plan` once in a new session and confirms that the second question follows from the first answer.

## 2. Acceptance Criteria

- **AC-1**: The planning instructions in `ag-plan`, `ag` and `agi-plan` contain one shared interview text, and none of them says to ask at most two questions.
- **AC-2**: The interview text says to read the code, plan and specs first, state anything it is at least 80% sure of as a finding, ask one question at a time, and stop the turn until the person answers.
- **AC-3**: The interview text says each question must follow from the last answer and name what in that answer led to it, that a fixed list of questions must not be used, and that an answer in the person's own words can open new questions.
- **AC-4**: The interview text contains these limits: a full spec asks at least 2 and normally up to 8 questions, then offers to continue or to accept written assumptions; a small task asks 0 to 3; setup asks up to 12 for an existing project and 2 for an empty one.
- **AC-5**: The interview text says no spec, plan row or task is written before the interview ends, and that a detailed request does not replace the interview of a full spec.
- **AC-6**: The interview text says every request is rewritten as a work order with six parts: do, change only, leave alone, test, done when, and criteria. A clear small task shows its work order and is added in the same turn. A full spec is shown, marked ready with `agtoosa spec approve`, and does not wait for a signature or a reply.
- **AC-7**: `agtoosa spec new` writes the header line `> **Interview:** required` and an `## Interview` section with three parts: found without asking, asked and answered, and assumptions.
- **AC-8**: `agtoosa spec approve` refuses a spec with that header line until it records at least 2 answered questions, or the person's own words accepting the assumptions. The message says which is missing.
- **AC-9**: Specs without that header line, and specs made with `agtoosa spec quick`, are approved by the same rules as before.
- **AC-10**: When a person runs `agtoosa spec new` in a terminal, the goal and proof they type are recorded as the first two answered questions.

## Decisions

- **One text, three skills.** The rule was lost because it lived in a title and a sentence in a document. One shared text with tests on its wording cannot drift apart between skills.
- **What the check proves.** Approval can prove that answers were recorded. It cannot prove that the questions were good, or that each one followed from the last. That is why the success proof includes one real run by a person.
- **Not in scope:** switching the editor into its plan mode, user stories, test plan files and the other legacy sections that were dropped.

## 3. Tasks

- [x] **Task 1.1**: Write the shared interview text. **Do:** add one constant that holds the interview text described in AC-2 to AC-6, in at most 45 lines, and place it in the bodies of `ag-plan`, `ag` and `agi-plan`. Remove both sentences that allow at most two questions. In `ag-plan`, run the interview before `agtoosa init`, `agtoosa task add` and `agtoosa spec new`, and pass the setup answers with the existing `--users`, `--proof`, `--workflow` and `--epic` options. **Change only:** `agtoosa/workflow/workflow_skills.py`, `tests/test_workflow_skills.py`. **Leave alone:** skill names, descriptions and their size limit, and the clarify, checklist, analyze, approve and verify order. **Test:** for each of the three skills, check every rule and every number in AC-2 to AC-6, and that the two-question sentence is gone. **Done when:** `python -m pytest tests/test_workflow_skills.py tests/test_slash_commands.py tests/test_spec_context.py -q` passes. (AC-1, AC-2, AC-3, AC-4, AC-5, AC-6)
- [x] **Task 1.2**: Give new specs an interview section. **Do:** in `create()`, for specs that are not quick, add the header line and the `## Interview` section from AC-7, before the Goal Contract. Add an optional `interview` argument, a list of question and answer pairs, and write them as `- **Q1**: question — **Answer:** answer`. In `_author()`, pass the goal and proof a person typed as those pairs. **Change only:** `agtoosa/workflow/spec_authoring.py`, `agtoosa/cli/spec_cmd.py`, `tests/test_spec_authoring.py`. **Leave alone:** the other sections, the plan row and the story id rules. Do not put unfilled TODO markers in the new section; Task 1.3 does the checking. **Test:** a full spec has the line and section and still parses into a story, criteria and tasks; a quick spec has neither; typed answers appear as Q1 and Q2. **Done when:** `python -m pytest tests/test_spec_authoring.py tests/test_spec_cli.py tests/test_spec_format.py -q` passes. (AC-7, AC-9, AC-10)
- [x] **Task 1.3**: Refuse approval without an interview record. **Do:** in `must_fix()`, when the header line is present, report a gap unless the section has 2 questions with an answer that is not empty, or a filled line `- **Assumptions accepted by the person:**`. The gap says how many answers were found and names both ways to fix it. **Change only:** `agtoosa/workflow/spec_quality.py`, `tests/test_spec_gates.py`, `tests/test_spec_authoring.py`. **Leave alone:** specs without the header line and the existing checks. Existing tests that create and then approve a full spec need two answers added; do not weaken the check for them. **Test:** 0 answers, 1 answer, 2 answers, 2 questions with one empty answer, accepted assumptions, a spec without the header line, and a quick spec. **Done when:** `python -m pytest tests/test_spec_gates.py tests/test_spec_authoring.py tests/test_approvals.py tests/test_insight.py -q` passes. (AC-8, AC-9)
- [x] **Task 1.4**: Update the installed skills and the docs. **Do:** run `python -m agtoosa skill install --workflows` to refresh the installed copies. In the format notes, change the interview row from dropped to restored. In the simple flow, say in at most five sentences what the interview does. **Change only:** `docs/spec-format-delta.md`, `docs/simple-flow.md`, `.claude/skills/ag-plan/SKILL.md`, `.agents/skills/ag-plan/SKILL.md`, `.opencode/skills/ag-plan/SKILL.md`. **Leave alone:** installed copies of skills whose text did not change, and the owner's uncommitted onboarding files. The same command also refreshes the copies of `ag` and `agi-plan`. **Test:** check that each installed `ag-plan`, `ag` and `agi-plan` copy equals its rendered text. **Done when:** `python -m pytest tests/test_workflow_skills.py tests/test_slash_commands.py -q` passes. (AC-1)

## 4. Dependencies

- None. It restores the part of DEV-227 that was never built.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/spec_authoring.py`: `create`, `_mark_plan_build_ready`, `_add_plan_row`
  - Called by: nothing outside this file
  - Tests: `make` in `tests/test_approvals.py`, `test_agent_can_record_signed_spec_approval` in `tests/test_approvals.py`, `test_approval_for_v1_does_not_unlock_v2` in `tests/test_approvals.py` and 24 more
- `agtoosa/workflow/workflow_skills.py`: `install_workflows`, `render_command`, `_remove_internal`
  - Called by: `cmd_tracker` in `agtoosa/cli/delivery_cmds.py`, `cmd_skill_install` in `agtoosa/cli/graph_cmd.py`, `cmd_skill_list` in `agtoosa/cli/graph_cmd.py` and 2 more
  - Tests: `test_ag_next_installs_and_routes_its_aliases` in `tests/test_ag_next_skill.py`, `test_ag_status_installs_and_routes` in `tests/test_ag_status_skill.py`, `test_internal_skills_are_installed_only_in_the_agtoosa_repo` in `tests/test_existing_project.py` and 11 more
- `agtoosa/workflow/spec_quality.py`: `must_fix`, `clarify`, `checklist`
  - Called by: `next_decision` in `agtoosa/workflow/decision_step.py`, `quality_problems` in `agtoosa/workflow/spec_authoring.py`
  - Tests: `test_spec_quality_gates_have_no_must_fix_for_reconciled_specs` in `tests/test_legacy_delta.py`, `test_clean_spec_has_no_must_fix` in `tests/test_spec_gates.py`, `test_clarify_flags_vague_and_open_questions` in `tests/test_spec_gates.py`
- `agtoosa/cli/spec_cmd.py`: `_author`, `_ask_many`, `_linked_for`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cmd_spec_authoring_36` in `tests/test_verified_cli_b.py`
- `agtoosa/workflow/other_copies.py`: `format_copy_warnings`, `_removal_command`, `_is_running_copy`
  - Called by: `cmd_version` in `agtoosa/cli/main.py`
  - Tests: `_find` in `tests/test_other_copies.py`, `test_broken_pipx_install_is_reported_once_and_kept` in `tests/test_other_copies.py`, `test_windows_wrapper_of_the_running_venv_is_not_another_copy` in `tests/test_other_copies.py`

## Approval

- 2026-12-24: approved by Navid (spec 2f8871af630f), recorded by an agent

## Evidence

- 2026-12-24 Task 1.1: `.venv/bin/python -m pytest -q -n 4 tests/test_workflow_skills.py tests/test_slash_commands.py tests/test_spec_context.py` passed (exit 0)
- 2026-12-24 Task 1.2: `.venv/bin/python -m pytest -q -n 4 tests/test_spec_authoring.py tests/test_spec_cli.py tests/test_spec_format.py` passed (exit 0)
- 2026-12-24 Task 1.3: `.venv/bin/python -m pytest -q -n 4 tests/test_spec_gates.py tests/test_spec_authoring.py tests/test_approvals.py tests/test_insight.py` passed (exit 0)
- 2026-12-24 Task 1.4: `.venv/bin/python -m pytest -q -n 4 tests/test_workflow_skills.py tests/test_slash_commands.py` passed (exit 0)
- 2026-12-24 Trial by a person: Navid ran `/ag-plan` in a new session and confirmed in chat that the second question built on the first answer.
