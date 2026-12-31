"""Knowledge ingestion, documentation and queries."""


def register(add) -> None:
    # agtoosa ingest <target> (DEV-033)
    ingest_p = add("ingest", help="Ingest multimodal diagram, markdown, or URL")
    ingest_p.add_argument("target", type=str, help="Path to diagram, doc, or URL")
    ingest_p.add_argument("--json", action="store_true", help="Output ingestion result as JSON")

    # agtoosa add <url> (DEV-033)
    add_p = add("add", help="Add remote documentation or RFC URL")
    add_p.add_argument("url", type=str, help="Target URL")
    add_p.add_argument("--json", action="store_true", help="Output ingestion result as JSON")

    # agtoosa wiki ... (DEV-034)
    wiki_p = add("wiki", help="Living C4 architecture wiki and Martin metrics engine")
    wiki_sub = wiki_p.add_subparsers(dest="wiki_action", required=True)
    wiki_build_p = wiki_sub.add_parser("build", help="Generate living architecture wiki and C4 diagrams")
    wiki_build_p.add_argument("-d", "--dir", type=str, help="Target wiki directory (default: .agtoosa/wiki)")
    wiki_build_p.add_argument("-f", "--format", type=str, default="obsidian", choices=["obsidian", "standard"], help="Markdown format (default: obsidian)")
    wiki_build_p.add_argument("--json", action="store_true", help="Output wiki summary as JSON")

    wiki_metrics_p = wiki_sub.add_parser("metrics", help="Compute Robert C. Martin coupling and stability metrics")
    wiki_metrics_p.add_argument("--json", action="store_true", help="Output Martin metrics as JSON")

    # agtoosa extract semantic (DEV-035)
    extract_p = add("extract", help="Multi-agent semantic extraction and hallucination guard")
    extract_sub = extract_p.add_subparsers(dest="extract_action", required=True)
    extract_sem_p = extract_sub.add_parser("semantic", help="Extract grounded concepts from documentation assets")
    extract_sem_p.add_argument("-d", "--dir", "--docs", dest="dir", type=str, help="Documentation directory (default: docs/)")
    extract_sem_p.add_argument("--chunk-size", type=int, default=15, help="Batch size for parallel/chunk processing (default: 15)")
    extract_sem_p.add_argument("--strict-grounding", action="store_true", help="Reject ungrounded symbols without fuzzy repair")
    extract_sem_p.add_argument("--json", action="store_true", help="Output extraction report as JSON")

    # agtoosa audit (DEV-036)
    audit_p = add("audit", help="Run Socratic architecture audit & generate GRAPH_REPORT.md")
    audit_p.add_argument("-o", "--output", type=str, help="Output file path (default: GRAPH_REPORT.md)")
    audit_p.add_argument("-f", "--format", type=str, default="markdown", choices=["markdown", "json"], help="Output format (default: markdown)")
    audit_p.add_argument("--generate-blueprints", action="store_true", default=True, help="Attach 1-click refactoring blueprints")
    audit_p.add_argument("--json", action="store_true", help="Output audit report as JSON to stdout")

    # agtoosa query <question> (DEV-037)
    budget_query_p = add("query", help="Token-budgeted topology query with AST skeleton extraction")
    budget_query_p.add_argument("query", nargs="+", help="Question or target symbol to search; 'project <question>' answers across code, specs, decisions, runs and PRs with cited, freshness-flagged lines (DEV-278)")
    budget_query_p.add_argument("-b", "--budget", type=int, default=1500, help="Maximum token budget (default: 1500)")
    budget_query_p.add_argument("-s", "--strategy", type=str, default="hybrid", choices=["pagerank", "bfs", "dfs", "hybrid"], help="Traversal ranking strategy (default: hybrid)")
    budget_query_p.add_argument("--json", action="store_true", help="Output context pack as JSON")
    budget_query_p.add_argument("--explain", action="store_true", help="Also show how the answer was chosen, with its numbers")
    budget_query_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")


def dispatch(args, workspace_root):
    if args.command == "ingest":
        from agtoosa.cli.graph_cmd import cmd_ingest
        return cmd_ingest(args, workspace_root)
    elif args.command == "add":
        from agtoosa.cli.graph_cmd import cmd_add
        return cmd_add(args, workspace_root)
    elif args.command == "wiki":
        if args.wiki_action == "build":
            from agtoosa.cli.graph_cmd import cmd_wiki_build
            return cmd_wiki_build(args, workspace_root)
        elif args.wiki_action == "metrics":
            from agtoosa.cli.graph_cmd import cmd_wiki_metrics
            return cmd_wiki_metrics(args, workspace_root)
    elif args.command == "extract":
        if args.extract_action == "semantic":
            from agtoosa.cli.graph_cmd import cmd_extract_semantic
            return cmd_extract_semantic(args, workspace_root)
    elif args.command == "audit":
        from agtoosa.cli.graph_cmd import cmd_audit
        return cmd_audit(args, workspace_root)
    elif args.command == "query":
        from agtoosa.cli.graph_cmd import cmd_budgeted_query
        return cmd_budgeted_query(args, workspace_root)
    return NotImplemented
