"""Story planning, verification and project investigation."""

import json
from typing import Any, Dict

from agtoosa.mcp.tools import ToolContext


def next_work_order(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.workflow import project_state, work_order
    story = args.get("story") or None
    decision = project_state.snapshot(ctx.workspace_root, ctx.store, story_id=story)["next"]
    payload = dict(decision, work_order=None)
    if decision.get("phase") == "build" and decision.get("story"):
        try:
            payload["work_order"] = work_order.build(ctx.workspace_root, decision["story"], store=ctx.store)
        except work_order.WorkOrderError:
            pass
    return json.dumps(payload, indent=2)


def investigate(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.workflow.answer_surface import answer_payload
    return json.dumps(answer_payload(ctx.store, args.get("question", "")), indent=2)


def verify_ship(ctx: ToolContext, args: Dict[str, Any]) -> str:
    story_id = args.get("story_id", "")
    can_ship, reasons = ctx.lifecycle.verify_ship_proof(story_id)
    return json.dumps({"approved": can_ship, "reasons": reasons}, indent=2)


def watch_status(ctx: ToolContext, args: Dict[str, Any]) -> str:
    stats = ctx.store.get_stats().to_dict()
    review_res = ctx.lifecycle.review()
    return json.dumps({
        "status": "active",
        "graph_stats": stats,
        "review_verdict": review_res.get("verdict"),
        "modified_files": review_res.get("modified_files", []),
        "findings": review_res.get("findings", [])
    }, indent=2)


def ask_project(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph import project_graph
    result = project_graph.ask_project(ctx.store, ctx.workspace_root, args.get("question", ""))
    return json.dumps(result, indent=2)


def list_specs(ctx: ToolContext, args: Dict[str, Any]) -> str:
    import argparse
    import io
    from contextlib import redirect_stdout
    from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_spec

    target = args.get("target", "all")
    buf = io.StringIO()
    with redirect_stdout(buf):
        cmd_lifecycle_spec(argparse.Namespace(target=target, json=True), ctx.workspace_root)
    return buf.getvalue().strip()
