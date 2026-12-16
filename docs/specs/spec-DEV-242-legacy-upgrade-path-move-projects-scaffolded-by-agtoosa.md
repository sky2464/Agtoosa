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

**Source:** AgToosa-legacy migrate/update/lock/transaction libraries; projects scaffolded with it (a Flutter app, a security console, a maintainer routine, a purple-team platform).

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
