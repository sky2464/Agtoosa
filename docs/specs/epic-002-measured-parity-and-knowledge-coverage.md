# Epic EPIC-002: Measured Parity and Complete Knowledge Coverage

**Status:** Closed. Paired retrieval, answer and citation runs were skipped by owner decision (2026-12-20), so no parity claim is made.  
**Milestone:** 21 — acceptance closure, content coverage, and cited investigation. Release version assigned after acceptance.  
**Created:** 2026-09-30.  
**Research:** [Parity revalidation, R-15–19](../research/2026-09-30-parity-revalidation.md).  
**Predecessor:** [EPIC-001](epic-001-trusted-knowledge-intelligence.md), preserving existing DEV-033–063 identifiers and implementation records.  
**Children:** DEV-064–069. IDs express identity; dependency order governs execution.

## 1. Goal and boundaries

Developers and coding assistants should receive accurate relationships and cited answers across their code and project knowledge, with visible uncertainty and measurable comparison evidence. Close the original foundation's remaining acceptance gaps before broadening ingestion or increasing automation.

The user selected accuracy before breadth, all current languages, local-first with optional cloud AI, and first-party ownership. This epic records future development under the user's request to extend the latest Master Plan with detailed research. It does not authorize a new app, a production the reference tool dependency, or a bypass of lifecycle gates.

Current languages: Python; JS/TS and existing module/JSX/TSX variants; Shell/Bash/Zsh; Go; Rust; Java/Kotlin; C/C++; C#; SQL; Dockerfile; Prisma. Every family needs declared dialect/construct coverage and tests. Unsupported dynamic behavior stays unknown; syntax grammars cannot prove arbitrary runtime dispatch.

Preserve the CLI, MCP, Studio and extension surfaces. Keep the dependency-free core usable, integrations optional, source indexing offline, configuration durable, workspace boundaries and secret redaction enforced. Semantic enrichment uses the active assistant or explicitly configured providers through the existing gateway.

## 2. Future child specifications

### DEV-064 — Measured quality and honest gate accounting

**Research:** R-15/19. **Dependencies:** none. **Priority:** first.

- [x] Replace assigned precision constants with true/false-positive and false-negative counts over exhaustive gold labels. Score nodes and directed typed edges separately. *Delivered for all eleven current families with one tiny fixture each; no development/held-out split yet.*
- [x] Add independent labels, ambiguity/negative cases and development/held-out partitions for every current family. *Delivered by DEV-276 in `tests/fixtures/gold_corpora`.* Publish denominators, unsupported cases and per-family metrics.
- [x] Reject incomplete manifests and empty corpora as invalid evaluations; a missing family cannot yield an all-language passing gate.
- [x] Retain the old three-family fixtures as a smoke suite. Give their results a limited scope rather than calling them full precision evidence. *Reported with an explicit smoke-corpus scope.*
- [x] Write evaluator mutation tests: extra predicted gold-negative node/edge lowers precision; a missing labelled relation lowers recall; a wrong concrete resolution fails the ambiguity gate.

**Touchpoints:** `scripts/evaluate_graph_quality.py`, `tests/fixtures/trusted_graph/`, evaluation tests and claim ledger.

**Acceptance AC-01:** Every reported metric has raw counts and a declared scored universe.  
**Acceptance AC-02:** Every current family is independently reported, or full-scope acceptance fails.  
**Evidence:** Versioned manifest, gold labels, raw results and metric mutation tests.

### DEV-065 — Complete optional grammar-backed adapters

**Research:** R-16. **Dependencies:** DEV-064 evaluation contract.

- [x] Add optional grammar-backed adapters for non-Python families while retaining Python `ast` and explicitly labelled limited fallbacks. *Delivered: Go, TypeScript/JavaScript, Rust, Java, Kotlin, C#, C++, shell, SQL and Dockerfile adapters with regex fallbacks; Prisma uses its specialized parser (`tests/test_grammar_adapters.py`).*
- [x] Bind imports/aliases/exports, packages, lexical scopes, qualified names and overload identities through language-specific rules; preserve candidate sets and unresolved references. *Delivered for imports, type-only imports, qualified names, nested ownership and overload ids; unknown receivers stay unresolved (`tests/test_grammar_adapters.py`).*
- [x] Derive active backend/coverage reporting from actual adapter selection, installed dependency versions and parse diagnostics rather than a static promise. *Delivered: live backend, grammar versions and parse diagnostics in `agtoosa graph capabilities` and the parser signature (`test_capability_summary_reports_live_grammar_versions_and_selection`, `test_grammar_syntax_errors_are_recorded_on_file_nodes`, `test_parser_signature_tracks_installed_grammar_versions`).*
- [x] Verify existing routes, DI, event lineage and schema relationships survive the backend change. *Verified by `tests/test_event_lineage.py`, `tests/test_framework_semantics.py` and `tests/test_framework_safety.py` running in the grammar CI job.*
- [x] Test comments/string ghosts, multiline/nested syntax, shadowing, aliases, external references, malformed sources, missing dependencies and unresolvable dynamic constructs for each family. *Delivered per family with the DEV-276 ghost and ambiguity corpora plus malformed and missing-dependency tests (`tests/test_grammar_adapters.py`, `tests/test_gold_corpora.py`).*

**Touchpoints:** `agtoosa/parser/`, resolver/capability registry, optional dependency/package configuration and language fixtures.

**Acceptance AC-03:** Each current family has a tested grammar-backed or specialized syntax adapter with declared supported constructs; fallback states cannot pass as upgraded coverage.  
**Acceptance AC-04:** Designated ambiguous fixtures produce zero wrong concrete targets, and downstream actions refuse ambiguous targets.  
**Evidence:** Per-family adapter results, install-profile tests and downstream regression suite.

### DEV-066 — Atomic index-run publication and reliable invalidation

**Research:** R-17. **Dependencies:** DEV-064; consume DEV-065 parser envelopes.

- [x] Stage changed-file extraction and resolution before deleting any published nodes. Commit nodes, edges, original reference facts, fingerprints and snapshot metadata in one publication transaction. *Delivered: per-file extraction failures retained, and one publication transaction for removals, rows, fingerprints, metadata and resolution.*
- [x] On parser/publication failure, retain the old complete snapshot, report the failure and mark freshness correctly. Never advance a successful fingerprint for failed extraction.
- [x] Re-resolve unchanged callers after target edits/deletions/renames. Parser/configuration changes invalidate fingerprints even if source bytes are unchanged. *Parser set, version and path-alias signature stored per run.*
- [x] Preserve manual lifecycle/evidence records and user-owned configuration through clean rebuilds and backed-up migrations. *Delivered by DEV-274 (`tests/test_manual_preservation.py`).*
- [x] Test injected extraction/write failures, mid-index source changes, concurrent readers and clean/incremental equivalence after mutation/branch-switch sequences. *Extraction failure, manual-record survival and incremental-versus-clean equivalence are tested; concurrent readers are tested with threaded readers.*

**Touchpoints:** parser orchestration, `agtoosa/graph/store.py`, original reference persistence, watcher and migration tests.

**Acceptance AC-05:** The reproduced failed-extraction case retains the old function and previous publication identity without claiming the changed source is current.  
**Acceptance AC-06:** Normalized incremental and clean snapshots match for all declared mutation sequences; manual evidence survives.  
**Evidence:** Fault-injection, snapshot-equivalence and retention tests.

### DEV-067 — Real document and media content adapters

**Research:** R-18. **Dependencies:** DEV-064–066 foundation acceptance.

- [x] Expand Markdown/text into content-bearing sections, stable repeated-heading identities, links, rationale and citation nodes; distinguish fetched bodies from URL metadata/error placeholders. *Sections, stable repeated-heading ids and line citations; fetched bodies, URL metadata and error placeholders are distinct (`content_status`), DEV-274.*
- [x] Add manifests/configuration/schema content, then optional PDF/Office adapters with page/sheet/paragraph citations and explicit parsing limits. *docx/xlsx/pptx via stdlib; PDF through the optional pypdf adapter with page citations and stated limits (DEV-274).*
- [x] Add optional image/OCR/diagram and audio/video transcription adapters, preserving region/time citations and model/provider provenance. *Adapters record provenance and region/time citations; verified only with fakes, not real tesseract/Whisper runs. Video is unsupported.*
- [x] Use the existing semantic gateway for enrichment. Cache by content hash, adapter/provider/model/prompt versions and configuration; invalidate stale enrichments independently of code.
- [x] Validate URL schemes, redirects, workspace paths, response sizes and processing limits. Missing tools/providers return unsupported diagnostics; partial/failed ingestion cannot count as complete.

**Touchpoints:** multimodal parsers, scanner policy, ingestion CLI/MCP, gateway and optional dependency packaging.

**Acceptance AC-07:** Every enabled format returns retrievable content with source-bound citations, or an explicit unsupported/partial/error result.  
**Acceptance AC-08:** Offline/minimal installs remain usable and make no implicit cloud request.  
**Evidence:** Real-format fixtures, repeated-section tests, cache invalidation, egress and error-path tests.

### DEV-068 — Cited investigation and continuously current knowledge

**Research:** original roadmap goals plus the foundations above. **Dependencies:** DEV-067.

- [x] Reuse existing query/context/wiki infrastructure to answer why, impact and change questions with supporting directed paths, citations, contradictions, uncertainty and missing evidence. *`agtoosa investigate`: cited, snapshot-bound, with ambiguity, unresolved-link and coverage uncertainty. Contradictions with two cited sources are detected (DEV-273).*
- [x] Separate lexical/hashed-feature retrieval from optional learned semantic providers and evaluate each variant on held-out questions.
- [x] Bind answers, community reports, wiki pages and context packs to a published snapshot; refresh affected outputs through the existing watcher and retain source-inspection fallback.
- [x] Render the same freshness/coverage/citation semantics in CLI, MCP, Studio and extension. Preserve current playbook, swimlane and feature-lens work.
- [x] Suggest relevant checks and repair previews through existing verified-action contracts; graph/semantic suggestions cannot fabricate passing test evidence or establish causality from an unlabelled static relationship.

**Touchpoints:** query/context compiler, semantic gateway, wiki/report generator, watcher and existing consumer surfaces.

**Acceptance AC-09:** Each factual answer has supporting snapshot-bound citations; unknown/conflicting questions return uncertainty rather than invented facts.  
**Acceptance AC-10:** All surfaces expose the same freshness/coverage contract; budgets include citations and uncertainty.  
**Evidence:** Gold question set, grounded-answer/contradiction tests, cross-surface fixtures and UI inspection.

### DEV-069 — Reproducible comparison and acceptance ledger

**Research:** R-19. **Dependencies:** DEV-064–068.

- [x] Freeze Agtoosa2 and the reference tool commits, install profiles, corpus hashes, ignore rules, model/provider configuration, hardware and budgets. Use the reference tool `1cd9a36c0c57a661d2d2234bc3207e887e1ba104` for this cohort. *Delivered: `docs/evidence/cohort-freeze.json`.*
- [ ] Run paired node/edge/retrieval/answer/citation evaluations, then cold/warm index, update/query latency, memory, context-token and cost measurements. Publish raw samples and workload-specific limits. *Node, edge and latency runs are recorded; retrieval, answer and citation runs skipped by owner decision.*
- [x] Check stale-patch refusal, reindex-after-repair, required project checks, rollback reconciliation and non-synthetic benchmark evidence against the new foundation. File regressions in existing owning stories before release acceptance. *Delivered: `tests/test_repair_verification.py`.*
- [x] Maintain a capability ledger with implementation-present, limited, planned and acceptance-verified states. Every parity/superiority claim links to the exact run and scoped metric. *`agtoosa ledger`; paired comparison runs are pending.*
- [x] Run core/optional install suites, documentation/architecture checks and appropriate UI validation. Assign a release version only after evidence review. *Suites and architecture checks passed (`docs/evidence/install-checks.json`); release 0.0.2 assigned by the owner.*

**Acceptance AC-11:** Comparative claims identify paired versions/inputs/budgets, raw counts and limitations; no full parity claim covers missing formats or language families.  
**Acceptance AC-12:** Foundation, evidence and verified-action regressions pass; absent runs remain pending.  
**Evidence:** Run manifests, paired reports, evidence ledger, CI/check logs and release review.

## 3. Dependency and evidence gates

```mermaid
flowchart LR
    E[DEV-064: Measured evaluation] --> P[DEV-065: All-language adapters]
    E --> A[DEV-066: Atomic indexing]
    P --> G{Foundation acceptance}
    A --> G
    G --> I[DEV-067: Content adapters]
    I --> Q[DEV-068: Cited investigation]
    Q --> R[DEV-069: Paired comparison and release ledger]
```

**Foundation gate:** AC-01–06 have actual evidence, every declared current family is evaluated, designated ambiguity cases have zero wrong concrete resolutions, and publication/retention/equivalence regressions pass. Quality scores report their actual values; no unmeasured precision threshold or improvement is claimed.

**Content/investigation gate:** AC-07–10 have format-specific content/citation evidence, explicit missing-component behavior, egress tests and aligned freshness semantics.

**Comparison gate:** AC-11/12 have paired run artifacts and verified-action regressions. "Better" is always scoped to measured metrics; a signature, a feature count, a smoke-test pass or a diagram alone cannot satisfy this gate.

All checkboxes describe future work. Child implementation specifications must fix grammar/dependency versions, migrations, schemas and adapters before code changes. Existing completed records remain historical; this epic closes the revalidated acceptance gaps.

## 4. Epic acceptance criteria

- **AC-13**: Every one of the 11 current language families reports its actual grammar-backed or specialized adapter coverage and declared supported constructs, with 0 families passing as upgraded while using an undeclared or limited fallback and 0 wrong concrete targets across all designated ambiguity fixtures.
- **AC-14**: Gold corpus parity holds when every current family publishes development and held-out partitions and 100% of reported metrics include raw true-positive, false-positive and false-negative counts against declared denominators, with unsupported cases reported explicitly.
- **AC-15**: Paired comparison evidence identifies frozen versions, inputs, budgets and raw samples for every comparative claim, with 0 parity or superiority claims covering a missing format or language family and 0 acceptance-verified capability ledger entries lacking a linked run and scoped metric.
