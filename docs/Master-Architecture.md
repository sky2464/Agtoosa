# Agtoosa2 — Master Architecture

> **Architecture Document for Agtoosa Revision 2**
> **Core Concept:** Unified Graph-Native Engineering Operating System.

---

## 1. Architectural Mission

Agtoosa2 unifies code comprehension, project planning, and delivery assurance into a single, queryable knowledge graph. Instead of relying on fragile text templates and duplicate shell scripts, Agtoosa2 delivers a Python 3.11+ engine that parses abstract syntax trees (ASTs), tracks engineering specifications and tasks, compiles bounded context for AI coding agents, and mathematically verifies lifecycle gates before release.

---

## 2. Quality Attributes & Design Principles

| Attribute | Target | Architectural Mechanism |
|---|---|---|
| **Simplicity** | Single cross-platform runtime | Modern Python 3.14+ CLI replacing dual Bash/PowerShell codebases. |
| **Performance** | Sub-second queries, fast indexing | SQLite transactional storage with FTS5 inverted indexes and NetworkX in-memory graphs. |
| **Token Efficiency** | >70% context reduction for LLMs | Graph-compiled Context Packs (Context RAG v2) instead of giant static prompt dumps. |
| **Integrity** | Mathematical proof of readiness | Graph invariant verification for `Spec → Build → Review → Ship` transitions. |
| **Zero Bloat** | Low dependency footprint | Self-contained project-local `.agtoosa/` storage; no external database servers or daemons required. |

---

## 3. C4 Architecture Models

### 3.1 System Context

```mermaid
flowchart LR
    Dev[Developer / Maintainer]
    Agent[AI Coding Agent\nClaude, Cursor, Gemini, Copilot]
    Agtoosa[Agtoosa2 Core CLI & Engine]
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
        Parser[Tree-sitter AST Parser Engine]
        Context[Context Compiler v2 - Graph RAG]
        Lifecycle[Lifecycle State Machine]
        Query[Graph Query & Impact Engine]
    end

    subgraph Data & Storage
        Store[(SQLite FTS5 Store\n.agtoosa/graph.db)]
        Network[NetworkX MultiDiGraph Runtime]
        Cache[Content Fingerprint Cache]
    end

    CLI --> Parser
    CLI --> Lifecycle
    CLI --> Query
    MCP --> Query
    MCP --> Context
    Parser --> Store
    Parser --> Cache
    Query <--> Network
    Network <--> Store
    Lifecycle <--> Store
```

---

## 4. Unified Graph Data Model

The core storage model in `.agtoosa/graph.db` consists of:

### 4.1 Node Categories

```
┌────────────────────────────────────────────────────────────────────────┐
│                          Unified Node Schema                           │
├─────────────────┬──────────────────┬─────────────────┬─────────────────┤
│ Implementation  │ Specification    │ Verification    │ Provenance      │
├─────────────────┼──────────────────┼─────────────────┼─────────────────┤
│ • File          │ • Epic           │ • TestCase      │ • Commit        │
│ • Module        │ • Story (DEV-XX) │ • TestRun       │ • Snapshot      │
│ • Class         │ • Criterion      │ • Evidence      │ • Fingerprint   │
│ • Function      │ • Task           │ • ReviewSignoff │ • Author        │
│ • Package       │ • ADR / Decision │                 │                 │
└─────────────────┴──────────────────┴─────────────────┴─────────────────┘
```

### 4.2 Edge Semantics
- `CALLS`: Function A calls Function B.
- `IMPORTS`: Module A imports Symbol B.
- `DEFINES`: File A defines Class/Function B.
- `IMPLEMENTS`: Symbol A implements Task/Criterion B.
- `VERIFIES`: Test A verifies Criterion B.
- `EVIDENCED_BY`: Test/Story A is backed by Evidence B.
- `DEPENDS_ON`: Node A requires Node B.

---

## 5. Failure Containment & Degradation

1. **Non-destructive Storage**: All generated graph data is strictly stored in `.agtoosa/graph.db` and can be reconstructed cleanly via `agtoosa graph build --clean`.
2. **Graceful Fallback**: If Python dependencies or the graph database are temporarily unavailable, core project files and documentation remain standard human-readable Markdown and code.
3. **Atomic Writes**: Individual database operations use SQLite transactions. Whole-index publication is a future acceptance requirement: the [2026-09-30 fault probe](research/2026-09-30-parity-revalidation.md) shows that extraction failure can remove previously indexed symbols. DEV-066 must stage extraction and publish graph state, references, fingerprints and metadata together.

## 6. Future Architecture: EPIC-002 Acceptance Closure

[EPIC-002](specs/epic-002-measured-parity-and-knowledge-coverage.md) extends the existing engine with measured evaluation (DEV-064), optional language adapters (DEV-065), atomic publication (DEV-066), content adapters (DEV-067), cited investigation (DEV-068), and a paired comparison/evidence ledger (DEV-069). These components are planned; current syntax extraction uses Python AST and mostly limited non-Python backends. The Tree-sitter component in the conceptual diagram is a target capability, not the installed default.

The publication boundary must own a complete snapshot. Failed extraction retains the previous valid snapshot with accurate freshness; derived indexing cannot erase manual lifecycle/evidence records. Content adapters emit source-bound body/page/region/time citations and feed semantic enrichment through explicit provider configuration. Query/wiki/context results share snapshot, coverage and uncertainty semantics across CLI, MCP, Studio and the extension. Measured claim artifacts identify their versions, scored universe and budgets; they do not promote inferred knowledge into lifecycle approval or test-pass evidence.
