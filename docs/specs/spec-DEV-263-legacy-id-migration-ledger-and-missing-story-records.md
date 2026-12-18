# DEV-263: Legacy ID migration ledger and missing story records

> **Cycle:** DEV-263  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

The Master-Plan says legacy ids DEV-159 to DEV-224 are transferred and nothing is pre-retired before the stories carrying their ideas ship, but the repo has no mapping for them. Twenty-five legacy ids (epics and stories) have no spec, no ledger row and no code reference. The legacy specs themselves record the knowledge-engine source-story mapping to the delivered Agtoosa2 DEV-001 to DEV-063 series, and legacy `DEV-199` is never mentioned in this repo. Delivered stories `DEV-200`, `DEV-201` and `DEV-220` have no spec file.

## 2. Goal Contract

- Outcome: `docs/legacy-migration-ledger.md` lists every legacy story and epic id from the legacy 157 to 224 range with its disposition, new story ids and source reference, and `docs/Master-Plan.md` links the ledger; delivered stories without specs get spec records or recorded notes.
- Success proof: a test reads the legacy id list and fails when the ledger misses an id; spec quality checks pass; every legacy id has one disposition row.

## 3. Acceptance Criteria

- **AC-1**: `docs/legacy-migration-ledger.md` lists every legacy story and epic id in the 157 to 224 range with disposition, new ids and a source reference.
- **AC-2**: The ledger lists the mapping from legacy knowledge-engine ids 159 to 179 to the delivered new-repo story ids 001 to 063.
- **AC-3**: The ledger records legacy `DEV-199` with an explicit status.
- **AC-4**: `docs/Master-Plan.md` contains a link to the ledger and lists a status for every transferred legacy id.
- **AC-5**: Stories `DEV-200`, `DEV-201` and `DEV-220` each contains a spec file under `docs/specs/` or a delivered note in the Master-Plan linking to `docs/specs/`.
- **AC-6**: A test reads the legacy master-plan id list and fails when the ledger misses an id.

## 4. Tasks

- [x] **Task 1.1**: Create `docs/legacy-migration-ledger.md` with one row per legacy id from the legacy epic and backlog tables. — _Requirements: AC-1_
- [x] **Task 1.2**: Copy the knowledge-engine source-story mappings from the legacy specs into ledger rows for legacy ids 159 to 179. — _Requirements: AC-2_
- [x] **Task 1.3**: Add rows for the four legacy epics and for legacy `DEV-199`. — _Requirements: AC-1, AC-3_
- [x] **Task 1.4**: Update `docs/Master-Plan.md` with the ledger link and a transferred-id status summary. — _Requirements: AC-4_
- [x] **Task 1.5**: Add spec records for `DEV-200`, `DEV-201` and `DEV-220` (delivered notes or short specs). — _Requirements: AC-5_
- [x] **Task 1.6**: Add a test that checks every legacy id in the ledger and every ledger reference resolves. — _Requirements: AC-6_
- [x] **Task 1.7**: Run the spec and platform tests and quality gates. — _Requirements: AC-6_

## 5. Dependencies

DEV-262 defines the legacy reference section and linked source pin.

## Approval

- 2026-12-18: approved by Navid (spec 081502e27fb5)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/legacy-migration-ledger.md\").read_text(); rows=[l for l in t.splitlines() if l.startswith(\"| DEV-\")]; assert len(rows)==68; ids={r.split(\"|\")[1].strip() for r in rows}; assert {f\"DEV-{n}\" for n in range(157,225)} <= ids"` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/legacy-migration-ledger.md\").read_text(); s=t.split(\"## Knowledge-engine source-story map\",1)[1]; assert \"| DEV-159 | DEV-001,\" in s and \"| DEV-179 |\" in s; assert sum(1 for l in s.splitlines() if l.startswith(\"| DEV-\"))==21"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/legacy-migration-ledger.md\").read_text(); assert all(x in t for x in (\"DEV-157\",\"DEV-158\",\"DEV-197\",\"DEV-198\",\"DEV-199\")); assert \"superseded by the AgToosa v1.0.0 Python\" in t"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/Master-Plan.md\").read_text(); s=t.split(\"### Legacy id migration ledger\",1)[1]; assert \"legacy-migration-ledger.md\" in s; assert all(f\"DEV-{n}\" in s for n in range(157,225))"` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -c "from pathlib import Path; root=Path(\".\"); files=[\"docs/specs/spec-DEV-200-hook-guard-layer.md\",\"docs/specs/spec-DEV-201-workflows-as-on-demand-skills.md\",\"docs/specs/spec-DEV-220-ag2sa-defect-fixes.md\"]; assert all((root/f).is_file() and \"**Status:** ✅ Done\" in (root/f).read_text() for f in files); plan=(root/\"docs/Master-Plan.md\").read_text(); assert all(Path(f).name in plan for f in files)"` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_legacy_migration_ledger.py -q` passed (exit 0)
- 2026-12-18 Task 1.7: `.venv/bin/python -m pytest tests/test_legacy_migration_ledger.py tests/test_spec_cli.py -q` passed (exit 0)
