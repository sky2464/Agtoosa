"""Main command-line entrypoint for AgToosa."""

from agtoosa.cli.output import add_format_args
from agtoosa.cli.release_cmd import add_versioning_args
from agtoosa.core.versioning import looks_like_version
import json
import re
import argparse
from pathlib import Path
import sys
from typing import Any

# Python version guard
if sys.version_info < (3, 11):
    sys.exit(f"Error: AgToosa requires Python 3.11 or newer (currently running on Python {sys.version.split()[0]}).")

# Ensure repository root is on sys.path if run directly as a script
repo_root = Path(__file__).resolve().parent.parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa import __version__



def cmd_version(args, workspace_root: Path) -> int:
    """Display comprehensive system diagnostics and packaging version."""
    import json
    import platform
    import sqlite3
    from agtoosa.cli.graph_cmd import get_default_db_path
    from agtoosa.workflow import other_copies

    is_frozen = getattr(sys, "frozen", False)
    mode = "Standalone Binary (PyInstaller)" if is_frozen else "Python Environment (Source/Package)"

    # Test SQLite FTS5 capability
    fts5_enabled = False
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE test_fts USING fts5(content);")
        conn.close()
        fts5_enabled = True
    except Exception:
        pass

    db_path = get_default_db_path(workspace_root)
    graph_info = {"db_exists": False}
    if db_path.exists():
        try:
            conn = sqlite3.connect(db_path)
            node_count = conn.execute("SELECT COUNT(*) FROM nodes;").fetchone()[0]
            edge_count = conn.execute("SELECT COUNT(*) FROM edges;").fetchone()[0]
            conn.close()
            graph_info = {
                "db_exists": True,
                "path": str(db_path),
                "size_bytes": db_path.stat().st_size,
                "node_count": node_count,
                "edge_count": edge_count,
            }
        except Exception:
            pass

    diag_data = {
        "version": __version__,
        "execution_mode": mode,
        "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python_version": sys.version.split()[0],
        "sqlite_version": sqlite3.sqlite_version,
        "fts5_enabled": fts5_enabled,
        "workspace_root": str(workspace_root),
        "graph": graph_info,
        "other_copies": other_copies.find_other_copies(),
    }

    if getattr(args, "json", False):
        print(json.dumps(diag_data, indent=2))
        return 0

    print(f"🏛️  AgToosa v{__version__} — Unified Graph-Native Engineering Operating System")
    print("System & Runtime Diagnostics:")
    print(f"   • Execution Mode:    {mode}")
    print(f"   • Platform:          {diag_data['platform']}")
    print(f"   • Python Runtime:    {diag_data['python_version']}")
    print(f"   • SQLite Engine:     v{diag_data['sqlite_version']} (FTS5: {'✅ Supported' if fts5_enabled else '❌ Missing'})")
    print(f"   • Active Workspace:  {workspace_root}")

    if graph_info.get("db_exists"):
        kb_size = int(graph_info["size_bytes"]) / 1024
        print(f"   • Knowledge Graph:   {db_path.name} ({kb_size:.1f} KB, {graph_info['node_count']} nodes, {graph_info['edge_count']} edges)")
    else:
        print(f"   • Knowledge Graph:   Not initialized (run 'agtoosa graph build' in '{workspace_root.name}')")

    for line in other_copies.format_copy_warnings(diag_data["other_copies"]):
        print(line)

    return 0


def cmd_update(args: Any, workspace_root: Path) -> int:
    """Install the newest checked release, or pull when this folder is Agtoosa's own source (DEV-337)."""
    from agtoosa.workflow import command_log, self_update

    flags = {name: bool(getattr(args, name, False)) for name in ("allow_unverified", "accept_breaking")}
    try:
        return command_log.run_noted(workspace_root, "update", "", flags, lambda: self_update.run(workspace_root, __version__, **flags))
    except (self_update.UpdateError, OSError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


def ensure_utf8_stdio() -> None:
    """Read and write UTF-8 also where Windows defaults to cp1252, which has no emoji."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _positive_iterations(value: str) -> int:
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("iterations must be at least 1")
    return count


def main(argv=None) -> int:
    if argv is None:
        ensure_utf8_stdio()  # the installed 'agtoosa' command starts here, not in __main__
        argv = sys.argv[1:]

    # Fast-path for emergency rollback: always works even if codebase has syntax errors
    fast = [a for i, a in enumerate(argv)
            if a not in ("-C", "--workspace") and not (i and argv[i - 1] in ("-C", "--workspace"))]
    if len(fast) >= 2 and fast[0] == "refactor" and fast[1] == "rollback":
        workspace = Path.cwd()
        for idx, a in enumerate(argv):
            if a in ("-C", "--workspace") and idx + 1 < len(argv):
                workspace = Path(argv[idx + 1])
        from agtoosa.refactor.engine import RefactorEngine
        engine = RefactorEngine(workspace)
        backup_id = fast[2] if len(fast) > 2 else ""
        if not backup_id or backup_id.startswith("-"):
            # DEV-313: never guess which backup to restore; list them instead.
            backups = engine.list_backups()
            print("❌ Error: Missing backup snapshot ID. Usage: agtoosa refactor rollback <backup_id>")
            if not backups:
                print("ℹ️  There are no refactoring backups to roll back.")
            else:
                print("   Backups, newest first:")
                for b in backups:
                    print(f"   agtoosa refactor rollback {b['backup_id']}   ({b.get('created_at') or 'unknown date'})")
            return 1
        if engine.rollback(backup_id):
            print(f"✅ Successfully rolled back refactoring snapshot '{backup_id}'. Original files restored.")
            return 0
        else:
            print(f"❌ Rollback failed: Backup snapshot '{backup_id}' not found.")
            return 1


    bare = [a for i, a in enumerate(argv)
            if a not in ("-C", "--workspace") and not (i and argv[i - 1] in ("-C", "--workspace"))]
    if bare in (["-h"], ["--help"]):
        from agtoosa.cli import help_cmd
        print(help_cmd.short_help())
        return 0

    parser = argparse.ArgumentParser(
        prog="agtoosa",
        description="AgToosa: Unified Graph-Native Engineering Operating System"
    )
    parser.add_argument(
        "-v", "--version", action="version", version=f"agtoosa {__version__}"
    )
    parser.add_argument(
        "-C", "--workspace", type=str, default=".", help="Target workspace root (default: current directory)"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available command families")

    # agtoosa graph ...
    graph_parser = subparsers.add_parser("graph", help="Graph-native knowledge engine operations")
    graph_sub = graph_parser.add_subparsers(dest="graph_action", required=True)

    # agtoosa graph build
    build_p = graph_sub.add_parser("build", help="Index workspace into local knowledge graph")
    build_p.add_argument("--clean", action="store_true", help="Clean rebuild of all graph tables")

    # agtoosa graph status
    graph_sub.add_parser("status", help="Display graph status and health metrics")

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

    # agtoosa build (DEV-003 alias for agtoosa graph build)
    top_build_p = subparsers.add_parser("build", help="Build and index the knowledge graph, or 'build DEV-n' to work through a story's tasks")
    top_build_p.add_argument("--clean", action="store_true", help="Clean rebuild of all graph tables")
    top_build_p.add_argument("target", nargs="?", default="all", help="Story ID (DEV-n) for the task loop, otherwise the build target (default: all)")
    top_build_p.add_argument("--done", action="store_true", help="Story loop: run --test and, if green, tick the next task and commit the staged slice")
    top_build_p.add_argument("--test", type=str, help="Story loop: test command that proves the slice")
    top_build_p.add_argument("--expedite", action="store_true", help="Story loop: skip the build-ready requirement for a small fix")
    top_build_p.add_argument("--json", action="store_true", help="Output as JSON")
    top_build_p.add_argument("--dispatch", action="store_true", help="Story loop: run the approved spec as bounded agent runs on agtoosa/story/DEV-n")
    top_build_p.add_argument("--agent", type=str, help="With --dispatch: adapter name from .agtoosa/dispatch.json")
    top_build_p.add_argument("--parallel", type=int, help="With --dispatch: how many runs at once")
    top_build_p.add_argument("--recover", action="store_true", help="With --dispatch: only clean up after a dispatch that died")

    # agtoosa task add (DEV-228)
    task_p = subparsers.add_parser("task", help="Capture a bug or chore without writing a spec")
    task_sub = task_p.add_subparsers(dest="task_action", required=True)
    task_add_p = task_sub.add_parser("add", help="Add one task row to docs/Master-Plan.md")
    task_add_p.add_argument("title", nargs="*", help="What needs doing")
    task_add_p.add_argument("--type", choices=["bug", "chore", "follow-up"], default="chore", help="Task type (default: chore)")
    task_add_p.add_argument("--now", action="store_true", help="Mark it to be done now instead of queued")
    task_add_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa status (alias for agtoosa graph status)
    top_status_p = subparsers.add_parser("status", help="Display knowledge graph status and health metrics (alias for 'agtoosa graph status'); 'status readiness' audits project gates")
    top_status_p.add_argument("section", nargs="?", choices=["readiness", "plan", "git", "metrics"], help="readiness: audit gates; plan: plan health score; git: story activity from git; metrics: finished task measurements")
    top_status_p.add_argument("--json", action="store_true", help="Output as JSON")
    top_status_p.add_argument("--explain", action="store_true", help="Also show how the forecast and graph figures are worked out")
    top_status_p.add_argument("--html", type=str, help="With 'plan': write an offline HTML dashboard to this file")
    top_status_p.add_argument("--accept-budget", action="store_true", help="Accept the proposed slice budget change")
    top_status_p.add_argument("--ignore-budget", action="store_true", help="Ignore the proposed slice budget change")

    deps_p = subparsers.add_parser("deps", help="Check dependency freshness and known vulnerabilities (cached, registry-aware)")
    deps_p.add_argument("action", nargs="?", choices=["check"], default="check")
    deps_p.add_argument("--offline", action="store_true", help="Use only the local cache; uncached packages are reported as unexamined")
    deps_p.add_argument("--max-major-behind", type=int, default=1, help="Warn when this many major versions behind (default 1)")
    deps_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(deps_p)

    const_p = subparsers.add_parser("constitution", help="Project constitution (docs/constitution.md) checked against every spec and plan")
    const_p.add_argument("constitution_action", choices=["init", "check", "amend"])
    const_p.add_argument("note", nargs="*", help="amend: what changed and why")
    const_p.add_argument("--story", type=str, help="check: only this story's spec")
    const_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(const_p)

    tscope_p = subparsers.add_parser("test", help="Right-sized testing: decide whether a change needs tests, and which")
    tscope_p.add_argument("test_action", choices=["scope"])
    tscope_p.add_argument("files", nargs="*", help="Changed files (default: from git)")
    tscope_p.add_argument("--ask", action="store_true", help="Tests were asked for: always required")
    tscope_p.add_argument("--skip", action="store_true", help="Explicitly skip tests for this change")
    tscope_p.add_argument("--json", action="store_true", help="Output as JSON")

    maint_p = subparsers.add_parser("maintenance", help="Open or close a window for editing protected framework files (people only)")
    maint_p.add_argument("maintenance_action", choices=["on", "off", "status"])
    maint_p.add_argument("reason", nargs="*", help="on: why the framework files need editing")
    maint_p.add_argument("--minutes", type=int, default=60, help="on: window length (default 60, max 480)")
    maint_p.add_argument("--json", action="store_true", help="Output as JSON")

    undo_p = subparsers.add_parser("undo", help="Undo the last file-writing AgToosa command, or list what can be undone")
    undo_p.add_argument("undo_action", nargs="?", choices=["last", "list", "id"], default="last")
    undo_p.add_argument("id", nargs="?", help="With 'id': the entry to undo")
    undo_p.add_argument("--force", action="store_true", help="Undo even if the file was edited since")
    undo_p.add_argument("--json", action="store_true", help="Output as JSON")

    sbom_p = subparsers.add_parser("sbom", help="Emit a CycloneDX SBOM from manifests and lockfiles")
    sbom_p.add_argument("-o", "--output", type=str, help="Write to this file instead of stdout")
    sbom_p.add_argument("--version", type=str, help="Version of the application the SBOM describes")

    redact_p = subparsers.add_parser("redact", help="Redact secrets and PII from a file or stdin")
    redact_p.add_argument("file", nargs="?", help="File to read (default: stdin)")
    redact_p.add_argument("-o", "--output", type=str, help="Write to this file instead of stdout")
    redact_p.add_argument("--kind", action="append", choices=["email", "ssn", "card", "iban", "phone", "ip"], help="Only these PII kinds")
    redact_p.add_argument("--json", action="store_true", help="With -o: print counts as JSON")

    econ_p = subparsers.add_parser("economics", help="Cache-aware cost report and resume check for a transcript")
    econ_p.add_argument("economics_action", choices=["report", "resume-check"])
    econ_p.add_argument("file", nargs="?", help="Transcript .jsonl (default: latest in ~/.claude/projects)")
    econ_p.add_argument("--top", type=int, default=5)
    econ_p.add_argument("--max-context", type=int, default=150000)
    econ_p.add_argument("--idle-minutes", type=int, default=60)
    econ_p.add_argument("--json", action="store_true")

    queue_p = subparsers.add_parser("queue", help="File-backed run queue that survives usage limits")
    queue_p.add_argument("queue_action", choices=["add", "status", "run", "concurrency"])
    queue_p.add_argument("command_args", nargs="*", help="With add: the command to run")
    queue_p.add_argument("--name", type=str)
    queue_p.add_argument("--max-seconds", type=int, default=1800)
    queue_p.add_argument("--n", type=int, default=1, help="With concurrency: how many at once")
    queue_p.add_argument("--json", action="store_true")

    live_p = subparsers.add_parser("live-status", help="Coarse live status of the running agent (no content)")
    live_p.add_argument("live_action", nargs="?", choices=["record", "show"], default="show")
    live_p.add_argument("--line", action="store_true", help="One short line for a shell prompt; empty when no agent runs")
    live_p.add_argument("--json", action="store_true")

    maint_p = subparsers.add_parser("maintainer", help="Repository upkeep: routine planning, GitHub labels, settings, merged branches and launch readiness")
    maint_p.add_argument("maintainer_action", choices=["validate", "plan", "labels", "surface-audit", "branches", "readiness"],
                         help="validate, plan: the scheduled routine (docs/maintainer/manifest.yml); labels: compare with docs/github-labels.json; "
                              "surface-audit: compare settings with docs/github-surface-manifest.json; branches: list merged branches; "
                              "readiness: the same check as 'ship all --readiness'")
    maint_p.add_argument("--apply", action="store_true", help="labels: create and update; branches: delete. Without it nothing changes")
    maint_p.add_argument("--days", type=int, default=30, help="branches: only those merged at least this many days ago (default: 30)")
    maint_p.add_argument("--repo", type=str, help="labels, surface-audit, branches: owner/name (default: this folder's repository)")
    maint_p.add_argument("--facts", type=str, help="JSON {repo: {head_sha, open_prs}}")
    maint_p.add_argument("--findings", type=str, help="JSON {repo: [issue titles]}")
    maint_p.add_argument("--events", type=str, help="JSON of commits, PRs and CI: also reconcile the plan and print the digest (DEV-280)")
    maint_p.add_argument("--apply-plan", action="store_true", help="With --events: write the plan changes (default is a dry run)")
    maint_p.add_argument("--json", action="store_true")

    mem_p = subparsers.add_parser("agent-memory", help="Layered agent memory: soul, persona, memory")
    mem_p.add_argument("memory_action", choices=["lint", "curate", "apply", "write", "show"])
    mem_p.add_argument("role")
    mem_p.add_argument("--layer", choices=["soul", "persona", "memory"], default="memory")
    mem_p.add_argument("--text", type=str)
    mem_p.add_argument("--append", action="store_true")

    plan_p = subparsers.add_parser("plan", help="Plan: dependencies, schedule, capacity, views, estimates, what-if, import/export, report, rules, advice")
    plan_p.add_argument("plan_action", choices=["init", "sync", "check", "schedule", "capacity", "view", "set", "import", "export", "estimate", "errors", "what-if", "forecast", "report", "rules", "advise", "reconcile", "act", "check-parallel"])
    plan_p.add_argument("--all", action="store_true", help="With check-parallel: every open story")
    plan_p.add_argument("items", nargs="*", help="Story id, view name, file or key=value pairs, depending on the action")
    plan_p.add_argument("--start", type=str, help="Start date (default: today)")
    plan_p.add_argument("--end", type=str, help="End date for capacity")
    plan_p.add_argument("--since", type=str, help="Date or git ref for the report")
    plan_p.add_argument("--format", choices=["csv", "json", "yaml"], default="json")
    plan_p.add_argument("-o", "--output", type=str)
    plan_p.add_argument("--map", action="append", help="Import column mapping: column=field")
    plan_p.add_argument("--dry-run", action="store_true")
    plan_p.add_argument("--undo", action="store_true", help="With import: undo the latest import")
    plan_p.add_argument("--slip", action="append", help="what-if: DEV-123=5d")
    plan_p.add_argument("--drop", action="append", help="what-if: DEV-123")
    plan_p.add_argument("--add", action="append", help="what-if: DEV-900=3d[:DEV-100]")
    plan_p.add_argument("--accept", type=str, help="advise: accept a suggestion id")
    plan_p.add_argument("--ignore", type=str, help="advise: ignore a suggestion id")
    plan_p.add_argument("--events", type=str, help="reconcile and report --digest: JSON of commits, prs and ci (default: recent git commits)")
    plan_p.add_argument("--apply", action="store_true", help="reconcile: write the plan changes (default is a dry run)")
    plan_p.add_argument("--digest", action="store_true", help="report: blocked, stale, over-estimate and dependency-slip digest")
    plan_p.add_argument("--weekly", action="store_true", help="report --digest: weekly instead of daily")
    plan_p.add_argument("--approve", action="store_true", help="act: a person approves a gated action (needs an interactive terminal)")
    plan_p.add_argument("--breaker-open", action="store_true", help="reconcile and act: a repo circuit breaker is open, so write nothing")
    plan_p.add_argument("--seed", type=int, default=None, help="forecast: random seed (default 42)")
    plan_p.add_argument("--rounds", type=int, default=None, help="forecast: simulation rounds (capped at 5000)")
    plan_p.add_argument("--json", action="store_true")

    ka_p = subparsers.add_parser("keep-awake", help="Run a command with the system kept awake (optional, no-op if unsupported)")
    ka_p.add_argument("run_args", nargs=argparse.REMAINDER, help="-- command ...")

    sb_p = subparsers.add_parser("sandbox", help="Run a command with a throwaway home directory and no credentials")
    sb_p.add_argument("run_args", nargs=argparse.REMAINDER, help="-- command ...")

    stack_p = subparsers.add_parser("stack", help="Stack-aware package checks and workspace notes placement")
    stack_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(stack_p)

    am_p = subparsers.add_parser("arch-map", help="Check docs/architecture-map.md against the code")
    am_p.add_argument("map_action", choices=["init", "check"])
    am_p.add_argument("--update", action="store_true", help="With init: refresh an existing map, keeping descriptions")
    am_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(am_p)

    tc_p = subparsers.add_parser("typecheck", help="Optional external type-safety hook (off by default)")
    tc_p.add_argument("files", nargs="*")

    addon_p = subparsers.add_parser("addons", help="Which add-ons would load for a command")
    addon_p.add_argument("command_name")

    subparsers.add_parser("parity", help="Check that every installed AI-tool adapter carries the same rules")

    integ_p = subparsers.add_parser("integrity", help="Plan integrity: detect stories dropped since a git ref")
    integ_p.add_argument("--since", default="HEAD~1", help="Git ref to compare with (default HEAD~1)")

    ho_p = subparsers.add_parser("handoff", help="Export a handoff capsule for a story, or write a session handoff (--session)")
    ho_p.add_argument("story", nargs="?")
    ho_p.add_argument("--session", action="store_true", help="Write docs/handoffs/SESSION.md so a fresh AI session can resume")
    ho_p.add_argument("--note", action="append", help="With --session: a session-only note; repeat for more")
    ho_p.add_argument("--files", action="append", help="Owned file or glob (default: from the spec's work packages)")
    ho_p.add_argument("--max-files", type=int, default=50)
    ho_p.add_argument("--max-minutes", type=int, default=60)
    ho_p.add_argument("-o", "--output", type=str)
    ho_p.add_argument("--json", action="store_true", help="With --session: output the handoff summary as JSON")

    cap_p = subparsers.add_parser("capsule", help="Pack a story for another agent, take its result back, and verify both are unchanged")
    cap_p.add_argument("capsule_action", choices=["pack", "return", "verify"])
    cap_p.add_argument("story")
    cap_p.add_argument("result", nargs="?", help="With return: the JSON result the agent wrote")
    cap_p.add_argument("--format", choices=["json", "markdown"], default="json", help="With pack: what to export")
    cap_p.add_argument("--files", action="append", help="With pack: owned file or glob (default: from the spec's work packages)")
    cap_p.add_argument("--max-files", type=int, default=50)
    cap_p.add_argument("--max-minutes", type=int, default=60)
    cap_p.add_argument("-o", "--output", type=str, help="With pack: where to write the export")
    cap_p.add_argument("--json", action="store_true", help="Output the outcome as JSON")

    scn_p = subparsers.add_parser("scenario", help="Run the scenario corpus against this workspace, or verify the saved run")
    scn_p.add_argument("scenario_action", choices=["run", "verify"])
    scn_p.add_argument("--corpus", type=str, help="Another corpus file (default: the one in the package)")
    scn_p.add_argument("--json", action="store_true", help="Output as JSON")

    prf_p = subparsers.add_parser("proof", help="Rebuild a story's proof graph and compare every recorded hash with the files now")
    prf_p.add_argument("proof_action", choices=["verify"])
    prf_p.add_argument("story")
    prf_p.add_argument("--strict", action="store_true", help="Also require a current passing run for every criterion")
    prf_p.add_argument("--json", action="store_true", help="Output as JSON")

    trt_p = subparsers.add_parser("product-truth", help="Check the claims in docs/product-truth.json against the code they name")
    trt_p.add_argument("truth_action", choices=["check", "accept"])
    trt_p.add_argument("claim", nargs="?", help="With accept: the claim you have read again")
    trt_p.add_argument("--json", action="store_true", help="Output as JSON")

    imp_p = subparsers.add_parser("import", help="Check or accept a handed-off result against its capsule")
    imp_p.add_argument("import_action", choices=["check", "run"])
    imp_p.add_argument("capsule")
    imp_p.add_argument("result")

    lane_p = subparsers.add_parser("lane", help="Work-package lanes on git worktrees, with sequential fallback")
    lane_p.add_argument("lane_action", choices=["plan", "create", "status", "merge"])
    lane_p.add_argument("story")
    lane_p.add_argument("--cleanup", action="store_true", help="With merge: remove lanes afterwards")

    reg_p = subparsers.add_parser("registry", help="Verified pack registry (offline by default)")
    reg_p.add_argument("registry_action", choices=["list", "search", "show", "install", "validate"])
    reg_p.add_argument("name", nargs="?", help="Pack name; with validate, a pack name or a folder (default: every official pack)")
    reg_p.add_argument("--json", action="store_true", help="With validate: output as JSON")
    reg_p.add_argument("--yes", action="store_true", help="Consent to the previewed writes")
    reg_p.add_argument("--online", action="store_true", help="Use a remote index (needs --index-url and policy approval)")
    reg_p.add_argument("--index-url", type=str)
    reg_p.add_argument("--all", action="store_true", help="With list: show the whole index")

    subparsers.add_parser("catalog", help="Browse extensions and presets")

    trk_p = subparsers.add_parser("tracker", help="Keep GitHub Issues matching the plan (opt-in /ag-sync); export and import stories")
    trk_p.add_argument("tracker_action", choices=["export", "sync", "import", "enable"])
    trk_p.add_argument("file", nargs="?", help="With import: the neutral JSON file")
    trk_p.add_argument("-o", "--output", type=str)
    trk_p.add_argument("--existing", type=str, help="With sync: preview against a JSON list of issues instead of GitHub")
    trk_p.add_argument("--apply", action="store_true", help="With sync: write the previewed changes through the gh CLI")
    trk_p.add_argument("--repo", type=str)
    trk_p.add_argument("--decline", action="append", default=[], metavar="DEV-n", help="With sync: reject GitHub's change; push the plan's value")
    trk_p.add_argument("--link", action="append", default=[], metavar="DEV-n=NUMBER", help="With sync: this issue is that story")
    trk_p.add_argument("--create", action="append", default=[], metavar="DEV-n", help="With sync: create an issue despite similar ones")

    bl_p = subparsers.add_parser("baseline", help="Freeze an allowlist baseline of the working tree")
    bl_p.add_argument("baseline_action", choices=["freeze"])

    dr_p = subparsers.add_parser("drift", help="Assess drift since the baseline and suggest test rigor")
    dr_p.add_argument("drift_action", choices=["assess"])
    dr_p.add_argument("--provider", choices=["git-inventory"],
                      help="Measure with git's file list instead of every file on disk, and save the report in .agtoosa/drift-report.json")
    dr_p.add_argument("--json", action="store_true")

    ct_p = subparsers.add_parser("contracts", help="Published file formats: list them, or check a file against its schema")
    ct_p.add_argument("contracts_action", choices=["list", "check"])
    ct_p.add_argument("file", nargs="?", help="With check: the JSON file (default: every file Agtoosa wrote here)")
    ct_p.add_argument("--contract", type=str, help="With check FILE: the format, when it cannot be told from the content")
    ct_p.add_argument("--json", action="store_true", help="Output as JSON")

    ix_p = subparsers.add_parser("interchange", help="Export or propose-import specs for Spec Kit, OpenSpec, BMAD and Kiro")
    ix_p.add_argument("interchange_action", choices=["export", "import"])
    ix_p.add_argument("framework", choices=["speckit", "openspec", "bmad", "kiro"])
    ix_p.add_argument("target", help="export: story id; import: directory")
    ix_p.add_argument("-o", "--output", type=str, help="export: output directory")

    sk_p = subparsers.add_parser("skills", help="Engineering skill library and stack-matched skills")
    sk_p.add_argument("skills_action", choices=["list", "show", "install", "detect", "generate"])
    sk_p.add_argument("names", nargs="*")
    sk_p.add_argument("--dry-run", action="store_true")

    gl_p = subparsers.add_parser("global", help="User-global install of the rules, without per-repo files")
    gl_p.add_argument("global_action", choices=["install", "status", "uninstall"])
    gl_p.add_argument("platform", nargs="*")
    gl_p.add_argument("--home", type=str, help="Home directory to use (default: your home)")
    gl_p.add_argument("--detected", action="store_true", help="Only AI CLIs found on PATH")

    for _verb, _help in (("install", "Install the rules for AI assistants, per user (default) or per project"),
                         ("uninstall", "Remove only the managed rules blocks (whole setup: agtoosa offboard)")):
        _p = subparsers.add_parser(_verb, help=_help)
        _p.add_argument("--platform", action="append", help="Assistant id (repeatable); default: all with a file")
        _p.add_argument("--project", action="store_true", help="Write project-scoped files in this repository")
        _p.add_argument("--home", type=str, help="Home directory to use (default: your home)")

    st_p = subparsers.add_parser("state", help="Where AgToosa keeps its state: in the repo or outside it")
    st_p.add_argument("state_action", choices=["status", "externalize", "internalize"])
    st_p.add_argument("folder", nargs="?", help="With externalize: a folder outside the repository")

    evd_p = subparsers.add_parser("logs", help="Ingest logs and CI failures into redacted templates and search them")
    evd_p.add_argument("evidence_action", choices=["ingest", "search"], help="ingest log|ci FILE | search WORDS")
    evd_p.add_argument("items", nargs="*")

    frs_p = subparsers.add_parser("freshness", help="Track which recorded evidence went stale because its inputs changed")
    frs_p.add_argument("evidence_action", choices=["record", "stale", "forget"], help="record KEY RESULT INPUT... | stale | forget KEY")
    frs_p.add_argument("items", nargs="*")

    dec_p = subparsers.add_parser("decide", help="The one decision that unblocks the next step")
    dec_p.add_argument("--story", type=str)
    dec_p.add_argument("--json", action="store_true")

    lvl_p = subparsers.add_parser("level", help="Experience level: how much explanation replies carry")
    lvl_p.add_argument("level_action", choices=["show", "set"])
    lvl_p.add_argument("value", nargs="?", help="beginner, standard, expert or auto")

    ovr_p = subparsers.add_parser("override", help="Propose and (as a person) approve logged overrides of findings")
    ovr_p.add_argument("override_action", choices=["propose", "approve", "revoke", "list"])
    ovr_p.add_argument("items", nargs="*")
    ovr_p.add_argument("--days", type=int, default=30)

    scf_p = subparsers.add_parser("scaffold", help="Architecture-first scaffolding and pattern validation")
    scf_p.add_argument("scaffold_action", choices=["patterns", "init", "validate"])
    scf_p.add_argument("items", nargs="*")
    scf_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(scf_p)

    cpt_p = subparsers.add_parser("checkpoint", help="Human verification checkpoints at the end of a build phase")
    cpt_p.add_argument("checkpoint_action", choices=["status", "confirm"])
    cpt_p.add_argument("story")
    cpt_p.add_argument("phase", nargs="?")
    cpt_p.add_argument("--verifier", type=str)

    hel_p = subparsers.add_parser("hello", help="Calm start: say hi, pick a project, see the next step")
    hel_p.add_argument("--pick", type=str, help="Project name or number")
    hel_p.add_argument("--home", type=str)

    bud_p = subparsers.add_parser("budget", help="Lean token budget: light first start and lean context per slice")
    bud_p.add_argument("budget_action", choices=["first-start", "slice"])
    bud_p.add_argument("story", nargs="?")
    bud_p.add_argument("--json", action="store_true")

    rol_p = subparsers.add_parser("roles", help="Role agents and per-job model routing")
    rol_p.add_argument("roles_action", choices=["list", "route", "specialists"],
                       help="list: roles and tiers; route: the role for a job; specialists: job and review lanes with the commands each uses")
    rol_p.add_argument("job", nargs="?")
    rol_p.add_argument("--json", action="store_true")

    trk_p = subparsers.add_parser("track", help="Dogfood track in the Agtoosa repo: engine (internal logic) or product (next specs)")
    trk_p.add_argument("track_value", nargs="?", choices=["engine", "product", "auto"])
    trk_p.add_argument("--request", nargs="+", help="Show the track for one request; words like 'engine' or 'internal logic' select engine")
    trk_p.add_argument("--json", action="store_true")

    cnt_p = subparsers.add_parser("content", help="Read a document (md, docx, xlsx, pptx) into cited sections")
    cnt_p.add_argument("file", nargs="?")
    cnt_p.add_argument("--adapters", action="store_true", help="Show which optional adapters (pdf, ocr, audio) are installed")
    cnt_p.add_argument("--json", action="store_true")
    cnt_p.add_argument("--limit", type=int, default=20)

    inq_p = subparsers.add_parser("investigate", help="Cited answer from the graph, with uncertainty and missing evidence")
    inq_p.add_argument("question", nargs="+")
    inq_p.add_argument("--json", action="store_true")

    led_p = subparsers.add_parser("ledger", help="Capability and evidence ledger (measured vs claimed)")
    led_p.add_argument("--json", action="store_true")

    wsp_p = subparsers.add_parser("workspace", help="Adopt projects and propagate updates across them")
    wsp_p.add_argument("workspace_action", choices=["adopt", "list", "status", "propagate"])
    wsp_p.add_argument("target", nargs="?", help="With adopt: the project folder (default .)")
    wsp_p.add_argument("--name", type=str)
    wsp_p.add_argument("--apply", action="store_true")
    wsp_p.add_argument("--home", type=str)

    structure_p = subparsers.add_parser("structure", help="Code-structure guardrails with enforcement levels (.agtoosa/structure.yml)")
    structure_p.add_argument("structure_action", choices=["init", "check"])
    structure_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(structure_p)

    compliance_p = subparsers.add_parser("compliance", help="Security validation at spec, build, review and ship with a report")
    compliance_p.add_argument("--stage", action="append", choices=["spec", "build", "review", "ship"], help="Limit to a stage (repeatable)")
    compliance_p.add_argument("--online", action="store_true", help="Allow registry lookups (default: cache only)")
    compliance_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(compliance_p)

    adapters_p = subparsers.add_parser("adapters", help="Platform adapters and their earned compatibility tiers")
    ad_sub = adapters_p.add_subparsers(dest="adapters_action", required=True)
    ad_sub.add_parser("list", help="List supported platforms")
    ad_i = ad_sub.add_parser("install", help="Install the rules into platform files")
    ad_i.add_argument("platform", nargs="*")
    ad_i.add_argument("--detected", action="store_true", help="Install only the adapters of AI CLIs found on PATH")
    ad_sub.add_parser("detect", help="List AI CLIs found on PATH")
    ad_v = ad_sub.add_parser("verify", help="Run install/render/scenario checks")
    ad_v.add_argument("platform", nargs="*")
    ad_m = ad_sub.add_parser("matrix", help="Show the compatibility matrix")
    ad_m.add_argument("--write", action="store_true", help="Write docs/adapter-matrix.json and docs/adapters.md")
    ad_r = ad_sub.add_parser("record", help="Record a live scenario result with evidence")
    ad_r.add_argument("platform_id")
    ad_r.add_argument("scenario")
    ad_r.add_argument("result", choices=["pass", "fail"])
    ad_r.add_argument("--evidence", required=True)
    adapters_p.add_argument("--json", action="store_true", help="Output as JSON")

    migrate_p = subparsers.add_parser("migrate", help="Migrate legacy AgToosa layouts (reversible)")
    mg_sub = migrate_p.add_subparsers(dest="migrate_action", required=True)
    mg_l = mg_sub.add_parser("legacy", help="Plan (default) or apply a legacy migration")
    mg_l.add_argument("--apply", action="store_true")
    mg_r = mg_sub.add_parser("revert", help="Undo a migration")
    mg_r.add_argument("id")
    mg_r.add_argument("--force", action="store_true", help="Restore even if migrated files were edited")
    mg_sub.add_parser("list", help="List recorded migrations")
    migrate_p.add_argument("--json", action="store_true", help="Output as JSON")

    doctor_p = subparsers.add_parser("doctor", help="Diagnose the install and project state with fixes")
    doctor_p.add_argument("--json", action="store_true", help="Output as JSON (schema in docs/doctor.md)")
    doctor_p.add_argument("--strict", action="store_true", help="Exit 1 on warnings too")
    doctor_p.add_argument("--migrate", action="store_true", help="Upgrade old state in place first")

    # agtoosa init / goal (DEV-226)
    init_p = subparsers.add_parser("init", help="Create project context files and a Master-Plan charter (never overwrites)")
    init_p.add_argument("--name", type=str, help="Project name (default: folder name)")
    init_p.add_argument("--goal", type=str, help="One-sentence project goal")
    init_p.add_argument("--users", type=str, help="Who the project is for")
    init_p.add_argument("--proof", type=str, help="How you will know it worked")
    init_p.add_argument("--workflow", type=str, help="How work is tested, reviewed and shipped")
    init_p.add_argument("--stack", type=str, help="Languages and runtime (greenfield; brownfield is detected)")
    init_p.add_argument("--epic", action="append", help="Epic title; repeat for more than one")
    init_p.add_argument("--no-input", action="store_true", help="Never prompt; unknown answers become [TODO] placeholders")
    init_p.add_argument("--json", action="store_true", help="Output as JSON")

    add_versioning_args(init_p)

    # agtoosa onboard (0.0.3): one-command setup for a new or existing repository
    onboard_p = subparsers.add_parser(
        "onboard",
        help="Set up AgToosa in a new or existing repo in one step: context, agent guardrails, hooks, MCP config and graph",
    )
    onboard_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    onboard_p.add_argument("--name", type=str, help="Project name (default: folder name)")
    onboard_p.add_argument("--goal", type=str, help="One-sentence project goal")
    onboard_p.add_argument("--users", type=str, help="Who the project is for")
    onboard_p.add_argument("--proof", type=str, help="How you will know it worked")
    onboard_p.add_argument("--workflow", type=str, help="How work is tested, reviewed and shipped")
    onboard_p.add_argument("--stack", type=str, help="Languages and runtime (greenfield; brownfield is detected)")
    onboard_p.add_argument("--epic", action="append", help="Epic title; repeat for more than one")
    onboard_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    onboard_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    onboard_p.add_argument("--no-mcp", action="store_true", help="Do not create or update .mcp.json")
    onboard_p.add_argument("--no-graph", action="store_true", help="Skip building the knowledge graph")
    onboard_p.add_argument("--clean", action="store_true", help="Rebuild the knowledge graph from scratch")
    onboard_p.add_argument("--dispatch-preset", type=str, default=None,
                           help="Write the safe dispatch preset for a detected AI CLI tool (for example claude-code)")
    onboard_p.add_argument("--json", action="store_true", help="Output the onboarding report as JSON")

    add_versioning_args(onboard_p)

    # agtoosa offboard (DEV-344)
    offboard_p = subparsers.add_parser("offboard", help="List everything setup added to this project, then remove it after a yes and keep a backup")
    offboard_p.add_argument("-y", "--yes", action="store_true", help="Remove without asking")
    offboard_p.add_argument("--dry-run", action="store_true", help="Only list; never ask")
    offboard_p.add_argument("--backup-dir", type=str, help="Folder outside the project for the backup (default: ~/.agtoosa/removed)")
    offboard_p.add_argument("--json", action="store_true", help="Output as JSON; removes only with --yes")

    # agtoosa release (DEV-343)
    release_p = subparsers.add_parser("release", help="Tie stories to versions: show the release plan, plan a version, or set the numbering rule")
    release_p.add_argument("release_action", nargs="?", default="show", choices=["show", "plan", "drop", "rule"],
                           help="show (default); plan <version|next> [DEV-n ...]: add a version and move stories into it; drop <version>; rule: set the numbering rule")
    release_p.add_argument("release_target", nargs="?", metavar="version", help="A version such as 0.2.0 or 1.0.0-beta.1, or 'next' for the proposed one")
    release_p.add_argument("stories", nargs="*", metavar="DEV-n", help="plan: stories to move into the version")
    release_p.add_argument("--step", choices=["patch", "minor", "major"], help="plan next: raise this number instead of the proposed one")
    release_p.add_argument("--stage", choices=["alpha", "beta", "rc"], help="plan next: plan a test release of the version")
    release_p.add_argument("--first", type=str, help="rule: the first version to work towards")
    add_versioning_args(release_p, first=False)
    release_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa merge-driver (DEV-353)
    md_p = subparsers.add_parser("merge-driver", help="Merge CHANGELOG.md, the Master-Plan and plan.json without conflicts between parallel stories")
    md_p.add_argument("md_action", choices=["install", "run"], help="install: set up .gitattributes and git config; run: called by git")
    md_p.add_argument("md_files", nargs="*", metavar="file", help="run: the base, current and other file, then the path (git's %%O %%A %%B %%P)")
    md_p.add_argument("--json", action="store_true", help="Output as JSON")

    goal_p = subparsers.add_parser("goal", help="Write a Goal Contract (outcome and success proof)")
    goal_p.add_argument("kind", choices=["project", "story"])
    goal_p.add_argument("story", nargs="?", help="Story id, required for 'goal story' (e.g. DEV-012)")
    goal_p.add_argument("--outcome", type=str, help="What will be true when done")
    goal_p.add_argument("--proof", type=str, help="The observable check that shows it")
    goal_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa ingest <target> (DEV-033)
    ingest_p = subparsers.add_parser("ingest", help="Ingest multimodal diagram, markdown, or URL")
    ingest_p.add_argument("target", type=str, help="Path to diagram, doc, or URL")
    ingest_p.add_argument("--json", action="store_true", help="Output ingestion result as JSON")

    # agtoosa add <url> (DEV-033)
    add_p = subparsers.add_parser("add", help="Add remote documentation or RFC URL")
    add_p.add_argument("url", type=str, help="Target URL")
    add_p.add_argument("--json", action="store_true", help="Output ingestion result as JSON")

    # agtoosa wiki ... (DEV-034)
    wiki_p = subparsers.add_parser("wiki", help="Living C4 architecture wiki and Martin metrics engine")
    wiki_sub = wiki_p.add_subparsers(dest="wiki_action", required=True)
    wiki_build_p = wiki_sub.add_parser("build", help="Generate living architecture wiki and C4 diagrams")
    wiki_build_p.add_argument("-d", "--dir", type=str, help="Target wiki directory (default: .agtoosa/wiki)")
    wiki_build_p.add_argument("-f", "--format", type=str, default="obsidian", choices=["obsidian", "standard"], help="Markdown format (default: obsidian)")
    wiki_build_p.add_argument("--json", action="store_true", help="Output wiki summary as JSON")

    wiki_metrics_p = wiki_sub.add_parser("metrics", help="Compute Robert C. Martin coupling and stability metrics")
    wiki_metrics_p.add_argument("--json", action="store_true", help="Output Martin metrics as JSON")

    # agtoosa extract semantic (DEV-035)
    extract_p = subparsers.add_parser("extract", help="Multi-agent semantic extraction and hallucination guard")
    extract_sub = extract_p.add_subparsers(dest="extract_action", required=True)
    extract_sem_p = extract_sub.add_parser("semantic", help="Extract grounded concepts from documentation assets")
    extract_sem_p.add_argument("-d", "--dir", "--docs", dest="dir", type=str, help="Documentation directory (default: docs/)")
    extract_sem_p.add_argument("--chunk-size", type=int, default=15, help="Batch size for parallel/chunk processing (default: 15)")
    extract_sem_p.add_argument("--strict-grounding", action="store_true", help="Reject ungrounded symbols without fuzzy repair")
    extract_sem_p.add_argument("--json", action="store_true", help="Output extraction report as JSON")

    # agtoosa audit (DEV-036)
    audit_p = subparsers.add_parser("audit", help="Run Socratic architecture audit & generate GRAPH_REPORT.md")
    audit_p.add_argument("-o", "--output", type=str, help="Output file path (default: GRAPH_REPORT.md)")
    audit_p.add_argument("-f", "--format", type=str, default="markdown", choices=["markdown", "json"], help="Output format (default: markdown)")
    audit_p.add_argument("--generate-blueprints", action="store_true", default=True, help="Attach 1-click refactoring blueprints")
    audit_p.add_argument("--json", action="store_true", help="Output audit report as JSON to stdout")

    # agtoosa query <question> (DEV-037)
    budget_query_p = subparsers.add_parser("query", help="Token-budgeted topology query with AST skeleton extraction")
    budget_query_p.add_argument("query", nargs="+", help="Question or target symbol to search; 'project <question>' answers across code, specs, decisions, runs and PRs with cited, freshness-flagged lines (DEV-278)")
    budget_query_p.add_argument("-b", "--budget", type=int, default=1500, help="Maximum token budget (default: 1500)")
    budget_query_p.add_argument("-s", "--strategy", type=str, default="hybrid", choices=["pagerank", "bfs", "dfs", "hybrid"], help="Traversal ranking strategy (default: hybrid)")
    budget_query_p.add_argument("--json", action="store_true", help="Output context pack as JSON")
    budget_query_p.add_argument("--explain", action="store_true", help="Also show how the answer was chosen, with its numbers")
    budget_query_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")

    # agtoosa skill ... (DEV-037)
    skill_p = subparsers.add_parser("skill", help="Universal multi-host agent skill installation")
    skill_sub = skill_p.add_subparsers(dest="skill_action", required=True)
    skill_inst_p = skill_sub.add_parser("install", help="Install skill files for any supported agent host")
    skill_inst_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "gemini", "antigravity"], help="Target location (default: all; agents = portable .agents/skills, opencode = .opencode/skills; host names are compatibility aliases)")
    skill_inst_p.add_argument("-p", "--path", type=str, help="Custom output directory or file path")
    skill_inst_p.add_argument("--workflows", action="store_true", help="Install the everyday slash commands (/ag, /ag-plan, /ag-build, /ag-ship, /ag-status) instead of the single bundle")
    skill_inst_p.add_argument("--advanced", action="store_true", help="Also add the opt-in commands; implies --workflows")
    skill_inst_p.add_argument("--json", action="store_true", help="Output installation summary as JSON")
    skill_rm_p = skill_sub.add_parser("remove", help="Remove the opt-in slash commands from this project")
    skill_rm_p.add_argument("--advanced", action="store_true", required=True, help="Remove every opt-in command Agtoosa installed; your own files stay")
    skill_rm_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_list_p = skill_sub.add_parser("list", help="List workflow skills and their up-front context cost")
    skill_list_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_route_p = skill_sub.add_parser("route", help="Pick the skill for a request deterministically (explains every candidate)")
    skill_route_p.add_argument("request", nargs="+", help="The request text")
    skill_route_p.add_argument("--json", action="store_true", help="Output as JSON")
    skill_check_p = skill_sub.add_parser("check", help="Validate the skill catalog: priorities, fallbacks, deprecations")
    skill_check_p.add_argument("--json", action="store_true", help="Output as JSON")


    # agtoosa agent-init ... (DEV-058)
    agent_init_p = subparsers.add_parser("agent-init", help="Enforce AgToosa architectural guardrails in AGENTS.md and CLAUDE.md")
    agent_init_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    agent_init_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    agent_init_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    agent_init_p.add_argument("--json", action="store_true", help="Output status report as JSON")

    # agtoosa policy ... (DEV-237)
    policy_p = subparsers.add_parser("policy", help="Repo-local boundary contract (.agtoosa/policy.yml): init, show, check, migrate")
    policy_sub = policy_p.add_subparsers(dest="policy_action")
    policy_sub.add_parser("init", help="Write a starter .agtoosa/policy.yml (never overwrites)")
    policy_sub.add_parser("migrate", help="Upgrade an older policy file to the current schema (keeps a .bak)")
    policy_show_p = policy_sub.add_parser("show", help="Show what the policy enforces and what is advisory")
    policy_show_p.add_argument("--json", action="store_true", help="Output as JSON")
    policy_check_p = policy_sub.add_parser("check", help="Evaluate one planned action; exit 2 when denied")
    policy_check_p.add_argument("kind", choices=["path", "command", "tool", "network"])
    policy_check_p.add_argument("value")
    policy_check_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa revert / debug / qa (DEV-231, DEV-229)
    revert_p = subparsers.add_parser("revert", help="Undo a story, phase or task by logical unit (dry-run unless --apply)")
    revert_p.add_argument("unit", help="DEV-n, DEV-n:Task 1.2 or DEV-n:phase-1")
    revert_p.add_argument("--apply", action="store_true", help="Create revert commits (never rewrites history)")
    revert_p.add_argument("--json", action="store_true", help="Output as JSON")
    debug_p = subparsers.add_parser("debug", help="Six-phase diagnosis loop with a recorded repro and regression test")
    debug_sub = debug_p.add_subparsers(dest="debug_action", required=True)
    d_start = debug_sub.add_parser("start", help="Open a debug session")
    d_start.add_argument("name")
    d_start.add_argument("--mode", choices=["quick", "deep"], default="quick", help="quick: phases 1-3; deep: all six plus instrumentation")
    d_start.add_argument("--problem", type=str, default="", help="One-line problem statement")
    d_phase = debug_sub.add_parser("phase", help="Complete a phase with notes")
    d_phase.add_argument("name")
    d_phase.add_argument("phase", type=int)
    d_phase.add_argument("notes")
    d_repro = debug_sub.add_parser("repro", help="Run and record the minimal repro (it must fail)")
    d_repro.add_argument("name")
    d_repro.add_argument("command")
    d_link = debug_sub.add_parser("link-test", help="Link the regression test (path or path::test)")
    d_link.add_argument("name")
    d_link.add_argument("test_id")
    d_inst = debug_sub.add_parser("instrument", help="Record instrumentation added (deep mode)")
    d_inst.add_argument("name")
    d_inst.add_argument("note")
    d_stat = debug_sub.add_parser("status", help="Show what the session still needs")
    d_stat.add_argument("name")
    for sub_p in (d_start, d_phase, d_repro, d_link, d_inst, d_stat):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")
    qa_p = subparsers.add_parser("qa", help="AC-mapped QA: plan, run, select regression tests by blast radius")
    qa_sub = qa_p.add_subparsers(dest="qa_action", required=True)
    qa_plan = qa_sub.add_parser("plan", help="Map acceptance criteria to test ids")
    qa_plan.add_argument("story")
    qa_plan.add_argument("--map", action="append", metavar="AC-n=TEST", help="Map a criterion to a test id (repeatable)")
    qa_plan.add_argument("--smoke", action="append", metavar="AC-n", help="Mark a criterion as part of the smoke set (repeatable)")
    qa_run = qa_sub.add_parser("run", help="Run the mapped tests; report AC coverage; capture defects as tasks")
    qa_run.add_argument("story")
    qa_run.add_argument("--smoke", action="store_true", help="Only the smoke set")
    qa_sel = qa_sub.add_parser("select", help="Pick regression tests in the blast radius of changed files")
    qa_sel.add_argument("files", nargs="*", help="Changed files (default: git working tree)")
    for sub_p in (qa_plan, qa_run, qa_sel):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa verify ... (DEV-232)
    verify_p = subparsers.add_parser("verify", help="Run the numbered verifier gates: 1 plan, 2 drift, 3 evidence, 4 fingerprints, 5 release")
    verify_p.add_argument("gates", nargs="*", help="Gate names or numbers (default: all)")
    verify_p.add_argument("--strict", action="store_true", help="Treat warnings as blockers")
    add_format_args(verify_p)

    # agtoosa evidence ... (DEV-217)
    evidence_p = subparsers.add_parser("evidence", help="Four-state evidence per acceptance criterion: status, run, claim, check")
    evidence_sub = evidence_p.add_subparsers(dest="evidence_action")
    for name, text in (("status", "Show proven, contradicted, claimed and missing criteria"),
                       ("check", "Like status, but exit 1 unless every criterion is proven")):
        p_ = evidence_sub.add_parser(name, help=text)
        p_.add_argument("story")
        p_.add_argument("--json", action="store_true", help="Output as JSON")
    ev_run = evidence_sub.add_parser("run", help="Run a command (no shell) and record its exit code against a criterion")
    ev_run.add_argument("story")
    ev_run.add_argument("criterion", help="e.g. AC-1")
    ev_run.add_argument("test_command", help="Quoted command, e.g. 'python -m pytest tests/test_x.py -q'")
    ev_run.add_argument("--cite", action="append", default=[], metavar="FILE", help="Evidence file whose hash is recorded (repeatable)")
    ev_run.add_argument("--json", action="store_true", help="Output as JSON")
    ev_claim = evidence_sub.add_parser("claim", help="Record an assertion with no run; never counts as proof")
    ev_claim.add_argument("story")
    ev_claim.add_argument("criterion")
    ev_claim.add_argument("note")
    ev_claim.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa hook ... (DEV-200)
    hook_p = subparsers.add_parser("hook", help="Agent-host hook guard: block unsafe tool calls before they run")
    hook_sub = hook_p.add_subparsers(dest="hook_action")
    hook_sub.add_parser("pre-tool-use", help="Hook entrypoint: read a PreToolUse event on stdin, exit 2 to block")
    hook_sub.add_parser("install", help="Install the Claude Code PreToolUse hook into .claude/settings.json")
    hook_sub.add_parser("uninstall", help="Remove only the AgToosa hook entries")
    hook_status_p = hook_sub.add_parser("status", help="Report whether the hook is installed")
    hook_status_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa autopilot (alias for agent-init)
    autopilot_p = subparsers.add_parser("autopilot", help="Turn on zero-friction architecture autopilot for AI agents and git hooks (alias for 'agent-init')")
    autopilot_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    autopilot_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    autopilot_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    autopilot_p.add_argument("--json", action="store_true", help="Output status report as JSON")

    # agtoosa setup (alias for agent-init)
    setup_p = subparsers.add_parser("setup", help="Set up AI agent guardrails and automated git hooks (alias for 'agent-init')")
    setup_p.add_argument("-t", "--target", type=str, default="all", choices=["all", "agents", "opencode", "claude", "cursor", "windsurf", "copilot"], help="Target AI agent environment (default: all)")
    setup_p.add_argument("--no-git-hooks", action="store_true", help="Do not add any git hooks")
    setup_p.add_argument("--git-hooks", action="store_true", help="Add the git hooks that can block a commit or push without asking")
    setup_p.add_argument("--json", action="store_true", help="Output status report as JSON")
    setup_p.add_argument("--only", choices=["rules", "skills", "guard", "hooks"],
                         help="Reinstall one part: agent rules, skills and slash commands, the Claude Code guard, or git hooks")
    setup_p.add_argument("--clean", action="store_true", help="With --only: also remove what an older version left in that part")
    setup_sub = setup_p.add_subparsers(dest="setup_action")
    setup_tx = setup_sub.add_parser("transaction", help="List setup runs, or put back the files from before one")
    setup_tx_sub = setup_tx.add_subparsers(dest="transaction_action", required=True)
    setup_status = setup_tx_sub.add_parser("status", help="List recorded setup runs, newest first")
    setup_recover = setup_tx_sub.add_parser("recover", help="Restore the files as they were before a setup run")
    setup_recover.add_argument("transaction_id")
    setup_recover.add_argument("--force", action="store_true", help="Restore even files edited since; those edits are lost")
    for sub_p in (setup_status, setup_recover):
        sub_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa context compile <target>
    context_parser = subparsers.add_parser("context", help="Context Compilation v2 (Graph RAG for AI Agents)")
    context_sub = context_parser.add_subparsers(dest="context_action", required=True)
    compile_p = context_sub.add_parser("compile", help="Compile bounded context pack for task/story")
    compile_p.add_argument("target", type=str, help="Target Story, Task, or Symbol name")
    compile_p.add_argument("-r", "--radius", type=int, default=2, help="Context extraction radius (default: 2)")
    compile_p.add_argument("-o", "--output", type=str, help="Write context pack to file")
    compile_p.add_argument("-b", "--budget", type=int, default=1500, help="Token budget for the whole pack (default: 1500)")
    compile_p.add_argument("--hybrid", action="store_true", help="Enable Hybrid GraphRAG v2 combining lexical FTS5, vector similarity, and structural graph traversal")
    compile_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")

    explain_p = context_sub.add_parser("explain", help="Show what a context pack included, excluded and why, with freshness and coverage")
    explain_p.add_argument("target", type=str, help="Target Story, Task, or Symbol name")
    explain_p.add_argument("-r", "--radius", type=int, default=2, help="Context extraction radius (default: 2)")
    explain_p.add_argument("--hybrid", action="store_true", help="Use Hybrid GraphRAG v2 selection")
    explain_p.add_argument("-b", "--budget", type=int, default=1500, help="Token budget for the whole pack (default: 1500)")
    explain_p.add_argument("--json", action="store_true", help="Output as JSON")
    eval_p = context_sub.add_parser("eval", help="Compare pack tokens and recall with a plain-search baseline over a task rubric")
    eval_p.add_argument("--rubric", type=str, default="docs/context-rubric.json", help="Rubric JSON (default: docs/context-rubric.json)")
    eval_p.add_argument("--hybrid", action="store_true", help="Use Hybrid GraphRAG v2 selection")
    eval_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa review ...
    review_parser = subparsers.add_parser("review", help="Review working tree changes against graph invariants")
    review_parser.add_argument("--diff", type=str, help="Diff against Git base ref (e.g. main, HEAD~1)")
    review_parser.add_argument("--strict", action="store_true", help="Fail with non-zero exit code on any drift warning")
    review_parser.add_argument("--junit", type=str, help="JUnit XML results for the spec drift gate (a failing proving test fails its criterion)")
    review_parser.add_argument("--json", action="store_true", help="Output review report as JSON")
    review_parser.add_argument("--cross-model", action="store_true",
                               help="Print a review prompt for a second model, with secrets redacted. Nothing is sent and no verdict is given")
    review_parser.add_argument("--result", type=str, metavar="FILE", help="With --cross-model: record the second model's reply as evidence")
    review_parser.add_argument("--story", type=str, metavar="DEV-n", help="With --cross-model: include this story's acceptance criteria")
    add_format_args(review_parser)
    review_sub = review_parser.add_subparsers(dest="review_action")

    remember_p = review_sub.add_parser("remember", help="Record architectural decision into project memory")
    remember_p.add_argument("rule", type=str, help="Architectural rule or invariant to remember")
    remember_p.add_argument("-d", "--domain", type=str, help="Associated domain or subsystem")
    remember_p.add_argument("-t", "--tags", type=str, help="Comma-separated tags")
    remember_p.add_argument("-p", "--paths", action="append", help="Apply only to files matching this glob (repeatable)")

    reflect_p = review_sub.add_parser("reflect", help="View stored architectural rules and memory")
    reflect_p.add_argument("-d", "--domain", type=str, help="Filter by domain")

    promote_p = review_sub.add_parser("promote", help="Turn a remembered rule into an enforced policy check (needs a person)")
    promote_p.add_argument("rule_id", type=str, help="Rule ID shown by remember or reflect")
    promote_what = promote_p.add_mutually_exclusive_group(required=True)
    promote_what.add_argument("--deny-path", type=str, help="Glob of files agents must not write")
    promote_what.add_argument("--deny-command", type=str, help="Pattern of shell commands agents must not run")

    boundaries_p = review_sub.add_parser("boundaries", help="Enforce monorepo package encapsulation and import boundaries")
    boundaries_p.add_argument("--path", type=str, default=".", help="Workspace root path (default: current dir)")
    boundaries_p.add_argument("--strict", action="store_true", help="Fail if any warnings are detected")
    boundaries_p.add_argument("--json", action="store_true", help="Output boundaries report as JSON")

    # agtoosa ci ...
    ci_parser = subparsers.add_parser("ci", help="CI/CD Quality Gate & automated PR verification")
    ci_sub = ci_parser.add_subparsers(dest="ci_action", required=True)

    ci_review_p = ci_sub.add_parser("review", help="Run CI architectural drift review and generate PR comment")
    ci_review_p.add_argument("--base-ref", type=str, default="origin/main", help="Base git ref for PR diff (default: origin/main)")
    ci_review_p.add_argument("--strict", action="store_true", help="Fail with non-zero exit code if warnings or alarms are present")
    ci_review_p.add_argument("--output-comment", type=str, help="Path to write GitHub PR Markdown comment (e.g. pr-comment.md)")
    ci_review_p.add_argument("--post-comment", action="store_true", help="Post or update sticky PR comment via GitHub REST API")
    ci_review_p.add_argument("--github-token", type=str, help="GitHub token for PR comment posting (defaults to $GITHUB_TOKEN)")
    ci_review_p.add_argument("--pr-number", type=int, help="Pull Request number (defaults to $PR_NUMBER or CI detection)")
    ci_review_p.add_argument("--repo", type=str, help="GitHub repository owner/repo (defaults to $GITHUB_REPOSITORY)")

    ci_check_p = ci_sub.add_parser("check", help="Fast CI gate check returning 0 on clean architecture, 1 on violation")
    ci_check_p.add_argument("--base-ref", type=str, default="origin/main", help="Base git ref for diff")
    ci_check_p.add_argument("--strict", action="store_true", help="Treat warnings as failures")

    ci_pr_bot_p = ci_sub.add_parser("pr-bot", help="Run PR Blast Radius & Breaking Schema Review Bot")
    ci_pr_bot_p.add_argument("--base", type=str, default="origin/main", help="Base git ref for PR diff (default: origin/main)")
    ci_pr_bot_p.add_argument("--pr", type=int, help="Pull Request number (defaults to $PR_NUMBER or CI detection)")
    ci_pr_bot_p.add_argument("--post-comment", action="store_true", help="Post or update sticky PR comment via GitHub REST API")
    ci_pr_bot_p.add_argument("-o", "--output", type=str, help="Path to write GitHub PR Markdown comment")
    ci_pr_bot_p.add_argument("--json", action="store_true", help="Output analysis data as JSON")
    ci_pr_bot_p.add_argument("--fail-on-p0", action="store_true", help="Fail if P0_CRITICAL production traffic is impacted")
    ci_pr_bot_p.add_argument("--strict", action="store_true", help="Fail if any warnings or errors are present")

    ci_guard_p = ci_sub.add_parser("guard", help="Untrusted-input safety: fork detection, credential check, publish revalidation")
    ci_guard_p.add_argument("guard_action", choices=["fork", "record", "publish"])
    ci_guard_p.add_argument("--event", type=str, help="fork: GitHub event JSON (default $GITHUB_EVENT_PATH)")
    ci_guard_p.add_argument("--head", type=str, help="record/publish: head commit sha")
    ci_guard_p.add_argument("--base", type=str, help="record/publish: base commit sha")
    ci_guard_p.add_argument("--recorded", type=str, help="publish: file written by 'guard record'")
    ci_guard_p.add_argument("-o", "--output", type=str, help="record: where to write the record")
    ci_guard_p.add_argument("--json", action="store_true", help="Output as JSON")

    ci_repair_p = ci_sub.add_parser("repair", help="Autonomous AI repair agent diagnosing and healing architectural violations")
    ci_repair_p.add_argument("--apply", action="store_true", help="Apply refactor patch and verify invariants")
    ci_repair_p.add_argument("--dry-run", action="store_true", help="Preview unified repair diff without modifying files")
    ci_repair_p.add_argument("--base", type=str, help="Base git ref for diff evaluation")
    ci_repair_p.add_argument("--branch", type=str, help="Create and commit to a new git branch (e.g. fix/arch-repair)")
    ci_repair_p.add_argument("--json", action="store_true", help="Output repair plan as JSON")
    ci_repair_p.add_argument("--maintainer-approved", action="store_true", help="Allow repair on a fork PR (a maintainer has reviewed it)")

    ci_benchmark_p = ci_sub.add_parser("benchmark", help="Run automated CI continuous performance regression benchmark against baseline")
    ci_benchmark_p.add_argument("--base", type=str, default="origin/main", help="Base git ref for diff evaluation")
    ci_benchmark_p.add_argument("--threshold", type=float, default=10.0, help="Regression threshold percentage (default: 10.0%%)")
    ci_benchmark_p.add_argument("--strict", action="store_true", help="Fail with non-zero exit code if performance regressions are detected")
    ci_benchmark_p.add_argument("--save-baseline", action="store_true", help="Save current measurements as the new baseline")
    ci_benchmark_p.add_argument("-o", "--output", type=str, help="Path to write GitHub PR Markdown comment")
    ci_benchmark_p.add_argument("--json", action="store_true", help="Output benchmark results as JSON")

    # agtoosa benchmark ...
    bench_parser = subparsers.add_parser("benchmark", help="Continuous performance benchmarking & regression detection")
    bench_sub = bench_parser.add_subparsers(dest="benchmark_action", required=True)

    bench_run_p = bench_sub.add_parser("run", help="Run micro-benchmarks on specified target symbol or path")
    bench_run_p.add_argument("--target", type=str, help="Target symbol name, node ID, or file path to benchmark")
    bench_run_p.add_argument("--iterations", type=_positive_iterations, default=100, help="Number of benchmark iterations (default: 100)")
    bench_run_p.add_argument("--threshold", type=float, default=10.0, help="Regression threshold percentage (default: 10.0%%)")
    bench_run_p.add_argument("--save-baseline", action="store_true", help="Save current measurements to baseline")
    bench_run_p.add_argument("--json", action="store_true", help="Output benchmark results as JSON")

    bench_ctx_p = bench_sub.add_parser("context", help="Measure graph context packets against raw file reading on a pinned task set")
    bench_ctx_p.add_argument("--tasks", type=str, default="docs/evidence/context-bench/tasks.json", help="Pinned task set JSON")
    bench_ctx_p.add_argument("--transcripts", type=str, help="Recorded agent runs (JSON list) instead of the offline simulated agent")
    bench_ctx_p.add_argument("--price-per-mtok", type=float, default=3.0, help="USD per million input tokens used for cost (default: 3.0)")
    bench_ctx_p.add_argument("--top-k", type=int, default=3, help="Packet files counted in the hit rate (default: 3)")
    bench_ctx_p.add_argument("--check-claims", action="store_true", help="Also fail when a README/docs claim is unmeasured or stale")
    bench_ctx_p.add_argument("--json", action="store_true", help="Output the report as JSON")

    bench_ret_p = bench_sub.add_parser("retrieval", help="Recall@k on LoCoMo or LongMemEval-S (fixed seed, pinned dataset hash)")
    bench_ret_p.add_argument("--dataset", required=True, choices=["locomo", "longmemeval"])
    bench_ret_p.add_argument("--k", type=int, default=10, help="Cut-off for recall@k (default: 10)")
    bench_ret_p.add_argument("--n", type=int, default=None, help="Questions to sample (default: 300 locomo, 50 longmemeval)")
    bench_ret_p.add_argument("--seed", type=int, default=42, help="Sampling seed (default: 42)")
    bench_ret_p.add_argument("--cache", type=str, help="Dataset cache (default: ~/.cache/agtoosa/datasets)")
    bench_ret_p.add_argument("--path", type=str, help="Use a local dataset file instead of the cache")
    bench_ret_p.add_argument("--judgments", type=str, help="QA mode: JSON {qid: {judge_a: bool, judge_b: bool}}")
    bench_ret_p.add_argument("--output", type=str, help="Report directory (default: docs/evidence/retrieval-bench)")
    bench_ret_p.add_argument("--json", action="store_true", help="Output the report summary as JSON")

    bench_snapshot_p = bench_sub.add_parser("snapshot", help="Capture and persist current performance baseline snapshot")
    bench_snapshot_p.add_argument("--name", type=str, default="latest", help="Baseline snapshot tag/name (default: latest)")
    bench_snapshot_p.add_argument("--json", action="store_true", help="Output snapshot status as JSON")

    # agtoosa version
    version_parser = subparsers.add_parser("version", help="Display version and runtime diagnostic information")
    version_parser.add_argument("--json", action="store_true", help="Output diagnostic information as JSON")

    # agtoosa spec [target]
    spec_parser = subparsers.add_parser("spec", help="Query specs, or author them: spec new|quick|approve|amend|verify|clarify|checklist|analyze|drift")
    spec_parser.add_argument("target", nargs="?", default="all", help="Story ID (e.g. DEV-001), 'all' (default), or an action: new, quick, approve, amend, verify")
    spec_parser.add_argument("subject", nargs="*", help="Title for new/quick; story ID for approve/amend")
    spec_parser.add_argument("--goal", type=str, help="new/quick: what will be true when done")
    spec_parser.add_argument("--proof", type=str, help="new/quick: how success is shown")
    spec_parser.add_argument("--criterion", action="append", help="new/quick: acceptance criterion; repeat")
    spec_parser.add_argument("--task", action="append", help="new/quick: task slice; repeat")
    spec_parser.add_argument("--change", choices=["fix", "feature", "breaking"], help="new/quick: how large the change is; decides which version it fits")
    spec_parser.add_argument("--target-version", type=str, help="new/quick: the release it belongs to, or 'next' (default: the planned version that fits)")
    spec_parser.add_argument("--no-links", action="store_true", help="new/quick: do not look up linked code and tests in the graph")
    spec_parser.add_argument("--from-scan", type=str, metavar="SCAN_ID", help="new: start from a suggestion in this scan (needs --item)")
    spec_parser.add_argument("--item", type=str, metavar="SCAN-n", help="new: which suggestion to use, e.g. SCAN-001")
    spec_parser.add_argument("--by", nargs="?", const="", default=None, type=str,
                             help="approve: who is approving (optional; defaults to git user.name or the OS user, bare --by uses the default)")
    spec_parser.add_argument("--note", type=str, help="amend: what changed and why")
    spec_parser.add_argument("--diff", type=str, help="drift: Git base ref to compare against (default: HEAD)")
    spec_parser.add_argument("--junit", type=str, help="drift: JUnit XML results; a failing proving test fails its criterion")
    spec_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa ship [story]
    ship_parser = subparsers.add_parser("ship", help="Verify proof graph and ship story or full repository release gate")
    ship_parser.add_argument("story", nargs="?", default="all", help="Story ID to verify and ship, a planned version such as 0.2.0 to release, or 'all' (default: all)")
    ship_parser.add_argument("extra", nargs="?", default=None, help="With `ship retro`: the story id")
    ship_parser.add_argument("--release", action="store_true", help="Ship phase: readiness, changelog entry, spec archive and plan update in one run")
    ship_parser.add_argument("--readiness", action="store_true", help="Show what blocks the story without shipping; with 'all', run the project launch checklist")
    ship_parser.add_argument("--release-version", type=str, default=None, help="Changelog heading version (default: Unreleased)")
    ship_parser.add_argument("--deploy", action="store_true", help="After --release, run .agtoosa/ship.yml deploy hook (person at a terminal, explicit confirmation)")
    ship_parser.add_argument("--json", action="store_true", help="Output ship verification as JSON")
    ship_parser.add_argument("--strict", action="store_true", help="Enforce strict zero-warning policy on shipping")
    ship_parser.add_argument("--require-evidence", action="store_true", help="Also require a test or evidence link ('verifies' or 'evidenced_by') on each story's criteria or tasks")

    # agtoosa next ... (DEV-225)
    next_p = subparsers.add_parser("next", help="Pick the active story and run exactly one lifecycle phase (spec, build, review, fix, ship)")
    next_p.add_argument("mode", nargs="?", choices=["dry", "pick", "fix", "test", "docs", "auto"],
                        help="dry: show the decision without running it; pick: list backlog candidates; fix, test, docs: tributary routing; auto: dispatch the approved story to a review-ready branch")
    next_p.add_argument("--story", type=str, help="Route a specific story instead of the highest-priority one")
    next_p.add_argument("--hint", action="store_true", help="Print one line with the next command and why; runs nothing")
    next_p.add_argument("--limit", type=int, default=10, help="Candidates to list with 'pick' (default: 10)")
    next_p.add_argument("--json", action="store_true", help="Output the decision as JSON")
    next_p.add_argument("--explain", action="store_true", help="Also show how the next step was chosen")
    next_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and use the stored graph snapshot")
    next_p.add_argument("--test", type=str, help="With 'auto': test command for dispatched runs")
    next_p.add_argument("--agent", type=str, help="With 'auto': adapter name from .agtoosa/dispatch.json")
    next_p.add_argument("--parallel", type=int, help="With 'auto': how many runs at once")

    # agtoosa telemetry ...
    telem_parser = subparsers.add_parser("telemetry", help="Runtime observability, OpenTelemetry ingestion, and heatmaps")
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
    refactor_parser = subparsers.add_parser("refactor", help="Autonomous architectural refactoring and cycle decoupling")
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
    guard_parser = subparsers.add_parser("guard", help="Pre-push architectural guard, drift linter & background daemon")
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
    c4_parser = subparsers.add_parser("c4", help="C4 Architecture-as-Code export, live diagram sync, and CI drift linting")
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
    attest_parser = subparsers.add_parser("attest", help="Zero-knowledge architecture cryptographic attestation")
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
    synth_parser = subparsers.add_parser("synthesize", help="Autonomous cross-language microservice synthesis")
    synth_sub = synth_parser.add_subparsers(dest="synthesize_subcommand", required=True)

    synth_ms_p = synth_sub.add_parser("microservice", help="Synthesize gRPC, OpenAPI, and client/server adapters")
    synth_ms_p.add_argument("-s", "--service", type=str, help="Target service name")
    synth_ms_p.add_argument("-t", "--target", type=str, default="python", choices=["python", "typescript", "go"], help="Target programming language (default: python)")
    synth_ms_p.add_argument("-f", "--format", type=str, default="all", choices=["proto", "openapi", "code", "all"], help="Generated artifact format (default: all)")
    synth_ms_p.add_argument("-o", "--output", type=str, help="Output directory path")
    synth_ms_p.add_argument("--json", action="store_true", help="Output synthesis manifest as JSON")

    # agtoosa mcp
    mcp_p = subparsers.add_parser("mcp", help="Launch native Model Context Protocol (MCP) server on stdio")
    mcp_p.add_argument("--all-tools", action="store_true", help="List every MCP tool instead of the eight everyday ones")
    mcp_p.add_argument("--scan", help="Serve a read-only scan (id or directory from 'agtoosa scan') instead of this workspace")

    # agtoosa scan (DEV-283): read-only graph and report for a repository you do not own
    scan_p = subparsers.add_parser("scan", help="Scan a path or https git URL into a graph and report without modifying it")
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

    # agtoosa update / upgrade
    for name, text in (("update", "Update AgToosa to the newest checked release on GitHub"), ("upgrade", "Alias for update")):
        update_p = subparsers.add_parser(name, help=text)
        update_p.add_argument("--allow-unverified", action="store_true", help="Install even when the release has no usable checksum")
        update_p.add_argument("--accept-breaking", action="store_true", help="Install a version that may need changes in your projects")

    help_p = subparsers.add_parser("help", help="Show the six commands, or 'help all' for every command")
    help_p.add_argument("topic", nargs="?", choices=["all"])

    args = parser.parse_args(argv)

    workspace_root = Path(args.workspace).resolve()

    if args.command == "graph":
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
    elif args.command == "task":
        from agtoosa.cli.build_cmd import cmd_task
        return cmd_task(args, workspace_root)
    elif args.command == "build":
        if re.fullmatch(r"DEV-\d+", getattr(args, "target", "") or ""):
            from agtoosa.cli.build_cmd import cmd_build_story
            args.story = args.target
            if args.dispatch:
                from agtoosa.cli.build_cmd import cmd_dispatch
                return cmd_dispatch(args, workspace_root)
            if args.recover:
                print("❌ --recover goes with --dispatch", file=sys.stderr)
                return 1
            return cmd_build_story(args, workspace_root)
        if args.dispatch or args.recover:
            print("❌ --dispatch needs a story id like DEV-012", file=sys.stderr)
            return 1
        from agtoosa.cli.graph_cmd import cmd_graph_build
        return cmd_graph_build(args, workspace_root)
    elif args.command == "init":
        from agtoosa.cli.intake_cmd import cmd_init
        return cmd_init(args, workspace_root)
    elif args.command == "onboard":
        from agtoosa.cli.onboard_cmd import cmd_onboard
        from agtoosa.workflow import onboard as _ob
        _ob._CLI_ACCEPT = getattr(args, "dispatch_preset", None)
        try:
            code = cmd_onboard(args, workspace_root)
        finally:
            _ob._CLI_ACCEPT = None
        if code == 0 and not getattr(args, "json", False) and _ob.LAST_DISPATCH.get("offers"):
            for offer in _ob.LAST_DISPATCH["offers"]:
                print(f"   Dispatch preset:         {offer['tool']} detected; run `agtoosa onboard --dispatch-preset {offer['tool']}` to accept")
        return code
    elif args.command == "offboard":
        from agtoosa.cli.offboard_cmd import cmd_offboard
        return cmd_offboard(args, workspace_root)
    elif args.command == "goal":
        from agtoosa.cli.intake_cmd import cmd_goal
        return cmd_goal(args, workspace_root)
    elif args.command in ("sbom", "redact"):
        from agtoosa.cli import hygiene_cmds
        return (hygiene_cmds.cmd_sbom if args.command == "sbom" else hygiene_cmds.cmd_redact)(args, workspace_root)
    elif args.command in ("test", "maintenance", "undo"):
        from agtoosa.cli import hygiene_cmds
        return {"test": hygiene_cmds.cmd_test_scope, "maintenance": hygiene_cmds.cmd_maintenance,
                "undo": hygiene_cmds.cmd_undo}[args.command](args, workspace_root)
    elif args.command in ("deps", "structure", "compliance", "constitution"):
        from agtoosa.cli import hygiene_cmds
        return getattr(hygiene_cmds, "cmd_" + args.command)(args, workspace_root)
    elif args.command in ("economics", "queue", "live-status", "maintainer", "agent-memory"):
        from agtoosa.cli import ops_cmds
        return {"economics": ops_cmds.cmd_economics, "queue": ops_cmds.cmd_queue, "live-status": ops_cmds.cmd_live_status,
                "maintainer": ops_cmds.cmd_maintainer, "agent-memory": ops_cmds.cmd_agent_memory}[args.command](args, workspace_root)
    elif args.command == "plan":
        from agtoosa.cli.plan_cmds import cmd_plan
        return cmd_plan(args, workspace_root)
    elif args.command in ("keep-awake", "sandbox", "stack", "arch-map", "typecheck", "addons", "parity", "integrity"):
        from agtoosa.cli import tooling_cmds
        return {"keep-awake": tooling_cmds.cmd_keep_awake, "sandbox": tooling_cmds.cmd_sandbox, "stack": tooling_cmds.cmd_stack,
                "arch-map": tooling_cmds.cmd_arch_map, "typecheck": tooling_cmds.cmd_typecheck, "addons": tooling_cmds.cmd_addons,
                "parity": tooling_cmds.cmd_parity, "integrity": tooling_cmds.cmd_integrity}[args.command](args, workspace_root)
    elif args.command in ("handoff", "capsule", "import", "lane", "registry", "catalog", "tracker", "baseline", "drift", "interchange"):
        from agtoosa.cli import delivery_cmds
        return {"handoff": delivery_cmds.cmd_handoff, "capsule": delivery_cmds.cmd_capsule, "import": delivery_cmds.cmd_import, "lane": delivery_cmds.cmd_lane,
                "registry": delivery_cmds.cmd_registry, "catalog": delivery_cmds.cmd_catalog, "tracker": delivery_cmds.cmd_tracker,
                "baseline": delivery_cmds.cmd_baseline, "drift": delivery_cmds.cmd_drift,
                "interchange": delivery_cmds.cmd_interchange}[args.command](args, workspace_root)
    elif args.command in ("scenario", "proof", "product-truth"):
        from agtoosa.cli import proof_cmds
        return {"scenario": proof_cmds.cmd_scenario, "proof": proof_cmds.cmd_proof,
                "product-truth": proof_cmds.cmd_product_truth}[args.command](args, workspace_root)
    elif args.command == "contracts":
        from agtoosa.cli.contracts_cmd import cmd_contracts
        return cmd_contracts(args, workspace_root)
    elif args.command in ("skills", "global", "state", "install", "uninstall"):
        from agtoosa.cli import setup_cmds
        return {"skills": setup_cmds.cmd_skills, "global": setup_cmds.cmd_global, "state": setup_cmds.cmd_state,
                "install": setup_cmds.cmd_install, "uninstall": setup_cmds.cmd_uninstall}[args.command](args, workspace_root)
    elif args.command in ("logs", "freshness", "decide", "level", "override", "scaffold"):
        from agtoosa.cli import insight_cmds
        return {"logs": insight_cmds.cmd_evidence, "freshness": insight_cmds.cmd_evidence, "decide": insight_cmds.cmd_decide,
                "level": insight_cmds.cmd_level, "override": insight_cmds.cmd_override,
                "scaffold": insight_cmds.cmd_scaffold}[args.command](args, workspace_root)
    elif args.command == "track":
        from agtoosa.cli import flow_cmds
        return flow_cmds.cmd_track(args, workspace_root)
    elif args.command in ("checkpoint", "hello", "budget", "roles", "workspace"):
        from agtoosa.cli import flow_cmds
        return {"checkpoint": flow_cmds.cmd_checkpoint, "hello": flow_cmds.cmd_hello, "budget": flow_cmds.cmd_budget,
                "roles": flow_cmds.cmd_roles, "workspace": flow_cmds.cmd_workspace}[args.command](args, workspace_root)
    elif args.command in ("content", "investigate", "ledger"):
        from agtoosa.cli import knowledge_cmds
        return {"content": knowledge_cmds.cmd_content, "investigate": knowledge_cmds.cmd_investigate,
                "ledger": knowledge_cmds.cmd_ledger}[args.command](args, workspace_root)
    elif args.command == "adapters":
        from agtoosa.cli.platform_cmds import cmd_adapters
        return cmd_adapters(args, workspace_root)
    elif args.command == "migrate":
        from agtoosa.cli.platform_cmds import cmd_migrate
        return cmd_migrate(args, workspace_root)
    elif args.command == "doctor":
        from agtoosa.cli.platform_cmds import cmd_doctor
        return cmd_doctor(args, workspace_root)
    elif args.command == "status":
        from agtoosa.workflow import run_metrics as _rm
        if getattr(args, "accept_budget", False) or getattr(args, "ignore_budget", False):
            try:
                result = (_rm.accept_budget_proposal(workspace_root) if getattr(args, "accept_budget", False)
                          else _rm.ignore_budget_proposal(workspace_root))
            except _rm.BudgetProposalError as exc:
                print(json.dumps({"error": str(exc)}) if getattr(args, "json", False) else f"❌ {exc}")
                return 1
            if getattr(args, "json", False):
                print(json.dumps(result, indent=2))
            elif result.get("accepted"):
                print(f"✅ Budget slice set to {result['slice_tokens']} tokens in {result['path']}")
            else:
                print("✅ Budget proposal ignored; the slice budget is unchanged.")
            return 0
        if getattr(args, "section", None) in ("plan", "git"):
            from agtoosa.cli.platform_cmds import cmd_status_plan
            return cmd_status_plan(args, workspace_root)
        if getattr(args, "section", None) == "readiness":
            from agtoosa.cli.intake_cmd import cmd_readiness
            return cmd_readiness(args, workspace_root)
        if getattr(args, "section", None) == "metrics" or getattr(args, "json", False):
            report = _rm.status_report(workspace_root)
            print(json.dumps(report, indent=2) if getattr(args, "json", False) else _rm.render_status(report))
            return 0
        from agtoosa.cli.graph_cmd import cmd_graph_status
        args.plain = True
        code = cmd_graph_status(args, workspace_root)
        report = _rm.status_report(workspace_root)
        print()
        print(_rm.render_status(report))
        from agtoosa.cli import help_cmd
        help_cmd.print_status_notes(args, workspace_root)
        return 0 if report["summary"]["task_count"] else code
    elif args.command == "ingest":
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
    elif args.command == "skill":
        if args.skill_action == "install":
            from agtoosa.cli.graph_cmd import cmd_skill_install
            return cmd_skill_install(args, workspace_root)
        if args.skill_action == "remove":
            from agtoosa.cli.graph_cmd import cmd_skill_remove
            return cmd_skill_remove(args, workspace_root)
        if args.skill_action in ("route", "check"):
            from agtoosa.cli.hygiene_cmds import cmd_skill_route
            return cmd_skill_route(args, workspace_root)
        if args.skill_action == "list":
            from agtoosa.cli.graph_cmd import cmd_skill_list
            return cmd_skill_list(args, workspace_root)
    elif args.command in ("agent-init", "autopilot", "setup"):
        from agtoosa.cli.lifecycle_cmd import cmd_agent_init
        return cmd_agent_init(args, workspace_root)
    elif args.command == "context":
        from agtoosa.cli import lifecycle_cmd
        if args.context_action == "explain":
            return lifecycle_cmd.cmd_context_explain(args, workspace_root)
        if args.context_action == "eval":
            return lifecycle_cmd.cmd_context_eval(args, workspace_root)
        return lifecycle_cmd.cmd_context_compile(args, workspace_root)
    elif args.command == "review":
        if getattr(args, "review_action", None) == "remember":
            from agtoosa.cli.lifecycle_cmd import cmd_review_remember
            return cmd_review_remember(args, workspace_root)
        elif getattr(args, "review_action", None) == "reflect":
            from agtoosa.cli.lifecycle_cmd import cmd_review_reflect
            return cmd_review_reflect(args, workspace_root)
        elif getattr(args, "review_action", None) == "promote":
            from agtoosa.cli.lifecycle_cmd import cmd_review_promote
            return cmd_review_promote(args, workspace_root)
        elif getattr(args, "review_action", None) == "boundaries":
            from agtoosa.cli.lifecycle_cmd import cmd_review_boundaries
            return cmd_review_boundaries(args, workspace_root)
        elif args.cross_model:
            from agtoosa.cli.phase_cmds import cmd_cross_review
            return cmd_cross_review(args, workspace_root)
        elif args.result or args.story:
            print("❌ --result and --story go with --cross-model", file=sys.stderr)
            return 3
        else:
            from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_review
            return cmd_lifecycle_review(args, workspace_root)
    elif args.command == "ci":
        if args.ci_action == "review":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_review
            return cmd_ci_review(args, workspace_root)
        elif args.ci_action == "check":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_check
            return cmd_ci_check(args, workspace_root)
        elif args.ci_action == "pr-bot":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_pr_bot
            return cmd_ci_pr_bot(args, workspace_root)
        elif args.ci_action == "guard":
            from agtoosa.cli.hygiene_cmds import cmd_ci_guard
            return cmd_ci_guard(args, workspace_root)
        elif args.ci_action == "repair":
            from agtoosa.cli.hygiene_cmds import refuse_fork_repair
            if refuse_fork_repair(args):
                return 1
            from agtoosa.cli.lifecycle_cmd import cmd_ci_repair
            return cmd_ci_repair(args, workspace_root)
        elif args.ci_action == "benchmark":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_benchmark
            return cmd_ci_benchmark(args, workspace_root)
    elif args.command == "benchmark":
        if args.benchmark_action == "run":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_run
            return cmd_benchmark_run(args, workspace_root)
        elif args.benchmark_action == "context":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_context
            return cmd_benchmark_context(args, workspace_root)
        elif args.benchmark_action == "retrieval":
            from agtoosa.cli import tooling_cmds
            return tooling_cmds.cmd_benchmark_retrieval(args, workspace_root)
        elif args.benchmark_action == "snapshot":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_snapshot
            return cmd_benchmark_snapshot(args, workspace_root)
    elif args.command == "spec":
        from agtoosa.cli.spec_cmd import ACTIONS, cmd_spec_authoring
        if args.target in ACTIONS:
            return cmd_spec_authoring(args, workspace_root)
        if args.subject:
            print(f"❌ Unexpected argument(s): {' '.join(args.subject)}")
            return 2
        from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_spec
        return cmd_lifecycle_spec(args, workspace_root)
    elif args.command == "revert":
        from agtoosa.cli.phase_cmds import cmd_revert
        return cmd_revert(args, workspace_root)
    elif args.command == "debug":
        from agtoosa.cli.phase_cmds import cmd_debug
        return cmd_debug(args, workspace_root)
    elif args.command == "qa":
        from agtoosa.cli.phase_cmds import cmd_qa
        return cmd_qa(args, workspace_root)
    elif args.command == "merge-driver":
        from agtoosa.cli.release_cmd import cmd_merge_driver
        return cmd_merge_driver(args, workspace_root)
    elif args.command == "release":
        from agtoosa.cli.release_cmd import cmd_release
        return cmd_release(args, workspace_root)
    elif args.command == "ship" and "." in args.story and looks_like_version(args.story):
        from agtoosa.cli.release_cmd import cmd_ship_version
        return cmd_ship_version(args, workspace_root)
    elif args.command == "ship" and (args.story == "retro" or args.release or args.readiness or args.deploy):
        from agtoosa.cli import phase_cmds
        return phase_cmds.cmd_ship_readiness(args, workspace_root) if args.readiness else phase_cmds.cmd_ship_phase(args, workspace_root)
    elif args.command == "ship":
        from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_ship
        return cmd_lifecycle_ship(args, workspace_root)
    elif args.command == "next":
        from agtoosa.cli.next_cmd import cmd_next
        return cmd_next(args, workspace_root, run=main)
    elif args.command == "telemetry":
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
    elif args.command == "verify":
        from agtoosa.cli.verify_cmd import cmd_verify
        return cmd_verify(args, workspace_root)
    elif args.command == "evidence":
        from agtoosa.cli.evidence_cmd import cmd_evidence
        return cmd_evidence(args, workspace_root)
    elif args.command == "policy":
        from agtoosa.cli.policy_cmd import cmd_policy
        return cmd_policy(args, workspace_root)
    elif args.command == "hook":
        from agtoosa.cli.hook_cmd import cmd_hook
        return cmd_hook(args, workspace_root)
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
    elif args.command == "version":
        return cmd_version(args, workspace_root)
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
    elif args.command in ("update", "upgrade"):
        return cmd_update(args, workspace_root)

    from agtoosa.cli import help_cmd
    if args.command is None:
        return help_cmd.cmd_first_screen(workspace_root)
    if args.command == "help":
        print(help_cmd.full_help(subparsers.choices) if args.topic == "all" else help_cmd.short_help())
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
