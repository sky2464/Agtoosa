# DEV-255: Cited context packets — `context explain`, freshness and coverage diagnostics

> **Cycle:** DEV-255  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done    
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#119](https://github.com/sky2464/Agtoosa/issues/119) — Epic #86 — evidence and context  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

A context pack is only trustworthy if each item says where it came from, why it was included and whether it is stale. Kernaloom also measured packs against plain search with token accounting.

**Source:** Kernaloom cited context packets and 20-task evaluation with plain-search baseline.

**Already in AgToosa (not to be duplicated):** `context compile` packs within a budget; items have no citations or freshness, and there is no explain mode.

---

## 2. Scope

- Every pack item carries file, line range, revision and inclusion reason (score and path).
- `agtoosa context explain <task>` shows what was included, excluded and why; freshness flags items changed since the graph build.
- Coverage diagnostics: unresolved imports, unsupported languages, files over limit.
- Keep a small rubric of tasks with a plain-search baseline and token accounting in CI (links to DEV-064 evaluation).

---

## 3. Acceptance Criteria

- **AC-1**: Every item in a pack has a citation that resolves.
- **AC-2**: Stale items are flagged after an edit without rebuild.
- **AC-3**: Rubric report shows pack tokens versus baseline.

---

## 4. Dependencies

DEV-245, EPIC-002 DEV-064.

---

## 5. Delivered

See [context-packets.md](../context-packets.md). Tests: `tests/test_context_citations.py`.
