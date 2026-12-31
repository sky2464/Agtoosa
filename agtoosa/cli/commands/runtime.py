"""Telemetry, refactoring, architecture and server tools."""

import sys
from pathlib import Path

from agtoosa.cli.output import add_format_args


def register(add) -> None:
    # agtoosa telemetry ...
    telem_parser = add("telemetry", help="Runtime observability, OpenTelemetry ingestion, and heatmaps")
    telem_sub = telem_parser.add_subparsers(dest="telem_action", required=True)

    ingest_p = telem_sub.add_parser("ingest", help="Ingest OpenTelemetry trace spans or profiler data")
    ingest_p.add_argument("file", type=str, help="Path to OpenTelemetry JSON, Py-Spy, or metrics JSON")
    ingest_p.add_argument("--format", type=str, choices=["otel", "pyspy", "generic"], help="Format hint")

    traces_p = telem_sub.add_parser("traces", help="Ingest distributed traces (OTLP, Jaeger, Zipkin) and reconstruct dynamic service topology")
    traces_p.add_argument("file", type=str, help="Path to OTLP JSON, Jaeger JSON, or Zipkin JSON trace file")
    traces_p.add_argument("--format", type=str, choices=["otel", "jaeger", "zipkin"], help="Format hint")
    traces_p.add_argument("--no-stitch", action="store_true", help="Disable automatic stitching to local AST HTTP endpoints")
    traces_p.add_argument("--json", action="store_true", help="Output parsed topology as JSON")

    status_p = telem_sub.add_parser("status", help="Display runtime telemetry tracking stats")
    status_p.add_argument("--json", action="store_true", help="Output status as JSON")

    heatmap_p = telem_sub.add_parser("heatmap", help="Compute execution hotspot heatmaps across symbols")
    heatmap_p.add_argument("--top", type=int, default=20, help="Top N hotspots to display (default: 20)")
    heatmap_p.add_argument("--json", action="store_true", help="Output heatmap data as JSON")

    clear_p = telem_sub.add_parser("clear", help="Clear all stored runtime telemetry")

    # agtoosa telemetry causal <source> <target> (DEV-055)
    causal_p = telem_sub.add_parser("causal", help="Causal architecture inference: Pearl's do-calculus and confounding resolution (DEV-055)")
    causal_p.add_argument("source", nargs="?", default=None, help="Cause variable / symbol X")
    causal_p.add_argument("target", nargs="?", default=None, help="Effect variable / symbol Y")
    causal_p.add_argument("--source", dest="source_flag", type=str, default=None, help="Cause variable / symbol X")
    causal_p.add_argument("--target", dest="target_flag", type=str, default=None, help="Effect variable / symbol Y")
    causal_p.add_argument("--data", type=str, help="Optional path to contingency JSON observations")
    causal_p.add_argument("--json", action="store_true", help="Output causal effect as JSON")

    # agtoosa refactor ...
    refactor_parser = add("refactor", help="Autonomous architectural refactoring and cycle decoupling")
    refactor_sub = refactor_parser.add_subparsers(dest="refactor_action", required=True)

    decouple_p = refactor_sub.add_parser("decouple", help="Generate dependency injection and decoupling blueprints for cyclic dependencies")
    decouple_p.add_argument("--json", action="store_true", help="Output blueprints as JSON")
    decouple_p.add_argument("--apply", action="store_true", help="Apply decoupling interface generation to workspace")
    decouple_p.add_argument("--dry-run", action="store_true", help="Preview unified diff without modifying files")

    dead_code_p = refactor_sub.add_parser("dead-code", help="Identify dead code / zombie symbols and generate safe deletion blueprints")
    dead_code_p.add_argument("--json", action="store_true", help="Output dead code report as JSON")
    dead_code_p.add_argument("--min-confidence", type=str, default="low", choices=["low", "medium", "high"], help="Minimum confidence threshold (default: low)")
    dead_code_p.add_argument("--apply", action="store_true", help="Apply safe dead-code pruning to workspace")
    dead_code_p.add_argument("--dry-run", action="store_true", help="Preview unified diff without modifying files")
    dead_code_p.add_argument("--only", type=str, metavar="PATH:NAME[:LINE]",
                             help="With --apply or --dry-run: this symbol only. Add the line when a file has two of that name")
    dead_code_p.add_argument("--test", type=str, metavar="COMMAND",
                             help="With --apply: test command to run before and after deleting (default: test_command in .agtoosa/dispatch.json)")
    dead_code_p.add_argument("--diff", action="store_true", help="When combined with --dry-run, output full unified diff blocks")
    add_format_args(dead_code_p)
    dead_code_p.add_argument("-v", "--verbose", action="store_true", help="Display per-symbol rationales and step-by-step deletion guides")

    rollback_p = refactor_sub.add_parser("rollback", help="Roll back an applied refactoring using backup snapshot ID")
    rollback_p.add_argument("backup_id", type=str, help="Backup snapshot ID to restore")

    refactor_sub.add_parser("backups", help="List available refactoring rollback backups")

    # agtoosa guard ...
    guard_parser = add("guard", help="Pre-push architectural guard, drift linter & background daemon")
    guard_parser.add_argument("--strict", action="store_true", help="Fail with exit code 1 on any warning or threshold breach")
    guard_parser.add_argument("--max-blast-radius", type=int, default=None, help="Warn when a changed file has this many callers, and block with --strict (default: list only)")
    guard_parser.add_argument("--base-ref", type=str, help="Base Git ref for diff evaluation (e.g. origin/main)")
    guard_parser.add_argument("--daemon", action="store_true", help="Run in continuous background monitoring daemon mode")
    guard_parser.add_argument("--interval", type=float, default=3.0, help="Daemon polling interval in seconds (default: 3.0)")
    guard_parser.add_argument("--install-hooks", action="store_true", help="Install pre-push and pre-commit Git hooks")
    guard_parser.add_argument("--uninstall-hooks", action="store_true", help="Remove Agtoosa Git hooks")
    guard_parser.add_argument("--status", action="store_true", help="Query existing cached guard status (.agtoosa/guard_status.json)")
    guard_parser.add_argument("--edit-phase", choices=["pre", "post"], help="Agent edit guard: pre previews blast radius and tests, post re-indexes and runs the strict check")
    guard_parser.add_argument("--path", action="append", default=[], help="With --edit-phase: file the agent edits (repeat)")
    guard_parser.add_argument("-C", "--workspace", type=str, default=".", help="Target workspace root")
    guard_parser.add_argument("--json", action="store_true", help="Output guard report as JSON")
    add_format_args(guard_parser)

    # agtoosa c4 ...
    c4_parser = add("c4", help="C4 Architecture-as-Code export, live diagram sync, and CI drift linting")
    c4_sub = c4_parser.add_subparsers(dest="c4_action", required=True)

    c4_export_p = c4_sub.add_parser("export", help="Export C4 diagram (Mermaid, PlantUML, Structurizr DSL)")
    c4_export_p.add_argument("-l", "--level", type=str, default="container", choices=["context", "container", "component", "1", "2", "3"], help="C4 Level (default: container)")
    c4_export_p.add_argument("-f", "--format", type=str, default="mermaid", choices=["mermaid", "plantuml", "structurizr"], help="Diagram format (default: mermaid)")
    c4_export_p.add_argument("-o", "--output", type=str, help="Output file path")

    c4_sync_p = c4_sub.add_parser("sync", help="Synchronize C4 diagrams into markdown docs and verify drift in CI")
    c4_sync_p.add_argument("-d", "--dir", type=str, default="docs/architecture", help="Target architecture directory (default: docs/architecture)")
    c4_sync_p.add_argument("-f", "--format", type=str, default="mermaid", choices=["mermaid", "plantuml", "structurizr"], help="Diagram format (default: mermaid)")
    c4_sync_p.add_argument("--check", action="store_true", help="CI validation mode: fail if diagrams are out-of-sync")
    c4_sync_p.add_argument("--json", action="store_true", help="Output sync result as JSON")

    # agtoosa attest ...
    attest_parser = add("attest", help="Zero-knowledge architecture cryptographic attestation")
    attest_sub = attest_parser.add_subparsers(dest="attest_subcommand", required=True)

    attest_gen_p = attest_sub.add_parser("generate", help="Generate zero-knowledge architectural attestation certificate")
    attest_gen_p.add_argument("-o", "--output", type=str, help="Output JSON file path")
    attest_gen_p.add_argument("-k", "--key", type=str, help="HMAC-SHA256 signing secret key")
    attest_gen_p.add_argument("--salt", type=str, help="Optional custom salt hex string")
    attest_gen_p.add_argument("--include-leaves", action="store_true", help="Include full compliant leaf hashes in payload")
    attest_gen_p.add_argument("--json", action="store_true", help="Output attestation certificate as JSON")

    attest_ver_p = attest_sub.add_parser("verify", help="Verify zero-knowledge architectural attestation certificate")
    attest_ver_p.add_argument("path", type=str, help="Path to attestation JSON certificate")
    attest_ver_p.add_argument("-k", "--key", type=str, help="HMAC-SHA256 signing secret key")
    attest_ver_p.add_argument("--json", action="store_true", help="Output verification result as JSON")

    # agtoosa synthesize ...
    synth_parser = add("synthesize", help="Autonomous cross-language microservice synthesis")
    synth_sub = synth_parser.add_subparsers(dest="synthesize_subcommand", required=True)

    synth_ms_p = synth_sub.add_parser("microservice", help="Synthesize gRPC, OpenAPI, and client/server adapters")
    synth_ms_p.add_argument("-s", "--service", type=str, help="Target service name")
    synth_ms_p.add_argument("-t", "--target", type=str, default="python", choices=["python", "typescript", "go"], help="Target programming language (default: python)")
    synth_ms_p.add_argument("-f", "--format", type=str, default="all", choices=["proto", "openapi", "code", "all"], help="Generated artifact format (default: all)")
    synth_ms_p.add_argument("-o", "--output", type=str, help="Output directory path")
    synth_ms_p.add_argument("--json", action="store_true", help="Output synthesis manifest as JSON")

    # agtoosa mcp
    mcp_p = add("mcp", help="Launch native Model Context Protocol (MCP) server on stdio")
    mcp_p.add_argument("--all-tools", action="store_true", help="List every MCP tool instead of the eight everyday ones")
    mcp_p.add_argument("--scan", help="Serve a read-only scan (id or directory from 'agtoosa scan') instead of this workspace")

    # agtoosa scan (DEV-283): read-only graph and report for a repository you do not own
    scan_p = add("scan", help="Scan a path or https git URL into a graph and report without modifying it")
    scan_p.add_argument("target", nargs="?", help="Local directory or https/ssh git URL, or one of: fleet <manifest>, rescan <manifest>, report <scan id>")
    scan_p.add_argument("extra", nargs="?", help="Manifest for 'fleet' and 'rescan', scan id for 'report'")
    scan_p.add_argument("--baseline", help="Compare with an earlier scan (id or directory): new and resolved cycles, hotspots, coverage")
    scan_p.add_argument("--facts", help="'rescan': JSON of facts per repo ({name: {head_sha, open_prs}}) gathered by the scheduler")
    scan_p.add_argument("--format", choices=["html", "md"], default="md", help="'report': shareable file format")
    scan_p.add_argument("--ref", help="Branch or tag to clone (git URLs only)")
    scan_p.add_argument("--out", help="Scan directory (default ~/.agtoosa/scans/<id>/); must be outside the target")
    scan_p.add_argument("--json", action="store_true", help="Print the report as JSON")
    scan_p.add_argument("--serve", action="store_true", help="Open a read-only Studio on the scan graph")
    scan_p.add_argument("--port", type=int, default=8080, help="Studio port with --serve")
    scan_p.add_argument("--open", action="store_true", help="Open the browser with --serve")
    scan_p.add_argument("--adopt", action="store_true", help="After scanning a local path, run 'onboard' on it (writes to that repository)")
    scan_p.add_argument("--list", action="store_true", help="List existing scans")
    scan_p.add_argument("--allow-host", action="append", help="Only clone from this host (repeatable)")
    scan_p.add_argument("--max-files", type=int, help="Stop after this many files")
    scan_p.add_argument("--max-mb", type=float, help="Stop after this many megabytes")
    scan_p.add_argument("--max-seconds", type=float, help="Stop after this many seconds")


def dispatch(args, workspace_root):
    if args.command == "telemetry":
        from agtoosa.cli.observability_cmd import cmd_telemetry
        return cmd_telemetry(args, workspace_root)
    elif args.command == "refactor":
        if args.refactor_action == "decouple":
            from agtoosa.cli.refactor_cmd import cmd_refactor_decouple
            return cmd_refactor_decouple(args, workspace_root)
        elif args.refactor_action == "dead-code":
            from agtoosa.cli.refactor_cmd import cmd_refactor_dead_code
            return cmd_refactor_dead_code(args, workspace_root)
        elif args.refactor_action == "rollback":
            from agtoosa.cli.refactor_cmd import cmd_refactor_rollback
            return cmd_refactor_rollback(args, workspace_root)
        elif args.refactor_action == "backups":
            from agtoosa.cli.refactor_cmd import cmd_refactor_backups
            return cmd_refactor_backups(args, workspace_root)
    elif args.command == "guard":
        from agtoosa.cli.guard_cmd import cmd_guard
        return cmd_guard(args, workspace_root)
    elif args.command == "c4":
        from agtoosa.cli.c4_cmd import cmd_c4
        return cmd_c4(args, workspace_root)
    elif args.command == "attest":
        from agtoosa.cli.attest_cmd import cmd_attest
        return cmd_attest(args, workspace_root)
    elif args.command == "synthesize":
        from agtoosa.cli.synthesize_cmd import cmd_synthesize
        return cmd_synthesize(args, workspace_root)
    elif args.command == "mcp":
        from agtoosa.mcp.server import MCPServer
        if getattr(args, "scan", None):
            from agtoosa.workflow import scan as scan_wf
            try:
                meta = scan_wf.load_scan(args.scan)
            except scan_wf.ScanError as exc:
                print(f"❌ {exc}", file=sys.stderr)
                return 1
            server = MCPServer(Path(meta["root"]), db_path=Path(meta["graph_db"]), read_only=True,
                               all_tools=args.all_tools)
        else:
            server = MCPServer(workspace_root, all_tools=args.all_tools)
        server.run_stdio()
        return 0
    elif args.command == "scan":
        from agtoosa.cli.scan_cmd import cmd_scan
        return cmd_scan(args, workspace_root)
    return NotImplemented
