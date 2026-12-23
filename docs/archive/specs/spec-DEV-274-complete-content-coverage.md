# DEV-274: Complete content coverage: PDF, image, audio and manual-record preservation (EPIC-002 DEV-067/066 remainder)

> **Cycle:** DEV-274  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

PDF is reported unsupported, image/OCR and audio/video adapters do not exist, fetched bodies are not distinguished from URL placeholders, and manual lifecycle and evidence records are not proven to survive clean rebuilds and backed-up migrations.

---

## 1. Goal Contract

- Outcome: Every enabled format returns retrievable content with source-bound citations or an explicit unsupported, partial or error result, and manual records survive rebuilds.
- Success proof: Real-format fixtures, egress and error-path tests pass offline, and agtoosa graph build then agtoosa review --strict is green.

## 2. Acceptance Criteria

- **AC-1**: An optional PDF adapter returns text with page citations and states its parsing limits; without the dependency it returns an unsupported diagnostic.
- **AC-2**: Optional image/OCR and audio/video transcription adapters use the semantic gateway, keep region or time citations and model/provider provenance, and cache by content hash plus adapter, provider, model and prompt version.
- **AC-3**: Fetched bodies are distinguished from URL metadata and error placeholders; URL schemes, redirects, workspace paths, response sizes and processing limits are validated.
- **AC-4**: Partial or failed ingestion never counts as complete, and offline installs make no implicit cloud request, proven by an egress test.
- **AC-5**: Manual lifecycle and evidence records and user configuration survive a clean rebuild and a backed-up migration.

## 3. Tasks

- [x] **Task 1.1**: Add the optional PDF adapter with page citations, limits and unsupported diagnostics.
- [x] **Task 1.2**: Add optional image/OCR and audio/video adapters through the semantic gateway with content-hash caching and provenance.
- [x] **Task 1.3**: Separate fetched bodies from URL placeholders and add URL, redirect, path and size validation.
- [x] **Task 1.4**: Add egress and error-path tests proving offline use and no partial-as-complete results.
- [x] **Task 1.5**: Preserve manual records and configuration through clean rebuilds and backed-up migrations, with tests.
- [x] **Task 1.6**: Update docs/knowledge-coverage.md and tick the matching EPIC-002 boxes.

## 4. Dependencies

- DEV-273 not required; DEV-270 to DEV-272 recommended first.

## Evidence

- 2026-12-20 Task 1.1: `python -m pytest tests/test_derived_content.py -q` passed (exit 0)
- 2026-12-20 Task 1.2: `python -m pytest tests/test_derived_content.py tests/test_knowledge.py -q` passed (exit 0)
- 2026-12-20 Task 1.3: `python -m pytest tests/test_url_ingestion.py -q` passed (exit 0)
- 2026-12-20 Task 1.4: `python -m pytest tests/test_offline_egress.py -q` passed (exit 0)
- 2026-12-20 Task 1.5: `python -m pytest tests/test_manual_preservation.py -q` passed (exit 0)
- 2026-12-20 Task 1.6: `python -m pytest tests/test_offline_egress.py tests/test_manual_preservation.py -q` passed (exit 0)

## Approval

- 2026-12-21: approved by Navid (spec 26854ef73261)
