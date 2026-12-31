"""MCP tool catalogue, visibility policy and name-to-handler bindings."""

from typing import Any, Callable, Dict, List

from agtoosa.mcp.tools import ToolContext, analysis, architecture, graph, review, workflow, workspace

HANDLERS: Dict[str, Callable[[ToolContext, Dict[str, Any]], str]] = {
    "agtoosa_next_work_order": workflow.next_work_order,
    "agtoosa_investigate": workflow.investigate,
    "agtoosa_verify_ship": workflow.verify_ship,
    "agtoosa_watch_status": workflow.watch_status,
    "agtoosa_ask_project": workflow.ask_project,
    "agtoosa_list_specs": workflow.list_specs,
    "agtoosa_search_graph": graph.search_graph,
    "agtoosa_hybrid_search": graph.hybrid_search,
    "agtoosa_get_symbol": graph.get_symbol,
    "agtoosa_query_impact": graph.query_impact,
    "agtoosa_get_task_context": graph.get_task_context,
    "agtoosa_budgeted_query": graph.budgeted_query,
    "agtoosa_submodular_context": graph.submodular_context,
    "agtoosa_caption_request": workspace.caption_request,
    "agtoosa_caption_submit": workspace.caption_submit,
    "agtoosa_list_federated_repos": workspace.list_federated_repos,
    "agtoosa_sync_federation": workspace.sync_federation,
    "agtoosa_synthesize_microservice": workspace.synthesize_microservice,
    "agtoosa_check_monorepo_boundaries": architecture.check_monorepo_boundaries,
    "agtoosa_get_route_context": architecture.get_route_context,
    "agtoosa_get_di_graph": architecture.get_di_graph,
    "agtoosa_get_event_lineage": architecture.get_event_lineage,
    "agtoosa_get_service_topology": architecture.get_service_topology,
    "agtoosa_get_c4_diagram": architecture.get_c4_diagram,
    "agtoosa_generate_attestation": architecture.generate_attestation,
    "agtoosa_verify_attestation": architecture.verify_attestation,
    "agtoosa_spectral_analysis": analysis.spectral_analysis,
    "agtoosa_curvature_audit": analysis.curvature_audit,
    "agtoosa_causal_effect": analysis.causal_effect,
    "agtoosa_get_telemetry_heatmap": analysis.get_telemetry_heatmap,
    "agtoosa_run_performance_benchmark": analysis.run_performance_benchmark,
    "agtoosa_suggest_cycle_decoupling": review.suggest_cycle_decoupling,
    "agtoosa_detect_dead_code": review.detect_dead_code,
    "agtoosa_auto_repair_pr": review.auto_repair_pr,
    "agtoosa_get_socratic_audit": review.get_socratic_audit,
}


class ToolRegistry:
    """Keep presentation separate from invocation: hidden tools remain callable."""

    # Tools that write, run commands or call git in the workspace. A scan is read-only: its workspace is
    # a repository we do not own, so these are neither listed nor callable (DEV-283).
    WRITE_TOOLS = frozenset({
        "agtoosa_auto_repair_pr", "agtoosa_run_performance_benchmark", "agtoosa_synthesize_microservice",
        "agtoosa_sync_federation", "agtoosa_watch_status", "agtoosa_verify_ship",
        "agtoosa_caption_request", "agtoosa_caption_submit",
    })

    # Listed by default (DEV-290). Hidden tools still run when called by name.
    DEFAULT_TOOLS = (
        "agtoosa_ask_project", "agtoosa_search_graph", "agtoosa_get_symbol", "agtoosa_query_impact",
        "agtoosa_get_task_context", "agtoosa_investigate", "agtoosa_next_work_order", "agtoosa_verify_ship",
    )

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        tools = self._all_tool_definitions()
        if self.read_only:
            tools = [t for t in tools if t["name"] not in self.WRITE_TOOLS]
        return tools

    def listed_tools(self) -> List[Dict[str, Any]]:
        """What ``tools/list`` shows. Hiding is presentation only; read-only rules still apply to calls."""
        tools = self.get_tool_definitions()
        return tools if self.all_tools else [t for t in tools if t["name"] in self.DEFAULT_TOOLS]

    def _all_tool_definitions(self) -> List[Dict[str, Any]]:
        return self._caption_tool_definitions() + [
            {
                "name": "agtoosa_next_work_order",
                "description": "The one next step for this project and, when it is a build step, its work order.",
                "inputSchema": {"type": "object", "properties": {"story": {"type": "string", "description": "Optional story id, e.g. DEV-012"}}}
            },
            {
                "name": "agtoosa_search_graph",
                "description": "Full-text search across all codebase symbols, docstrings, and specifications.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query string"},
                        "limit": {"type": "integer", "description": "Maximum matches to return", "default": 10}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "agtoosa_get_symbol",
                "description": "Inspect an exact symbol or file: definition, docstring, callers, and callees.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string", "description": "Symbol name or file path"}
                    },
                    "required": ["symbol"]
                }
            },
            {
                "name": "agtoosa_query_impact",
                "description": "Calculate upstream blast radius (who calls or depends on target) before making edits.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "description": "Modified symbol or file"},
                        "depth": {"type": "integer", "description": "Max traversal depth", "default": 3},
                        "federated": {"type": "boolean", "description": "Include cross-repository callers and dependents", "default": True},
                        "production": {"type": "boolean", "description": "Weight blast radius with runtime traffic and error rates", "default": False}
                    },
                    "required": ["target"]
                }
            },
            {
                "name": "agtoosa_list_federated_repos",
                "description": "List all registered federated repositories and their contract synchronization status.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "agtoosa_sync_federation",
                "description": "Synchronize and ingest API schema contracts from registered federated repositories.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "repo_name": {"type": "string", "description": "Specific repository alias or omit for all"}
                    }
                }
            },
            {
                "name": "agtoosa_get_task_context",
                "description": "Compile a bounded, high-signal prompt pack for an active task or story.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "task_or_story": {"type": "string", "description": "Story ID (e.g. DEV-001) or Task ID"},
                        "hybrid": {"type": "boolean", "description": "Enable Hybrid GraphRAG v2 with semantic vector embeddings", "default": True},
                        "budget_tokens": {"type": "integer", "description": "Maximum tokens for the whole pack", "default": 1500}
                    },
                    "required": ["task_or_story"]
                }
            },
            {
                "name": "agtoosa_investigate",
                "description": "Cited answer with contradictions, snapshot, freshness and coverage fields.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"question": {"type": "string"}},
                    "required": ["question"]
                }
            },
            {
                "name": "agtoosa_hybrid_search",
                "description": "Hybrid semantic vector and full-text keyword search across codebase symbols using Reciprocal Rank Fusion (RRF).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query string"},
                        "limit": {"type": "integer", "description": "Maximum matches to return", "default": 10}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "agtoosa_verify_ship",
                "description": "Verify that all acceptance criteria and tasks for a story are complete.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "story_id": {"type": "string", "description": "Story ID to verify"}
                    },
                    "required": ["story_id"]
                }
            },
            {
                "name": "agtoosa_watch_status",
                "description": "Get real-time continuous watcher status, graph stats, and pending drift findings.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "agtoosa_check_monorepo_boundaries",
                "description": "Inspect monorepo package isolation boundaries, encapsulation leaks, circular package dependencies, and undeclared imports.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "strict": {"type": "boolean", "description": "Fail on warnings as well as errors", "default": False}
                    }
                }
            },
            {
                "name": "agtoosa_get_telemetry_heatmap",
                "description": "Retrieve runtime execution hotspot heatmaps (invocations, latency, error rates) across knowledge graph symbols.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "top": {"type": "integer", "description": "Top N hotspots to return", "default": 20}
                    }
                }
            },
            {
                "name": "agtoosa_suggest_cycle_decoupling",
                "description": "Analyze architectural cycles and generate dependency injection / protocol decoupling blueprints.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "agtoosa_detect_dead_code",
                "description": "Identify dead code / zombie symbols with zero callers and generate safe deletion blueprints.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "min_confidence": {"type": "string", "description": "Minimum confidence threshold: low, medium, or high", "default": "low"}
                    }
                }
            },
            {
                "name": "agtoosa_get_route_context",
                "description": "Retrieve comprehensive endpoint architecture: HTTP route, bound handler, injected DI services, and ORM tables.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "URL route path (e.g. /users or /orders/{id})"},
                        "method": {"type": "string", "description": "Optional HTTP verb (e.g. GET, POST)"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "agtoosa_get_di_graph",
                "description": "Retrieve dependency injection providers and consumers for a function, class, or service.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string", "description": "Symbol or service name (e.g. get_db_session or UsersService)"}
                    },
                    "required": ["symbol"]
                }
            },
            {
                "name": "agtoosa_get_event_lineage",
                "description": "Retrieve message queue topics, async publishers, subscribers, and event lineage across brokers (Kafka, RabbitMQ, Redis, Celery, BullMQ).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "topic": {"type": "string", "description": "Optional topic name, channel name, or task queue filter"}
                    }
                }
            },
            {
                "name": "agtoosa_get_service_topology",
                "description": "Retrieve distributed runtime service topology, cross-service RPC/HTTP call paths, latency percentiles, and network bottlenecks.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "service": {"type": "string", "description": "Optional service name to filter dependencies"}
                    }
                }
            },
            {
                "name": "agtoosa_get_c4_diagram",
                "description": "Generate hierarchical C4 Architecture-as-Code diagrams (Level 1: System Context, Level 2: Container, Level 3: Component) in Mermaid, PlantUML, or Structurizr DSL directly from the knowledge graph.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "level": {"type": "string", "description": "C4 level: context, container, or component", "default": "container"},
                        "format": {"type": "string", "description": "Diagram format: mermaid, plantuml, or structurizr", "default": "mermaid"},
                        "title": {"type": "string", "description": "Optional custom diagram title"}
                    }
                }
            },
            {
                "name": "agtoosa_auto_repair_pr",
                "description": "Autonomous AI repair agent diagnosing and synthesizing verified AST refactoring patches for circular dependencies, dead code, and architectural drift.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "dry_run": {"type": "boolean", "description": "Preview refactoring patch diff without modifying files", "default": True},
                        "base_ref": {"type": "string", "description": "Optional base git ref for diff evaluation"}
                    }
                }
            },
            {
                "name": "agtoosa_run_performance_benchmark",
                "description": "Execute continuous performance regression benchmarks on modified PR symbols or specific functions, comparing p95/p50 latency against baseline telemetry.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "description": "Optional symbol name, node ID, or path to benchmark"},
                        "base_ref": {"type": "string", "description": "Optional base git ref to benchmark modified symbols"},
                        "threshold_pct": {"type": "number", "description": "Regression threshold percentage (default: 10.0)", "default": 10.0},
                        "iterations": {"type": "integer", "description": "Benchmark iterations per symbol (default: 50)", "default": 50},
                        "save_baseline": {"type": "boolean", "description": "Whether to persist current measurements as new baseline", "default": False}
                    }
                }
            },
            {
                "name": "agtoosa_get_socratic_audit",
                "description": "Run active Socratic architecture audit detecting God nodes, cyclic hotspots, and unverified cross-modality couplings with 1-click refactoring blueprints (DEV-036).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "generate_blueprints": {"type": "boolean", "description": "Attach executable refactoring blueprints", "default": True}
                    }
                }
            },
            {
                "name": "agtoosa_ask_project",
                "description": "Answer a cross-artifact project question (code, specs, tests, decisions, runs, PRs, evidence) with cited lines; each citation carries a current, stale or unknown freshness flag (DEV-278).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "Question such as 'which code, tests and decisions support DEV-278?'"}
                    },
                    "required": ["question"]
                }
            },
            {
                "name": "agtoosa_budgeted_query",
                "description": "Execute token-budgeted topology query extracting high-centrality AST code skeletons within strict token limits (DEV-037).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query or target symbol"},
                        "budget_tokens": {"type": "integer", "description": "Maximum token budget", "default": 1500},
                        "strategy": {"type": "string", "description": "Ranking strategy (hybrid, pagerank, bfs, dfs)", "default": "hybrid"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "agtoosa_generate_attestation",
                "description": "Generate zero-knowledge architecture cryptographic attestation certificate with Merkle invariant proofs and blind commitments (DEV-038).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "signing_key": {"type": "string", "description": "Optional HMAC-SHA256 signing secret key"},
                        "salt": {"type": "string", "description": "Optional custom salt hex string"},
                        "include_leaves": {"type": "boolean", "description": "Include compliant leaf hashes in certificate", "default": False}
                    }
                }
            },
            {
                "name": "agtoosa_verify_attestation",
                "description": "Verify zero-knowledge architecture cryptographic attestation certificate (DEV-038).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "attestation": {"type": "object", "description": "Attestation JSON payload to verify"},
                        "signing_key": {"type": "string", "description": "Optional HMAC-SHA256 signing secret key"}
                    },
                    "required": ["attestation"]
                }
            },
            {
                "name": "agtoosa_synthesize_microservice",
                "description": "Autonomous cross-language microservice synthesis: generates gRPC (.proto), OpenAPI (3.0), and client/server adapters in Python, TypeScript, or Go (DEV-039).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "service_name": {"type": "string", "description": "Target service name"},
                        "target_lang": {"type": "string", "description": "Target language: python, typescript, go", "default": "python"},
                        "format": {"type": "string", "description": "Output format: proto, openapi, code, all", "default": "all"},
                        "output_dir": {"type": "string", "description": "Optional output directory to write artifacts to"}
                    }
                }
            },
            {
                "name": "agtoosa_list_specs",
                "description": "Inspect engineering specifications, criteria, and lifecycle tasks tracked in the Agtoosa knowledge graph (DEV-003).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "description": "Story ID (e.g. DEV-001) or 'all' to list all specifications", "default": "all"}
                    }
                }
            },
            {
                "name": "agtoosa_spectral_analysis",
                "description": "Execute algebraic and spectral graph theory analysis (DEV-052): graph Laplacian, Fiedler vector, Cheeger conductance bounds, spectral radius, minimum feedback arc set (FAS), transitive reduction, and Von Neumann graph entropy.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "mode": {
                            "type": "string",
                            "description": "Spectral analysis mode: 'all', 'cut' (Fiedler & Cheeger), 'radius' (Perron-Frobenius), 'fas' (Minimum Feedback Arc Set), 'transitive' (Transitive reduction / Hasse)",
                            "default": "all"
                        }
                    }
                }
            },
            {
                "name": "agtoosa_submodular_context",
                "description": "Compile a prompt pack within a token budget and report a certified lower bound on how close its coverage score is to the best possible (DEV-053, DEV-286).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "string",
                            "description": "Target story ID (e.g. DEV-001), task ID, or symbol name"
                        },
                        "budget_tokens": {
                            "type": "integer",
                            "description": "Token budget constraint for the prompt pack",
                            "default": 2000
                        }
                    },
                    "required": ["target"]
                }
            },
            {
                "name": "agtoosa_curvature_audit",
                "description": "Audit discrete differential geometry invariants (DEV-054): Forman-Ricci edge curvature identifying architectural choke points and Gromov delta-hyperbolicity measuring tree-likeness.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "top": {
                            "type": "integer",
                            "description": "Top N fragile negative-curvature choke points to return",
                            "default": 20
                        },
                        "hyperbolic": {
                            "type": "boolean",
                            "description": "Compute Gromov 4-point delta-hyperbolicity",
                            "default": True
                        }
                    }
                }
            },
            {
                "name": "agtoosa_causal_effect",
                "description": "Evaluate Structural Causal Models and Pearl's Do-Calculus (DEV-055): identify back-door paths, minimal adjustment sets, and compute Average Causal Effect (ACE) to unconfound correlation from causation.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Cause / treatment variable (symbol or node ID)"
                        },
                        "target": {
                            "type": "string",
                            "description": "Effect / outcome variable (symbol or node ID)"
                        },
                        "contingency_data": {
                            "type": "array",
                            "description": "Optional empirical observational records list: [{'var1': 0/1, 'var2': 0/1, ...}, ...]",
                            "items": {"type": "object"}
                        }
                    },
                    "required": ["source", "target"]
                }
            }
        ]


    @staticmethod
    def _caption_tool_definitions() -> List[Dict[str, Any]]:
        return [
            {
                "name": "agtoosa_caption_request",
                "description": "Ask the calling assistant to caption a workspace image (DEV-321). Returns a request_id, the image path and the prompt.",
                "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
            },
            {
                "name": "agtoosa_caption_submit",
                "description": "Submit the caption for a request_id; stored redacted as INFERRED with engine provenance 'assistant'.",
                "inputSchema": {"type": "object", "properties": {
                    "request_id": {"type": "string"}, "caption": {"type": "string"},
                    "model": {"type": "string"}}, "required": ["request_id", "caption"]},
            },
        ]
