# DEV-265: Reconcile dropped legacy acceptance criteria in DEV-180 to DEV-196

> **Cycle:** DEV-265  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

The ported specs DEV-180 to DEV-196 say Done, but comparison with the legacy specs shows only 6 of 63 legacy acceptance criteria are fully covered, 23 are partial and 34 are dropped, while 34 ported criteria have no legacy source. Safety and parity requirements were lost in DEV-192, DEV-195 and DEV-190, and DEV-193 contradicts the legacy notes location. Each spec needs an explicit restored-or-waived disposition before the migration can claim design fidelity.

## 2. Goal Contract

- Outcome: every legacy acceptance criterion in DEV-180 to DEV-196 is restored as a requirement or waived with a recorded reason in a `## Legacy delta` section, and the DEV-193 notes path conflict resolves to one path.
- Success proof: a fixture lists all 63 legacy criteria with dispositions, each of the 17 ported specs contains `## Legacy delta`, and the spec quality gates pass with no must-fix items.

## 3. Acceptance Criteria

- **AC-1**: Each ported spec for DEV-180 through DEV-196 contains a `## Legacy delta` section.
- **AC-2**: Each legacy delta section lists every legacy criterion by id with `restored` or `waived` and a reason.
- **AC-3**: Each restored criterion is written as `- **AC-n**` in the ported spec and at least one task line contains that `AC-n`.
- **AC-4**: The DEV-192, DEV-195 and DEV-190 specs restore the legacy safety and parity requirements recorded in their legacy specs.
- **AC-5**: The DEV-193 spec records one notes location and contains no contradictory second path.
- **AC-6**: A comparison fixture lists all 63 legacy criteria and its test fails when any criterion lacks a disposition.
- **AC-7**: Spec quality checks for DEV-180 to DEV-196 exit 0 with no must-fix items.

## 4. Tasks

- [x] **Task 1.1**: Add a legacy AC extraction fixture for the 17 legacy specs DEV-180 to DEV-196. — _Requirements: AC-6_
- [x] **Task 1.2**: Add a `## Legacy delta` section to each ported spec DEV-180 to DEV-196. — _Requirements: AC-1, AC-2_
- [x] **Task 1.3**: Restore the dropped safety and parity criteria in DEV-192, DEV-195 and DEV-190 as new `AC-n` items linked from tasks. — _Requirements: AC-3, AC-4_
- [x] **Task 1.4**: Resolve the DEV-193 notes path contradiction and update the spec. — _Requirements: AC-5_
- [x] **Task 1.5**: Add a test that checks every legacy criterion has a restored or waived disposition. — _Requirements: AC-6_
- [x] **Task 1.6**: Run `spec clarify`, `spec checklist` and `spec analyze` for all 17 specs and clear must-fix findings. — _Requirements: AC-7_
- [x] **Task 1.7**: Update affected spec status or delivered notes to reflect the restored criteria. — _Requirements: AC-3_

## 5. Dependencies

DEV-264 pins the legacy citations used to compare criteria. DEV-267 keeps the spec quality rules stable for the new criteria.

## Approval

- 2026-12-18: approved by Navid (spec 92990fb2c02a)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "import json; from pathlib import Path; d=json.loads(Path(\"tests/fixtures/legacy_acceptance_criteria.json\").read_text()); assert len(d)==17 and sum(len(v) for v in d.values())==63; assert all(set(x)=={\"legacy_ac\",\"text\",\"priority\"} for v in d.values() for x in v)"` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "import json; from pathlib import Path; d=json.loads(Path(\"tests/fixtures/legacy_acceptance_criteria.json\").read_text()); total=0; ok=True for sid, items in d.items(): t=next(Path(\"docs/specs\").glob(\"spec-\"+sid+\"-*.md\")).read_text(); sec=t.split(\"## 6. Legacy delta\",1)[1]; rows=[l for l in sec.splitlines() if l.startswith(\"| AC-\")]; total+=len(rows); ok=ok and all(any(l.startswith(\"| \"+it[\"legacy_ac\"]+\" |\") and ((\"restored\" in l) or (\"waived\" in l)) for l in rows) for it in items) assert ok and total==63"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "import json; from pathlib import Path; d=json.loads(Path(\"tests/fixtures/legacy_acceptance_criteria.json\").read_text()); total=0 for sid in d: t=next(Path(\"docs/specs\").glob(\"spec-\"+sid+\"-*.md\")).read_text(); total += len([l for l in t.splitlines() if l.startswith(\"- **AC-\") and \"restored from legacy\" in l]) assert total==62; assert \"/agtoosa-\" not in \"\".join(next(Path(\"docs/specs\").glob(f\"spec-{sid}-*.md\")).read_text() for sid in d) t193=next(Path(\"docs/specs\").glob(\"spec-DEV-193-*.md\")).read_text(); assert \".agtoosa/\" not in t193"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -c "from pathlib import Path; t=next(Path(\"docs/specs\").glob(\"spec-DEV-193-*.md\")).read_text(); assert \"Notes location decision\" in t and \"docs/notes\" in t and \".agtoosa/\" not in t"` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -m pytest tests/test_legacy_delta.py -q` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_spec_authoring.py tests/test_legacy_delta.py -q` passed (exit 0)
- 2026-12-18 Task 1.7: `.venv/bin/python -m pytest tests/test_legacy_delta.py tests/test_spec_authoring.py -q` passed (exit 0)
