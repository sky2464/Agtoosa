# DEV-229: `agtoosa debug` and `qa` — six-phase diagnosis loop and AC-mapped QA runs

> **Cycle:** DEV-229  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#93](https://github.com/sky2464/Agtoosa/issues/93) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Debugging goes faster with a fixed loop (build a feedback loop, reproduce, minimise, hypothesise, fix, regression-test). QA is stronger when every acceptance criterion maps to a test id and a smoke set.

**Source:** AgToosa-legacy [docs/AgToosa_Debug.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Debug.md), [docs/AgToosa_QA.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_QA.md); [agent-skills](https://github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131) debugging-and-error-recovery at commit `1f66d57`.

**Already in AgToosa (not to be duplicated):** `ship verify` proves story to test to evidence; no guided debug or QA plan.

---

## 2. Scope

- `debug` runs six phases with `quick` (phases 1 to 3) and `deep` (extra instrumentation) modes and records the minimal repro.
- `qa plan` maps ACs to test ids, categories and a smoke set; `qa run` executes with structured AC coverage; defects land as tasks.
- Uses graph blast radius to pick regression tests.

---

## 3. Acceptance Criteria

- **AC-1**: Debug session writes a repro and a regression test link.
- **AC-2**: `qa run` reports AC coverage and uncovered ACs.
- **AC-3**: Blast-radius test selection is covered by a test.

---

## 4. Dependencies

DEV-228.

---

## 5. Delivered

Docs: docs/workflow-commands.md. Tests: tests/test_phase_workflow.py.
