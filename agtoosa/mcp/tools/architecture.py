"""Architecture queries, diagrams and attestations."""

import json
from typing import Any, Dict

from agtoosa.mcp.tools import ToolContext


def check_monorepo_boundaries(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.review.monorepo import MonorepoBoundaryEngine
    strict = args.get("strict", False)
    engine = MonorepoBoundaryEngine(ctx.workspace_root, store=ctx.store)
    report = engine.check_boundaries(strict=strict)
    return json.dumps(report.to_dict(), indent=2)


def get_route_context(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import query_routes
    req_path = args.get("path", "")
    req_method = args.get("method")
    all_routes = query_routes(ctx.store, method=req_method)
    matches = [r for r in all_routes if r["path"] == req_path or req_path in r["path"]]
    return json.dumps({"query_path": req_path, "matched_routes": matches}, indent=2)


def get_di_graph(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import query_di
    symbol = args.get("symbol", "")
    di_res = query_di(ctx.store, symbol)
    return json.dumps(di_res, indent=2)


def get_event_lineage(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import query_events
    topic_filter = args.get("topic")
    ev_res = query_events(ctx.store, topic=topic_filter)
    return json.dumps(ev_res, indent=2)


def get_service_topology(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.query import query_topology
    svc_filter = args.get("service")
    topo_res = query_topology(ctx.store, service=svc_filter)
    return json.dumps(topo_res, indent=2)


def get_c4_diagram(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.c4.generator import C4DiagramGenerator
    generator = C4DiagramGenerator(ctx.store, ctx.workspace_root)
    lvl = args.get("level", "container")
    fmt = args.get("format", "mermaid")
    title = args.get("title")
    diagram = generator.generate(level=lvl, format_type=fmt, title=title)
    return json.dumps({
        "level": lvl,
        "format": fmt,
        "diagram": diagram
    }, indent=2)


def generate_attestation(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.security.attestation import ArchitectureAttestationEngine
    engine = ArchitectureAttestationEngine(ctx.store, ctx.workspace_root)
    signing_key = args.get("signing_key")
    salt = args.get("salt")
    include_leaves = bool(args.get("include_leaves", False))
    attestation = engine.generate_attestation(signing_key=signing_key, salt=salt, include_leaves=include_leaves)
    return json.dumps(attestation, indent=2)


def verify_attestation(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.security.attestation import ArchitectureAttestationEngine
    attestation = args.get("attestation", {})
    signing_key = args.get("signing_key")
    valid, log = ArchitectureAttestationEngine.verify_attestation(attestation, signing_key=signing_key)
    return json.dumps({
        "valid": valid,
        "log": log,
        "merkle_root": attestation.get("merkle_root"),
        "version": attestation.get("version")
    }, indent=2)
