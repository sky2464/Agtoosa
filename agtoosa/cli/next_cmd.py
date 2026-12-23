"""``agtoosa next`` — run exactly one lifecycle phase (DEV-225)."""

import json
from pathlib import Path
from typing import Any, Callable, List

from agtoosa.workflow import next_router
from agtoosa.graph.store import GraphStore


def _open_store(workspace_root: Path):
    from agtoosa.cli.graph_cmd import get_default_db_path
    db_path = get_default_db_path(workspace_root)
    return GraphStore(db_path) if db_path.exists() else None


def cmd_next(args: Any, workspace_root: Path, run: Callable[[List[str]], int]) -> int:
    mode = getattr(args, "mode", None) or "run"
    tributary = mode if mode in ("fix", "test", "docs") else None
    as_json = getattr(args, "json", False)
    store = _open_store(workspace_root)
    if store is not None and mode not in ("pick", "dry"):
        from agtoosa.workflow import auto_refresh
        auto_refresh.refresh_for_read(workspace_root, store, no_refresh=getattr(args, "no_refresh", False),
                                      json_output=as_json)

    if mode == "pick":
        stories = next_router.backlog(next_router.load_stories(workspace_root))[: getattr(args, "limit", 10)]
        rows = [{"story": s.id, "title": s.title, "wave": s.wave, "in_progress": s.in_progress,
                 "has_spec": s.has_spec} for s in stories]
        if as_json:
            print(json.dumps({"candidates": rows}, indent=2))
        else:
            print("\n📋 Backlog candidates (in progress first, then queue order)")
            for r in rows:
                wave = f"wave {r['wave']}" if r["wave"] else "unqueued"
                flag = "▶ in progress" if r["in_progress"] else ("no spec yet" if not r["has_spec"] else "planned")
                print(f"   • {r['story']}  {r['title']}  [{wave}, {flag}]")
            if not rows:
                print("   (nothing open)")
            print()
        return 0

    if tributary:
        decision = next_router.decide(workspace_root, store, story_id=getattr(args, "story", None), tributary=tributary)
    else:
        decision = next_router.decide(workspace_root, store, story_id=getattr(args, "story", None))

    if as_json:
        print(json.dumps({**decision.to_dict(), "dry": mode == "dry"}, indent=2))
        if mode == "dry" or decision.command is None:
            return 0
    else:
        print(f"\n{decision.banner()}\n")
        if mode == "dry":
            print("   (dry run: nothing was changed)\n")
            return 0
        if decision.command is None:
            return 0

    return run(["-C", str(workspace_root)] + decision.command)
