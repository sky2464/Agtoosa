# AgToosa Native Knowledge Engine — Documentation Baseline

> **Baseline date:** 2026-10-03
> **Status:** Documentation drafted; implementation, stage interviews, approval and acceptance evidence pending.
> **Portfolio:** DEV-156–DEV-164 under DEV-001 (generator), DEV-002 (workflows) and DEV-004 (testing).
> **Authority:** Master Plan, approved specifications, ADRs and the evidence verifier retain their existing roles.

## Outcome and confirmed direction

Build an AgToosa-owned knowledge engine that maps implementation, documents and delivery decisions into a persistent, queryable graph. Existing workflows consult it automatically; developers can invoke `/agtoosa-graph` directly. AgToosa implements extraction rules, graph semantics, entity resolution, incremental updates and user experience. Established parsing/graph primitives are dependencies; the reference tool is a capability reference, never an engine dependency or copied implementation.

The user supplied the nine-stage roadmap, selected the knowledge-engine track over the saved DEV-152 route, and selected **automatic setup during /agtoosa-init**. This overrides the proposed explicit-setup default. Manual `/agtoosa-graph setup` remains available for retry, repair and offline preparation.

This baseline introduces planned documentation only. There is no graph runtime, no shipped graph command, no test execution evidence for engine behavior, and no stage approval marker. The active DEV-152/153/155 cycle, its tasks, release version and current Product Truth inventory remain intact. There is no approved specialist roster in this repository.

## Story map and delivery dependencies

| Stage | Story | Deliverable | Depends on | Draft specification |
|-------|-------|-------------|------------|---------------------|
| 1 | DEV-156 | Native project graph, distribution, automatic init setup, initial extraction, basic query/JSON export | Documentation baseline | [Native Project Graph](../archived/spec-DEV-156.md) |
| 2 | DEV-157 | Correct incremental updates, resolution, explain/path/impact, recovery/concurrency | DEV-156 | [Reliable Updates and Investigation](../archived/spec-DEV-157.md) |
| 3 | DEV-158 | Delivery records, context-compilation v2, automatic lifecycle consultation | DEV-157 | [AgToosa Delivery Intelligence](../archived/spec-DEV-158.md) |
| 4 | DEV-159 | Active-assistant semantic batches, validated ingestion/cache, configured providers | DEV-158 | [Semantic Document Understanding](../archived/spec-DEV-159.md) |
| 5 | DEV-160 | Analysis, offline viewer, reports/wiki/Obsidian/SVG/GraphML/Cypher/call-flow exports | DEV-157, DEV-159 | [Architecture Exploration and Exports](../archived/spec-DEV-160.md) |
| 6 | DEV-161 | Fixture-backed language/schema/manifest/config coverage | DEV-157 | [Broad Language and Schema Coverage](../archived/spec-DEV-161.md) |
| 7 | DEV-162 | Documents/media, bounded URLs, PostgreSQL schema and Workspace ingestion | DEV-159 | [Documents, Media and Source Ingestion](../archived/spec-DEV-162.md) |
| 8 | DEV-163 | Watch/hooks, read-only MCP, registered projects, import/merge, optional publishing | DEV-157, DEV-160 | [Continuous and Shared Access](../archived/spec-DEV-163.md) |
| 9 | DEV-164 | Read-only PR/worktree intelligence and explicitly recorded project learning | DEV-158, DEV-163 | [Review Intelligence and Project Learning](../archived/spec-DEV-164.md) |

Stages 1–3 establish the primary AgToosa benefit. Each child has one canonical draft spec and one test plan, eight Must ACs, eight AC-linked tasks and a sequential work-package DAG. Estimates are provisional XL because these are substantial delivery stages; split execution packages during stage review before enrollment rather than claiming sprint-sized scope. Stage 6 can proceed after Stage 2 without waiting for semantic/viewer work.

The documentation set exists before runtime implementation. Detailed child drafts are **needs-interview**, rather than being automatically approved from portfolio-level answers. Review each stage, resolve its draft assumptions, approve and enroll it explicitly, and use a separate invocation for build. Do not displace the current cycle.

## Planned architecture

```mermaid
flowchart LR
  Generator[Bash / native PowerShell generator] -->|owned source + manifests| Runtime[Project-local first-party Python engine]
  Host[Active assistant + lifecycle adapters] -->|shared graph requests| Runtime
  Sources[Allowed project sources] --> Discovery[Discovery + Tree-sitter / format extraction]
  Discovery --> Resolve[Entity resolution + provenance]
  Resolve --> Store[SQLite snapshots + FTS5]
  Runtime --> Discovery
  Runtime --> Store
  Store --> Retrieve[Bounded retrieval / NetworkX analysis]
  Retrieve --> Host
  Retrieve --> Viewer[Offline Cytoscape.js / exports]
  Host -->|validated semantic results| Semantic[Semantic ingestion + pending batches]
  Semantic --> Resolve
  Decisions[Master Plan / approved specs / ADRs / evidence verifier] -->|references only| Discovery
```

The engine modules separate bootstrap, discovery, extractors, model/storage, updates/resolution, queries/impact, semantic analysis, analysis/exports, ingestion, access and learning. Shell/PowerShell adapters contain dispatch/installation glue; they do not implement independent graph engines. Module files remain below 500 lines.

SQLite owns persistent normalized state. NetworkX loads bounded subgraphs for query/impact and stage-specific projections for analysis; it does not replace transactional storage. Initial community analysis uses seeded Louvain and records projection/weights/seed, with retained original directed edges. Functional community/report outcomes are the parity target; identical Leiden partitions or copied heuristics are not promised.

### Runtime and ownership

| Path in generated project | Ownership / update policy |
|---------------------------|---------------------------|
| `.agtoosa/engine/graph/` | AgToosa-owned Python source, bootstrap, source manifest, dependency locks and bundled assets; replace only manifest-owned files transactionally |
| `.agtoosa/engine/venvs/<lock-hash>/` | Isolated dependency environments; build at their final path and activate only after successful validation; never move a venv or replace system Python |
| `.agtoosa/engine/runtime.json` | Runtime selection/health metadata; select a validated environment atomically |
| `.agtoosa/graph-config.json` | Project-owned configuration, exclusions, bounds and explicit source/provider/project registrations; initialize only when absent; preserve during update/rollback/uninstall |
| `.agtoosa/graph/` | Rebuildable snapshots, extraction/semantic caches, pending work, learning records and default exports |
| `Docs/` | User-owned project records and installed canonical workflow docs under existing merge/preservation rules |

Source ships from `template/.agtoosa/engine/graph/`. The repository already allows committed `template/.agtoosa/**` examples; generated projects keep operational `.agtoosa/` state ignored. The current copy inventory only includes individual example files; Stage 1 must add bounded recursive source manifests in both generators, staging, update ownership and uninstall. The existing release tarball includes `template/`, so verify hidden engine files are present rather than introducing a separate engine distribution service.

### Automatic initialization and setup

1. The writable `/agtoosa-init` workflow calls the standard-library bootstrap once, checking the selected project, supported Python, venv creation, pip/dependency availability and SQLite FTS5.
2. Use project-local isolated dependencies and pinned, platform-validated locks; prefer an explicitly configured wheelhouse. Offline setup uses no-index/find-links and reports missing wheels without attempting a network fallback.
3. With no offline setting, init may install declared dependencies from the configured package index as part of the user-selected automatic setup. Optional providers, connectors, transcription models, watchers and hooks are not enabled by init.
4. Activate a new environment only after dependency/grammar/FTS5 smoke checks pass; retain the previous usable environment on upgrade failure.
5. After success, establish a deterministic structural baseline. Stage 1 adds this minimal init behavior; Stage 3 adds richer lifecycle retrieval.
6. Missing Python, incompatible dependencies, network failure or denied filesystem access reports a concise reason and leaves normal init/workflows usable through source inspection. Do not auto-install Python, elevate privileges, edit shell profiles or mutate system/user-wide package environments.
7. A host read-only mode skips setup, builds, cache writes and publication. Status/query read existing immutable state and disclose missing or stale coverage.

`setup` remains an explicit command for subsequent retry and optional features. `status` reports missing prerequisites without creating state. An unsupported interpreter is a graph dependency finding, not a failure of the shell generator.

### Dependency evidence and candidate pins

Metadata was checked through official PyPI/npm endpoints on 2026-10-02. These are **candidate pins**, not evidence of joint compatibility or certified installation; Stage 1 must validate and lock them on macOS/Linux/Windows before shipping.

| Primitive | Candidate version | Evidence / compatibility note |
|-----------|-------------------|-------------------------------|
| Tree-sitter Python bindings | 0.26.0 | [Official package metadata](https://pypi.org/pypi/tree-sitter/0.26.0/json); Python >=3.10; platform-specific wheels |
| Bash grammar | 0.25.1 | [Official package metadata](https://pypi.org/pypi/tree-sitter-bash/0.25.1/json) |
| PowerShell grammar | 0.26.4 | [Official package metadata](https://pypi.org/pypi/tree-sitter-powershell/0.26.4/json) |
| Python grammar | 0.25.0 | [Official package metadata](https://pypi.org/pypi/tree-sitter-python/0.25.0/json) |
| JavaScript grammar | 0.25.0 | [Official package metadata](https://pypi.org/pypi/tree-sitter-javascript/0.25.0/json) |
| TypeScript/TSX grammar | 0.23.2 | [Official package metadata](https://pypi.org/pypi/tree-sitter-typescript/0.23.2/json); verify grammar ABI against bindings |
| NetworkX | 3.6.1 | [Official package metadata](https://pypi.org/pypi/networkx/3.6.1/json); supports >=3.11, excludes Python 3.14.1. Latest 3.7 requires >=3.12, conflicting with the agreed 3.11 minimum |
| SQLite / FTS5 | Python's bundled sqlite3 | [SQLite FTS5](https://www.sqlite.org/fts5.html); preflight actual interpreter build; no assumed FTS5 availability |
| Cytoscape.js | 3.34.3 | [Official npm metadata](https://registry.npmjs.org/cytoscape/3.34.3); bundle assets/licenses for Stage 5; no runtime npm or CDN requirement |

Initial release certification covers Python 3.11–3.13 on the three OS families. Newer interpreters require compatible validated locks; reject unsupported combinations explicitly and retain source fallback. Stage 1 records wheel hashes, transitive dependencies, licenses and supported architecture combinations; no compiler/build fallback is assumed on corporate/offline installs.

## Planned graph semantics and snapshots

- Model a directed multigraph. Entity identities include project namespace, relative source path, kind and qualified scope, with section/story/task identifiers where available. Preserve identities across unchanged content; renames reconcile an explicit move only when supported by unambiguous evidence, otherwise report removal/addition.
- Do not merge by display label. Store unresolved targets and ambiguous candidates independently of resolved entities.
- Every edge contains source binding, source fingerprint, extraction method/version, relation type and `EXTRACTED`, `INFERRED` or `AMBIGUOUS` classification. Structural calls describe source expressions, not guaranteed runtime execution.
- Code ranges use 1-based inclusive line ranges and zero-based UTF-8 byte offsets with an exclusive end. Converted inputs additionally retain original page/slide/sheet/cell or millisecond timestamp ranges.
- Snapshot identity binds the sorted source manifest, extractor/configuration fingerprints and graph contract version. Include Git ref/head and dirty-tree observations as freshness metadata, not a substitute for content fingerprints.
- Writers operate on staging SQLite state, using native OS advisory writer locks and SQLite transactions. Finalize/close a complete standalone database under `graph/snapshots/<snapshot-id>.sqlite3`, then atomically publish `graph/current.json`. Never replace an open immutable snapshot file.
- Readers open the selected standalone snapshot immutable/read-only, avoiding journal/cache writes in read-only hosts. Failed/cancelled builds or pointer publication retain the prior manifest/snapshot. Abandoned staging is recoverable; writer locks release on process exit.
- Retain at least the current and immediately previous complete snapshots for comparison; explicit exported/retained snapshots survive pruning. Bound cache/history growth and disclose skipped pruning for open Windows files.
- Source/content/config/extractor/semantic-provider changes invalidate affected outputs. Clean rebuild and incremental update must match after normalization. Worktree state lives inside each worktree; no shared cache follows the Git common directory.
- Source discovery respects scoped ignore files and additional graph exclusions. Default exclusions include credentials/private keys, binary/generated/dependency state and operational graph/env caches. Repository source exceptions such as `template/.agtoosa/engine/graph/` remain indexable; do not indiscriminately exclude every nested directory named `.agtoosa`.

## Planned public contracts

These shapes are design contracts; Stage 1/3/4 adds schemas and implementation in the appropriate story. No new machine schema or advertised command is shipped by this documentation baseline.

| Contract | Version / minimum content | Owning stage |
|----------|---------------------------|--------------|
| Knowledge snapshot | v1: snapshot/project IDs, source manifest/fingerprints, nodes, typed directed edges with provenance, coverage and warnings | 1 |
| Query result | v1: operation, snapshot identity, freshness, coverage, citations, warnings, bounded results and truncation/no-match state | 1 |
| Capability/status result | v1: engine/schema/extractor versions, implemented modes, per-input/edge-family coverage, dependencies, freshness and pending counts | 1 |
| Extraction batch | v1: batch/source IDs, source fingerprints/ranges, policy/extractor version, content budget and permitted outputs | 4; structural internal batch foundation in 1 |
| Semantic result | v1: batch identity, concepts/relationships, source-bound citations, extraction/provider provenance and uncertainty | 4 |
| Impact report | v1: changed sources/entities, affected entities and reason chains, snapshot comparison, direction/filter/bounds and warnings | 2 |
| Context compilation | v2: existing story/provenance/drift/task fields plus separate bounded knowledge section with result metadata and budget/truncation | 3; v1 remains the default unless v2 explicitly selected |

Schemas reject unsupported versions and unknown fields at ingestion; edge/source identities and range/fingerprint bindings are verified before publication. Result JSON contains no secret values or executable instructions. Knowledge context cannot set `proof_graph_verified`, create approval markers, change required tests or satisfy evidence authenticity checks.

### Shared dispatch

- Bash generator: `bash agtoosa.sh --graph query "question" --path <project> --format json`; graph operations follow `--graph`.
- Native PowerShell: add `-Graph <operation>` and `-GraphArgs <string[]>`, using `-Path` for the project and the same selected Python engine; preserve arguments without shell re-evaluation or a Bash requirement.
- Installed launcher: `<selected-python> .agtoosa/engine/graph/launch.py <operation> --project <project> [arguments]`. Bootstrap/setup/status preflights remain usable without importing missing optional graph dependencies.
- Assistant command: `/agtoosa-graph [path]` builds or refreshes the selected project; all other modes translate to the same request/engine. No separate assistant graph semantics.

Exit defaults: 0 successful operation (including no-match and health reports with warnings); 1 operation/integrity failure; 2 invalid invocation/schema; 3 explicit operation blocked by prerequisites. Automatic workflow callers disclose graph failures and continue with source inspection, while retaining their existing phase/test exit semantics.

Commands ship only with implementations. Stage 1 registers the command plus build/setup/status/query/verify/JSON export; Stage 2 adds explain/path/impact; Stage 5 adds report/view/export formats; Stages 7–9 add their ingestion/access/review/learning modes. Product Truth goes from 20 to 21 commands only in Stage 1, with modes added as they pass. Register six governed targets and separately validate Codex skill discovery, platform guidance, help and quick reference.

### Workflow contributions

| Workflow | Planned graph behavior |
|----------|------------------------|
| init | Automatic isolated setup and baseline; architecture discovery |
| spec | Relevant code, decisions, dependencies and affected areas |
| build | Bounded task context and refresh after completed change groups |
| review | Snapshot comparison and affected code/tests/docs |
| debug | Relevant directed call/dependency paths |
| status | Read-only health; no rebuild/setup/model invocation |
| ship | Record referenced knowledge snapshot while evidence verification retains authority |

Refresh at workflow boundaries, not each file read. Unavailable/stale/incomplete graph results disclose coverage and permit source inspection. Active-assistant semantic batches obey the host's data policy; headless/local providers require explicit configuration. Pending semantic work is resumable and remains visible in status.

## Security, compatibility and verification

Indexed content is data. Discovery, semantic ingestion, URL conversion, viewer labels, MCP access and imported graphs do not execute embedded instructions. URL intake requires explicit invocation, bounded downloads and redirect/DNS target validation. External schema/workspace adapters read only authorized sources; database publishing is a separately invoked optional write. Watchers, hooks and cross-project registrations are opt-in.

Graph learning records explicit `remember` outcomes only; `reflect` produces derived, source-invalidated lessons. Project decisions/Standing Corrections require their existing authoritative workflow. PR features are read-only and cannot post comments, submit reviews or merge.

Each stage's spec maps every task to ACs and each Must AC to concrete positive/negative acceptance scenarios and evidence. All RED/GREEN/host/performance evidence is pending. Planned validation covers extraction golden fixtures, incremental equivalence/cache hits, rename/deletion/branch changes, recovery/concurrent writers, cited queries, semantic source binding, lifecycle traces with negative gate controls, offline installs/upgrades/rollback/uninstall, actual host recognition, offline rendering, input bounds and external access denials.

For this documentation baseline, check local links, story uniqueness, AC/task/test/DAG consistency, absence of approval markers, unchanged active cycle/runtime inventory and relevant static Product Truth checks. Passing documentation checks proves traceability and static consistency only.

## Review and approval status

The supplied roadmap and portfolio answers establish direction; they do not approve generated child specs or implementation. All nine specs remain draft and un-enrolled. Proposed ADRs explicitly separate planned decisions from implemented architecture. Runtime implementation begins only in a separate build phase after its stage is reviewed, approved and enrolled.

References: [dated capability matrix](capability-matrix.md), [documentation verification evidence](documentation-evidence.md), [Master Plan](../Master-Plan.md), [Master Architecture](../Master-Architecture.md), [ADR-025](../adr/ADR-025-first-party-knowledge-runtime.md), [ADR-026](../adr/ADR-026-knowledge-provenance-and-authority.md).
