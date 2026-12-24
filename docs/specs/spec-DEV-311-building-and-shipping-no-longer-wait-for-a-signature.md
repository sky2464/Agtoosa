# DEV-311: Building and shipping no longer wait for a signature

> **Cycle:** DEV-311  
> **Status:** ✅ Done  
> **Type:** story

---

## 1. Goal Contract

- Outcome: a story goes from request to shipped without a person signing its spec, and a project that wants signatures can turn them back on with one setting.
- Success proof: `tests/test_optional_signature.py` passes, and the existing approval tests pass with the setting on.

## Problem

Every spec needed a signed approval before `build`, `next auto`, `ship` and `verify` accepted it. Asked on 2026-12-24 whether Agtoosa should stop asking for that signature on every spec, Navid said yes.

## 2. Acceptance Criteria

- **AC-1**: With no policy file, or with the default one, `build --done`, dispatch, `next auto` and `ship --readiness` accept a Build-ready spec that has no signed approval, and `ship --readiness` and `next auto` say that none is recorded.
- **AC-2**: With `approvals.require_signature: true` or `approvals.refuse_agent: true` in `.agtoosa/policy.yml`, each of those commands and `verify` refuses a spec whose signed approval is missing or out of date.
- **AC-3**: An approval record that is forged, damaged or copied from another story stops build, dispatch, ship and `verify`, whatever the setting says.
- **AC-4**: A policy file that cannot be read counts as requiring a signature, and a git worktree follows the policy of its main checkout.
- **AC-5**: Dispatch still refuses a story branch whose spec criteria or tasks differ from the spec it was started from.
- **AC-6**: A spec still has to be marked Build-ready by `agtoosa spec approve`, which refuses a spec with quality problems. When an agent runs it, the line written in the spec says so.
- **AC-7**: Studio lists and starts a Build-ready story that has no signature, shows that none is needed, and refuses to start a story that is not Build-ready.
- **AC-8**: The `/ag`, `/ag-plan` and `/agi-plan` slash commands no longer tell the agent to wait for the person's approval.

## Decisions

- **The default changes for every project.** The new default applies wherever Agtoosa is used, because a default that differs per repository would surprise people. The changelog and policy page say how to keep the old rule.
- **Unchanged:** the tests, recorded evidence, architecture gate and drift gate, and the actions only a person can do: deploy, maintenance, checkpoints, overrides and protected memory.

## 3. Tasks

- [x] **Task 1.1**: Add the setting in `agtoosa/security/policy.py` and one place that judges a signature in `agtoosa/security/approvals.py` (AC-1, AC-2, AC-3, AC-4)
- [x] **Task 1.2**: Use it in `agtoosa/workflow/build_loop.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/verify.py` and `agtoosa/workflow/compliance.py` (AC-1, AC-2, AC-3, AC-5)
- [x] **Task 1.3**: Say who recorded an approval in `agtoosa/workflow/spec_authoring.py`, and name the step in `agtoosa/workflow/next_router.py` (AC-6)
- [x] **Task 1.4**: Show it in Studio: `agtoosa/workflow/run_view.py`, `agtoosa/workflow/studio_data.py`, `agtoosa/graph/web/js/specs_view.js`, `agtoosa/graph/web/js/runs_view.js` and `agtoosa/graph/web/js/agents_view.js` (AC-7)
- [x] **Task 1.5**: Update the slash commands in `agtoosa/workflow/workflow_skills.py`, their installed copies and the docs (AC-8)

## 4. Dependencies

- DEV-243, DEV-281, DEV-291.

## 5. Evidence

- `tests/test_optional_signature.py` covers AC-1 to AC-8.

## Approval

- 2026-12-24: Navid answered "yes" in chat to dropping the signature on every spec. No signed record exists.
