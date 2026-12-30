"""DEV-276: full-scope gold corpora with development and held-out partitions."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_graph_quality as ev  # noqa: E402

CORPUS = ROOT / "tests" / "fixtures" / "gold_corpora"
FAMILIES = {"python", "typescript", "go", "jvm", "rust", "csharp", "cpp", "shell", "sql", "prisma", "dockerfile"}
LOCK = CORPUS / "heldout.lock"


def _digest() -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in (CORPUS / "heldout").rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(f.relative_to(CORPUS / "heldout").as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def _copy(tmp_path: Path) -> Path:
    dst = tmp_path / "gold_corpora"
    shutil.copytree(CORPUS, dst)
    return dst


def test_every_family_has_both_partitions_with_ghost_and_ambiguity_cases():
    for part in ev.PARTITIONS:
        manifest = json.loads((CORPUS / part / "gold.json").read_text(encoding="utf-8"))
        assert set(manifest["families"]) == FAMILIES, part
        amb = {c["family"] for c in manifest["ambiguity"]}
        for name, fam in manifest["families"].items():
            assert fam["negative_nodes"], (part, name)
            assert name in amb, (part, name)
    assert not ev.validate_partitions({p: json.loads((CORPUS / p / "gold.json").read_text(encoding="utf-8")) for p in ev.PARTITIONS})


def test_full_scope_reports_per_partition_counts_denominators_and_unsupported():
    res = ev.run_partitioned(CORPUS)
    assert res["verdict"] == "PASSED", res["regressions"]
    assert set(res["partitions"]) == {"dev", "heldout"}
    for part, pres in res["partitions"].items():
        assert pres["scope_kind"] == "full"
        for name, fam in pres["families"].items():
            for kind in ("nodes", "edges"):
                assert {"tp", "fp", "fn", "precision", "recall", "gold_total"} <= set(fam[kind])
            assert fam["denominators"]["nodes"] == fam["nodes"]["gold_total"] > 0
            assert "unsupported" in fam
    assert res["partitions"]["dev"]["families"]["prisma"]["unsupported"] == ["Entry"]


def test_missing_partition_or_family_fails_the_full_scope_gate(tmp_path):
    corpus = _copy(tmp_path)
    shutil.rmtree(corpus / "heldout")
    res = ev.run_partitioned(corpus)
    assert res["verdict"] == "FAILED" and any("heldout" in p for p in res["problems"])

    corpus = _copy(tmp_path / "b")
    m = json.loads((corpus / "heldout" / "gold.json").read_text(encoding="utf-8"))
    del m["families"]["go"]
    (corpus / "heldout" / "gold.json").write_text(json.dumps(m), encoding="utf-8")
    res = ev.run_partitioned(corpus)
    assert res["verdict"] == "FAILED" and any("go: missing heldout partition" in p for p in res["problems"])


def test_family_without_ghost_or_ambiguity_case_fails(tmp_path):
    corpus = _copy(tmp_path)
    m = json.loads((corpus / "dev" / "gold.json").read_text(encoding="utf-8"))
    m["families"]["shell"]["negative_nodes"] = []
    m["families"]["shell"]["negative_edges"] = []
    m["ambiguity"] = [c for c in m["ambiguity"] if c["family"] != "sql"]
    (corpus / "dev" / "gold.json").write_text(json.dumps(m), encoding="utf-8")
    problems = ev.run_partitioned(corpus)["problems"]
    assert any("shell: dev has no negative" in p for p in problems)
    assert any("sql: dev has no ambiguity case" in p for p in problems)


def test_wrong_concrete_resolution_on_an_ambiguity_fixture_fails(tmp_path):
    corpus = _copy(tmp_path)
    m = json.loads((corpus / "dev" / "gold.json").read_text(encoding="utf-8"))
    # `Invoice` is one class: a case claiming it is ambiguous must fail as a wrong concrete guess.
    m["ambiguity"].append({"family": "python", "query": "Invoice", "expect": "ambiguous", "min_candidates": 2})
    (corpus / "dev" / "gold.json").write_text(json.dumps(m), encoding="utf-8")
    res = ev.run_partitioned(corpus)
    assert res["verdict"] == "FAILED"
    assert "Invoice" in res["partitions"]["dev"]["wrong_target_guesses"]


def test_moving_a_label_from_heldout_to_dev_changes_published_counts(tmp_path):
    base = ev.run_partitioned(CORPUS)
    corpus = _copy(tmp_path)
    held = json.loads((corpus / "heldout" / "gold.json").read_text(encoding="utf-8"))
    dev = json.loads((corpus / "dev" / "gold.json").read_text(encoding="utf-8"))
    node = held["families"]["python"]["nodes"].pop()
    dev["families"]["python"]["nodes"].append(node)
    (corpus / "heldout" / "gold.json").write_text(json.dumps(held), encoding="utf-8")
    (corpus / "dev" / "gold.json").write_text(json.dumps(dev), encoding="utf-8")
    moved = ev.run_partitioned(corpus)
    b, m = base["partitions"], moved["partitions"]
    assert m["dev"]["families"]["python"]["nodes"]["gold_total"] == b["dev"]["families"]["python"]["nodes"]["gold_total"] + 1
    assert m["heldout"]["families"]["python"]["nodes"]["gold_total"] == b["heldout"]["families"]["python"]["nodes"]["gold_total"] - 1
    assert m["dev"]["families"]["python"]["node_recall"] < 1.0  # the dev corpus does not contain that symbol
    assert m["heldout"]["families"]["python"]["node_precision"] < 1.0  # now an unlabelled prediction


def test_smoke_results_stay_labelled_and_separate():
    smoke = ev.run_evaluation(ROOT / "tests" / "fixtures" / "trusted_graph")
    assert "smoke corpus" in smoke["scope"]
    full = ev.run_partitioned(CORPUS)
    assert "smoke" not in full["scope"] and set(full) >= {"partitions", "scope"}
    assert not any(k in full for k in ("families", "ambiguity"))  # nothing merged at the top level


def test_heldout_paths_never_appear_in_tuning_code():
    tokens = ["gold_corpora/heldout"]
    dev_names = {p.name for p in (CORPUS / "dev").rglob("*") if p.is_file()}
    other = {p.name for d in ("trusted_graph", "heldout_graph") for p in (ROOT / "tests" / "fixtures" / d).rglob("*") if p.is_file()}
    tokens += [p.name for p in (CORPUS / "heldout").rglob("*")
               if p.is_file() and p.name not in dev_names | other | {"gold.json"}]
    assert len(tokens) > 5
    allowed = {Path(__file__).resolve()}
    scanned = list((ROOT / "agtoosa").rglob("*.py")) + [p for p in (ROOT / "tests").glob("*.py") if p.resolve() not in allowed]
    hits = [(str(p.relative_to(ROOT)), t) for p in scanned for t in tokens if t in p.read_text(encoding="utf-8", errors="ignore")]
    assert not hits, hits


def test_heldout_content_is_pinned():
    assert LOCK.read_text(encoding="utf-8").strip() == _digest(), "held-out corpus changed; update heldout.lock only for a labelling fix, never to tune a parser"
