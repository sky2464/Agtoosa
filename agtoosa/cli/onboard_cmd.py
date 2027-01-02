"""``agtoosa onboard``: one-command setup for a new or existing repository (0.0.3)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.cli import release_cmd
from agtoosa.cli.progress import IndexProgress
from agtoosa.core.agent_rules import host_support
from agtoosa.watcher.hooks import BLOCKING_HOOKS, new_blocking_hooks
from agtoosa.workflow import autopilot
from agtoosa.workflow import offboard
from agtoosa.workflow import onboard as ob
from agtoosa.workflow.workflow_skills import REMOVED


ADD_HOOKS = "agtoosa guard --install-hooks"


def _what_blocks(hooks: List[str]) -> str:
    return " and ".join(f"{h} can block a {BLOCKING_HOOKS[h]}" for h in hooks)


def want_blocking_hooks(args: Any, root: Path, interactive: bool) -> bool:
    """Ask before adding git hooks that can stop a commit or push. No answer means no (DEV-344)."""
    if getattr(args, "no_git_hooks", False):
        return False
    if getattr(args, "git_hooks", False):
        return True
    new = new_blocking_hooks(root)
    if not new or not interactive:
        return False
    try:
        answer = input(f"Add git hooks that check the architecture? {_what_blocks(new)} until problems are fixed. [y/N]\n> ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def _with_replacement(rel: str) -> str:
    name = Path(rel).parent.name if rel.endswith("SKILL.md") else Path(rel).name.split(".")[0]
    return f"{rel} (now /{REMOVED[name]})" if name in REMOVED else rel


def _dispatch_note(dispatch: Dict[str, Any]) -> str:
    if dispatch["status"] == "created":
        return f"written to {dispatch['path']}"
    if dispatch["status"] == "kept":
        return f"{dispatch['path']} already exists and was kept; delete it first to choose another tool"
    return f"not written: {dispatch.get('error', dispatch['status'])}"


def cmd_onboard(args: Any, workspace_root: Path) -> int:
    wanted = getattr(args, "autopilot", None)
    if wanted and autopilot.mode(workspace_root) is not None:  # switching never reinstalls anything
        switched = autopilot.set_mode(workspace_root, wanted)
        print(json.dumps({"autopilot": switched}) if getattr(args, "json", False)
              else f"Autopilot: {switched['previous']} -> {switched['mode']}")
        return 0
    answers = {
        "name": getattr(args, "name", None),
        "goal": getattr(args, "goal", None),
        "users": getattr(args, "users", None),
        "proof": getattr(args, "proof", None),
        "workflow": getattr(args, "workflow", None),
        "stack": getattr(args, "stack", None),
        "epics": getattr(args, "epic", None) or [],
    }
    interactive = sys.stdin.isatty() and sys.stdout.isatty() and not getattr(args, "json", False)
    root = workspace_root.resolve()
    untouched = offboard.untouched_docs(root)
    try:
        # With --json nothing but the report is written, so `2>&1` stays valid JSON.
        blocking = want_blocking_hooks(args, workspace_root, interactive)
        with IndexProgress(enabled=not getattr(args, "json", False)) as shown:
            report = ob.onboard(
                workspace_root,
                target=getattr(args, "target", "all") or "all",
                answers=answers,
                build_graph=not getattr(args, "no_graph", False),
                clean=getattr(args, "clean", False),
                with_git_hooks=not getattr(args, "no_git_hooks", False),
                blocking_hooks=blocking,
                with_mcp=not getattr(args, "no_mcp", False),
                progress=shown.report,
                mode=wanted,
            )
    except OSError as exc:
        print(f"❌ Onboarding failed: {exc}", file=sys.stderr)
        return 1

    try:
        report["versioning"] = release_cmd.onboard_versions(args, workspace_root, interactive)
    except release_cmd.ReleaseError as exc:
        print(f"❌ Versions were not set: {exc}", file=sys.stderr)
        return 1
    finally:
        offboard.remember_docs(root, untouched)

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
        print(f"   Slash commands:          {len(agents['slash_commands'])} file(s)")
    if agents["skipped_user_files"]:
        print("   User files kept:         " + ", ".join(agents["skipped_user_files"]))
    changes = report["changes"]
    print(f"   Setup files:             {len(changes['new'])} new, {len(changes['changed'])} changed, "
          f"{changes['unchanged']} unchanged, {len(changes['removed'])} removed")
    if changes["changed"]:
        print("   Changed:                 " + ", ".join(changes["changed"]))
    if changes["removed"]:
        print("   Removed (retired):       " + ", ".join(_with_replacement(rel) for rel in changes["removed"]))
    if changes["new"] or changes["changed"] or changes["removed"]:
        print(f"   To take this back:       agtoosa setup transaction recover {report['transaction']}")
    if agents["git_hooks"]:
        ok = [h for h, installed in agents["git_hooks"].items() if installed]
        print("   Git hooks:               " + (", ".join(ok) if ok else "none installed"))
        blocking = [h for h in ok if h in BLOCKING_HOOKS]
        if blocking:
            print(f"   ⚠️  {_what_blocks(blocking)}, in every worktree of this repository.")
            print("      To remove them: agtoosa guard --uninstall-hooks")
    if agents["hooks_not_added"]:
        print(f"   Git hooks not added:     {_what_blocks(agents['hooks_not_added'])}, so they need your yes: {ADD_HOOKS}")
    if report["mcp"]["status"] != "skipped" or getattr(args, "no_mcp", False) is False:
        print(f"   MCP config:              {report['mcp']['file']} ({report['mcp']['status']})")
    else:
        print(f"   MCP config:              skipped ({report['mcp']['file']} was not modified)")

    enabled = report["autopilot"]["mode"]
    target = getattr(args, "target", "all") or "all"
    support = host_support("agents" if target == "all" else target)
    how = "plain requests work" if support["plain_requests"] and enabled in ("auto", "guided") else "use /ag commands"
    print(f"   Autopilot:               {enabled}, {how} (change: agtoosa onboard --autopilot manual)")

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

    if report["dispatch"]["status"] == "offered":
        print(f"   Dispatch preset:         {', '.join(report['dispatch']['detected'])} found. Pick one (only one is kept): "
              "agtoosa onboard --dispatch-preset <name>")
    elif report["dispatch"]["accepted"]:
        print(f"   Dispatch preset:         {_dispatch_note(report['dispatch'])}")

    if report["attention"]:
        print("─" * 70)
        print("   Needs your attention:")
        for item in report["attention"]:
            print(f"   ⚠️  {item['message']}")
            print(f"      Fix: {item['fix']}")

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
    print("   • Check the setup:  agtoosa doctor")
    print("   • Review changes:   agtoosa review  (uncommitted files; whole branch: agtoosa ci review)")
    print("   • Ask an agent:     use the agtoosa MCP server or /ag plan, build, ship")
    print("   • Take it back out: agtoosa offboard  (lists everything first and keeps a backup)")
    print("═" * 70 + "\n")
    return 0
