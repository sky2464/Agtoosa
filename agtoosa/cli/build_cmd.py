"""``agtoosa build`` and ``agtoosa task add`` (DEV-228)."""

import json
import sys
from pathlib import Path
from typing import Any

from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import dispatch as dp


def cmd_build_story(args: Any, workspace_root: Path) -> int:
    try:
        if args.done:
            from agtoosa.cli.graph_cmd import get_default_db_path
            from agtoosa.graph.store import GraphStore
            result = bl.finish_task(workspace_root, args.story, args.test or "", GraphStore(get_default_db_path(workspace_root)),
                                    expedite=args.expedite)
            message = (f"✅ {result['task']} done and committed as {result['commit']} "
                       f"({result['done']}/{result['total']})")
            if result.get("proven"):
                message += f"\n   Proof recorded for {', '.join(result['proven'])}"
            if result["left_out"]:
                names = result["left_out"]
                message += (f"\n   Not in this commit: {', '.join(names[:10])}"
                            + (f" and {len(names) - 10} more" if len(names) > 10 else ""))
        else:
            result = bl.next_task(workspace_root, args.story)
            if result["task"] is None:
                message = f"✅ {args.story}: all {result['total']} tasks are ticked. Next: agtoosa review"
            else:
                message = (f"\n▶ {args.story} {result['task']}: {result['description']}\n"
                           f"  {result['open']} of {result['total']} open. Write the test first, make it pass, then "
                           f"review, test and commit it with:\n"
                           f"  agtoosa build {args.story} --done --test \"<test command>\"\n")
    except bl.BuildError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else message)
    return 0


def cmd_dispatch(args: Any, workspace_root: Path) -> int:
    """``agtoosa build DEV-n --dispatch`` (DEV-281)."""
    try:
        if args.done or args.expedite:
            raise dp.DispatchError("--dispatch cannot be combined with --done or --expedite")
        if getattr(args, "recover", False):
            return _report_recovery(dp.recover(workspace_root), args.json)
        dp.require_lanes(workspace_root, args.story, args.parallel)
        config = dp.load_config(workspace_root)
        adapter = dp.adapter_from(config, args.agent)
        dispatcher = dp.Dispatcher(workspace_root, args.story, adapter,
                                   dp.settings_from(config, args.test or "", args.parallel),
                                   context_for=_context_packets(workspace_root),
                                   fallbacks=dp.fallbacks_from(config, adapter.name))
        result = dispatcher.run()
        from agtoosa.workflow import plan_sync
        plan_sync.sync_safely(workspace_root, "dispatch")
    except dp.LaneFallback as exc:
        return report_fallback(exc.info, args.json)
    except (dp.DispatchError, bl.BuildError, OSError) as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for item in result["recovered"]:
            print(f"↻ {item}")
        for run in result["runs"]:
            for switch in run.get("switches", []):
                print(f"↪ {run['unit']}: {switch['from']} → {switch['to']} ({switch['reason']})")
            mark = "✅" if run["status"] == "passed" else "❌"
            print(f"{mark} {run['unit']}: {run['status']} after {run['attempts']} attempt(s), ~{run['tokens']} tokens"
                  + ("" if run["status"] == "passed" else f"\n   {run['summary'].splitlines()[0]}\n   log: {run['log']}\n   handoff: {run['handoff']}"))
        for reason in result.get("serial_reasons", []):
            print(f"↔️ sequential: {reason}")
        if result["not_dispatched"]:
            print(f"Not dispatched (waiting on the above): {', '.join(result['not_dispatched'])}")
        if result["open_tasks"]:
            print(f"Open tasks: {', '.join(result['open_tasks'])}")
        print(f"Results are on {result['branch']}; nothing was pushed or merged into your branch.")
        if result["needs_human"]:
            print("A decision is waiting for you: agtoosa plan report --digest")
    return 1 if result["needs_human"] else 0


def report_fallback(info: Any, as_json: bool = False) -> int:
    """Say that lanes could not start and what to run instead. Exit code 0: the story can still be built (DEV-340)."""
    print(json.dumps({"fallback": info}, indent=2) if as_json else f"{info['message']}\nNext: {info['next_command']}")
    return 0


def _report_recovery(report: Any, as_json: bool) -> int:
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        for item in report["recovered"]:
            print(f"↻ recovered: {item}")
        for item in report["refused"]:
            print(f"❌ refused: {item}")
        if not report["recovered"] and not report["refused"]:
            print("Nothing to recover.")
    return 1 if report["refused"] else 0


def _context_packets(workspace_root: Path):
    """The cited context pack (DEV-282) for a story, compiled from a fresh index."""
    from agtoosa.core.context_compiler import ContextCompiler
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine

    cache: dict = {}

    def packet(story: str, unit: Any) -> str:
        if story not in cache:
            store = GraphStore(workspace_root / ".agtoosa" / "graph.db")
            ParserEngine().index_workspace(workspace_root, store)
            cache[story] = ContextCompiler(store, workspace_root).compile_context(story) or ""
        return cache[story]

    return packet


def cmd_task(args: Any, workspace_root: Path) -> int:
    title = " ".join(args.title or [])
    if not title and sys.stdin.isatty() and not args.json:
        title = input("What needs doing?\n> ").strip()
    try:
        result = bl.add_task(workspace_root, title, kind=args.type, now=args.now)
    except bl.BuildError as exc:
        print(json.dumps({"error": str(exc)}) if args.json else f"❌ {exc}")
        return 1
    print(json.dumps(result, indent=2) if args.json else
          f"✅ {result['task']} ({result['type']}, {result['state']}) added to docs/Master-Plan.md")
    return 0
