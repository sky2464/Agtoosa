# DEV-296: Handoff notes and agent fallback

> **Cycle:** DEV-296
> **Status:** Planned
> **Type:** story
> **Epic:** [EPIC-005](epic-005-safe-visible-agent-runs.md)

---

## Problem Statement

When a dispatched run stops, Agtoosa leaves a decision card and a raw log. The next agent or person has to work out what was done. A usage limit stops the whole dispatch even when another configured agent could carry on.

---

## 1. Goal Contract

- Outcome: Every stopped run leaves a short note that the next attempt reads, and a usage limit moves the work to the next agent the person listed.
- Success proof: `tests/test_dispatch_handoff.py` uses stand-in agents to show the note for each stop reason and a limited first agent handing over to a second.

## 2. Acceptance Criteria

- **AC-1**: Every run that does not pass writes `.agtoosa/runs/<run-id>.handoff.md`: the unit, the acceptance criteria, what is unproven, changed files, check output, why it stopped and the next action. It is built from recorded facts, with secrets redacted and a size limit.
- **AC-2**: The next dispatch of that unit includes the latest note in the prompt, marked as untrusted data from an earlier run.
- **AC-3**: `.agtoosa/dispatch.json` may list `fallback` adapters in order. Without the list, behaviour is unchanged.
- **AC-4**: Only a usage limit moves to the next adapter. Failed checks, guard violations, budget overruns and other errors never do.
- **AC-5**: A fallback adapter continues in the same lane with the handoff note, under the unit's remaining time and token budgets, and passes the same guards, tests and gate.
- **AC-6**: When every listed adapter is limited, the run stops as paused and the decision card says so. Each switch is recorded with its from, to and reason.

## 3. Tasks

- [ ] **Task 1.1**: Note builder in `agtoosa/workflow/handoff.py`.
- [ ] **Task 1.2**: Fallback list, switching and records in `agtoosa/workflow/dispatch.py`.
- [ ] **Task 1.3**: Config and behaviour in `docs/agent-runs.md`.
- [ ] **Task 1.4**: Tests in `tests/test_dispatch_handoff.py`.

## 4. Dependencies

DEV-281, DEV-284.

## 5. Notes

Predicting how much usage an agent has left, and ranking models by task type, are out of scope.
