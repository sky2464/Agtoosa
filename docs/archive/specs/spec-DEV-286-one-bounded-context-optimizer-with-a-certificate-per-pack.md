# DEV-286: One bounded context optimizer with a certificate per pack

> **Cycle:** DEV-286  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

`agtoosa query GraphStore --budget 1500` was stopped after 57 seconds at full CPU on this repository (9,156 nodes, 46,513 edges). A stack sample puts the time in `TopologyContextCompiler._compute_pagerank`, which scans every edge list for every node on each of 20 rounds. That default path also ranks by a hand-weighted score and never uses the submodular optimizer, which is reached only by `context compile` in hybrid mode and one MCP tool. The optimizer reports a fixed ratio of 0.632, but greedy plus best-single-item is not the algorithm that proof covers (it needs partial enumeration). In 4,000 random small cases the worst observed ratio was 0.677, so no failure was seen; the claim is unproven, not disproven.

---

## 1. Goal Contract

- Outcome: Every context surface picks code through one optimizer that answers in seconds and states how close to optimal each pack is.
- Success proof: The recorded slow query finishes inside its limit, brute-force tests confirm the certificate, and the commit replay report is checked in.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa query GraphStore --budget 1500` on this repository finishes within 3 seconds, and a test shows PageRank on 10,000 nodes and 50,000 edges finishes within 2 seconds.
- **AC-2**: `agtoosa/graph/metrics.py` and `agtoosa/core/topology_compiler.py` call one shared PageRank function, and a test shows both return equal scores for the same graph.
- **AC-3**: `agtoosa query`, `agtoosa context compile` and the MCP context tools select items through `SubmodularContextOptimizer`; a test at budgets of 500, 1,500 and 6,000 tokens shows each returned pack is within its budget under one shared token estimate.
- **AC-4**: Each pack reports a certified ratio equal to its score divided by an upper bound computed for that pack; across at least 500 brute-forced small cases the certified ratio never exceeds the true ratio.
- **AC-5**: The fixed 0.632 guarantee no longer appears in code, MCP descriptions, Studio text or the Capability Matrix, and DEV-053 contains a dated correction note.
- **AC-6**: A replay script reports, for at least 30 past commits indexed at their parent, the share of changed files present in the pack at 1,500 and 6,000 tokens for the old and new selection; the new selection becomes the default only if its share is not lower at either budget.

## 3. Tasks

- [x] **Task 1.1**: Add the replay script and record the current selection as the baseline.
- [x] **Task 1.2**: Replace both PageRank copies with one function whose work per round is proportional to nodes plus edges; add the size test.
- [x] **Task 1.3**: Add lazy greedy selection and the per-pack upper bound; add brute-force tests.
- [x] **Task 1.4**: Route query, context compile and MCP context tools through the optimizer with one token estimate.
- [x] **Task 1.5**: Remove the fixed guarantee from code, tests, Studio and docs; add the DEV-053 correction.
- [x] **Task 1.6**: Run the replay again, check in the report and set the default from its result.

### Files

- `agtoosa/core/ranking.py`, `agtoosa/core/submodular.py`, `agtoosa/core/context_selection.py`
- `agtoosa/core/context_compiler.py`, `agtoosa/core/topology_compiler.py`, `agtoosa/graph/metrics.py`
- `agtoosa/mcp/server.py`, `agtoosa/cli/main.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`
- `agtoosa/workflow/context_evidence.py`, `agtoosa/graph/web/js/playbooks.js`, `scripts/replay_context_selection.py`

## 4. Dependencies

- None. It complements DEV-282 (measured context benchmark and re-ranker): this story changes how packs are selected, DEV-282 measures them.

## 5. Threat model (STRIDE)

"Token" here means model context size, not a credential.

| Boundary | Threat | Mitigation |
|---|---|---|
| Graph text to context pack | Information disclosure: a secret in indexed text reaches a pack | Existing redaction runs before output; a regression test covers the new path |
| Query to optimizer | Denial of service: a large graph makes a query run for minutes | Work limits in AC-1 |
| Caller identity | Spoofing: not applicable | Local process with the user's own rights |
| Indexed text to ranking | Tampering: text is padded to raise its rank | Affects ranking only; the pack cites each source |
| Pack history | Repudiation: not applicable | Packs are reproducible from graph and query |
| Optimizer rights | Elevation of privilege: not applicable | Pure function with no file or command access |

## Approval

- 2026-12-23: approved by Navid (spec 7c706aab36a4)
- 2026-12-23: approved by Navid (spec 8a4b9a1f69b7)

## Evidence

- 2026-12-23 Task 1.1: `.venv/bin/python -m pytest -q tests/test_replay_context_selection.py` passed (exit 0)
- 2026-12-23 Task 1.2: `.venv/bin/python -m pytest -q tests/test_ranking.py tests/test_verified_core_a.py tests/test_verified_graph_a.py tests/test_metrics.py tests/test_universal_skill.py` passed (exit 0)
- 2026-12-23 Task 1.3: `.venv/bin/python -m pytest -q tests/test_submodular.py tests/test_mathematical_mcp.py tests/test_verified_core_a.py tests/test_universal_skill.py` passed (exit 0)
- 2026-12-23 Task 1.4: `.venv/bin/python -m pytest -q tests/test_context_budget.py tests/test_context_citations.py tests/test_hybrid_rag.py tests/test_lifecycle.py tests/test_scaling.py tests/test_mathematical_mcp.py tests/test_universal_skill.py tests/test_verified_core_a.py tests/test_mcp.py` passed (exit 0)
- 2026-12-23 Task 1.5: `.venv/bin/python -m pytest -q tests/test_submodular.py tests/test_mathematical_mcp.py tests/test_playbooks.py tests/test_master_plan_reference.py` passed (exit 0)
- 2026-12-23 Task 1.6: `.venv/bin/python -m pytest -q tests/test_replay_context_selection.py tests/test_context_budget.py tests/test_ranking.py tests/test_submodular.py` passed (exit 0)
