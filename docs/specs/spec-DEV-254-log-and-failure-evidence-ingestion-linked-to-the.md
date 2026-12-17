# DEV-254: Log and failure evidence ingestion linked to the graph

> **Cycle:** DEV-254  
> **Wave:** 4 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#118](https://github.com/sky2464/Agtoosa/issues/118) — Epic #86 — evidence and context  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Agents debug from logs and CI failures. Vector shows how: mine templates, search by keyword immediately and by vector as embeddings finish, and expose it as a tool.

**Source:** Vector log RAG evidence engine (Drain3 template mining, BM25 first then hybrid, MCP and skills).

**Already in AgToosa (not to be duplicated):** Observability ingests OpenTelemetry spans; logs, stack traces and CI failures are not linked to code.

---

## 2. Scope

- `agtoosa ingest log|ci` parses logs and test failures into templates with counts and first/last seen, stdlib only.
- Link templates to symbols through stack frames and file paths; show them in impact and context packs.
- Staged search: keyword results immediately, semantic when ready; MCP tool for evidence queries.

---

## 3. Acceptance Criteria

- **AC-1**: A CI failure log maps to the failing function in the graph.
- **AC-2**: Template mining is deterministic.
- **AC-3**: Secrets in logs are redacted before storage.

---

## 4. Dependencies

DEV-255, existing hybrid RAG.

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
