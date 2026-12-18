# DEV-234: Registry, catalog and official packs with verified install

> **Cycle:** DEV-234  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#98](https://github.com/sky2464/Agtoosa/issues/98) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Domain knowledge should be installable: curated packs and presets, discovered through a catalog, installed with preview, consent and checksum verification.

**Source:** AgToosa-legacy [docs/AgToosa_Registry.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Registry.md), [docs/AgToosa_Catalog.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Catalog.md), [packs/official-api/manifest.json](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/packs/official-api/manifest.json); official packs api, infra, react, security and web; community registry index.

**Already in AgToosa (not to be duplicated):** The public `agtoosa-registry` index and Homebrew tap exist; the Python CLI has no `registry` or `catalog` commands.

---

## 2. Scope

- `agtoosa registry list|search|install` with preview, explicit consent and SHA-256 verification; optional signature check.
- `agtoosa catalog` browses extensions (single packs) and presets (ordered, pinned sets).
- Port the five official packs; author guide for third-party packs and extensions.

---

## 3. Acceptance Criteria

- **AC-1**: Install refuses on checksum mismatch.
- **AC-2**: Offline mode lists installed packs only, documented in a network matrix.
- **AC-3**: Official packs install and pass render tests.

---

## 4. Dependencies

DEV-233, #48 connectors on demand, #67 skill library.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
