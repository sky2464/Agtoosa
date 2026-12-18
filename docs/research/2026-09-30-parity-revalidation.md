# Research: parity and acceptance revalidation

**Date:** 2026-09-30.  
**Initial upstream:** `c53f3df`; `git fetch origin` and `git pull --ff-only origin main` reported the checkout up to date. HEAD advanced concurrently to `b8dd70dd4b5cdb2da2722322d2ff358f5150a999` (README documentation change).  
**Inspected state:** Working tree, including pre-existing Studio/feature-lens changes. Runtime probes used temporary workspaces and databases; no application source was changed by this review.  
**Follow-up:** [EPIC-002 — Measured Parity and Complete Knowledge Coverage](../specs/epic-002-measured-parity-and-knowledge-coverage.md).  
**Earlier research:** [2026-09-13 baseline](2026-09-13-reftool-parity-and-trust.md).

## 1. Why revalidate

EPIC-001 and DEV-033–049 now have implementation records and child specifications. The next work should close observable acceptance gaps instead of recreating those records. Completed development cycles and test-file existence do not establish all-language accuracy, full content coverage, or a paired reference tool comparison.

The live [the reference tool README](https://github.com/the reference tool-Labs/reftool#what-it-does), inspected on this date, still describes grammar-based multilingual code extraction, document/media inputs, provenance, communities, query tools, exports, hooks, MCP, and several agent integrations. `git ls-remote` resolved `v8` to `1cd9a36c0c57a661d2d2234bc3207e887e1ba104`; use that immutable commit for the new evaluation cohort. The original `fe66389` cohort remains historical. Documentation is capability evidence; no the reference tool execution or paired performance comparison was performed during this update.

## 2. Findings and scope

| ID | Evidence observed on 2026-09-30 | Consequence | Follow-up |
|---|---|---|---|
| R-15 | [Evaluator](../../scripts/evaluate_graph_quality.py) sets `precision = 1.0` when one named ghost is absent, otherwise `0.85`. Its expected-symbol set and fixture inventory cover Python, TS and Go; the fixture directory contains only those three families. | This is a limited smoke evaluation, not measured typed-edge precision across all current languages. | DEV-064 |
| R-16 | [Capability registry](../../agtoosa/parser/capabilities.py) labels JS/TS and most other languages `regex_fallback`. [ParserEngine](../../agtoosa/parser/__init__.py) still selects the existing parsers; [optional dependencies](../../pyproject.toml) contain NetworkX but no grammar packages. | Registry transparency is present, while the original all-language grammar-backed upgrade remains future work. | DEV-065 |
| R-17 | `index_workspace` removes file data before extraction, catches parser exceptions, records the fingerprint, then inserts output in separate operations. A temporary fault-injection probe reproduces loss of the previous function after extraction fails. | Individual SQLite transactions do not guarantee atomic publication of an entire index run. | DEV-066 |
| R-18 | [`cmd_ingest`](../../agtoosa/cli/graph_cmd.py) routes diagram files, Markdown/text and HTTP(S); other formats return unsupported. [DocumentIngester](../../agtoosa/parser/multimodal/doc_ingester.py) extracts headings from local Markdown and a title from a URL; errors produce placeholders. | Existing ingestion does not demonstrate PDF/Office/image/audio/video extraction or rich body/citation retrieval. | DEV-067 |
| R-19 | Master Plan, capability matrix and EPIC-001 claim cleared all-language foundation/100% precision based on the narrow evaluator. | Qualify current claims and require a metric-specific release ledger before claiming parity or superiority. | DEV-064/069 |

These are focused observations, not an exhaustive security or runtime audit. They do not invalidate every feature in the original epic. Existing resolver, gateway, repair and Studio work should be reused and tested against the stronger acceptance gates.

## 3. Temporary-workspace probes

### Probe A: precision accounting

1. Copy `tests/fixtures/trusted_graph/` into a temporary directory.
2. Load `run_evaluation` using `runpy.run_path('scripts/evaluate_graph_quality.py')` and evaluate the copy.
3. Add `python/unlabelled_extra.py` with `class DefinitelyUnexpectedClass: pass`.
4. Re-evaluate; confirm that the inventory includes the additional class.

Observed output:

```json
{
  "baseline_precision": 1.0,
  "extra_symbol_present": true,
  "reported_precision_after_extra_symbol": 1.0,
  "verdict_after_extra_symbol": "PASSED"
}
```

The extra class is not labelled by this evaluator. The probe demonstrates that the reported precision does not count all predicted symbols against gold labels. It does not assert that a syntactically real class is itself a parser false positive. Proper evaluation needs an exhaustive labelled universe, true/false-positive counts, and separate node/edge scores.

### Probe B: failed extraction publication

1. Create temporary `a.py` with `def retained_until_publication(): return 1` and index it into a temporary `.agtoosa/graph.db`.
2. Change the return value to `2`.
3. Substitute a parser that accepts `.py` and raises `RuntimeError('injected extraction failure')` from `parse`.
4. Run `index_workspace` and inspect function nodes and fingerprints.

Observed output:

```json
{
  "before": ["retained_until_publication"],
  "after": [],
  "file_fingerprinted_after_failure": true
}
```

The index operation swallowed the failure and removed the old function. An accepted implementation must keep the prior valid snapshot and report its freshness/diagnostics when replacement extraction fails.

### Inspected source fingerprints

SHA-256 values captured immediately after the probes; `store.py` includes pre-existing local changes:

| File | SHA-256 |
|---|---|
| `scripts/evaluate_graph_quality.py` | `7b1ed24c5713f5b60a31db4514695af79054af1a0475f896af5fd20ae47105eb` |
| `agtoosa/parser/__init__.py` | `593141879f014fdcb5b9068b6ff75d8ab6ca3c20b0633b88274cddb5079a14b7` |
| `agtoosa/graph/store.py` | `edd6037a2caed0d1ad2a03bef9cb03ddb174704572d0a790a9a72cb12623913c` |

## 4. Research decisions for the next milestone

- Start with evaluation correctness, grammar-backed language coverage, and atomic publication. Preserve the user's accuracy-before-breadth decision.
- Explicitly distinguish implementation presence, limited coverage, measured acceptance, and comparative claims. Keep historical cycle records but qualify the current release gate.
- Expand documents before media. Require source-body/page/time citations and content hashes; an error placeholder must never count as successful extraction.
- Build cited investigation on validated snapshots. Entity existence alone cannot support a claimed relationship or a causal conclusion.
- Keep provider egress explicit and code indexing offline. Reuse the existing semantic gateway; absence of a provider cannot silently route content to the cloud.
- Link future tests and evidence to each child story. Capture raw denominators, failures and unsupported cases, not only aggregate success scores.

## 5. Comparison protocol

Freeze application/source/parser versions, ignore rules, dataset hashes, development versus held-out partitions, OS/hardware, provider configuration and budgets. Use an independently labelled corpus spanning every current language family and negative/dynamic cases. Report node and directed typed-edge precision/recall separately by family; include abstention accuracy, citation support, and normalized clean/incremental equivalence.

Compare retrieval and answers on identical questions with equal model/token/time budgets, recording latency, memory, context tokens and configured provider costs. Measure cold and warm indexing separately. No unsupported format is an empty success, and no synthetic workload is an application measurement. A superiority statement must name the tested metric, workload, versions and limitations; it cannot be inferred from the gate name or number of completed stages.
