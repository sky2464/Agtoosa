"""Direct proofs for observability units (DEV-272)."""

import json

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.observability import traces as trace_mod
from agtoosa.observability.causal import CausalEngine
from agtoosa.observability.ingester import HeatmapNode, TelemetryIngester, TelemetryRecord
from agtoosa.observability.traces import TraceSpan, TraceTopologyEngine


def _store(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    store.insert_batch([Node("func:a.py:alpha", "alpha", NodeType.FUNCTION, "a.py", 1, 2)], [])
    return store


def test_causal_engine_backdoor_and_adjustment():
    nodes = [{"id": n} for n in ("z", "x", "y")]
    edges = [{"source_id": "z", "target_id": "x"}, {"source_id": "z", "target_id": "y"},
             {"source_id": "x", "target_id": "y"}]
    engine = CausalEngine(nodes, edges)
    assert engine.get_descendants("z") == {"x", "y"}
    assert engine._get_ancestors("y") == {"z", "x"}
    assert engine._find_backdoor_paths("x", "y")
    ok, _ = engine.is_backdoor_admissible("x", "y", {"z"})
    assert ok is True
    bad, reason = engine.is_backdoor_admissible("x", "y", set())
    assert bad is False and "Condition 2" in reason
    assert engine.is_backdoor_admissible("x", "missing", set())[0] is False
    assert engine._is_path_blocked_by_z(["x", "z", "y"], {"z"}) is True
    assert engine._is_path_blocked_by_z(["x", "z", "y"], set()) is False
    assert engine.find_minimal_adjustment_set("x", "y") == {"z"}
    table = [{"x": 1, "y": 1, "z": 0, "count": 5}, {"x": 0, "y": 0, "z": 0, "count": 5}]
    assert isinstance(engine.compute_causal_effect("x", "y", table), dict)


def test_telemetry_records_and_ingestion(tmp_path):
    record = TelemetryRecord("n", "t", 2, 4.0, 2.0, 3.0, 0, 0.0)
    assert record.to_dict()["call_count"] == 2
    heat = HeatmapNode("n", "N", "function", "a.py", 1, 1.0, 0.0, 0.5, "MEDIUM")
    assert heat.to_dict()["heat_level"] == "MEDIUM"
    store = _store(tmp_path)
    ingester = TelemetryIngester(store, tmp_path)
    assert ingester._detect_format({"resourceSpans": []}) == "otel"
    assert ingester._detect_format({"frames": [], "version": 1}) == "pyspy"
    assert ingester._detect_format({"metrics": []}) == "generic"
    assert ingester._detect_format([{"target": "alpha"}]) == "generic"
    assert ingester._resolve_target_to_node("alpha")["id"] == "func:a.py:alpha"
    assert ingester._resolve_target_to_node("") is None
    generic = ingester._parse_generic_metrics({"metrics": [{"target": "alpha", "calls": 4, "duration_ms": 8.0}]})
    assert generic[0].node_id == "func:a.py:alpha" and generic[0].avg_duration_ms == 2.0
    pyspy = ingester._parse_pyspy_flamegraph({"frames": [{"name": "alpha", "file": "a.py", "line": 1}]})
    assert len(pyspy) == 1
    otel = ingester._parse_otel_spans({"spans": [
        {"name": "alpha", "startTimeUnixNano": 0, "endTimeUnixNano": 5_000_000, "status": {"code": 2}}]})
    assert isinstance(otel, list)
    payload = tmp_path / "t.json"
    payload.write_text(json.dumps({"metrics": [{"target": "alpha", "calls": 3, "duration_ms": 9.0}]}), encoding="utf-8")
    result = ingester.ingest_file(payload)
    assert result["format"] == "generic" and result["ingested_records"] == 1
    heatmaps = ingester.compute_heatmaps(top_k=5)
    assert heatmaps and heatmaps[0].node_id == "func:a.py:alpha"


def _span(span_id, parent=None, kind="SERVER", service="svc", route="/x"):
    return TraceSpan("t1", span_id, parent, service, "op", kind, 10.0, False, http_method="GET", http_route=route)


def test_trace_engine_parsers_and_topology(tmp_path):
    span = _span("s1")
    assert span.to_dict()["span_id"] == "s1"
    assert trace_mod._percentile([1.0, 2.0, 3.0, 4.0], 0.5) == 2.5
    assert trace_mod._percentile([], 0.9) == 0.0
    store = _store(tmp_path)
    engine = TraceTopologyEngine(store, tmp_path)
    assert engine.detect_format({"resourceSpans": []}) == "otel"
    assert engine.detect_format({"data": [{"spans": []}]}) == "jaeger"
    assert engine.detect_format([{"traceId": "a", "parentId": "b", "localEndpoint": {}}]) == "zipkin"
    assert engine._extract_attr_val({"stringValue": "v"}) == "v"
    assert engine._extract_attr_val({"arrayValue": {"values": [{"intValue": 1}]}}) == [1]
    assert engine._extract_attr_val("plain") == "plain"
    assert engine._normalize_span_kind(2) == "SERVER"
    assert engine._normalize_span_kind("SPAN_KIND_CLIENT") == "CLIENT"
    assert engine._normalize_span_kind(99) == "UNKNOWN"
    otlp = {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "api"}}]},
        "scopeSpans": [{"spans": [{"traceId": "t", "spanId": "a", "name": "GET /x", "kind": 2,
                                   "startTimeUnixNano": "0", "endTimeUnixNano": "2000000"}]}]}]}
    spans = engine._parse_otlp(otlp)
    assert spans[0].service_name == "api" and spans[0].kind == "SERVER"
    assert engine.parse_traces(otlp)[0].span_id == "a"
    jaeger = {"data": [{"processes": {"p1": {"serviceName": "web"}}, "spans": [
        {"traceID": "t", "spanID": "j1", "operationName": "op", "processID": "p1", "duration": 1000,
         "startTime": 0, "tags": [], "references": []}]}]}
    assert engine._parse_jaeger(jaeger)[0].service_name == "web"
    zipkin = [{"traceId": "t", "id": "z1", "name": "op", "kind": "SERVER", "duration": 2000,
               "localEndpoint": {"serviceName": "zsvc"}}]
    assert engine._parse_zipkin(zipkin)[0].service_name == "zsvc"
    topo = engine.build_topology([_span("a", kind="CLIENT", service="web"), _span("b", "a", service="api")],
                                 stitch_ast=False)
    assert isinstance(topo, dict)
    assert engine._find_matching_ast_route(_span("q"), []) is None
    payload = tmp_path / "tr.json"
    payload.write_text(json.dumps(otlp), encoding="utf-8")
    assert isinstance(engine.ingest_file(payload), dict)
