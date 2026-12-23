# Context benchmark and edit guard (DEV-282)

`agtoosa benchmark context` compares a graph context packet with raw file reading on a pinned task set
(`docs/evidence/context-bench/tasks.json`: an embedded 43-file workspace and six tasks). It reports
tokens, tool calls, wall time, success and cost for both modes.

- **Agents.** By default an offline, deterministic reading policy stands in for an agent. It is a
  simulation, not a language model, and the report says so. Pass `--transcripts runs.json` to score
  recorded agent runs instead (each run needs `task`, `mode`, `tokens`, `tool_calls`, `wall_s`, `success`).
- **Tokens and cost.** Four characters per token on both sides; cost uses `--price-per-mtok` (default 3.0 USD,
  an assumption). Wall time varies per machine and is left out of the report digest, so two runs of the
  same task set print the same digest.
- **What the numbers show.** The packet lists callers and tests but not downstream dependencies, so tasks that
  also need a shared helper such as `shop/config.py` fall back to searching. That limits the saving on this small set; the gain
  grows with repository size, which this benchmark does not claim.
- **Re-ranking.** `rerank_by_feedback` promotes files that agents read after the packet or edited outside it.
  The hit rate at top k is measured leave-one-out: a task never sees its own feedback.
- **Edit guard.** `agtoosa guard --edit-phase pre --path FILE` previews blast radius and the tests that verify
  the file or its callers (from `verifies` edges). `--edit-phase post` re-indexes, runs the strict architecture
  audit and exits non-zero on an error-level finding.
- **Claim ledger.** A measured claim in the README or docs carries `[claim:<id>]` and an entry in
  `docs/evidence/claims-ledger.json`. `agtoosa benchmark context --check-claims` fails when a marker has no entry,
  when the ledger value differs from a fresh run, or when a comparative number (a percentage or multiplier with "fewer", "faster" and similar) has no marker.
