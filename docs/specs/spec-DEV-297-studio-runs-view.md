# DEV-297: Studio view of agent runs

> **Cycle:** DEV-297
> **Status:** Planned
> **Type:** story
> **Epic:** [EPIC-006](epic-006-safe-visible-agent-runs.md)

---

## Problem Statement

Agent runs, their checks, handoff notes and waiting decisions are spread across `.agtoosa/runs.jsonl`, log files and decision cards. A person has to know the commands and file paths to see what is happening.

---

## 1. Goal Contract

- Outcome: One Studio screen shows what is running, what stopped and why, and what is waiting for the person.
- Success proof: `tests/test_studio_runs.py` shows the screen's data for running, passed, stopped and interrupted runs.

## 2. Acceptance Criteria

- **AC-1**: A Runs screen lists each story's units with state, agent, attempts, time, tokens and fallback switches, and updates while a dispatch runs.
- **AC-2**: Opening a run shows its test and gate results, changed files, diff, log and handoff note.
- **AC-3**: Waiting decision cards and spec approval state are shown with the exact command to run. The screen has no approve, merge or dispatch control: approval stays with a person at a terminal.
- **AC-4**: The data endpoints need the DEV-295 token, serve only files under `.agtoosa/runs/` for known run ids, and are absent from read-only scan Studios.
- **AC-5**: All agent-written text is shown as text, never as markup.

## 3. Tasks

- [ ] **Task 1.1**: A read model over run records that is passed in to the server, without new `GraphStore` calls from core.
- [ ] **Task 1.2**: Endpoints in `agtoosa/graph/server.py` and the view in `agtoosa/graph/web/`.
- [ ] **Task 1.3**: Tests in `tests/test_studio_runs.py`, including path traversal and markup in logs.

## 4. Dependencies

DEV-295, DEV-296. Shows DEV-294 interrupted runs when present.

## 5. Notes

Approving from the browser would change the human-only approval rule and needs its own spec.
