"""Top-level build, task and status commands."""

import json
import re
import sys


def register(add) -> None:
    # agtoosa build (DEV-003 alias for agtoosa graph build)
    top_build_p = add("build", help="Build and index the knowledge graph, or 'build DEV-n' to work through a story's tasks")
    top_build_p.add_argument("--clean", action="store_true", help="Clean rebuild of all graph tables")
    top_build_p.add_argument("target", nargs="?", default="all", help="Story ID (DEV-n) for the task loop, otherwise the build target (default: all)")
    top_build_p.add_argument("--done", action="store_true", help="Story loop: refresh the graph, run the strict review and --test, then tick the next task and commit its files")
    top_build_p.add_argument("--test", type=str, help="Story loop: test command that proves the slice")
    top_build_p.add_argument("--expedite", action="store_true", help="Story loop: skip the build-ready requirement for a small fix")
    top_build_p.add_argument("--json", action="store_true", help="Output as JSON")
    top_build_p.add_argument("--dispatch", action="store_true", help="Story loop: run the approved spec as bounded agent runs on agtoosa/story/DEV-n")
    top_build_p.add_argument("--agent", type=str, help="With --dispatch: adapter name from .agtoosa/dispatch.json")
    top_build_p.add_argument("--parallel", type=int, help="With --dispatch: how many runs at once")
    top_build_p.add_argument("--recover", action="store_true", help="With --dispatch: only clean up after a dispatch that died")

    # agtoosa task add (DEV-228)
    task_p = add("task", help="Capture a bug or chore without writing a spec")
    task_sub = task_p.add_subparsers(dest="task_action", required=True)
    task_add_p = task_sub.add_parser("add", help="Add one task row to docs/Master-Plan.md")
    task_add_p.add_argument("title", nargs="*", help="What needs doing")
    task_add_p.add_argument("--type", choices=["bug", "chore", "follow-up"], default="chore", help="Task type (default: chore)")
    task_add_p.add_argument("--now", action="store_true", help="Mark it to be done now instead of queued")
    task_add_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa status (alias for agtoosa graph status)
    top_status_p = add("status", help="Display knowledge graph status and health metrics (alias for 'agtoosa graph status'); 'status readiness' audits project gates")
    top_status_p.add_argument("section", nargs="?", choices=["readiness", "plan", "git", "metrics"], help="readiness: audit gates; plan: plan health score; git: story activity from git; metrics: finished task measurements")
    top_status_p.add_argument("--json", action="store_true", help="Output as JSON")
    top_status_p.add_argument("--explain", action="store_true", help="Also show how the forecast and graph figures are worked out")
    top_status_p.add_argument("--html", type=str, help="With 'plan': write an offline HTML dashboard to this file")
    top_status_p.add_argument("--accept-budget", action="store_true", help="Accept the proposed slice budget change")
    top_status_p.add_argument("--ignore-budget", action="store_true", help="Ignore the proposed slice budget change")


def dispatch(args, workspace_root):
    if args.command == "task":
        from agtoosa.cli.build_cmd import cmd_task
        return cmd_task(args, workspace_root)
    elif args.command == "build":
        if re.fullmatch(r"DEV-\d+[a-z]?", getattr(args, "target", "") or ""):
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
    return NotImplemented
