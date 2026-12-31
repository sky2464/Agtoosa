"""Graph search, impact and context compilation."""

import json
from typing import Any, Dict

from agtoosa.graph.query import compute_impact, explain_node
from agtoosa.mcp.results import ToolFailure
from agtoosa.mcp.tools import ToolContext


__benchmark_args__ = {"impact_depth": ("4",)}


def impact_depth(raw_depth: Any) -> int:
    """Clamp the requested traversal depth, defaulting malformed values to three."""
    try:
        return max(1, min(int(raw_depth), 5))
    except (ValueError, TypeError):
        return 3


def search_graph(ctx: ToolContext, args: Dict[str, Any]) -> str:
    query = args.get("query", "")
    limit = args.get("limit", 10)
    results = ctx.store.query_fts(query, limit=limit)
    return json.dumps(results, indent=2)


def hybrid_search(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import hybrid_search
    query = args.get("query", "")
    limit = args.get("limit", 10)
    results = hybrid_search(ctx.store, query, top_k=limit)
    return json.dumps(results, indent=2)


def get_symbol(ctx: ToolContext, args: Dict[str, Any]) -> str:
    symbol = args.get("symbol", "")
    res = explain_node(ctx.store, symbol)
    if not res:
        return ToolFailure.error(f"Symbol '{symbol}' not found", indent=2)
    return json.dumps(res, indent=2)


def query_impact(ctx: ToolContext, args: Dict[str, Any]) -> str:
    target = args.get("target", "")
    raw_depth = args.get("depth", 3)
    federated = args.get("federated", True)
    production = args.get("production", False)
    depth = impact_depth(raw_depth)
    res = compute_impact(ctx.store, target, max_depth=depth, federated=federated, production=production)
    if not res:
        return ToolFailure.error(f"Target '{target}' not found", indent=2)
    return json.dumps(res, indent=2)


def get_task_context(ctx: ToolContext, args: Dict[str, Any]) -> str:
    target = args.get("task_or_story", "")
    hybrid = args.get("hybrid", True)
    pack = ctx.compiler.compile_context(target, hybrid=hybrid, budget_tokens=int(args.get("budget_tokens", 1500)))
    if not pack:
        from agtoosa.core.security import redact_secrets
        return ToolFailure(redact_secrets(f"Target '{target}' not found in knowledge graph."))
    return pack


def budgeted_query(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.core.topology_compiler import TopologyContextCompiler
    compiler = TopologyContextCompiler(ctx.store)
    query_str = args.get("query", "")
    budget = int(args.get("budget_tokens", 1500))
    strategy = args.get("strategy", "hybrid")
    pack = compiler.compile_budgeted_query(query_str, budget_tokens=budget, strategy=strategy)
    return json.dumps(pack.to_dict(), indent=2)


def submodular_context(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import resolve_node
    from agtoosa.core.submodular import estimate_token_cost
    target = args.get("target", "")
    budget = int(args.get("budget_tokens", 2000))
    target_node = resolve_node(ctx.store, target)
    pack_md = ctx.compiler.compile_context(target, hybrid=True, budget_tokens=budget) if target_node else None
    if pack_md is None:
        return ToolFailure.error(f"Target '{target}' not found in knowledge graph", indent=2)
    report = ctx.compiler.last_report
    return json.dumps({
        "target": target_node["id"],
        "selected": [n["id"] for n in report.get("selected", [])],
        "tokens_used": estimate_token_cost(pack_md),
        "budget_tokens": budget,
        "coverage_score": report.get("coverage_score", 0.0),
        "certified_ratio": report.get("certified_ratio", 1.0),
        "candidate_count": report.get("candidate_count", 0),
        "prompt_pack": pack_md,
    }, indent=2)
