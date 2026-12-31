"""Graph mathematics, runtime evidence and performance measurement."""

import json
from typing import Any, Dict

from agtoosa.mcp.tools import ToolContext


def spectral_analysis(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.spectral import SpectralEngine
    nodes = ctx.store.get_all_nodes()
    edges = ctx.store.get_all_edges()
    engine = SpectralEngine(nodes, edges)
    mode = args.get("mode", "all")
    res: Dict[str, Any] = {}
    if mode in ("all", "cut"):
        res["cheeger_cut"] = engine.compute_fiedler_cut()
    if mode in ("all", "radius"):
        res["spectral_radius"] = engine.compute_spectral_radius()
    if mode in ("all", "fas"):
        res["feedback_arc_set"] = engine.compute_minimum_feedback_arc_set()
    if mode in ("all", "transitive"):
        res["transitive_reduction"] = engine.compute_transitive_reduction()
    if mode == "all":
        res["von_neumann_entropy"] = engine.compute_von_neumann_entropy()
    return json.dumps(res, indent=2)


def curvature_audit(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.graph.curvature import CurvatureEngine
    nodes = ctx.store.get_all_nodes()
    edges = ctx.store.get_all_edges()
    engine = CurvatureEngine(nodes, edges)
    top_k = int(args.get("top", 20))
    check_hyp = bool(args.get("hyperbolic", True))
    ric_res = engine.compute_forman_ricci_curvature()
    res = {
        "total_edges": ric_res["total_edges"],
        "average_curvature": ric_res["average_curvature"],
        "bottleneck_count": ric_res["bottleneck_count"],
        "cluster_edge_count": ric_res["cluster_edge_count"],
        "top_bottlenecks": ric_res["top_bottlenecks"][:top_k]
    }
    if check_hyp:
        res["hyperbolicity"] = engine.compute_gromov_hyperbolicity()
    return json.dumps(res, indent=2)


def causal_effect(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.observability.causal import CausalEngine
    from agtoosa.graph.query import resolve_node
    src_str = args.get("source", "")
    tgt_str = args.get("target", "")
    src_node = resolve_node(ctx.store, src_str)
    tgt_node = resolve_node(ctx.store, tgt_str)
    src_id = src_node["id"] if src_node else src_str
    tgt_id = tgt_node["id"] if tgt_node else tgt_str

    nodes = ctx.store.get_all_nodes()
    edges = ctx.store.get_all_edges()
    causal_eng = CausalEngine(nodes, edges)
    adj_set = causal_eng.find_minimal_adjustment_set(src_id, tgt_id)
    is_admissible, msg = causal_eng.is_backdoor_admissible(src_id, tgt_id, adj_set or set())
    obs_data = args.get("contingency_data") or []
    causal_res = causal_eng.compute_causal_effect(src_id, tgt_id, obs_data) if obs_data else None

    res = {
        "source": src_id,
        "source_name": src_node["name"] if src_node else src_id,
        "target": tgt_id,
        "target_name": tgt_node["name"] if tgt_node else tgt_id,
        "is_admissible": is_admissible,
        "minimal_adjustment_set": list(adj_set) if adj_set else [],
        "status_message": msg
    }
    if causal_res:
        res["causal_effect"] = causal_res
    return json.dumps(res, indent=2)


def get_telemetry_heatmap(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.observability.ingester import TelemetryIngester
    top_k = args.get("top", 20)
    ingester = TelemetryIngester(ctx.store, ctx.workspace_root)
    hotspots = ingester.compute_heatmaps(top_k=top_k)
    return json.dumps([h.to_dict() for h in hotspots], indent=2)


def run_performance_benchmark(ctx: ToolContext, args: Dict[str, Any]) -> str:
    from agtoosa.benchmark.harness import BenchmarkHarness
    from agtoosa.benchmark.analyzer import RegressionAnalyzer
    from agtoosa.benchmark.baseline import BenchmarkBaselineStore

    harness = BenchmarkHarness(ctx.store, ctx.workspace_root)
    baseline_store = BenchmarkBaselineStore(ctx.workspace_root)
    analyzer = RegressionAnalyzer(ctx.store, ctx.workspace_root, baseline_store)

    target = args.get("target")
    base_ref = args.get("base_ref")
    threshold_pct = float(args.get("threshold_pct", 10.0))
    iterations = int(args.get("iterations", 50))
    save_baseline = bool(args.get("save_baseline", False))

    targets = harness.discover_targets(base_ref=base_ref, target_path_or_symbol=target)
    results = []
    for t in targets:
        res = harness.run_benchmark(t, iterations=iterations, warmup=5)
        results.append(res)

    report = analyzer.analyze(results, threshold_pct=threshold_pct)
    if save_baseline and results:
        baseline_store.save_baseline(results)

    return json.dumps({
        "verdict": report.verdict,
        "total_benchmarked": report.total_benchmarked,
        "regressions_count": report.regressions_count,
        "threshold_pct": report.threshold_pct,
        "markdown": report.to_markdown(),
        "report": report.to_dict()
    }, indent=2)
