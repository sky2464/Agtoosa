# DEV-238: Tracker sync — GitHub Issues and Linear mirror with proposal-only import

> **Cycle:** DEV-238  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#102](https://github.com/sky2464/Agtoosa/issues/102) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Teams live in a tracker. AgToosa keeps `docs/Master-Plan.md` authoritative, mirrors stories out, and only proposes changes coming in.

**Source:** AgToosa-legacy [docs/AgToosa_TrackerSync.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_TrackerSync.md), [docs/agtoosa-tracker-sync.schema.json](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/agtoosa-tracker-sync.schema.json), [lib/github-issues.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/github-issues.sh), [lib/github-issues-discover.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/github-issues-discover.sh), [lib/github-issues-sync.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/lib/github-issues-sync.sh).

**Already in AgToosa (not to be duplicated):** No tracker integration. The open issues on this repo already use the mirror format, so the format is proven by hand.

---

## 2. Scope

- `agtoosa tracker export` writes a neutral JSON envelope and syncs to GitHub Issues (labels, story id marker, AC checklist) and Linear.
- `tracker import` turns tracker edits into pending proposals; accepted only through `spec amend` or `task`.
- Discovery of existing issues by story-id marker; no duplicates.

---

## 3. Acceptance Criteria

- **AC-1**: Re-running export is idempotent.
- **AC-2**: Import never edits the plan directly.
- **AC-3**: Works offline for the neutral export.

---

## 4. Dependencies

DEV-227.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
