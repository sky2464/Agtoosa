# DEV-283: Scan any repository into a graph

> **Cycle:** DEV-283
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

`agtoosa onboard` sets up a repository the user already owns and works in. There is no read-only scan that builds a graph and report for a project Agtoosa will not modify, such as a client repository or a dependency.

---

## 1. Goal Contract

- Outcome: `agtoosa scan <path or git url>` builds a graph of any repository without changing it, and prints an actionable report.
- Success proof: `tests/test_scan.py` scans a fixture repo, leaves it byte-identical, and produces a graph and a report that pass a schema check.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa scan` accepts a local path or an HTTPS git URL (shallow, optional ref), writes its graph and report outside the target (default `~/.agtoosa/scans/<id>/`), and never writes into the target.
- **AC-2**: The scan detects languages, frameworks, entrypoints, services and tests; reports coverage per language with honest unknowns (DEV-065 capability reporting).
- **AC-3**: The report lists architecture cycles, layer and dependency hotspots, dead code candidates, risky files, test gaps and a suggested spec backlog, each with citations.
- **AC-4**: `--json`, `--serve` (Studio on the scan graph) and MCP access to a scan are supported; `agtoosa scan --adopt` hands off to `onboard` only on explicit request.

## 3. Tasks

- [x] **Task 1.1**: Add `agtoosa/workflow/scan.py` and `cli/scan_cmd.py` using a separate graph database path.
- [x] **Task 1.2**: Add the report builder and a spec-backlog suggester over graph data.
- [x] **Task 1.3**: Add Studio and MCP access to scan graphs.
- [x] **Task 1.4**: Tests: read-only guarantee, URL and ref handling, unsupported languages, large repo limits.

## 4. Dependencies

DEV-278, DEV-284. Pillar: Pillar 5: AI scanner for other projects.

## 5. Evidence

`tests/test_scan.py` (20 cases: byte-identical target, schema check, URL and ref rules, limits, unsupported languages, read-only Studio and MCP, adopt on request only). Implementation: `agtoosa/workflow/scan.py`, `scan_report.py`, `cli/scan_cmd.py`.

Use: `agtoosa scan <path or url> [--ref R] [--json] [--serve] [--adopt]`, `agtoosa scan --list`, `agtoosa mcp --scan <id>`.

## Approval

- 2026-12-23: approved by Navid (spec ce2de19d7789)
