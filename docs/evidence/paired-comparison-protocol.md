# Paired comparison protocol (DEV-069)

Status: **no run recorded**. Until a valid record is in `paired-runs.json`, the ledger reports the comparison as `pending` and no parity or superiority claim is allowed.

## Frozen setup
- Reference tool: the pinned reference tool at commit `1cd9a36c0c57a661d2d2234bc3207e887e1ba104`, installed from that commit only.
- Corpus: the held-out partition (`tests/fixtures/heldout_graph`) and, separately, the development corpus. Never mix them in one number.
- Same files, same gold labels, same scoring code (`scripts/evaluate_graph_quality.py` scoring functions). The competitor's output must be converted to node and edge ids by an adapter that is committed next to the run record.
- Metrics: node precision/recall and edge precision/recall per family. Report the scope with every number.

## A record counts only if it has
`run_id, date, competitor, competitor_version, agtoosa_version, corpus, corpus_split, metric, scope, agtoosa_result, competitor_result, command, environment`. Records missing a field, or using another competitor commit, are listed as rejected and never count.

## Not yet possible here
The container used for development has no recorded reference-tool run and no frozen environment for it. Someone must run the protocol on a machine that can install the pinned commit, then add the record.

## Tooling (DEV-275)
`scripts/paired_eval.py freeze|measure|ledger` implements the freeze, the Agtoosa-side raw samples and the release gate. A run against an unfrozen cohort or a corpus that changed after the freeze is refused. See the owner steps in `docs/specs/spec-DEV-275-paired-evaluation-evidence-ledger.md`.
