# Spec format delta from AgToosa-legacy

This records how the current spec format relates to the legacy `docs/SPEC-FORMAT.md` at AgToosa-legacy commit `3f0ea7a` (v0.3.64). The current format is the one `MarkdownDocParser`, `spec_model.read`, and `agtoosa spec new` share. Workflow names in the legacy repository that used `/agtoosa-*` now map to the `/ag-*` commands; see [the simple flow](simple-flow.md#commands-that-were-removed).

| Legacy SPEC-FORMAT section | Status | Reason |
|---|---|---|
| Header metadata (`Story ID`, `Epic`, `Status`, `Estimate`, `Clarity`, `Spec created`) | partly kept | Current header keeps `Cycle`, `Status` and `Type`; estimates and capacity live in `docs/plan/plan.json` through `agtoosa plan`. |
| Plan-Mode Spec Interview (findings) | restored by DEV-316 | A new full spec has the header line `**Interview:** decisions` and an `## Interview` section with findings, answered questions and assumptions; `agtoosa spec approve` refuses it until scope, exclusions, constraints, proof and risks are recorded, nothing is open, and the person answered a scope check or accepted the assumptions (older `required` records still pass with two answers). It was dropped from 2026-12-18 to 2026-12-24. |
| Goal Contract (8 fields: Goal, User outcome, Success condition, Proof, Non-goals, Assumptions, Risks, Unresolved questions) | changed | Current 2-field Goal Contract keeps `Outcome` and `Success proof`; the other fields are optional prose in the story or plan. |
| User Stories | dropped | Not parsed by the story, criterion or task graph nodes. |
| Acceptance Criteria EARS table with MoSCoW priority | changed | Current bullet `- **AC-n**:` items are parsed by the graph; EARS wording is encouraged but the `Must`/`Should`/`Could` column is not required. Restored legacy criteria record their priority in the criterion text. |
| Out of Scope | dropped | Kept in the story conversation and issue text rather than a parsed spec section. |
| Design: Architecture Blueprint, Data Flow, STRIDE Threat Model, Build Scope | dropped from template | The spec quality checklist still asks for a STRIDE section when criteria touch a trust boundary; architecture detail lives in the graph and ADRs. |
| Task tree with `_Requirements: AC-NNN_` cross-reference and `[manual]` tags | changed | Current flat `- [ ] **Task 1.1**:` checklist is parsed by the graph; requirement cross-references are optional in task text and manual tags are not modeled. |
| Wave Plan | dropped | Task sequencing is expressed by work packages and `agtoosa plan` dependency scheduling. |
| Test Plan and TDD RED/GREEN evidence blocks | changed | The evidence ledger (`agtoosa evidence`), QA mapping and recorded test runs replace embedded test-plan evidence blocks. |
| Work Package DAG `PKG-*` 8-column table | changed | Current `- **WP-n**: title | files: ... | depends on: ...` list is parsed by `spec_model.read` into id, title, files and depends; `agtoosa lane` and build consume it. |
| Capability Delta | dropped | Living component capability records are not part of the current spec parser. |
| Spec Revision Log R-number table with inline markers | changed | Current `## Amendments` log records amendments and marks the spec as needing re-approval; the signed approval digest detects content changes automatically. |
| Approval marker `## ✅ Spec Approved` | changed | Current approval writes `**Status:** Build-ready`, an `## Approval` line, and a signed content-bound record at `.agtoosa/approvals/<story>.spec.json`; `agtoosa spec verify` checks it. |
| File location `docs/archived/spec-[story-id].md` | changed | Current specs live at `docs/specs/spec-DEV-nnn-<slug>.md`; finished specs may archive under `docs/archive/specs/`. |

The current `agtoosa spec approve <DEV-id>` records the signed approval with the approver resolved from git `user.name` or the OS user (optional `--by NAME`) and leaves the five-column `## Next Development Queue` rows in `docs/Master-Plan.md` unchanged.

Quality command exit logic: `spec_cmd` counts only failed must-fix items, so `spec clarify`, `spec checklist` and `spec analyze` exit 0 when all must-fix checks pass; covered by `tests/test_spec_authoring.py`.

Verification command: `.venv/bin/python -m pytest tests/test_spec_authoring.py tests/test_spec_format.py tests/test_spec_cli.py tests/test_spec_gates.py tests/test_delivery.py -q`.
