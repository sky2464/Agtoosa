# DEV-297: Studio view of agent runs

> **Cycle:** DEV-297
> **Status:** ✅ Shipped  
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

- [x] **Task 1.1**: A read model over run records that is passed in to the server, without new `GraphStore` calls from core.
- [x] **Task 1.2**: Endpoints in `agtoosa/graph/server.py` and the view in `agtoosa/graph/web/`.
- [x] **Task 1.3**: Tests in `tests/test_studio_runs.py`, including path traversal and markup in logs.

## 4. Dependencies

DEV-295, DEV-296. Shows DEV-294 interrupted runs when present.

## 5. Notes

Approving from the browser would change the human-only approval rule and needs its own spec.

## 6. Evidence

- 2026-12-23: `python -m pytest tests/test_studio_runs.py` passed with stand-in agents: screen data for running, passed, stopped and interrupted runs, token and read-only refusals, path traversal and hostile text. The screen was also rendered in headless Chromium against a sample workspace. No real agent was run.
- Files: `agtoosa/workflow/run_view.py`, `agtoosa/graph/server.py`, `agtoosa/graph/visualizer.py`, `agtoosa/graph/web/index.html`, `agtoosa/graph/web/js/runs_view.js`, `agtoosa/graph/web/js/app.js`, `agtoosa/graph/web/css/views.css`, `agtoosa/cli/graph_cmd.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/dispatch_recovery.py`.

## Approval

- 2026-12-23: approved by Navid (spec f285a1181b9c)
- 2026-12-23: approved by Navid (spec efd18f9d8f82)
