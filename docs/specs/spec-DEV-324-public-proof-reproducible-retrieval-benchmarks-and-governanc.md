# DEV-324: Public proof: reproducible retrieval benchmarks and governance docs

> **Cycle:** DEV-324  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; IDs DEV-320..DEV-324 are the next free numbers (DEV-319 already exists).
- Zero-dependency core (`project.dependencies = []`) and the tier rules in `agtoosa/review/intelligence.py` bind every task: new heavy code sits behind an optional extra and Tier 2 never imports Tier 1.
- Provenance already exists as `EXTRACTED`/`INFERRED` in `agtoosa/core/model.py` and `agtoosa/semantic/guard.py`; specs reuse it rather than adding a new scheme.
- `agtoosa/benchmark/` holds a regression harness, baselines, a claims ledger (`claims.py`, which checks that doc claims match measured values) and `context_bench.py` (token and call comparison against raw search).
- There is no public retrieval-quality benchmark on standard memory datasets, and no governance docs (`SECURITY.md`, `SUPPORT.md`, `RELEASING.md`, `CODE_OF_CONDUCT.md`, `VISION_VALUES.md`, `BENCHMARKS.md`).

### Asked and answered

- **Q1**: How should the five gap categories map to specs? — **Answer:** 5 specs, drop hosted connectors (Sentry/Jira-style ticket ingest is out of scope as non-local).
- **Q2**: Which math should be pinned for communities and path confidence? — **Answer:** Leiden refinement on the existing modularity Q; path confidence = minimum edge confidence (weakest hop), stdlib only.

### Assumptions

- Datasets: LoCoMo (n=300) and LongMemEval-S (n=50), downloaded on demand to a cache, never vendored.
- Metrics: recall@k = |relevant within top k| / |relevant|, averaged per question; QA accuracy is judged by a model checked against a second judge, with Cohen's kappa = (p_o - p_e) / (1 - p_e) reported; scoring is rejected if kappa < 0.6.
- Every published number is written into the claims ledger, so `agtoosa benchmark` fails if docs drift from measured values.
- The README is translated into 5 languages first (fa, zh, es, de, ja).
- Out of scope: hosted ticket/incident connectors and any cloud service.

## 1. Goal Contract

- Outcome: Publish reproducible retrieval-quality benchmarks against standard memory datasets and the community docs that make Agtoosa trustworthy.
- Success proof: `agtoosa benchmark retrieval --dataset locomo --k 10` writes a report, `claims.py` confirms that `BENCHMARKS.md` matches it, and `python -m pytest tests/test_retrieval_bench.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa benchmark retrieval --dataset {locomo,longmemeval} --k N` reports recall@k, with a fixed seed and a pinned dataset hash.
- **AC-2**: QA mode reports accuracy, judge agreement and Cohen's kappa; the run fails when kappa < 0.6.
- **AC-3**: `BENCHMARKS.md` is generated from the report, and the claims ledger fails CI on drift.
- **AC-4**: A link-check test confirms `SECURITY.md`, `SUPPORT.md`, `RELEASING.md`, `CODE_OF_CONDUCT.md` and `VISION_VALUES.md` exist and that the README links them and the 5 translations, failing on any missing file.
- **AC-5**: `tests/test_retrieval_bench.py` runs on a 10-question synthetic fixture and fails if any socket is opened.

## 3. Tasks

- [x] **Task 5.1**: Do: add the retrieval benchmark with dataset loaders, recall@k and kappa. Change only: `agtoosa/benchmark/retrieval_bench.py`, `agtoosa/cli/tooling_cmds.py`, `tests/test_retrieval_bench.py`. Leave alone: the regression harness. Test: the synthetic fixture with known recall and kappa. Done when: `python -m pytest tests/test_retrieval_bench.py -q` passes. (AC-1, AC-2, AC-5)
- [x] **Task 5.2**: Do: generate `BENCHMARKS.md` and wire it into the claims ledger. Change only: `agtoosa/benchmark/claims.py`, `BENCHMARKS.md`, `tests/test_benchmark_claims.py`. Leave alone: existing ledger entries. Test: a drift case fails. Done when: `python -m pytest tests/test_benchmark_claims.py -q` passes. (AC-3)
- [x] **Task 5.3**: Do: add the governance docs and README translations. Change only: `SECURITY.md`, `SUPPORT.md`, `RELEASING.md`, `CODE_OF_CONDUCT.md`, `VISION_VALUES.md`, `README.md`, `docs/i18n/README.fa.md`, `docs/i18n/README.zh.md`, `docs/i18n/README.es.md`, `docs/i18n/README.de.md`, `docs/i18n/README.ja.md`. Leave alone: `docs/specs/`. Test: link check. Done when: `python -m pytest tests/test_docs_links.py -q` passes. (AC-4)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| dataset download | Tampering via swapped dataset | pinned SHA-256, refuse mismatch |
| judge model API | Info disclosure of API token | token from env only, redacted in logs and reports |
| report -> BENCHMARKS.md | Repudiation of numbers | claims ledger and seed recorded |
| network | DoS or hang | timeouts, opt-in flag `--allow-network` |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with seed and engine provenance |
| all boundaries | Information disclosure | redaction and workspace-boundary checks |
| all boundaries | Denial of service | size, duration and timeout limits |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell, no setuid |

## Observability

- Each adapter run logs one structured line (adapter, file path relative to workspace, status, duration_ms), never content, secrets or PII; failures are counted in `agtoosa doctor` output.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/core/untrusted.py`: `validate_publish`
  - Called by: `cmd_ci_guard` in `agtoosa/cli/hygiene_cmds.py`
  - Tests: `test_publish_after_force_push_is_refused` in `tests/test_untrusted_and_compliance_docs.py`
- `agtoosa/graph/store.py`: `publish_atomic_snapshot`, `publish_index_run`, `publish_project_records`
  - Called by: `ingest_project_records` in `agtoosa/graph/project_graph.py`, `index_workspace` in `agtoosa/parser/__init__.py`
  - Tests: `test_publish_atomic_snapshot` in `tests/test_snapshot_integrity.py`, `test_store_repo_removal_and_publication` in `tests/test_verified_graph_a.py`
- `agtoosa/security/safe_git.py`: `_is_public`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/spec_drift.py`: `public_view`, `proof_pairs`
  - Called by: `_drift` in `agtoosa/cli/spec_cmd.py`, `_spec_links` in `agtoosa/graph/project_graph.py`, `check_spec_drift` in `agtoosa/review/intelligence.py` and 1 more
  - Tests: `test_proof_pairing_rules` in `tests/test_spec_drift.py`, `test_pr_comment_carries_the_drift_summary` in `tests/test_spec_drift.py`
- `agtoosa/graph/wiki.py`: `CommunitySummary`
  - Called by: nothing outside this file
  - Tests: `test_slice_wiki_and_drift` in `tests/test_verified_graph_a.py`

## Approval

- 2026-12-25: approved by Navid (spec 9052cdbe3f59), recorded by an agent
