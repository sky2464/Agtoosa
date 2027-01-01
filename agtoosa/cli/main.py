"""Main command-line entrypoint for AgToosa."""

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
# Historical imports used by callers of agtoosa.cli.main.
from agtoosa.cli.commands.quality import _positive_iterations
from agtoosa.cli.output import add_format_args
from agtoosa.cli.release_cmd import add_versioning_args
from agtoosa.core.versioning import looks_like_version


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
    from agtoosa.workflow import self_update

    flags = {name: bool(getattr(args, name, False)) for name in (
        "allow_unverified", "accept_breaking", "check", "confirm", "yes", "no_migrate",
        "convert_ids", "keep_legacy_ids", "skip_case_fix", "keep_legacy_hooks") if getattr(args, name, False)}
    try:
        return self_update.run(workspace_root, __version__, **flags)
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


    if fast in (["-h"], ["--help"]):
        from agtoosa.cli import help_cmd
        print(help_cmd.short_help())
        return 0

    # Keep command callbacks injectable and the emergency path independent of registration.
    from agtoosa.cli.registry import build_parser
    parser, routes = build_parser(run=main, version=cmd_version, update=cmd_update)
    args = parser.parse_args(argv)
    workspace_root = Path(args.workspace).resolve()
    if args.command is None:
        from agtoosa.cli import help_cmd
        return help_cmd.cmd_first_screen(workspace_root)
    result = routes[args.command](args, workspace_root)
    if result is NotImplemented:
        parser.print_help()
        return 0
    return result


if __name__ == "__main__":
    sys.exit(main())
