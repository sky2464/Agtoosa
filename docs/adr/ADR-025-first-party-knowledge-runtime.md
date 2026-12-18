# ADR-025: First-Party Project-Local Knowledge Runtime

**Status**: Proposed
**Date**: 2026-10-03
**Deciders**: User-confirmed portfolio direction; child specs pending review
**Related**: DEV-156–DEV-164; ADR-008 operating contexts; ADR-018 recoverable project transactions

## Context

AgToosa is a Bash/PowerShell framework generator. The requested native knowledge engine adds a persistent project-local runtime, structural/semantic extraction and graph retrieval without rewriting the generator. Current source inventory does not install recursive engine source; hidden template examples already have a repository gitignore exception. Existing workflows must remain usable when graph dependencies are absent.

## Decision

1. Ship AgToosa-owned Python 3.11+ source from `template/.agtoosa/engine/graph/` into the same project-local path through existing releases/installers. Tree-sitter, SQLite/FTS5, NetworkX and bundled Cytoscape.js supply primitives; no the reference tool package or copied engine is allowed.
2. Bash, native PowerShell, installed launchers and assistant adapters dispatch one engine. Bootstrap/setup/status preflights use the standard library and lazy optional imports.
3. The user selected automatic isolated dependency setup during writable `/agtoosa-init`; establish a structural baseline on success. Manual setup supports later retry/repair and an explicit offline wheelhouse.
4. Keep dependency environments outside the source ownership subtree, at stable final paths keyed by validated locks. Activate only a tested environment; preserve the previous selection on failure. Never change system Python or elevate.
5. Preserve project-owned `graph-config.json` and unrelated documents/configuration during update/rollback/uninstall. Keep rebuildable snapshots/caches/default exports under `.agtoosa/graph/`.
6. Missing Python/FTS5/network/dependencies produces disclosed graph degradation and source inspection, preserving the current lifecycle. Read-only hosts do not perform setup or graph mutation.
7. Keep runtime implementation and command/mode registration staged. All components in this ADR are planned until their stage passes acceptance.

## Rationale

A first-party Python boundary supports established parsing/graph libraries while the shell generators retain installation and lifecycle integration. One engine prevents divergent Windows behavior. Optional/degraded graph operations preserve existing installations; automatic init setup satisfies the user's selected onboarding behavior.

Official metadata shows NetworkX 3.7 requires Python >=3.12; 3.6.1 is the initial >=3.11 candidate (excluding 3.14.1). Candidate dependency versions, wheel architectures, licenses and grammar compatibility require actual matrix validation before release; see the baseline.

## Consequences

### Positive

- One graph implementation and result contract across existing platforms.
- Local deterministic indexing, isolated dependencies and explicit offline preparation.
- Existing generator behavior remains available without the Python runtime.

### Negative

- Adds dependency/wheel and three-OS release certification work.
- Requires recursive source ownership, update/rollback/uninstall changes and optional dependency reporting.
- Automatic init dependency installation can be unavailable under corporate/offline policies; fallback and retry must remain clear.

## Alternatives Considered

| Option | Rejected because |
|--------|------------------|
| Depend on the reference tool or fork/copy its engine | Conflicts with first-party ownership and the confirmed no-dependency/no-copied-engine boundary. |
| Reimplement all parsing/graph primitives in shell | Duplicates mature primitives and increases platform divergence. |
| Rewrite the Bash/PowerShell generator in Python | Expands scope and breaks the agreed generator boundary. |
| Global/user-wide pip environment | Violates isolated project ownership and safe update behavior. |
| Explicit setup as the only initial path | User selected setup during init; retain explicit setup for subsequent recovery/offline use. |
