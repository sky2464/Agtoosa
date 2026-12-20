# Paired comparison protocol (DEV-069)

Status: **node and edge runs recorded** for both corpora and both Agtoosa install profiles (`paired-runs.json`, run with `reference_adapter.py`). Retrieval, answer and citation comparisons have **not** been run, so no overall parity or superiority claim is allowed.

## Frozen setup
- Reference tool: the pinned reference tool at commit `1cd9a36c0c57a661d2d2234bc3207e887e1ba104`, installed from that commit only.
- Corpus: the held-out partition (`tests/fixtures/heldout_graph`) and, separately, the development corpus. Never mix them in one number.
- Same files, same gold labels, same scoring code (`scripts/evaluate_graph_quality.py` scoring functions). The competitor's output must be converted to node and edge ids by an adapter that is committed next to the run record.
- Metrics: node precision/recall and edge precision/recall per family. Report the scope with every number.

## A record counts only if it has
`run_id, date, competitor, competitor_version, agtoosa_version, corpus, corpus_split, metric, scope, agtoosa_result, competitor_result, command, environment`. Records missing a field, or using another competitor commit, are listed as rejected and never count.

## Recorded results (held-out corpus, all eleven families pooled)

| Side | Node precision / recall | Edge precision / recall |
|---|---|---|
| Agtoosa, core install | 0.75 / 0.64 | 0.74 / 0.67 |
| Agtoosa, grammars install | 1.00 / 0.98 | 0.97 / 0.98 |
| Reference tool (with its SQL extra) | 0.98 / 0.87 | 0.94 / 0.75 |

Limits on what these numbers support:
- The corpora are tiny smoke fixtures, and the gold labels were written by Agtoosa's authors in Agtoosa's conventions.
- The reference tool does not parse Prisma or Dockerfiles. Without those two families its node and edge recall on the held-out corpus are 0.98 and 0.87.
- Edge gold includes Agtoosa's placeholders for calls to names outside the corpus, which the reference tool does not emit. `raw/` also records the reference tool's scores without them.
- **The default (core) Agtoosa install scores below the reference tool.** Only the grammars install scores above it.
- Latency and memory are command-line timings on a corpus of a dozen files and say nothing about large repositories. No model was called, so model tokens and cost are zero. Query output sizes are not comparable without a relevance score, which was not measured.

## Tooling (DEV-275)
`scripts/paired_eval.py freeze|measure|ledger` implements the freeze, the Agtoosa-side raw samples and the release gate. A run against an unfrozen cohort or a corpus that changed after the freeze is refused. See the owner steps in `docs/specs/spec-DEV-275-paired-evaluation-evidence-ledger.md`.
