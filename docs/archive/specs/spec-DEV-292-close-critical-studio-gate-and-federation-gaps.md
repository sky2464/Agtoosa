# DEV-292: Close critical Studio, gate and federation gaps

> **Cycle:** DEV-292  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

A review of the whole codebase found six critical defects. A web page in another tab could make Studio change files. Patches and rollbacks could write outside the workspace. Repository text ran as script in Studio, and a script error stopped its tabs. Federation sync deleted the workspace's own graph. Installing hooks replaced hooks the user already had. The architecture gate approved code it had not examined.

The fixes were written before the spec-to-code drift gate (DEV-279) existed, so this spec records and owns them. DEV-291 depends on them, because approval buttons must not ship in a Studio that accepts cross-site requests.

---

## 1. Goal Contract

- Outcome: Studio accepts changes only from its own pages, federation leaves the workspace graph intact, user hooks survive, and the gate never approves what it did not examine.
- Success proof: The five test files named under Files pass, and `agtoosa review --strict` approves the change.

## 2. Acceptance Criteria

- **AC-1**: Studio returns 403 for a request with a foreign `Origin` or `Host`, returns 415 for a change that is not JSON, accepts changes only from this machine, and sends no cross-origin access header; a read-only scan Studio applies the same checks and refuses every change.
- **AC-2**: Patches, decoupling and rollbacks reject paths outside the workspace and paths in `.git/` or `.agtoosa/`.
- **AC-3**: The Studio script loads without an error, and repository text is shown as text, never run as markup or code.
- **AC-4**: Syncing or removing a federated repository leaves workspace nodes and edges unchanged, and a federated repository that uses the same story ids never replaces a workspace story or owns workspace code.
- **AC-5**: Installing Agtoosa's Git hooks never overwrites a hook the user already had, and each installed gate hook runs a graph build before its check.
- **AC-6**: The strict gate reports layer violations and import cycles between files, and blocks on a missing or stale graph, a check that crashes, or an unparsed code file.

## 3. Tasks

- [x] **Task 1.1**: Add request checks to the Studio server and combine them with read-only scan mode (AC-1).
- [x] **Task 1.2**: Contain patch, decouple and rollback paths (AC-2).
- [x] **Task 1.3**: Repair the Studio script and escape repository text (AC-3).
- [x] **Task 1.4**: Store federated nodes under their own ids and keep their stories out of the project chain and spec ownership (AC-4).
- [x] **Task 1.5**: Keep existing hooks and rebuild before the gate (AC-5).
- [x] **Task 1.6**: Check imports between files and refuse to approve an unexamined graph (AC-6).

### Files

- `agtoosa/graph/server.py`, `agtoosa/graph/store.py`, `agtoosa/graph/visualizer.py`, `agtoosa/graph/project_graph.py`, `agtoosa/graph/web/js/`
- `agtoosa/federation/manager.py`, `agtoosa/parser/__init__.py`, `agtoosa/parser/python_parser.py`, `agtoosa/parser/resolver.py`
- `agtoosa/review/freshness.py`, `agtoosa/review/guard.py`, `agtoosa/review/intelligence.py`, `agtoosa/review/module_graph.py`, `agtoosa/core/findings.py`
- `agtoosa/refactor/engine.py`, `agtoosa/watcher/hooks.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/guard_cmd.py`
- `tests/test_studio_security.py`, `tests/test_studio_scripts.py`, `tests/test_federation_isolation.py`, `tests/test_hook_preservation.py`, `tests/test_gate_truth.py`

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Browser to local API | Spoofing: another site sends a change | Host, Origin, content-type and local-machine checks (AC-1) |
| Patch path to files | Tampering: a crafted path writes outside the workspace | Path containment and protected folders (AC-2) |
| Repository text to page | Elevation of privilege: text runs as script in Studio | Text is escaped in every view (AC-3) |
| Studio API to other sites | Information disclosure: another site reads the graph | No cross-origin header, and foreign requests are refused (AC-1) |
| Federated repository to graph | Tampering: a repository overwrites workspace records | Separate ids and paths (AC-4) |
| Gate verdict | Repudiation: a verdict hides what was not examined | Stale, missing and unparsed inputs are findings (AC-6) |
| Local server | Denial of service: not addressed here | Studio listens on this machine by default |

Logging: refusals are returned to the caller with a reason. No new log is written.

## 4. Dependencies

- Builds on DEV-278, DEV-279, DEV-283 and DEV-284 (delivered). Required by DEV-291.

## Approval

- 2026-12-23: approved by Navid (spec 2a5b39328f71)
- 2026-12-23: approved by Navid (spec f8cf3f92f5b4)

## Evidence

- 2026-12-23 Task 1.1: `python -m pytest -q tests/test_studio_security.py` passed (exit 0)
- 2026-12-23 Task 1.2: `python -m pytest -q tests/test_studio_security.py` passed (exit 0)
- 2026-12-23 Task 1.3: `python -m pytest -q tests/test_studio_scripts.py` passed (exit 0)
- 2026-12-23 Task 1.4: `python -m pytest -q tests/test_federation_isolation.py` passed (exit 0)
- 2026-12-23 Task 1.5: `python -m pytest -q tests/test_hook_preservation.py` passed (exit 0)
- 2026-12-23 Task 1.6: `python -m pytest -q tests/test_gate_truth.py` passed (exit 0)
