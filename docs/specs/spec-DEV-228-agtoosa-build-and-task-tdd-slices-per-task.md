# DEV-228: `agtoosa build` and `task` — TDD slices, per-task commits and lightweight task capture

> **Cycle:** DEV-228  
> **Wave:** 1 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#92](https://github.com/sky2464/Agtoosa/issues/92) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Building should proceed in thin slices with a test first, one commit per task, and a cheap path to capture bugs found mid-build without writing a full spec.

**Source:** AgToosa-legacy [docs/AgToosa_Build.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Build.md), [docs/AgToosa_Task.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Task.md); [agent-skills](https://github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131) incremental-implementation and test-driven-development at commit `1f66d57`.

**Already in AgToosa (not to be duplicated):** Context packs per story exist (`context compile`); no build loop, no task capture.

---

## 2. Scope

- `build` takes the approved story, loads the bounded context pack, walks the task list one slice at a time (red, green, refactor), commits each task with a story-tagged subject and updates Master-Plan progress.
- Discovery triage: a bug or chore found mid-build is captured with `agtoosa task add` (no spec) and either done now or queued.
- Stops at red tests; never marks a task done without recorded evidence.
- Expedite path for small fixes.

---

## 3. Acceptance Criteria

- **AC-1**: Each completed task has a commit and a recorded test result.
- **AC-2**: `task add` writes a well-formed Master-Plan row in under five prompts.
- **AC-3**: Aborted build leaves a resumable state.
- **AC-4**: Respects #41 right-sized testing.

---

## 4. Dependencies

DEV-227, #41.

## 5. Delivered

Docs: docs/simple-flow.md. Tests: tests/test_build_loop.py.
