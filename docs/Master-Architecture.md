# Agtoosa — Master Architecture

> **Architecture Document for Agtoosa**
> **Core Concept:** Unified Graph-Native Engineering Operating System.

---

## 1. Architectural Mission

Agtoosa unifies code comprehension, project planning, and delivery assurance into a single, queryable knowledge graph. Instead of relying on fragile text templates and duplicate shell scripts, Agtoosa delivers a Python 3.11+ engine that parses abstract syntax trees (ASTs), tracks engineering specifications and tasks, compiles bounded context for AI coding agents, and mathematically verifies lifecycle gates before release.

---

## 2. Quality Attributes & Design Principles

| Attribute | Target | Architectural Mechanism |
|---|---|---|
| **Simplicity** | Single cross-platform runtime | Python 3.11+ CLI replacing dual Bash/PowerShell codebases. |
| **Performance** | Sub-second queries, fast indexing | SQLite transactional storage with FTS5 inverted indexes; unchanged files are skipped by content hash. |
| **Token Efficiency** | Context that fits a set token budget | Graph-compiled context packs (default 1,500 tokens). Measured results are in [context-benchmark.md](context-benchmark.md). |
| **Integrity** | Mathematical proof of readiness | Graph invariant verification for `Spec → Build → Review → Ship` transitions. |
| **Zero Bloat** | No required dependencies | Grammars, media readers and NetworkX are optional extras. Self-contained project-local `.agtoosa/` storage; no external database servers or daemons required. |

---

## 3. C4 Architecture Models

### 3.1 System Context

```mermaid
flowchart LR
    Dev[Developer / Maintainer]
    Agent[AI Coding Agent\nClaude, Cursor, Gemini, Copilot]
    Agtoosa[Agtoosa Core CLI & Engine]
    Repo[Codebase & Workspace]
    Graph[(Local Knowledge Graph\n.agtoosa/graph.db)]

    Dev -->|runs commands| Agtoosa
    Agent -->|invokes MCP tools & reads context| Agtoosa
    Agtoosa -->|indexes code & specs| Repo
    Agtoosa <-->|reads & writes state| Graph
```

### 3.2 Container Architecture

```mermaid
flowchart TB
    subgraph Host Integration
        CLI[agtoosa CLI / bin/agtoosa]
        MCP[Native MCP Server]
    end

    subgraph Core Engine
        Parser[Parser Engine\nPython AST, optional grammars, pattern fallback]
        Context[Context Compiler v2 - Graph RAG]
        Lifecycle[Lifecycle State Machine]
        Query[Graph Query & Impact Engine]
    end

    subgraph Data & Storage
        Store[(SQLite FTS5 Store\n.agtoosa/graph.db)]
        Cache[Content Fingerprint Cache]
    end

    CLI --> Parser
    CLI --> Lifecycle
    CLI --> Query
    MCP --> Query
    MCP --> Context
    Parser --> Store
    Parser --> Cache
    Query <--> Store
    Lifecycle <--> Store
```

---

## 4. Unified Graph Data Model

The core storage model in `.agtoosa/graph.db` consists of:

### 4.1 Node Categories

| Layer | Node types |
|---|---|
| Implementation | file, module, class, function, variable, import |
| Runtime and data | endpoint, table, topic, service |
| Specification | epic, story, criterion, task |
| Verification | test, evidence |
| Knowledge | adr, doc, concept |
| Project | decision, plan_item, agent_run, pr |

### 4.2 Edge Semantics

| Group | Edge types |
|---|---|
| Code | contains, calls, imports, defines, inherits, mixes_in, depends_on, type_depends_on, references |
| Runtime | routes_to, injects, maps_to, publishes, subscribes, network_calls |
| Delivery | implements, verifies, evidenced_by |
| Project | decides, plans, ran, reviews, proves |

Every edge records where it came from. Edges read from the source count as stronger than inferred or ambiguous ones, and a path is only as strong as its weakest link. The types are defined in `agtoosa/core/model.py`.

---

## 5. Failure Containment & Degradation

1. **Non-destructive Storage**: All generated graph data is strictly stored in `.agtoosa/graph.db` and can be reconstructed cleanly via `agtoosa graph build --clean`.
2. **Graceful Fallback**: If Python dependencies or the graph database are temporarily unavailable, core project files and documentation remain standard human-readable Markdown and code.
3. **Atomic Writes**: An index run publishes removals, nodes, edges, fingerprints, metadata and cross-file links in one SQLite transaction. If it fails, the previous complete snapshot stays, and a file that cannot be parsed keeps its earlier symbols and is reported.

## 6. Coverage and Evidence

[EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) delivered measured evaluation (DEV-064), optional grammar adapters (DEV-065), atomic publication (DEV-066), content readers (DEV-067), cited investigation (DEV-068) and an evidence ledger (DEV-069). It closed on 2026-12-20. The paired retrieval, answer and citation runs were skipped, so no overall parity claim is made.

- **Languages.** Python uses the standard-library AST. Most other languages use a tree-sitter grammar when the `grammars` extra is installed and pattern matching otherwise. Swift, PHP and Scala need the extra.
- **Content.** Markdown, text and Office files are read with the standard library. PDF, images, audio and video need optional extras. Sections cite their page, region or time.
- **Shared answers.** CLI, MCP, Studio and the extension show the same snapshot, freshness, coverage and citations.
- **Limits.** Inferred knowledge never counts as approval or as a passing test. Current numbers and gaps are in [knowledge-coverage.md](knowledge-coverage.md).
