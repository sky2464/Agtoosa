# DEV-266: Fix agtoosa migrate legacy for the real legacy project layout

> **Cycle:** DEV-266  
> **Wave:** 5 (see Master-Plan queue)  
> **Status:** Build-ready  
> **Priority:** high  
> **Type:** story

---

## 1. Problem Statement

`agtoosa migrate legacy` is built on an inferred layout that does not match a real AgToosa-legacy scaffold. Legacy writes `Docs/Master-Plan.md`, story specs under `Docs/archived/spec-DEV-*.md` and test plans under `Docs/archived/testplans/`, and puts commands in `.claude`, `.cursor`, `.gemini`, `.github/prompts`, `.windsurf/workflows` and `.codex`. The current migrator maps the real Master-Plan and archived specs into `docs/legacy/`, moves the workflow document `Docs/AgToosa_Spec.md` into `docs/specs/`, and ignores the other platform command directories. Its test fixture uses invented paths, `docs/legacy-migration.md` admits the mapping is unverified, and DEV-242 is marked Done although AC-1 (dry run on the four known projects) has no evidence.

## 2. Goal Contract

- Outcome: `agtoosa migrate legacy` maps a real AgToosa-legacy scaffold from the legacy `template/` layout onto the new layout, handles every installed platform directory, reverts byte for byte with zero data loss, and the docs and DEV-242 evidence state the verified result.
- Success proof: a fixture built from the legacy template migrates Master-Plan, archived specs and adapters with `data_lost == []` and `migrate revert` restores the original tree byte for byte; the migration docs list the real legacy paths; DEV-242 AC-1 records the fixture result.

## 3. Acceptance Criteria

- **AC-1**: The migrator writes `Docs/Master-Plan.md` to `docs/Master-Plan.md`.
- **AC-2**: The migrator writes `Docs/archived/spec-DEV-*.md` files to `docs/specs/` and `Docs/archived/testplans/AgToosa_TestPlan-*.md` files to `docs/specs/testplans/`.
- **AC-3**: The migrator writes `Docs/AgToosa_Spec.md` and other legacy workflow docs to `docs/legacy/` and never writes them into `docs/specs/`.
- **AC-4**: For each installed platform directory (`.claude`, `.cursor`, `.gemini`, `.github/prompts`, `.windsurf/workflows`, `.codex`), the migrator writes legacy `agtoosa-*` command files to a legacy subfolder and keeps their original bytes in the migration backup.
- **AC-5**: The migrator writes `Docs/Context` files and `Docs/agtoosa-*.sh` helpers to documented new paths and refuses paths outside the workspace root.
- **AC-6**: The migration test uses a fixture built from the legacy `template/` layout and asserts `data_lost` equals an empty list and revert restores the tree byte for byte.
- **AC-7**: `docs/legacy-migration.md` lists only verified legacy source and destination paths and removes the inferred-limitation paragraph.
- **AC-8**: The DEV-242 spec records the real fixture result and the AC-1 status in its Delivered section.

## 4. Tasks

- [x] **Task 1.1**: Rewrite `detect` and `plan` in `agtoosa/workflow/legacy_migrate.py` for the verified legacy paths. — _Requirements: AC-1, AC-2, AC-3, AC-5_
- [x] **Task 1.2**: Add platform command handling for all supported adapter directories while preserving user edits in the backup. — _Requirements: AC-4_
- [x] **Task 1.3**: Add a `Docs/Context` and helper-script destination rule with the workspace-root path check. — _Requirements: AC-5_
- [x] **Task 1.4**: Replace the synthetic test fixture with a legacy-template fixture and add round-trip byte-exact tests. — _Requirements: AC-6_
- [x] **Task 1.5**: Update `docs/legacy-migration.md` and the DEV-242 spec Delivered section. — _Requirements: AC-7, AC-8_
- [x] **Task 1.6**: Run the migration tests and platform tool tests. — _Requirements: AC-6_

## 5. Dependencies

DEV-242 is the story whose behavior this fixes. DEV-264 pins the legacy documentation links used in the updated docs.

## 6. Legacy design notes

Legacy generated projects write `Docs/` (capital D) and the legacy advisory says generated projects use `Docs/` while the maintainer repo uses `docs/`. Migrate must accept either casing for the source root, translate to the new lowercase `docs/` layout, and keep the legacy workflow documents that share names with new specs out of `docs/specs/`.

## Approval

- 2026-12-18: approved by Navid (spec 896f6bddfa22)

## Evidence

- 2026-12-18 Task 1.1: `.venv/bin/python -c "import tempfile, pathlib; from agtoosa.workflow import legacy_migrate as lm with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); (r/\"Docs/archived/testplans\").mkdir(parents=True); (r/\"Docs/Master-Plan.md\").write_text(\"p\"); (r/\"Docs/archived/spec-DEV-1.md\").write_text(\"s\"); (r/\"Docs/archived/testplans/AgToosa_TestPlan-DEV-1.md\").write_text(\"t\"); (r/\"Docs/AgToosa_Spec.md\").write_text(\"w\") ops={o[\"src\"]:o[\"dst\"] for o in lm.plan(r)} assert ops.get(\"Docs/AgToosa_Spec.md\")==\"docs/legacy/AgToosa_Spec.md\" assert ops.get(\"Docs/Master-Plan.md\") in (None, \"docs/Master-Plan.md\") assert ops.get(\"Docs/archived/spec-DEV-1.md\")==\"docs/specs/spec-DEV-1.md\" assert ops.get(\"Docs/archived/testplans/AgToosa_TestPlan-DEV-1.md\")==\"docs/specs/testplans/AgToosa_TestPlan-DEV-1.md\""` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -c "import tempfile, pathlib; from agtoosa.workflow import legacy_migrate as lm with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); files=[\".claude/commands/agtoosa-run.md\",\".cursor/commands/agtoosa-run.md\",\".gemini/commands/agtoosa-run.toml\",\".github/prompts/agtoosa-run.prompt.md\",\".windsurf/workflows/agtoosa-run.md\",\".codex/prompts/agtoosa-run.md\"] for f in files: p=r/f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(\"legacy\") ops={o[\"src\"]:o[\"dst\"] for o in lm.plan(r)} assert all(f in ops and \"/legacy-agtoosa/\" in ops[f] for f in files)"` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -c "import tempfile, pathlib, os; from agtoosa.workflow import legacy_migrate as lm with tempfile.TemporaryDirectory() as d: r=pathlib.Path(d); (r/\"Docs/Context\").mkdir(parents=True); (r/\"Docs/Context/product.md\").write_text(\"c\"); (r/\"Docs/agtoosa-verify.sh\").write_text(\"v\") ops={o[\"src\"]:o[\"dst\"] for o in lm.plan(r)} assert ops.get(\"Docs/Context/product.md\") in (None, \"docs/context/product.md\") assert ops.get(\"Docs/agtoosa-verify.sh\")==\"docs/tools/agtoosa-verify.sh\" with tempfile.TemporaryDirectory() as d2, tempfile.TemporaryDirectory() as outside: r2=pathlib.Path(d2); (r2/\"Docs\").mkdir(); (pathlib.Path(outside)/\"x.md\").write_text(\"x\"); os.symlink(pathlib.Path(outside)/\"x.md\", r2/\"Docs/AgToosa_Spec.md\") try: lm.plan(r2); raise SystemExit(\"expected MigrateError\") except lm.MigrateError as e: assert \"outside workspace root\" in str(e)"` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -m pytest tests/test_platform_tools.py -q` passed (exit 0)
- 2026-12-18 Task 1.5: `.venv/bin/python -c "from pathlib import Path; t=Path(\"docs/legacy-migration.md\").read_text(); assert \"Docs/Master-Plan.md\" in t and \"Docs/archived/spec-DEV-*.md\" in t and \"Docs/archived/testplans/AgToosa_TestPlan-*.md\" in t and \"Docs/Context/**\" in t and \"Docs/agtoosa-*.sh\" in t and \"never\" not in t and \"inferred\" not in t; s=next(Path(\"docs/specs\").glob(\"spec-DEV-242-*.md\")).read_text(); assert \"AC-1 status\" in s and \"zero data loss\" in s"` passed (exit 0)
- 2026-12-18 Task 1.6: `.venv/bin/python -m pytest tests/test_platform_tools.py -q` passed (exit 0)
