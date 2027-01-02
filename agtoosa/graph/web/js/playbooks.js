// ==========================================
// Agtoosa Studio: Interactive Scenario Playbooks (DEV-062)
// "Architecture in Action" Step-by-Step Execution Stepper
// ==========================================

const PLAYBOOK_SCENARIOS = [
  {
    id: "ingest_build",
    name: "How code gets into the graph",
    icon: "🧠",
    badge: "agtoosa graph build",
    description: "Traces raw source code discovery, polyglot AST extraction, transactional SQLite storage, and health metrics calculation.",
    steps: [
      {
        stepNum: 1,
        title: "Start the command",
        subsystem: "CLI Layer",
        targetNodeIds: ["file:agtoosa/cli/main.py", "func:agtoosa/cli/main.py:main", "file:agtoosa/cli/graph_cmd.py"],
        intent: "Read the command and its settings",
        description: "CLI receives 'graph build', parses flags, sets up the workspace boundary, and invokes the indexing orchestrator.",
        codeLocation: "agtoosa/cli/main.py:main",
        dataPassed: "Workspace path & target database configuration"
      },
      {
        stepNum: 2,
        title: "Find the files",
        subsystem: "AST Parser Subsystem",
        targetNodeIds: ["file:agtoosa/parser/scanner.py", "func:agtoosa/parser/scanner.py:scan_workspace"],
        intent: "Directory & File Enumeration",
        description: "Scans repository files, honoring .gitignore, hidden files, and exclusions to build a verified list of source files.",
        codeLocation: "agtoosa/parser/scanner.py:scan_workspace",
        dataPassed: "List of valid source files (.py, .ts, .js, .md)"
      },
      {
        stepNum: 3,
        title: "Read the code",
        subsystem: "AST Parser Subsystem",
        targetNodeIds: ["file:agtoosa/parser/capabilities.py", "file:agtoosa/parser/doc_parser.py"],
        intent: "Syntax Analysis & Symbol Resolution",
        description: "Extracts classes, functions, docstrings, imports, call references, and story criteria into discrete AST nodes.",
        codeLocation: "agtoosa/parser/capabilities.py",
        dataPassed: "Raw AST symbol nodes and directional edge tuples"
      },
      {
        stepNum: 4,
        title: "Save the graph",
        subsystem: "Knowledge Graph & Storage",
        targetNodeIds: ["file:agtoosa/graph/store.py", "class:agtoosa/graph/store.py:GraphStore"],
        intent: "Atomic Persistence & Indexing",
        description: "Commits AST nodes, relations, and full-text search indexes atomically into .agtoosa/graph.db with zero data corruption.",
        codeLocation: "agtoosa/graph/store.py:GraphStore",
        dataPassed: "Persistent SQLite relational tables (nodes, edges, metadata)"
      },
      {
        stepNum: 5,
        title: "Grade the code",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/graph/metrics.py", "class:agtoosa/graph/metrics.py:MetricsEngine", "func:agtoosa/graph/metrics.py:MetricsEngine.compute_all"],
        intent: "Architecture Verification & Scoring",
        description: "Finds the most connected code, detects circular dependency loops (Tarjan algorithm), and produces the architecture grade.",
        codeLocation: "agtoosa/graph/metrics.py:MetricsEngine.compute_all",
        dataPassed: "Health scorecard, Grade A-F, and top architectural hubs"
      }
    ]
  },
  {
    id: "ai_rag_query",
    name: "How an agent asks for context",
    icon: "🤖",
    badge: "agtoosa query",
    description: "How AI coding agents (Cursor, Claude, Antigravity) retrieve bounded subgraphs with zero token bloat.",
    steps: [
      {
        stepNum: 1,
        title: "Receive the question",
        subsystem: "Native MCP Protocol",
        targetNodeIds: ["file:agtoosa/mcp/server.py", "class:agtoosa/mcp/server.py:MCPServer", "func:agtoosa/mcp/server.py:MCPServer.handle_tool_call"],
        intent: "JSON-RPC Stdio Request",
        description: "AI assistant issues a tool call (e.g. 'get_context') requesting relevant symbols for an implementation task.",
        codeLocation: "agtoosa/mcp/server.py:MCPServer.handle_tool_call",
        dataPassed: "Target prompt / symbol query string"
      },
      {
        stepNum: 2,
        title: "Find related code",
        subsystem: "Knowledge Graph & Storage",
        targetNodeIds: ["file:agtoosa/graph/store.py", "class:agtoosa/graph/store.py:GraphStore"],
        intent: "K-Hop Neighborhood Expansion",
        description: "Traverses call graph outward from candidate matching symbols to collect direct callers, callees, and type definitions.",
        codeLocation: "agtoosa/graph/store.py:GraphStore",
        dataPassed: "Local subgraph neighborhood containing candidate symbols"
      },
      {
        stepNum: 3,
        title: "Keep what fits",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/core/submodular.py", "class:agtoosa/core/submodular.py:SubmodularContextOptimizer"],
        intent: "Budgeted Maximum Coverage",
        description: "Selects the most informative nodes under a strict token budget and shows how close each selection is to the best possible coverage score.",
        codeLocation: "agtoosa/core/submodular.py:SubmodularContextOptimizer",
        dataPassed: "Only the code related to this change"
      },
      {
        stepNum: 4,
        title: "Write the answer",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/core/agent_rules.py"],
        intent: "High-Fidelity Prompt Formatting",
        description: "Synthesizes code skeletons, types, and architectural guardrails into ready-to-consume markdown for the LLM.",
        codeLocation: "agtoosa/core/agent_rules.py",
        dataPassed: "Context formatted for your AI assistant"
      }
    ]
  },
  {
    id: "quality_review",
    name: "How a review works",
    icon: "🛡️",
    badge: "agtoosa review",
    description: "Automated verification gate checking circular imports and 3-tier layering before git commit or PR merge.",
    steps: [
      {
        stepNum: 1,
        title: "Start the review",
        subsystem: "CLI Layer",
        targetNodeIds: ["file:agtoosa/core/agent_rules.py", "file:agtoosa/cli/main.py"],
        intent: "Fast Local Review Ingress",
        description: "Executes on commit or PR creation. Extracts git diff or current workspace state.",
        codeLocation: "agtoosa/core/agent_rules.py",
        dataPassed: "Modified symbols and working tree diff"
      },
      {
        stepNum: 2,
        title: "Look for circular imports",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/refactor/decoupler.py", "class:agtoosa/graph/metrics.py:MetricsEngine"],
        intent: "Circular Loop Elimination",
        description: "Runs Tarjan strongly connected components across call graph to detect feedback loops (e.g. A ➔ B ➔ A).",
        codeLocation: "agtoosa/refactor/decoupler.py",
        dataPassed: "Set of cyclic dependency paths"
      },
      {
        stepNum: 3,
        title: "Check the layers",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/graph/metrics.py"],
        intent: "Boundary Guardrail Enforcement",
        description: "Verifies Tier 3 (Storage) never imports Tier 1 (CLI) and Core models remain decoupled from transport layers.",
        codeLocation: "agtoosa/graph/metrics.py",
        dataPassed: "Layer crossing audit report"
      },
      {
        stepNum: 4,
        title: "Give the result",
        subsystem: "Decisions & Architecture",
        targetNodeIds: ["file:agtoosa/graph/metrics.py"],
        intent: "Blocking Status or Clean Green Signal",
        description: "Provides actionable, plain-English refactoring suggestions if debt is detected; passes cleanly if architecture is sound.",
        codeLocation: "agtoosa/graph/metrics.py",
        dataPassed: "Review pass/fail status and remediation commands"
      }
    ]
  },
  {
    id: "refactor_decouple",
    name: "How code is cleaned up",
    icon: "🪓",
    badge: "agtoosa refactor",
    description: "Automated cycle decoupling, dead code pruning, and atomic patch generation.",
    steps: [
      {
        stepNum: 1,
        title: "Find unused code",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/refactor/dead_code.py"],
        intent: "Unreachable Symbol Analysis",
        description: "Identifies functions, classes, and imports with 0 incoming callers that are safe to prune without breaking public APIs.",
        codeLocation: "agtoosa/refactor/dead_code.py",
        dataPassed: "List of dead code candidates with confidence scores"
      },
      {
        stepNum: 2,
        title: "Break a circular import",
        subsystem: "Core Engine",
        targetNodeIds: ["file:agtoosa/refactor/decoupler.py"],
        intent: "Dependency Inversion Principle (DIP)",
        description: "Synthesizes abstract protocol / interface classes to invert tight coupling between mutually dependent components.",
        codeLocation: "agtoosa/refactor/decoupler.py",
        dataPassed: "Synthesized interface code abstraction"
      },
      {
        stepNum: 3,
        title: "Save a way back",
        subsystem: "Knowledge Graph & Storage",
        targetNodeIds: ["file:agtoosa/graph/store.py"],
        intent: "Zero-Risk Modification",
        description: "Saves pre-refactoring snapshot before patching files, enabling 1-click instant rollback if needed.",
        codeLocation: "agtoosa/graph/store.py",
        dataPassed: "Rollback snapshot metadata record"
      }
    ]
  }
];

if (typeof window !== "undefined") {
  window.PLAYBOOK_SCENARIOS = PLAYBOOK_SCENARIOS;
}
