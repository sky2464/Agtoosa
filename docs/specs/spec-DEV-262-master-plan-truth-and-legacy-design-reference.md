# DEV-262: Master-Plan truth and legacy design reference

> **Cycle:** DEV-262  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

`docs/Master-Plan.md` still shows version `0.9.11` and active milestone `v0.9.5` while the package and release notes are `1.0.0`, says Waves 1 to 3 are delivered while Wave 3 `DEV-170` is still open, and has no canonical section pinning the AgToosa-legacy workflow design it is migrating. Specs DEV-225 to DEV-228 also still say `Planned` although the Master-Plan and tracker say they are delivered. The legacy workflow commands `/agtoosa-*` were renamed in this repo to `/ag-*` product skills and `/agi-*` engine-track skills, and the reference section must record that rename map.

## 2. Goal Contract

- Outcome: `docs/Master-Plan.md` states the real version, milestone and wave status and carries a pinned AgToosa-legacy design-reference section, and the DEV-225 to DEV-228 specs show Done.
- Success proof: tests and text checks find version `1.0.0`, the `AgToosa` product name, Wave 3 `DEV-170` as open, legacy commit `3f0ea7a`, the `/agtoosa-*` to `/ag-*` and `/agi-*` rename map, and Done status in the four specs; spec quality gates and tests pass.

## 3. Acceptance Criteria

- **AC-1**: The `docs/Master-Plan.md` Project Charter shows version `1.0.0` and product `AgToosa`.
- **AC-2**: The wave status line lists Wave 3 `DEV-170` as open with issue `#27`.
- **AC-3**: A `## Legacy workflow migration and design reference` section contains `sky2464/AgToosa-legacy`, release `v0.3.64` and commit `3f0ea7a`.
- **AC-4**: The legacy reference section lists the rename of legacy `/agtoosa-*` commands to `/ag-*` product skills and `/agi-*` engine-track skills.
- **AC-5**: The legacy reference section lists the mapping from legacy workflow documents (`AgToosa_Next.md`, `AgToosa_Spec.md`, `SPEC-FORMAT.md`, `AgToosa_Build.md`, `AgToosa_Ship.md`) to the new CLI and spec paths.
- **AC-6**: The legacy reference section records that signed approval via `agtoosa spec approve` (approver from git user.name or the OS user) replaces the legacy sequential approval contract, while deploy and maintenance remain human-only.
- **AC-7**: The legacy reference section records the legacy Master-Plan section model and its new equivalent (`docs/plan/plan.json`, queue rows and `docs/specs/`).
- **AC-8**: Specs DEV-225, DEV-226, DEV-227 and DEV-228 show a Done status and each contains a Delivered section.
- **AC-9**: A test passes that checks the version, legacy commit pin and rename-map strings in `docs/Master-Plan.md`.

## 4. Tasks

- [x] **Task 1.1**: Update the Project Charter version, milestone and product branding in `docs/Master-Plan.md`. — _Requirements: AC-1_
- [x] **Task 1.2**: Correct the wave status line and Wave 3 queue row for DEV-170. — _Requirements: AC-2_
- [x] **Task 1.3**: Add the Legacy workflow migration and design reference section with the pinned legacy source, document map and command rename map. — _Requirements: AC-3, AC-4, AC-5_
- [x] **Task 1.4**: Add the approval divergence and legacy project-management schema delta to that section. — _Requirements: AC-6, AC-7_
- [x] **Task 1.5**: Update the DEV-225 to DEV-228 spec status headers and Delivered sections. — _Requirements: AC-8_
- [x] **Task 1.6**: Add a test for the charter fields, legacy commit pin and rename-map strings. — _Requirements: AC-9_
- [x] **Task 1.7**: Run the spec tests, architecture review and quality gates. — _Requirements: AC-9_

## 5. Dependencies

DEV-263 and DEV-264 link from the legacy reference section; DEV-267 uses the queue format described there.

## 6. Legacy design notes

The legacy docs are pinned at `sky2464/AgToosa-legacy` commit `3f0ea7a` (v0.3.64). Legacy `/agtoosa-*` workflow commands map to the current `/ag-*` product skills and `/agi-*` engine-track skills; use the new names in all new text and keep the legacy name only inside the historical mapping table. Legacy generated projects use `Docs/` while this repo uses `docs/`.

## Approval

- 2026-12-18: approved by Navid (spec 2e0f90e419d8)
- 2026-12-18: approved by Navid (spec d934a89970ee)

## Amendments

- 2026-12-18: AC-6 updated: spec approval uses the signed CLI record with default approver; deploy and maintenance remain human-only (after approval; needs re-approval)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/Master-Plan.md\").read_text(); assert \"Product | 'AgToosa'\" in t and \"Version | '1.0.0'\" in t"` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/Master-Plan.md\").read_text(); line=next(l for l in t.splitlines() if l.startswith(\"**Status (\")); assert \"Wave 3 'DEV-170'\" in line and \"#27\" in line and \"open\" in line.lower()"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/Master-Plan.md\").read_text(); s=t.split(\"## Legacy workflow migration and design reference\",1)[1]; assert \"sky2464/AgToosa-legacy\" in s and \"v0.3.64\" in s and \"3f0ea7a\" in s and \"/ag-*\" in s and \"/agi-*\" in s and all(x in s for x in (\"AgToosa_Next.md\",\"AgToosa_Spec.md\",\"SPEC-FORMAT.md\",\"AgToosa_Build.md\",\"AgToosa_Ship.md\"))"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/Master-Plan.md\").read_text(); s=t.split(\"## Legacy workflow migration and design reference\",1)[1]; assert \"agtoosa spec approve\" in s and \"git 'user.name'\" in s and \"Sequential Approval Contract\" in s and \"human-only\" in s and \"docs/plan/plan.json\" in s and \"docs/specs/\" in s and \"Active Cycle\" in s"` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -c "from pathlib import Path; fs=list(Path(\"docs/specs\").glob(\"spec-DEV-22[5-8]-*.md\")); assert len(fs)==4; assert all(\"**Status:** ✅ Done\" in p.read_text() and \"Delivered\" in p.read_text() for p in fs)"` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_master_plan_reference.py -q` passed (exit 0)
- 2026-12-18 Task 1.7: `.venv/bin/python -m pytest tests/test_master_plan_reference.py tests/test_spec_cli.py -q` passed (exit 0)
