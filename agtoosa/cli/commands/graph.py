"""Graph operations."""


def register(add) -> None:
    # agtoosa graph ...
    graph_parser = add("graph", help="Graph-native knowledge engine operations")
    graph_sub = graph_parser.add_subparsers(dest="graph_action", required=True)

    # agtoosa graph build
    build_p = graph_sub.add_parser("build", help="Index workspace into local knowledge graph")
    build_p.add_argument("--clean", action="store_true", help="Clean rebuild of all graph tables")

    # agtoosa graph status
    graph_sub.add_parser("status", help="Display graph status and health metrics")
    trust_p = graph_sub.add_parser("trust", help="Check graph coverage and freshness without reindexing")
    trust_p.add_argument("--json", action="store_true", help="Emit the versioned graph trust report")

    # agtoosa graph query <query>
    query_p = graph_sub.add_parser("query", help="Full-text search across indexed nodes")
    query_p.add_argument("query", type=str, help="Search query string")
    query_p.add_argument("-n", "--limit", type=int, default=15, help="Maximum results to return")
    query_p.add_argument("--hybrid", action="store_true", help="Perform hybrid search combining FTS5 lexical ranking and dense vector similarity")
    query_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")

    # agtoosa graph explain <target>
    explain_p = graph_sub.add_parser("explain", help="Inspect an entity's definition, callers, and callees")
    explain_p.add_argument("target", type=str, help="Target symbol or file name")
    explain_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa graph path <source> <target>
    path_p = graph_sub.add_parser("path", help="Find directed path between two entities")
    path_p.add_argument("source", type=str, help="Starting node name")
    path_p.add_argument("target", type=str, help="Destination node name")
    path_p.add_argument("--json", action="store_true", help="Print path, confidence and weakest_hop as JSON")

    # agtoosa graph impact <target>
    impact_p = graph_sub.add_parser("impact", help="Calculate upstream blast radius when an entity changes")
    impact_p.add_argument("target", type=str, help="Modified symbol or file name")
    impact_p.add_argument("-d", "--depth", type=int, default=3, help="Max traversal depth (default: 3)")
    impact_p.add_argument("--federated", action="store_true", help="Analyze blast radius across local and federated repositories")
    impact_p.add_argument("--production", action="store_true", help="Weight blast radius with runtime telemetry traffic and error rates")
    impact_p.add_argument("--json", action="store_true", help="Output as JSON")
    impact_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")

    # agtoosa graph symbols <file>
    symbols_p = graph_sub.add_parser("symbols", help="List all symbols in a file with line ranges, caller counts, and blast radius")
    symbols_p.add_argument("file", type=str, help="Target file path")
    symbols_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa graph export
    export_p = graph_sub.add_parser("export", help="Export graph to JSON, Obsidian, GraphML, Cypher, or DOT")
    export_p.add_argument("-o", "--output", type=str, help="Path to write export output")
    export_p.add_argument("-f", "--format", type=str, default="json", choices=["json", "obsidian", "graphml", "cypher", "dot"], help="Export format (default: json)")
    export_p.add_argument("--bundle", action="store_true", help="Write agtoosa-out/ with graph.html, AGTOOSA_REPORT.md and graph.json")
    export_p.add_argument("--out", type=str, default=None, help="Bundle parent directory inside the workspace (default: workspace root)")

    # agtoosa graph view
    view_p = graph_sub.add_parser("view", help="Generate standalone offline HTML graph visualizer")
    view_p.add_argument("-o", "--output", type=str, help="Path to write HTML file (default: .agtoosa/graph_view.html)")
    view_p.add_argument("--filter", type=str, help="Filter by node type (e.g. class, function, story)")
    view_p.add_argument("--open", action="store_true", help="Automatically open generated visualizer in web browser")
    view_p.add_argument("--serve", action="store_true", help="Start interactive Agtoosa Studio HTTP server with 2-way refactoring actions")
    view_p.add_argument("--port", type=int, default=8080, help="Port for Agtoosa Studio server (default: 8080)")
    view_p.add_argument("--host", type=str, default="127.0.0.1", help="Host address to bind Agtoosa Studio server (default: 127.0.0.1)")
    view_p.add_argument("--strict-port", action="store_true", help="Fail if the specified port is in use rather than finding the next available port")

    # agtoosa graph report
    report_p = graph_sub.add_parser("report", help="Generate architecture health, cycle detection, and centrality report")
    report_p.add_argument("-o", "--output", type=str, help="Path to write report output")
    report_p.add_argument("-f", "--format", type=str, default="text", choices=["text", "markdown", "json"], help="Report format (default: text)")

    # agtoosa graph watch
    watch_p = graph_sub.add_parser("watch", help="Continuously monitor workspace and incrementally sync graph")
    watch_p.add_argument("--interval", type=float, default=1.0, help="Poll interval in seconds (default: 1.0)")
    watch_p.add_argument("--debounce", type=float, default=0.5, help="Debounce window in seconds (default: 0.5)")

    # agtoosa graph hooks
    hooks_p = graph_sub.add_parser("hooks", help="Manage automated Agtoosa Git hooks")
    hooks_p.add_argument("hook_action", type=str, nargs="?", default="status", choices=["install", "remove", "status"], help="Action: install, remove, or status")

    # agtoosa graph embeddings
    emb_p = graph_sub.add_parser("embeddings", help="Manage dense semantic vector embeddings")
    emb_sub = emb_p.add_subparsers(dest="embeddings_action", required=True)
    emb_build = emb_sub.add_parser("build", help="Build or rebuild vector embeddings for all graph nodes")
    emb_build.add_argument("--clean", action="store_true", help="Clean rebuild of all stored embeddings")
    emb_sub.add_parser("status", help="Report vector embeddings index status")

    # agtoosa graph federate
    fed_p = graph_sub.add_parser("federate", help="Cross-repository graph federation and contract management")
    fed_sub = fed_p.add_subparsers(dest="federate_action", required=True)

    fed_add = fed_sub.add_parser("add", help="Register a federated repository (local path or git URL)")
    fed_add.add_argument("name", type=str, help="Repository unique alias")
    fed_add.add_argument("uri", type=str, help="Local directory path or Git clone URL")
    fed_add.add_argument("-s", "--schema", type=str, help="Path to API schema contract (OpenAPI, Proto, GraphQL)")

    fed_list = fed_sub.add_parser("list", help="List registered federated repositories")
    fed_list.add_argument("--json", action="store_true", help="Output list as JSON")

    fed_sync = fed_sub.add_parser("sync", help="Synchronize and ingest federated repositories and contracts")
    fed_sync.add_argument("name", type=str, nargs="?", help="Specific repository alias to sync (or all if omitted)")
    fed_sync.add_argument("--clean", action="store_true", help="Clean rebuild of federated repo nodes")

    fed_rm = fed_sub.add_parser("remove", help="Remove a federated repository and purge its nodes")
    fed_rm.add_argument("name", type=str, help="Repository unique alias to remove")

    # agtoosa graph routes
    routes_p = graph_sub.add_parser("routes", help="List discovered HTTP API endpoints and bound handler functions")
    routes_p.add_argument("-m", "--method", type=str, choices=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"], help="Filter by HTTP method")
    routes_p.add_argument("--json", action="store_true", help="Output routes as JSON")

    # agtoosa graph di <symbol>
    di_p = graph_sub.add_parser("di", help="Trace dependency injection providers and consumers for a symbol")
    di_p.add_argument("symbol", type=str, help="Target function, class, or service symbol")
    di_p.add_argument("--json", action="store_true", help="Output DI graph as JSON")

    # agtoosa graph events
    events_p = graph_sub.add_parser("events", help="List message queue topics, pub/sub channels, task queues, and async lineage")
    events_p.add_argument("-t", "--topic", type=str, help="Filter by topic or queue name")
    events_p.add_argument("--json", action="store_true", help="Output event lineage as JSON")

    # agtoosa graph topology
    topo_p = graph_sub.add_parser("topology", help="Inspect distributed runtime service topology, RPC links, and latency bottlenecks")
    topo_p.add_argument("-s", "--service", type=str, help="Filter topology to specific service name or ID")
    topo_p.add_argument("--json", action="store_true", help="Output service topology as JSON")

    # agtoosa graph capabilities (DEV-040/043)
    caps_p = graph_sub.add_parser("capabilities", help="Inspect installed parser coverage and language capabilities")
    caps_p.add_argument("--json", action="store_true", help="Output parser capabilities as JSON")

    # agtoosa graph verify (DEV-043)
    verify_p = graph_sub.add_parser("verify", help="Verify knowledge graph integrity and source hash freshness")
    verify_p.add_argument("--json", action="store_true", help="Output verification status as JSON")

    # agtoosa graph drift visual (DEV-033)
    drift_p = graph_sub.add_parser("drift", help="Detect architecture drift between models and code")
    drift_sub = drift_p.add_subparsers(dest="drift_action", required=True)
    drift_vis_p = drift_sub.add_parser("visual", help="Audit visual diagrams against AST callgraphs")
    drift_vis_p.add_argument("--strict", action="store_true", help="Exit 1 if drift or ghost nodes are detected")
    drift_vis_p.add_argument("--json", action="store_true", help="Output drift audit as JSON")

    # agtoosa graph spectral (DEV-052)
    spectral_p = graph_sub.add_parser("spectral", help="Algebraic and spectral graph theory analysis (Laplacian, Fiedler cut, spectral radius, FAS)")
    spectral_p.add_argument("--cut", action="store_true", help="Compute Cheeger conductance bisection cut")
    spectral_p.add_argument("--radius", action="store_true", help="Compute Perron-Frobenius spectral radius and epidemic threshold")
    spectral_p.add_argument("--fas", action="store_true", help="Compute Minimum Feedback Arc Set")
    spectral_p.add_argument("--transitive", action="store_true", help="Compute Poset Transitive Reduction (Hasse diagram)")
    spectral_p.add_argument("--json", action="store_true", help="Output spectral analysis as JSON")

    # agtoosa graph curvature (DEV-054)
    curv_p = graph_sub.add_parser("curvature", help="Discrete differential geometry: Forman-Ricci curvature and Gromov hyperbolicity")
    curv_p.add_argument("-n", "--top", type=int, default=10, help="Top fragile choke points to display (default: 10)")
    curv_p.add_argument("--hyperbolic", action="store_true", help="Evaluate Gromov delta-hyperbolicity tree-likeness")
    curv_p.add_argument("--json", action="store_true", help="Output curvature analysis as JSON")


def dispatch(args, workspace_root):
    from agtoosa.cli.graph_cmd import (
        cmd_graph_build,
        cmd_graph_status,
        cmd_graph_query,
        cmd_graph_export,
    )
    if args.graph_action == "build":

        return cmd_graph_build(args, workspace_root)
    elif args.graph_action == "status":
        return cmd_graph_status(args, workspace_root)
    elif args.graph_action == "trust":
        from agtoosa.cli.graph_cmd import cmd_graph_trust
        return cmd_graph_trust(args, workspace_root)
    elif args.graph_action == "query":
        return cmd_graph_query(args, workspace_root)
    elif args.graph_action == "explain":
        from agtoosa.cli.graph_cmd import cmd_graph_explain
        return cmd_graph_explain(args, workspace_root)
    elif args.graph_action == "path":
        from agtoosa.cli.graph_cmd import cmd_graph_path
        return cmd_graph_path(args, workspace_root)
    elif args.graph_action == "impact":
        from agtoosa.cli.graph_cmd import cmd_graph_impact
        return cmd_graph_impact(args, workspace_root)
    elif args.graph_action == "symbols":
        from agtoosa.cli.graph_cmd import cmd_graph_symbols
        return cmd_graph_symbols(args, workspace_root)
    elif args.graph_action == "export":
        return cmd_graph_export(args, workspace_root)
    elif args.graph_action == "view":
        from agtoosa.cli.graph_cmd import cmd_graph_view
        return cmd_graph_view(args, workspace_root)
    elif args.graph_action == "report":
        from agtoosa.cli.graph_cmd import cmd_graph_report
        return cmd_graph_report(args, workspace_root)
    elif args.graph_action == "watch":
        from agtoosa.cli.graph_cmd import cmd_graph_watch
        return cmd_graph_watch(args, workspace_root)
    elif args.graph_action == "hooks":
        from agtoosa.cli.graph_cmd import cmd_graph_hooks
        return cmd_graph_hooks(args, workspace_root)
    elif args.graph_action == "embeddings":
        if args.embeddings_action == "build":
            from agtoosa.cli.graph_cmd import cmd_graph_embeddings_build
            return cmd_graph_embeddings_build(args, workspace_root)
        elif args.embeddings_action == "status":
            from agtoosa.cli.graph_cmd import cmd_graph_embeddings_status
            return cmd_graph_embeddings_status(args, workspace_root)
    elif args.graph_action == "federate":
        from agtoosa.cli.graph_cmd import cmd_graph_federate
        return cmd_graph_federate(args, workspace_root)
    elif args.graph_action == "routes":
        from agtoosa.cli.graph_cmd import cmd_graph_routes
        return cmd_graph_routes(args, workspace_root)
    elif args.graph_action == "di":
        from agtoosa.cli.graph_cmd import cmd_graph_di
        return cmd_graph_di(args, workspace_root)
    elif args.graph_action == "events":
        from agtoosa.cli.graph_cmd import cmd_graph_events
        return cmd_graph_events(args, workspace_root)
    elif args.graph_action == "topology":
        from agtoosa.cli.graph_cmd import cmd_graph_topology
        return cmd_graph_topology(args, workspace_root)
    elif args.graph_action == "capabilities":
        from agtoosa.cli.graph_cmd import cmd_graph_capabilities
        return cmd_graph_capabilities(args, workspace_root)
    elif args.graph_action == "verify":
        from agtoosa.cli.graph_cmd import cmd_graph_verify
        return cmd_graph_verify(args, workspace_root)
    elif args.graph_action == "drift":
        if args.drift_action == "visual":
            from agtoosa.cli.graph_cmd import cmd_graph_drift_visual
            return cmd_graph_drift_visual(args, workspace_root)
    elif args.graph_action == "spectral":
        from agtoosa.cli.graph_cmd import cmd_graph_spectral
        return cmd_graph_spectral(args, workspace_root)
    elif args.graph_action == "curvature":
        from agtoosa.cli.graph_cmd import cmd_graph_curvature
        return cmd_graph_curvature(args, workspace_root)
    return NotImplemented
