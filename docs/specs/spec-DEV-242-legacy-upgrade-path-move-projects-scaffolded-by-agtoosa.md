# DEV-242: Legacy upgrade path — move projects scaffolded by AgToosa-legacy onto AgToosa

> **Cycle:** DEV-242  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#106](https://github.com/sky2464/Agtoosa/issues/106) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Retiring the Bash generator requires that every project it scaffolded can move without losing its Master-Plan, specs, context files or customisations.

**Source:** AgToosa-legacy [lib/migrate.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/migrate.sh), [lib/update.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/update.sh), [lib/lock.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/lock.sh), [lib/transaction.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/transaction.sh) and projects scaffolded with the legacy generator.

**Already in AgToosa (not to be duplicated):** None. Epic #82 lists this as a checkbox without a story.

---

## 2. Scope

- `agtoosa migrate legacy` detects `Docs/AgToosa_*`, `.claude/commands/agtoosa-*`, Master-Plan and context files; maps them to the Python layout.
- Dry-run report, backup, then apply; reversible.
- Replace legacy command files with the new adapters; keep user edits.

---

## 3. Acceptance Criteria

- **AC-1**: Dry run on each of the four known projects lists every change.
- **AC-2**: Apply then revert restores the original tree byte for byte.
- **AC-3**: No project data lost.

---

## 4. Dependencies

DEV-226, DEV-233. Gate for archiving AgToosa-legacy.

---

## 5. Delivered

Docs: docs/legacy-migration.md. Tests: tests/test_platform_tools.py.

DEV-266 update: verified against a legacy-template fixture with docs/Master-Plan.md, docs/specs, docs/specs/testplans, docs/context, docs/tools and all platform legacy-agtoosa folders; apply reported zero data loss and revert restored the tree byte for byte. AC-1 status: verified on the template fixture; the four external projects were not available in this workspace.
