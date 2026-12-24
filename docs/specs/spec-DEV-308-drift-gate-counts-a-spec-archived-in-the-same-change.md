# DEV-308: Drift gate counts a spec archived in the same change

> **Cycle:** DEV-308  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A change that ships a story and archives its spec passes the CI drift gate, while older archived specs still approve nothing.
- Success proof: `tests/test_spec_drift.py` passes, and a branch that changes code and archives its owning spec exits 0 from `agtoosa ci review --base-ref origin/main` while a branch that changes code owned only by an older archived spec exits 1.

## 2. Acceptance Criteria

- **AC-1**: When a change adds a spec to `docs/archive/specs/` that was not in the archive at the base ref, the gate returns no "no owning spec" finding for the code that spec names, and `agtoosa ci review` exits 0 when nothing else is wrong. This covers a spec moved from `docs/specs/` and a spec written and shipped in one branch, committed or not.
- **AC-2**: An archived spec whose story was already in the archive at the base ref never owns changed code, even when the change edits or renames that archived file. The change is blocked with "no owning spec".
- **AC-3**: When there is no base ref, or git cannot read it, no archived spec counts (the gate fails closed).
- **AC-4**: A spec archived in the change keeps every other check: approved status, readable format, and a test for each criterion. The gate also still runs when the change archives the last spec in `docs/specs/`.
- **AC-5**: `agtoosa spec drift` never proposes amending an archived spec.
- **AC-6**: `agtoosa review` without `--diff` prints a note on stderr when the branch has committed files that differ from the remote default branch, giving the file count and the `agtoosa ci review --base-ref` command. The note changes neither the verdict, the exit code nor stdout, and is absent when there is nothing unchecked or no remote branch.

## Decisions

- **Which archived specs count:** only those the change itself put in the archive, matched by story id against the base ref. A spec created already archived counts too: it is new in the diff, so a reviewer sees it, and it is no weaker than adding a Done spec to `docs/specs/`.
- **Note, not warning, for local review:** a warning would fail `--strict` on every branch with commits, including in the pre-commit hook. Changing the default comparison to the remote branch was rejected because it would change what existing hooks check.
- **Not in scope:** a project whose specs were all archived by earlier changes still skips the gate, as today.

## 3. Tasks

- [x] **Task 1.1**: Load specs newly archived since the base ref in `agtoosa/workflow/spec_drift.py`, skip them in amendment proposals, and run the gate for them in `agtoosa/review/intelligence.py`; prove it in `tests/test_spec_drift.py` with the failure paths for an old, edited or renamed archived spec and an unreadable base ref (AC-1 to AC-5)
- [x] **Task 1.2**: Print the unchecked-commits note from `agtoosa/cli/lifecycle_cmd.py`, proven in `tests/test_spec_drift.py` (AC-6)
- [x] **Task 1.3**: Describe both behaviours in `docs/spec-drift.md`, and give the branch-wide command beside the local one in `AGENTS.md` and `CLAUDE.md` (AC-1, AC-2, AC-6)

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-24: approved by Navid (spec 9d273c809c84)

## Evidence

- 2026-12-24 Task 1.1: `.venv/bin/python -m pytest tests/test_spec_drift.py -q -n 8` passed (exit 0)
- 2026-12-24 Task 1.2: `.venv/bin/python -m pytest tests/test_spec_drift.py -q -n 8` passed (exit 0)
- 2026-12-24 Task 1.3: `.venv/bin/python -m pytest tests/test_spec_drift.py -q -n 8` passed (exit 0)
