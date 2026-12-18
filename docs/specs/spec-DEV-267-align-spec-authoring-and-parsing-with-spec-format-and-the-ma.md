# DEV-267: Align spec authoring and parsing with SPEC-FORMAT and the Master-Plan queue

> **Cycle:** DEV-267  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

`agtoosa spec new` appends rows to a `## Stories` section that does not exist in this repo's Master-Plan, while the real queue is the five-column rank-first `## Next Development Queue` table. `agtoosa spec approve` looks for a three-column `| DEV-n | title | status |` row and therefore cannot update the real plan. The new spec template is much thinner than the legacy `SPEC-FORMAT.md` (two Goal Contract fields, bullet criteria, no wave plan, no package table), `spec_model` parses a different `- **WP-n**:` package syntax than the legacy `PKG-*` table, and no decision record states which legacy fields are intentionally dropped.

## 2. Goal Contract

- Outcome: `agtoosa spec new` and `spec approve` work against the real five-column Master-Plan queue without adding a `## Stories` section, the created spec carries the documented sections, `spec_model` parses the documented package format, and a decision document lists every legacy SPEC-FORMAT field as kept or dropped.
- Success proof: tests run `spec new` and `spec approve` against a copy of `docs/Master-Plan.md` and assert the queue row contains the spec filename and no `## Stories` section appears; parser tests cover criteria, tasks and package entries; `docs/spec-format-delta.md` exists.

## 3. Acceptance Criteria

- **AC-1**: `agtoosa spec new "<title>"` writes one row into the `## Next Development Queue` table and the row contains the spec filename in the Spec cell.
- **AC-2**: `agtoosa spec approve DEV-n` (optional `--by NAME`; defaults to git user.name or the OS user with no prompt) writes `**Status:** Build-ready` in the spec header and leaves `docs/Master-Plan.md` with no new `## Stories` section and the existing queue columns unchanged.
- **AC-3**: `agtoosa spec new` writes a spec with Goal Contract, Acceptance Criteria, Tasks and Dependencies sections and matching `- **AC-n**` and `- [ ] **Task n**` entries.
- **AC-4**: `spec_model.read` parses `- **AC-n**` criteria, `- [ ] **Task n**` task lines and `- **WP-n**: title | files: ... | depends on: ...` package entries.
- **AC-5**: `docs/spec-format-delta.md` lists each legacy SPEC-FORMAT section as kept or dropped with a reason, including the 8-field Goal Contract, EARS table with MoSCoW priority, wave plan, work-package DAG and approval marker.
- **AC-6**: Tests run `spec new` and `spec approve` against a copy of `docs/Master-Plan.md` and the resulting queue row contains the spec filename with no `## Stories` section.
- **AC-7**: `agtoosa spec clarify`, `agtoosa spec checklist` and `agtoosa spec analyze` exit 0 with no must-fix items on the created fixture spec.

## 4. Tasks

- [x] **Task 1.1**: Change `spec_authoring._add_plan_row` to append rows to the `## Next Development Queue` table with the next rank and a linked Spec cell. — _Requirements: AC-1, AC-6_
- [x] **Task 1.2**: Change `spec_authoring.approve` plan handling to preserve queue columns and update only the spec status header; resolve a missing or bare `--by` approver from `git user.name` or the OS user with no prompt. — _Requirements: AC-2, AC-6_
- [x] **Task 1.3**: Update `spec_authoring.create` to write Goal Contract, Acceptance Criteria, Tasks and Dependencies sections in the documented shape. — _Requirements: AC-3_
- [x] **Task 1.4**: Update `spec_model.read` package parsing and add parser tests for criteria, tasks and package entries. — _Requirements: AC-4_
- [x] **Task 1.5**: Write `docs/spec-format-delta.md` mapping every legacy SPEC-FORMAT section to kept or dropped with a reason. — _Requirements: AC-5_
- [x] **Task 1.6**: Add queue-copy tests for `spec new`, `spec approve` and the quality commands. — _Requirements: AC-6, AC-7_
- [x] **Task 1.7**: Fix the spec quality command exit logic so it blocks only failed must-fix checks and exits 0 when all must-fix checks pass. — _Requirements: AC-7_
- [x] **Task 1.8**: Run the spec authoring, spec quality and parser tests. — _Requirements: AC-6_

## 5. Dependencies

DEV-262 documents the legacy reference section. DEV-225 and DEV-265 consume the spec format this story defines.

## 6. Legacy design notes

Legacy `SPEC-FORMAT.md` (AgToosa-legacy commit `3f0ea7a`) defines the 8-field Goal Contract, EARS acceptance table, task tree with `_Requirements: AC-NNN_`, wave plan, `PKG-*` package DAG and `## Spec Approved` marker. The new repo keeps `AC-n` bullets and task checkboxes through `MarkdownDocParser`; anything not kept must appear in `docs/spec-format-delta.md` with a reason instead of drifting silently. New workflow names are `/ag-*` product skills and `/agi-*` engine skills.

## Approval

- 2026-12-18: approved by Navid (spec e05e17eec000)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "import tempfile, pathlib, shutil; from agtoosa.workflow import spec_authoring as sa with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); (r/\"docs\").mkdir(); shutil.copy(\"docs/Master-Plan.md\", r/\"docs/Master-Plan.md\") res=sa.create(r, \"Queue row test\", goal=\"g\", proof=\"p\", criteria=[\"c is written\"], tasks=[\"do it\"]) t=(r/\"docs/Master-Plan.md\").read_text(); assert \"## Stories\" not in t; row=next(l for l in t.splitlines() if res[\"story\"] in l and \"specs/\" in l); assert pathlib.Path(res[\"path\"]).name in row and row.startswith(\"| \")"` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "import tempfile, pathlib, shutil; from agtoosa.workflow import spec_authoring as sa with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); (r/\"docs\").mkdir(); shutil.copy(\"docs/Master-Plan.md\", r/\"docs/Master-Plan.md\") res=sa.create(r, \"Queue approve test\", goal=\"g\", proof=\"p\", criteria=[\"c is written\"], tasks=[\"do it\"]) before=(r/\"docs/Master-Plan.md\").read_text(); out=sa.approve(r, res[\"story\"], \"Navid\"); after=(r/\"docs/Master-Plan.md\").read_text() assert out[\"plan_updated\"] is False and before==after and \"## Stories\" not in after; assert \"**Status:** Build-ready\" in (r/res[\"path\"]).read_text()"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "import tempfile, pathlib; from agtoosa.workflow import spec_authoring as sa with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); res=sa.create(r, \"Sections test\", goal=\"g\", proof=\"p\", criteria=[\"c returns ok\"], tasks=[\"do it\"]); t=(r/res[\"path\"]).read_text(); assert all(h in t for h in (\"## 1. Goal Contract\",\"## 2. Acceptance Criteria\",\"## 3. Tasks\",\"## 4. Dependencies\")); assert \"- **AC-1**: c returns ok\" in t and \"- [ ] **Task 1.1**: do it\" in t; assert sa.quality_problems(r, res[\"story\"])==[]"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -m pytest tests/test_spec_format.py tests/test_delivery.py -q` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/spec-format-delta.md\").read_text(); assert all(x in t for x in (\"8 fields\", \"EARS\", \"MoSCoW\", \"Wave Plan\", \"Work Package DAG\", \"Approval\", \"PKG-*\", \"kept\", \"dropped\", \"changed\"))"` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_spec_authoring.py tests/test_spec_format.py -q` passed (exit 0)
- 2026-12-18 Task 1.7: `.venv/bin/python -m pytest tests/test_spec_authoring.py tests/test_spec_format.py tests/test_spec_cli.py tests/test_spec_gates.py -q` passed (exit 0)
- 2026-12-18 Task 1.8: `.venv/bin/python -m pytest tests/test_spec_authoring.py tests/test_spec_format.py tests/test_spec_cli.py tests/test_spec_gates.py tests/test_delivery.py -q` passed (exit 0)
