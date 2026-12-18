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
    dev_nodes = {n for f in json.loads((DEV / "gold.json").read_text())["families"].values() for n in f["nodes"]}
    held_nodes = {n for f in json.loads((HELD / "gold.json").read_text())["families"].values() for n in f["nodes"]}
    assert not dev_nodes & held_nodes


def test_heldout_content_is_pinned():
    """Editing held-out files requires deliberately updating heldout.lock, which shows up in review."""
    assert LOCK.read_text().strip() == _digest(), "held-out fixtures changed; update heldout.lock only for a labelling fix, never to tune a parser"


def test_ledger_reports_held_out_beside_development():
    from agtoosa.workflow import capability_ledger as cl
    dev, held = ev.run_evaluation(DEV), ev.run_evaluation(HELD)
    caps = [{"family": "python", "tier": "full_ast", "backend": "python_ast", "limitations": []}]
    row = cl.build_ledger(caps, dev, held_out=held)["rows"][0]
    assert row["measured"]["held_out"]["node_recall"] == held["families"]["python"]["node_recall"]
    assert "held-out" in cl.render_markdown(cl.build_ledger(caps, dev, held_out=held))
