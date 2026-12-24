# DEV-284: Safe scanning of untrusted repositories

> **Cycle:** DEV-284
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

A scanner that reads code it does not own is an attack surface: hostile paths, symlinks, huge files, secrets, and prompt injection in comments or docs that agents later read.

---

## 1. Goal Contract

- Outcome: Scanning a hostile repository cannot execute its code, escape its directory, leak secrets or steer an agent.
- Success proof: `tests/test_scan_safety.py` covers each hostile fixture and every case ends with no execution, no escape and redacted output.

## 2. Acceptance Criteria

- **AC-1**: The scanner only reads files: no build, install, hooks, scripts or package managers run in the target; git is invoked with hooks and filters disabled.
- **AC-2**: Symlinks, `..` paths, device files, oversized files and binary blobs are skipped with a counted reason, enforcing the workspace boundary; total size, file count and time limits are configurable.
- **AC-3**: Secrets and PII are redacted before they reach the graph, report or any model; scan content handed to agents is marked untrusted per `docs/untrusted-input.md`.
- **AC-4**: Network is limited to the clone host; URLs to private or link-local addresses are refused.

## 3. Tasks

- [x] **Task 1.1**: Add the read-only filesystem walker and limits to the scanner.
- [x] **Task 1.2**: Reuse redaction and untrusted-input markers; add the URL allow rules.
- [x] **Task 1.3**: Add hostile fixtures: symlink loop, path escape, huge file, secret, prompt-injection text.
- [x] **Task 1.4**: Document the threat model in `docs/threat-model-scanning.md`.

## 4. Dependencies

None. Lands before DEV-283 is released. Pillar: Pillar 5: AI scanner for other projects.

## 5. Evidence

`tests/test_scan_safety.py` (27 cases: hostile tree, loop, limits, redaction, fencing, URL rules, hardened git, federation).

## Approval

- 2026-12-23: approved by Navid (spec fcc0a3de9596)
