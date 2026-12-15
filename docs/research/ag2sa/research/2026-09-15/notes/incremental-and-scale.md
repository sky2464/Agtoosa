# Incremental computation and scale: simplify before optimizing

Research date: 2026-09-15. This challenges [the initial recommendation](../../2026-09-14/RECOMMENDATION.md). It is a proposed design, not implemented behavior or a capacity benchmark. Five primary sources were checked: the Build Systems à la Carte paper, Bazel Skyframe documentation, Salsa's algorithm reference, SCIP's schema, and SQLite's WAL documentation.

## Main revision

Keep the modular monolith and separate work/evidence/knowledge authority. Simplify the first indexer to **content-cached per-file parsing, whole-project resolution, atomic publication**. Full-project resolution over cached facts is a legitimate incremental strategy: it saves parsing while keeping invalidation understandable. Optimize resolution only after measurements establish the need. The previous recommendation's incremental/full equivalence requirement is sound, but it leaves the dependency contract underspecified and risks committing prematurely to a miniature compiler framework.

Build Systems à la Carte separates scheduling—when a computation runs—from rebuilding—whether it needs to run. That distinction provides a useful module boundary without requiring a new general build engine. Its formal model also distinguishes correctness from avoiding unnecessary computation; a conservative rebuild may be correct without being maximally economical. [Mokhov, Mitchell and Peyton Jones, 2018, §§2–4](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems-final.pdf).

## Three graphs, three meanings

Use separate types and APIs rather than one universal graph with arbitrary edges:

| Graph | Meaning | Cycle policy |
|---|---|---|
| Source relations | A symbol references/imports/calls another | Cycles are valid: recursion and mutual imports exist. Preserve them. |
| Artifact dependencies | A result was computed using specified inputs | V1 uses an acyclic staged pipeline. Reject accidental stage cycles. |
| Task precedence | A task must finish before another may start | Reject cycles or ask to revise the plan; do not silently pick an order. |

A cyclic source graph does not force a cyclic computation: parse all files, construct a symbol catalog, resolve references against it, then publish. Strongly connected components can later summarize source cycles; contracting them produces a DAG, but does not turn recursive code into independent work. Nor does “A calls B” imply that task A must wait for task B. Shared write surfaces are resource conflicts, separate from precedence.

## Minimal artifact contract

Each computation should accept explicit values and return a typed artifact plus diagnostics. Start with five stage types: inventory, file facts, symbol catalog, resolved references, query projection. Keep their interface in the core; adapters provide file facts rather than mutating database internals.

Suggested record:

```text
Artifact {
  key: (kind, scope_id, logical_name),
  schema_version,
  producer: (id, version_or_digest, normalized_options),
  input_fingerprints: [(dependency_key, value_digest)],
  output_digest, payload_ref,
  completeness: complete | partial | failed,
  diagnostics
}
```

For deterministic stages, define `F = H(schema, producer, options, canonical input fingerprints)`. Canonical ordering and serialization are part of the contract. Reuse requires an exact fingerprint match, an intact payload, and compatible completeness policy. Hashes establish content identity under the chosen hash assumption; they do not establish semantic validity. “Partial” output can support explicitly degraded navigation, but must never masquerade as complete coverage.

Parser inputs include file bytes, relative path when language semantics depend on it, grammar version, language mode and relevant configuration. Resolver inputs include the complete fact inventory, package manifests, dependency lockfiles, compiler options, and declared external-index artifacts. Enumeration must include relevant additions/deletions; absence is an input too. If a resolver previously found no `payments.gateway`, adding that module can change its result without modifying the caller. A future fine-grained engine must track the searched namespace/directory or negative lookup, not just edges that happened to resolve.

Bazel explicitly warns that reading inputs outside its dependency mechanism creates incorrect incremental builds, and models directory listings separately from file contents. It also supports pruning propagation when recomputation produces the same value. These principles justify the explicit input boundary; they do not require adopting Bazel. [Skyframe](https://bazel.build/reference/skyframe).

Store raw reference sites even when unresolved or ambiguous. Re-resolution replaces a result associated with that site and producer; it should not delete unchanged callers merely because a target changed. Path renames count as removal plus addition initially. Stable identity across arbitrary refactors is a separate feature, not a requirement for correct snapshots.

## Correctness and change propagation

The primary invariant is:

`normalize(incremental(S, delta)) = normalize(clean(apply(S, delta)))`

Compare semantic facts, references, diagnostics and coverage; exclude operational timings and generated run IDs. This tests implementation equivalence under the supported input model, **not correctness relative to every runtime execution**. Test edit/delete/rename/add, same-size edits, import-option changes, grammar upgrades, unresolved-to-resolved transitions, branch switches, crash points, and two worktrees. A clean evaluator is an independent oracle for caching bugs, although shared parser defects still require separate golden/compiler fixtures.

Later, fingerprint stage outputs independently from inputs. A whitespace edit may change source bytes and spans while leaving exported symbol signatures unchanged; consumers of signatures can reuse results, while location consumers must refresh. Salsa's backdating illustrates re-executing a changed dependency but stopping propagation if its output is equal. Its durability means expected input-change frequency, not disk durability or trust. We should borrow the idea only after defining exact output equality, rather than introduce Salsa or Rust solely for incremental machinery. [Salsa algorithm](https://salsa-rs.github.io/salsa/reference/algorithm.html).

Do not cache check execution or LLM output as deterministic facts by default. Persist their observed runs with explicit inputs, environment and provenance. A prior successful test may remain applicable by policy, but an unchanged command string alone cannot justify reusing its verdict.

## Snapshots, worktrees and publication

Use separate local index databases for active worktrees in v1. Identify a worktree with a local registration ID plus resolved root/Git metadata; branch name and HEAD alone are insufficient because dirty files differ. A snapshot manifest records the actual inventoried paths and content digests, configuration, producers, and exclusions. Reuse immutable per-file artifacts across worktrees only when their full input keys match; never share mutable resolution state.

Read each file into captured bytes once for a build. Detect observed changes during capture, retry or mark the build outdated, and reconcile inventory before advertising freshness. A live filesystem scan is not automatically a filesystem-wide atomic snapshot. Exact release evidence should run on an immutable checkout or captured input set with declared external dependencies. Navigation can tolerate an older identified snapshot; approvals must bind the reviewed content.

Stage expensive computation outside the publication transaction. Publish validated rows, coverage, fingerprint records and a new active snapshot pointer together. Compare the expected worktree generation before publication: a superseded worker may retain its artifact, but cannot label it current. Readers select one snapshot throughout a query. Cancellation leaves the last published snapshot usable. Generated HTML and reports derive from the snapshot and may lag visibly; they are not separate truth stores requiring distributed transactions.

SQLite WAL permits concurrent readers and a writer, but only one writer at a time. Long-lived reads can delay checkpoints, and WAL is not a shared network-filesystem solution. Therefore use one local writer queue, bounded read transactions, explicit busy handling and checkpoint telemetry. Keep operational/evidence durability settings deliberate; SQLite documents different power-loss behavior for `FULL` and `NORMAL`. [SQLite WAL documentation](https://www.sqlite.org/wal.html).

## Provenance-aware impact and external indexes

Return impact as candidates with witness paths, relation types, snapshot, producer and coverage. Distinguish syntactic references, compiler-resolved facts, runtime observations, and heuristic suggestions. Missing static paths cannot establish safety in dynamic code. Traversal limits must produce an explicit `truncated` result. Never translate graph distance or centrality into failure probability, or use heuristic edges as grounds to skip required tests.

Adopt a small optional SCIP import boundary rather than invent another compiler index format. The schema includes producer metadata, project-relative documents, occurrences and position encodings; it explicitly permits both compiler-backed and heuristic indexers. Thus “SCIP” is a transport capability, not a universal accuracy certificate. Symbol references also need not be calls. [Official SCIP schema](https://github.com/scip-code/scip/blob/main/scip.proto).

The adapter contract should validate schema, root/path safety, encoding, source-content binding, producer version and declared coverage. Preserve external symbol IDs and unmapped fields alongside normalized facts. Reject or quarantine imports without adequate snapshot binding; retain conflicting producer assertions rather than silently merging them by display name. Start with importing a user/CI-produced index, not installing and orchestrating every language's compiler toolchain. The first-party engine remains responsible for storage, reconciliation, policy and queries.

## Scale levels and measurable triggers

These are proposed pilot thresholds, not SQLite capacity claims. Publish reference hardware/corpora and measure p50/p95, peak memory, facts/edges, changed files, queue time and cold/warm state.

| Level | Design | Trigger to investigate the next level |
|---|---|---|
| V1: one local worktree | File cache; whole-project resolution; SQLite; indexed adjacency and text lookup | Across three representative sessions: edit-to-current p95 >2 s, query p95 >300 ms, or indexer RSS >1 GiB on the declared reference machine |
| Larger local project | Parallel parse workers; package-scoped resolution; streamed/batched imports; bounded caches | Profile shows resolution dominates rebuild cost or measured peak memory exceeds the agreed project budget |
| Several local worktrees | Independent writers/indexes; optional shared immutable file artifacts | Duplicated artifacts exceed retention budget or simultaneous jobs harm interactive latency |
| Multi-user remote service | Separate service and remote publication contract | Demonstrated requirement for multi-host writes/shared access, not merely a large node count |

Tune query indexes and avoid materializing the whole graph before changing databases. For giant impact neighborhoods, pagination and truncation are necessary even with a graph database. Partitioning resolution requires explicit cross-package dependencies; do not introduce it merely to satisfy a nominal file-count target.

## What not to build in v1

No general dynamic query language, distributed scheduler, global incremental graph engine, vector database, graph database server, automatic refactor identity tracking, whole-program theorem claims, or cross-repository federation. No custom watcher protocol as a correctness authority: events prompt reconciliation. No requirement that source graphs be DAGs. Ship a small measured pipeline with replaceable producers, explicit artifacts and one publication path; earn sophisticated invalidation through profiling and equivalence tests.
