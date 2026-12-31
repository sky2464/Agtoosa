"""Workspace captions, federated repositories and service generation."""

import json
from pathlib import Path
from typing import Any, Dict

from agtoosa.mcp.results import ToolFailure
from agtoosa.mcp.tools import ToolContext


def caption_request(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.parser.multimodal import derived
    captions = derived.CaptionStore(ctx.workspace_root)
    try:
        return json.dumps(captions.request(str(args.get("path", ""))), indent=2)
    except ValueError as exc:
        return ToolFailure.error(str(exc))


def caption_submit(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.parser.multimodal import derived
    captions = derived.CaptionStore(ctx.workspace_root)
    try:
        record = captions.submit(str(args.get("request_id", "")), str(args.get("caption", "")),
                                 str(args.get("model") or "assistant"))
    except ValueError as exc:
        return ToolFailure.error(str(exc))
    nodes, edges = derived.caption_graph_records(record)
    ctx.store.insert_batch(nodes, edges)
    return json.dumps({**record, "node_id": nodes[0].id}, indent=2)


def list_federated_repos(ctx: ToolContext, args: Dict[str, Any]) -> str:
    repos = ctx.store.get_federated_repos()
    return json.dumps(repos, indent=2)


def sync_federation(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.federation.manager import FederationManager
    mgr = FederationManager(ctx.store, ctx.workspace_root)
    repo_name = args.get("repo_name")
    try:
        res = mgr.sync_repository(repo_name) if repo_name else mgr.sync_all()
        return json.dumps(res, indent=2)
    except Exception as e:
        return ToolFailure.error(str(e), indent=2)


def synthesize_microservice(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.federation.synthesis import MicroserviceSynthesizer
    synthesizer = MicroserviceSynthesizer(ctx.store, ctx.workspace_root)
    service_name = args.get("service_name")
    target_lang = args.get("target_lang", "python")
    fmt = args.get("format", "all")
    out_dir_str = args.get("output_dir")

    inferred_name, endpoints, schemas = synthesizer.discover_service_endpoints(service_name)
    svc_name = service_name or inferred_name

    output_dir = Path(out_dir_str) if out_dir_str else ctx.workspace_root / "generated" / svc_name
    files = synthesizer.synthesize_microservice_bundle(
        service_name=svc_name,
        output_dir=output_dir,
        target_lang=target_lang,
        format_type=fmt
    )
    return json.dumps({
        "status": "success",
        "service": svc_name,
        "target_lang": target_lang,
        "format": fmt,
        "endpoints_count": len(endpoints),
        "schemas_count": len(schemas),
        "files": files
    }, indent=2)
