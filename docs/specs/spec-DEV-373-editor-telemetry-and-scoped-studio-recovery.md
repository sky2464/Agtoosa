# DEV-373: Editor telemetry and scoped Studio recovery

> **Cycle:** DEV-373  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 12, 13 at 75a561c: Invoke telemetry heatmap with explicit coverage and verify hotspot decorations and failure behavior; Preserve the chosen symbol or strategy after offline, failed or uncertain operations; never recommend a broader apply; Exercise integrated argument parsing, lost responses and successful recovery in editor and Studio fixtures.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Editor telemetry and scoped Studio recovery for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_extension.py -q; python -m pytest tests/test_studio_recovery.py -q; python -m pytest tests/test_extension.py tests/test_studio_scripts.py tests/test_studio_recovery.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Invoke telemetry heatmap with explicit coverage and verify hotspot decorations and failure behavior.
- **AC-2**: Preserve the chosen symbol or strategy after offline, failed or uncertain operations; never recommend a broader apply.
- **AC-3**: Exercise integrated argument parsing, lost responses and successful recovery in editor and Studio fixtures.

## 3. Tasks

- [x] **Task 1.1**: Do: Invoke telemetry heatmap with explicit coverage and verify hotspot decorations and failure behavior. Change only: `extension/extension.js`, `tests/test_extension.py`, `tests/extension_stub.js`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_extension.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Preserve the chosen symbol or strategy after offline, failed or uncertain operations; never recommend a broader apply. Change only: `agtoosa/graph/web/js/radar_view.js`, `tests/test_studio_recovery.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_studio_recovery.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Exercise integrated argument parsing, lost responses and successful recovery in editor and Studio fixtures. Change only: `extension/extension.js`, `agtoosa/graph/web/js/radar_view.js`, `tests/test_extension.py`, `tests/test_studio_scripts.py`, `tests/test_studio_recovery.py`, `tests/extension_stub.js`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_extension.py tests/test_studio_scripts.py tests/test_studio_recovery.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Invoke telemetry heatmap with explicit coverage and verify hotspot decorations and failure behavior | 1.1 | — | `extension/extension.js`, `tests/test_extension.py`, `tests/extension_stub.js` | `python -m pytest tests/test_extension.py -q` | builder | standard |
| WP-2 | Preserve the chosen symbol or strategy after offline | 1.2 | — | `agtoosa/graph/web/js/radar_view.js`, `tests/test_studio_recovery.py` | `python -m pytest tests/test_studio_recovery.py -q` | builder | standard |
| WP-3 | Exercise integrated argument parsing | 1.3 | WP-1, WP-2 | `extension/extension.js`, `agtoosa/graph/web/js/radar_view.js`, `tests/test_extension.py`, `tests/test_studio_scripts.py`, `tests/test_studio_recovery.py`, `tests/extension_stub.js` | `python -m pytest tests/test_extension.py tests/test_studio_scripts.py tests/test_studio_recovery.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec f9f855f54c0c), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 879b2995d974), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_extension.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_studio_recovery.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_extension.py tests/test_studio_scripts.py tests/test_studio_recovery.py -q` passed (exit 0)
