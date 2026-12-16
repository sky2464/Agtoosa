# ADR-026: Knowledge Provenance, Snapshots and Authority

**Status**: Proposed
**Date**: 2026-10-03
**Deciders**: User-confirmed portfolio direction; child specs pending review
**Related**: DEV-156–DEV-164; ADR-020 delivery proof fabric; ADR-022 adaptive delivery

## Context

AgToosa already has a derived delivery proof graph and context-compilation v1. A knowledge graph must aid discovery without establishing verification or approval. Structural/semantic/imported/learning relationships can be incomplete or inferred; failures and concurrent writers must not erase the last complete graph.

## Decision

1. Persist a directed multigraph in SQLite, with namespaced entities and typed parallel edges. Every edge retains source location/hash, extraction method/version and EXTRACTED/INFERRED/AMBIGUOUS classification. Labels alone never establish identity.
2. Fingerprint source content, configuration, extractor and semantic provenance. Incremental graphs must equal clean rebuilds after normalization; worktrees retain independent state.
3. Stage mutations under an OS writer lock and SQLite transaction, finalize immutable standalone snapshot databases, then atomically publish a snapshot pointer. Read-only clients open immutable snapshots without creating journals/caches. Retain the previous complete snapshot through failures.
4. Preserve proof-graph schemas and v1 compilation. Add opt-in context-compilation v2 with a separate bounded knowledge section; graph data cannot set proof verification fields or approval markers.
5. The active assistant analyzes bounded semantic batches under its host data policy. Validate result schemas and source fingerprints/ranges before publication; invalid results are rejected and unavailable analysis stays pending. Headless/local providers require explicit configuration.
6. Imported graphs, reports and reflected lessons remain derived. Explicitly recorded outcomes bind lessons to sources/snapshots; changed sources revoke/stale their reuse. Authoritative project decisions and evidence gates retain their own workflows.
7. Consult/refresh at permitted lifecycle boundaries with disclosed fallback. Graph suggestions cannot remove required tests or skip lifecycle gates.

## Rationale

Identity, provenance and explicit uncertainty prevent invented precision. Immutable snapshots support strict read-only hosts and last-complete-state recovery across Windows/POSIX. Separate knowledge and proof contracts avoid promoting discovery links into approval authority.

## Consequences

### Positive

- Cited investigation and semantic enrichment with inspectable uncertainty.
- Recoverable updates and independent worktree snapshots.
- Compatibility with existing proof/v1 consumers and human decisions.

### Negative

- Snapshot retention/cache management adds storage and recovery complexity.
- Cross-file/semantic resolution needs ambiguity and source-binding fixtures.
- Source-change invalidation reduces reuse when upstream sources move or change.

## Alternatives Considered

| Option | Rejected because |
|--------|------------------|
| Knowledge edges directly satisfy proof gates | Discovery/inference is not authenticated verification or approval. |
| Merge entities by label | Conflates unrelated symbols, concepts and per-story criteria. |
| Update the only graph file in place without publication state | Interrupted or partial work can erase usable context. |
| Active assistant bypasses schema/range validation | Fabricated or stale citations can become persistent graph facts. |
| Embed graph fields into the existing closed v1 schema | Breaks current consumers and blurs the proof boundary. |
| Automatic durable recording of every query/conversation | Conflicts with explicit outcome recording and derived-memory authority. |
