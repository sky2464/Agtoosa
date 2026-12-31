"""``agtoosa next`` — run exactly one lifecycle phase (DEV-225)."""

import json
import sys
from pathlib import Path
from typing import Any, Callable, List

from agtoosa.workflow import next_router, plan_overview, project_state, work_order
from agtoosa.graph.store import GraphStore


def _open_store(workspace_root: Path):
    from agtoosa.cli.graph_cmd import get_default_db_path
    db_path = get_default_db_path(workspace_root)
    return GraphStore(db_path) if db_path.exists() else None


def _graph_notes(store: Any, decision: dict) -> dict:
    """What the graph adds to the next step: the story's code and tests, or untested code when nothing is open."""
    if store is None:
        return {}
    nodes, edges = store.get_all_nodes(), store.get_all_edges()
    if decision.get("story"):
        links = plan_overview.story_links(nodes, edges).get(decision["story"])
        return {"graph": links} if links else {}
    return {"suggestions": plan_overview.untested_hot_code(nodes, edges)}


def _print_graph_notes(notes: dict) -> None:
    for line in plan_overview.graph_lines(notes["graph"]) if notes.get("graph") else []:
        print(f"   {line}")
    if notes.get("suggestions"):
        print("   Worth a story, from the graph (no test reaches this code directly):")
        for gap in notes["suggestions"]:
            print(f"   • {gap['name']} in {gap['path']}:{gap['line']}, used by {gap['used_in']} files")


def cmd_next(args: Any, workspace_root: Path, run: Callable[[List[str]], int]) -> int:
    mode = getattr(args, "mode", None) or "run"
    tributary = mode if mode in ("fix", "test", "docs") else None
    as_json = getattr(args, "json", False)
    if any(getattr(args, name, None) for name in ("until", "run", "delivery_driver")):
        from agtoosa.workflow import verified_loop
        try:
            if mode != "auto" or not args.until or args.hint or args.story:
                raise ValueError("Use next auto --until with the queue, without --story or --hint")
            result = verified_loop.run_queue(workspace_root, args.until, args.delivery_driver,
                                             run=args.run or "default", limit=args.limit, agent=args.agent,
                                             parallel=args.parallel, test_command=args.test or "")
        except (ValueError, OSError) as exc:
            print(json.dumps({"error": str(exc)}) if as_json else f"Stopped: {exc}")
            return 1
        print(json.dumps(result, indent=2) if as_json else result["status"])
        return 0 if result["status"] in {"released", "backlog-empty"} else 1
    store = _open_store(workspace_root)

    if getattr(args, "hint", False):
        if mode in ("pick", "auto"):
            print(f"❌ --hint does not go with 'next {mode}'", file=sys.stderr)
            return 2
        decision = next_router.decide(workspace_root, store, getattr(args, "story", None), tributary).to_dict()
        line = next_router.hint_line(decision)
        print(json.dumps({"hint": line, "command": decision["command"], "skill": decision["skill"], "story": decision["story"],
                          "reason": decision["reason"]}) if as_json else line)
        return 0
    if store is not None and mode not in ("pick", "dry"):
        from agtoosa.workflow import auto_refresh
        auto_refresh.refresh_for_read(workspace_root, store, no_refresh=getattr(args, "no_refresh", False),
                                      json_output=as_json)

    if mode == "auto":
        from agtoosa.workflow import build_loop as bl
        from agtoosa.workflow import dispatch as dp
        try:
            result = dp.auto(workspace_root, getattr(args, "story", None),
                             test_command=getattr(args, "test", None) or "",
                             parallel=getattr(args, "parallel", None),
                             agent=getattr(args, "agent", None),
                             emit=(None if as_json else print))
        except dp.LaneFallback as exc:
            from agtoosa.cli.build_cmd import report_fallback
            return report_fallback(exc.info, as_json)
        except (dp.DispatchError, bl.BuildError, OSError) as exc:
            print(json.dumps({"error": str(exc)}) if as_json else f"❌ {exc}")
            return 1
        if as_json:
            print(json.dumps(result, indent=2))
        else:
            for run in result.get("runs", []):
                mark = "✅" if run.get("status") == "passed" else "❌"
                print(f"{mark} {run.get('unit')}: {run.get('status')} after {run.get('attempts', 0)} attempt(s), "
                      f"~{run.get('tokens', 0)} tokens")
            for reason in result.get("serial_reasons", []):
                print(f"↔️ sequential: {reason}")
            for item in result.get("readiness", []):
                mark = "❌" if item.get("severity") == "critical" else "⚠️"
                print(f"{mark} readiness: {item.get('message')}")
            print(f"Draft PR text: {result['draft_pr']}")
            print(f"Stopped at branch {result['stopped_at']}; nothing was pushed, merged, released or deployed.")
        return 1 if result.get("needs_human") else 0

    if mode == "pick":
        everything = next_router.load_stories(workspace_root)
        stories = next_router.backlog(everything)[: getattr(args, "limit", 10)]
        graph = (store.get_all_nodes(), store.get_all_edges()) if store is not None else None
        together = next_router.run_together(workspace_root, everything, graph)
        rows = [{"story": s.id, "title": s.title, "wave": s.wave, "in_progress": s.in_progress,
                 "has_spec": s.has_spec, "parallel": s.parallel or None} for s in stories]
        if as_json:
            print(json.dumps({"candidates": rows, "together": together}, indent=2))
        else:
            print("\n📋 Backlog candidates (in progress first, then queue order)")
            for r in rows:
                wave = f"wave {r['wave']}" if r["wave"] else "unqueued"
                flag = "▶ in progress" if r["in_progress"] else ("no spec yet" if not r["has_spec"] else "planned")
                print(f"   • {r['story']}  {r['title']}  [{wave}, {flag}]"
                      + (f"  parallel: {r['parallel']}" if r["parallel"] else ""))
            if not rows:
                print("   (nothing open)")
            if together:
                print(f"   Can be built at the same time: {', '.join(together)}")
            print()
        return 0

    snap = project_state.snapshot(workspace_root, store, story_id=getattr(args, "story", None), tributary=tributary)
    decision = snap["next"]

    notes = _graph_notes(store, decision) if mode == "dry" or as_json else {}
    if as_json:
        output = {**decision, **notes, "dry": mode == "dry"}
        if decision.get("phase") == "build" and decision.get("story"):
            try:
                output["work_order"] = work_order.build(workspace_root, decision["story"], store=store)
            except work_order.WorkOrderError:
                output["work_order"] = None
        print(json.dumps(output, indent=2))
        if mode == "dry" or decision.get("command") is None:
            return 0
    else:
        print(f"\n{snap['next_banner']}\n")
        from agtoosa.cli import help_cmd
        help_cmd.print_next_notes(args, snap)
        if mode == "dry":
            _print_graph_notes(notes)
            print(f"   Slash command: {decision['skill']}")
            print("   (dry run: nothing was changed)\n")
            return 0
        if decision.get("command") is None:
            return 0

    argv = list(decision["command"])
    if argv and argv[0] == "agtoosa":
        argv = argv[1:]
    return run(["-C", str(workspace_root)] + argv)
