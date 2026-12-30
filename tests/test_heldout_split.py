"""Held-out partition: separate files, pinned content, scored with the same evaluator."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_graph_quality as ev  # noqa: E402

DEV = ROOT / "tests" / "fixtures" / "trusted_graph"
HELD = ROOT / "tests" / "fixtures" / "heldout_graph"
LOCK = HELD / "heldout.lock"


def _digest() -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in HELD.rglob("*") if p.is_file() and p.name != "heldout.lock" and "__pycache__" not in p.parts):
        h.update(f.relative_to(HELD).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def test_heldout_passes_and_is_labelled_held_out():
    res = ev.run_evaluation(HELD)
    assert res["verdict"] == "PASSED", res["regressions"]
    assert res["split"] == "held_out"
    assert ev.run_evaluation(DEV)["split"] == "development"


def test_splits_do_not_share_files_or_symbols():
    dev = {p.name for p in DEV.rglob("*") if p.is_file()}
    held = {p.name for p in HELD.rglob("*") if p.is_file() and p.name != "heldout.lock"}
    assert not (dev & held - {"gold.json"})
    dev_nodes = {n for f in json.loads((DEV / "gold.json").read_text(encoding="utf-8"))["families"].values() for n in f["nodes"]}
    held_nodes = {n for f in json.loads((HELD / "gold.json").read_text(encoding="utf-8"))["families"].values() for n in f["nodes"]}
    assert not dev_nodes & held_nodes


def test_heldout_content_is_pinned():
    """Editing held-out files requires deliberately updating heldout.lock, which shows up in review."""
    assert LOCK.read_text(encoding="utf-8").strip() == _digest(), "held-out fixtures changed; update heldout.lock only for a labelling fix, never to tune a parser"


def test_ledger_reports_held_out_beside_development():
    from agtoosa.workflow import capability_ledger as cl
    dev, held = ev.run_evaluation(DEV), ev.run_evaluation(HELD)
    caps = [{"family": "python", "tier": "full_ast", "backend": "python_ast", "limitations": []}]
    row = cl.build_ledger(caps, dev, held_out=held)["rows"][0]
    assert row["measured"]["held_out"]["node_recall"] == held["families"]["python"]["node_recall"]
    assert "held-out" in cl.render_markdown(cl.build_ledger(caps, dev, held_out=held))


def _run(**over):
    base = {"run_id": "r1", "date": "2027-01-01", "competitor": "ag-graph",
            "competitor_version": "1cd9a36c0c57a661d2d2234bc3207e887e1ba104", "agtoosa_version": "x",
            "corpus": "heldout_graph", "corpus_split": "held_out", "metric": "node_recall", "scope": "python",
            "agtoosa_result": 1.0, "competitor_result": 0.9, "command": "run.sh", "environment": "linux"}
    base.update(over)
    return base


def test_only_complete_pinned_runs_count_as_evidence():
    from agtoosa.workflow import capability_ledger as cl
    led = cl.build_ledger([], None, runs=[_run(), _run(run_id="r2", competitor_version="abc"), _run(run_id="r3", command="")])
    assert led["comparison"]["state"] == "recorded" and len(led["comparison"]["runs"]) == 1
    assert len(led["comparison"]["rejected_runs"]) == 2
    assert cl.build_ledger([], None, runs=[_run(corpus_split="other")])["comparison"]["state"] == "pending"


def test_repository_recorded_runs_are_all_valid_evidence():
    from agtoosa.workflow import capability_ledger as cl
    data = json.loads((ROOT / "docs" / "evidence" / "paired-runs.json").read_text(encoding="utf-8"))
    valid, rejected = cl.split_runs(data["runs"])
    assert valid and not rejected
    assert {r["corpus_split"] for r in valid} == {"development", "held_out"}
