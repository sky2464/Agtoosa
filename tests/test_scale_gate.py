"""Proof for the offline graph scale gate."""

import json
import tracemalloc

import pytest

from agtoosa.benchmark import scale_gate as gate


# DEV-382 AC-1
def test_deterministic_corpus_and_real_graph(tmp_path, monkeypatch):
    assert gate.SCALES == {"small": 25, "medium": 500, "enterprise": 5000}
    gate._write_module(tmp_path, 0)
    path = tmp_path / "part_00000.py"
    first = path.read_bytes()
    gate._write_module(tmp_path, 0, edited=True)
    assert path.read_bytes() != first
    gate._write_module(tmp_path, 0)
    assert path.read_bytes() == first
    # Exercise every phase without running the expensive profiles in CI.
    monkeypatch.setattr(gate, "SCALES", {"small": 4, "medium": 5, "enterprise": 6})
    path = tmp_path / "run.json"
    assert gate.main(["run", str(path)]) == 0
    data = json.loads(path.read_text())
    assert data["contract"]["files"] == gate.SCALES
    for name in gate.SCALES:
        row = data["results"][name]
        assert set(row) == {"index_ns", "refresh_ns", "query_median_ns", "peak_bytes"}
        assert min(row.values()) > 0
    assert gate.main(["run", str(path)]) == 2
    assert json.loads(path.read_text()) == data


# DEV-382 AC-1
def test_bad_graph_never_publishes_report(tmp_path, monkeypatch):
    monkeypatch.setattr(gate.GraphStore, "find_nodes_by_name", lambda *args: [])
    output = tmp_path / "bad.json"
    assert gate.main(["--scale", "small", "run", str(output)]) == 2
    assert not output.exists()
    assert not tracemalloc.is_tracing()


def _report():
    return {"contract": gate._contract(gate.SCALES),
            "results": {size: dict.fromkeys(gate.METRICS, 100) for size in gate.SCALES}}


# DEV-382 AC-2
@pytest.mark.parametrize("metric", gate.METRICS)
def test_comparison_at_threshold(tmp_path, metric, capsys):
    baseline, candidate = tmp_path / "base", tmp_path / "new"
    args = ["compare", str(baseline), str(candidate)]
    report = _report()
    baseline.write_text(json.dumps(report))
    report["results"]["enterprise"][metric] = 110
    candidate.write_text(json.dumps(report))
    assert gate.main(args) == 0
    assert gate.main(args + ["--threshold", "9"]) == 1
    assert f"enterprise.{metric}" in capsys.readouterr().err
    assert gate.main(args + ["--threshold", "-1"]) == 2


# DEV-382 AC-2
@pytest.mark.parametrize("bad", [None, 0, -1, True, float("nan"), float("inf"), "100"])
def test_invalid_measurements_on_either_side(tmp_path, bad):
    valid, broken = tmp_path / "valid", tmp_path / "broken"
    report = _report()
    valid.write_text(json.dumps(report))
    report["results"]["medium"]["refresh_ns"] = bad
    broken.write_text(json.dumps(report))
    for left, right in [(valid, broken), (broken, valid)]:
        assert gate.main(["compare", str(left), str(right)]) == 2


# DEV-382 AC-2
def test_missing_incompatible_or_malformed(tmp_path):
    valid, broken = tmp_path / "valid", tmp_path / "broken"
    valid.write_text(json.dumps(_report()))
    args = ["compare", str(valid), str(broken)]
    assert gate.main(args) == 2
    for key in ("python", "files", "format", "queries"):
        report = _report()
        report["contract"][key] = "different"
        broken.write_text(json.dumps(report))
        assert gate.main(args) == 2
    report = _report()
    del report["results"]["enterprise"]
    incomplete = _report()
    del incomplete["results"]["small"]["peak_bytes"]
    for raw in (json.dumps(report), json.dumps(incomplete), "[]", "{", '{"a":1,"a":2}'):
        broken.write_text(raw)
        assert gate.main(args) == 2
