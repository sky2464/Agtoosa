# DEV-291: Studio as the full product

> **Cycle:** DEV-291  
> **Status:** Build-ready  
> **Type:** story  
> **Epic:** [EPIC-005](epic-005-one-connected-product.md)

---

## Problem Statement

Studio shows the code graph well, but it has no spec, plan or agent screens, and its first screens lead with method names. Someone who prefers a browser cannot approve a spec, see the forecast or follow an agent run.

---

## 1. Goal Contract

- Outcome: A person can run the whole loop from the browser: see the next step, approve a spec, start agents and follow them to a ready branch.
- Success proof: `tests/test_studio_api.py` covers each view's data and the write rules; a browser check at 375 px and desktop width, in light and dark, is recorded with screenshots.

## 2. Acceptance Criteria

- **AC-1**: Studio opens on Home, which shows the next step, forecast, graph health, running agents and waiting decisions; each value without data shows a named empty state.
- **AC-2**: Navigation contains five sections: Home, Graph, Specs, Plan and Agents; today's radar, spectral and blast views open from Graph under Advanced.
- **AC-3**: Specs shows criteria, proof and drift for a story and offers Approve; Plan shows the timeline and critical path; Agents shows live runs, budget used and stop reasons.
- **AC-4**: Approve and Run work only with a one-time session link that is printed when a person starts Studio at a terminal; without it, or when an agent starts Studio, those requests return 403 and the page is view-only.
- **AC-5**: Studio never offers merge, release or deploy, and read-only scan graphs offer no actions.
- **AC-6**: For the same fixture project, Studio, `agtoosa next --json` and the MCP work-order tool return the same story, task and reason.
- **AC-7**: Every control can be reached and used by keyboard, and no view scrolls sideways at 375 px width.

## 3. Tasks

- [x] **Task 1.1**: Add the read endpoints for home, specs, plan and agents over the shared snapshot, with the parity test (AC-6).
- [x] **Task 1.2**: Add the session link, its checks and the 403 tests (AC-4, AC-5).
- [x] **Task 1.3**: Add the five-section navigation and move the advanced views (AC-2).
- [x] **Task 1.4**: Build the Home view with empty states (AC-1).
- [x] **Task 1.5**: Build the Specs view with Approve (AC-3).
- [x] **Task 1.6**: Build the Plan view (AC-3).
- [x] **Task 1.7**: Build the Agents view with Run (AC-3).
- [x] **Task 1.8**: Check keyboard use, 375 px width, and light and dark in a browser, and record it (AC-7).

### Files

- `agtoosa/graph/server.py`, `agtoosa/workflow/studio_data.py` (new), `agtoosa/security/approvals.py`, `agtoosa/cli/graph_cmd.py`
- `agtoosa/graph/web/index.html`, `agtoosa/graph/web/css/views.css`, `agtoosa/graph/web/js/app.js`, `agtoosa/graph/web/js/project_lens.js`, `agtoosa/graph/web/js/delivery_view.js`
- `agtoosa/graph/web/js/home_view.js`, `agtoosa/graph/web/js/specs_view.js`, `agtoosa/graph/web/js/plan_view.js`, `agtoosa/graph/web/js/agents_view.js` (all new)
- `tests/test_studio_api.py` (new), `docs/threat-model-approvals.md`

### Design notes

- Plain JavaScript and the existing theme files; no framework and no new dependency.
- The session link is checked with `approvals.caller_identity()` when Studio starts. The approval record says it was made in Studio (DEV-289 AC-8).
- Work in progress is polled at a fixed interval; no socket is added.
- Logging: each approve or run request logs time, action, story id and outcome locally, without the session value.

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Browser to local API | Spoofing: another site or local page sends an approval | Host and Origin checks from the critical-fixes branch plus the one-time session value on every write |
| Session link | Information disclosure: the link leaks through history or logs | Single use, exchanged for a same-site HttpOnly cookie, never logged and dropped when Studio stops |
| Agent to Studio | Elevation of privilege: an agent starts Studio to approve its own spec | No link is issued to a non-human caller; a process that reads the user's terminal or key remains a documented residual risk |
| Spec text to page | Tampering: markup in a spec runs as script | Text is inserted as text, never as HTML, with a hostile-title test |
| Approvals | Repudiation: nobody knows who approved | Signed record holds approver, time, content digest and Studio as the source |
| Local server | Denial of service: polling overloads a large project | Snapshot is cached and one refresh runs at a time |

## 4. Dependencies

- The merge of `fix/critical-review-findings`; approval buttons must not ship before it.
- DEV-288, DEV-289 and DEV-290.

## Approval

- 2026-12-23: approved by Navid (spec b5a957afe448)

## Evidence

- 2026-12-23 Task 1.1: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.2: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.3: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.4: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.5: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.6: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.7: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
- 2026-12-23 Task 1.8: `python -m pytest tests/test_studio_api.py -q` passed (exit 0)
