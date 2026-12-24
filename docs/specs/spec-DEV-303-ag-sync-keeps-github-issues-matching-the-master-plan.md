# DEV-303: ag-sync keeps GitHub issues matching the Master-Plan

> **Cycle:** DEV-303  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A person who asks for it keeps GitHub issues matching the Master-Plan without duplicates
- Success proof: `tests/test_issue_sync.py` passes and a preview on this repository writes nothing
- Design: `docs/superpowers/specs/2026-12-23-ag-sync-design.md`

## 2. Acceptance Criteria

- **AC-1**: An existing issue is found by marker, `agtoosa:DEV-n` label, story id in the title, same wording or an epic range before any issue is created; similar wording is left for the person to decide
- **AC-2**: The Master-Plan status wins over a spec status, and GitHub changes (closed, dropped, reopened, retitled, new) are proposals that change nothing until accepted or declined
- **AC-3**: Apply keeps hand-written body text and unrelated labels, closes finished and duplicate issues, and a second run does nothing
- **AC-4**: The preview makes no write, and `ag-sync` is installed only after `agtoosa tracker enable`

## 3. Tasks

- [x] **Task 1.1**: Matching and planning (AC-1, AC-2, AC-3) in `agtoosa/workflow/issue_sync.py` and `tests/test_issue_sync.py`
- [x] **Task 1.2**: CLI and opt-in skill (AC-4) in `agtoosa/cli/main.py`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/workflow/tracker.py`, `agtoosa/workflow/workflow_skills.py`, `tests/test_delivery.py`, `tests/test_verified_cli_c.py` and `docs/architecture-map.md`

## 4. Dependencies

- None recorded.

## Evidence

- 2026-12-23 Task 1.1: `python -m pytest tests/test_issue_sync.py tests/test_delivery.py tests/test_devtools.py tests/test_verified_cli_c.py -q` passed (exit 0)
- 2026-12-23 Task 1.2: `python -m pytest tests/test_issue_sync.py tests/test_delivery.py tests/test_devtools.py tests/test_verified_cli_c.py -q` passed (exit 0)

## Approval

- 2026-12-23: approved by Navid (spec 3d768ae40595)
