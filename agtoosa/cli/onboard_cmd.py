"""``agtoosa onboard``: one-command setup for a new or existing repository (0.0.3)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.cli import release_cmd
from agtoosa.watcher.hooks import BLOCKING_HOOKS
from agtoosa.workflow import onboard as ob


def cmd_onboard(args: Any, workspace_root: Path) -> int:
    answers = {
        "name": getattr(args, "name", None),
        "goal": getattr(args, "goal", None),
        "users": getattr(args, "users", None),
        "proof": getattr(args, "proof", None),
        "workflow": getattr(args, "workflow", None),
        "stack": getattr(args, "stack", None),
        "epics": getattr(args, "epic", None) or [],
    }
    try:
        report = ob.onboard(
            workspace_root,
            target=getattr(args, "target", "all") or "all",
            answers=answers,
            build_graph=not getattr(args, "no_graph", False),
            clean=getattr(args, "clean", False),
            with_git_hooks=not getattr(args, "no_git_hooks", False),
            with_mcp=not getattr(args, "no_mcp", False),
        )
    except OSError as exc:
        print(f"❌ Onboarding failed: {exc}", file=sys.stderr)
        return 1

    interactive = sys.stdin.isatty() and sys.stdout.isatty() and not getattr(args, "json", False)
    try:
        report["versioning"] = release_cmd.onboard_versions(args, workspace_root, interactive)
    except release_cmd.ReleaseError as exc:
        print(f"❌ Versions were not set: {exc}", file=sys.stderr)
        return 1

    if getattr(args, "json", False):
        print(json.dumps(report, indent=2))
        return 0

    name = workspace_root.name
    print(f"\n🚀 AgToosa onboarding ({report['mode']}): {name}")
    print("═" * 70)
    created = report["init"]["created"]
    kept = report["init"]["kept"]
    if created:
        print("   Project context created: " + ", ".join(created))
    if kept:
        print("   Project context kept:    " + ", ".join(kept))
    if not created and not kept:
        print("   Project context:         already in place")

    agents = report["agents"]
    if agents["installed_files"]:
        print("   Agent guardrails:        " + ", ".join(agents["installed_files"]))
    if agents["retired_rules"]:
        print("   Old rules replaced:      " + ", ".join(agents["retired_rules"]) + " (to undo, find it with: agtoosa undo list)")
    if agents["workflow_files"]:
        print(f"   Workflow skills:         {len(agents['workflow_files'])} file(s)")
    if agents["slash_commands"]:
        print(f"   OpenCode slash commands: {len(agents['slash_commands'])} file(s) in .opencode/commands/")
    if agents["skipped_user_files"]:
        print("   User files kept:         " + ", ".join(agents["skipped_user_files"]))
    if agents["git_hooks"]:
        ok = [h for h, installed in agents["git_hooks"].items() if installed]
        print("   Git hooks:               " + (", ".join(ok) if ok else "none installed"))
        blocking = [f"{h} can block a {BLOCKING_HOOKS[h]}" for h in ok if h in BLOCKING_HOOKS]
        if blocking:
            print(f"   ⚠️  {' and '.join(blocking)}, in every worktree of this repository.")
            print("      To skip installing git hooks: agtoosa onboard --no-git-hooks")
    if report["mcp"]["status"] != "skipped" or getattr(args, "no_mcp", False) is False:
        print(f"   MCP config:              {report['mcp']['file']} ({report['mcp']['status']})")
    else:
        print(f"   MCP config:              skipped ({report['mcp']['file']} was not modified)")

    graph = report["graph"]
    if graph.get("built"):
        print(
            f"   Knowledge graph:         {graph['db']} "
            f"({graph['nodes']} nodes, {graph['edges']} edges, {graph['files_indexed']} files)"
        )
    else:
        print("   Knowledge graph:         skipped (--no-graph)")

    print(f"   Versions:                {report['versioning']['note']}")

    if report["placeholders"]:
        print("   Still to fill in (replace the [TODO] placeholders):")
        for item in report["placeholders"]:
            print(f"     - {item['file']} ({item['count']})")

    print("─" * 70)
    print("   Next steps:")
    if report["old_layout"]:
        print("   • Older AgToosa layout found. Preview the move: agtoosa migrate legacy")
    if report["placeholders"]:
        print("   • Fill in the files listed above")
    if graph.get("built"):
        print("   • Open Studio:      agtoosa graph view --serve --open")
    else:
        print("   • Build the graph:  agtoosa graph build")
    print("   • Check readiness:  agtoosa status readiness")
    print("   • Review the repo:  agtoosa review")
    print("   • Ask an agent:     use the agtoosa MCP server or /ag plan, build, ship")
    print("═" * 70 + "\n")
    return 0
