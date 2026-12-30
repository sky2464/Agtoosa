"""DEV-336: capsule, scenario, proof, drift provider and product-truth commands."""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from cli_capture import make_workspace

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.core import schema_check as sc
from agtoosa.workflow import adapters
from agtoosa.workflow import baseline as bl
from agtoosa.workflow import capsule_export as cx
from agtoosa.workflow import command_log
from agtoosa.workflow import drift_providers as dp
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import product_truth as pt
from agtoosa.workflow import proof_graph as pg
from agtoosa.workflow import scenario_run as sr


@pytest.fixture
def ws(tmp_path):
    return make_workspace(tmp_path)


def run(ws, capsys, *argv):
    capsys.readouterr()
    code = main(["-C", str(ws), *map(str, argv), "--json"])
    return code, json.loads(capsys.readouterr().out)


def refuse(monkeypatch, name):
    real = sc.contract_schema
    monkeypatch.setattr(sc, "contract_schema",
                        lambda asked: {**real(asked), "required": ["never_there"]} if asked == name else real(asked))


# ---- AC-1: capsules ----

def packed(ws, capsys, *extra):
    code, out = run(ws, capsys, "capsule", "pack", "DEV-001", "--files", "a.py", *extra)
    assert code == 0
    return out, json.loads(Path(out["capsule"]).read_text(encoding="utf-8"))


def result_for(capsule, **changes):
    return {"capsule_id": capsule["capsule_id"], "changed_files": ["a.py"], "evidence": [{"ac": "AC-1", "proof": "test_a"}],
            "commands": [{"cmd": c, "exit_code": 0} for c in capsule["verify"]], **changes}


def handed_back(ws, doc):
    path = ws / "result.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_capsule_round_trip(ws, capsys):
    """DEV-336 AC-1"""
    out, capsule = packed(ws, capsys)
    assert out["export"] == out["capsule"] and capsule == ho.build(ws, "DEV-001", ["a.py"])
    code, back = run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, result_for(capsule)))
    assert code == 0 and (ws / back["record"]).is_file()
    code, seen = run(ws, capsys, "capsule", "verify", "DEV-001")
    assert code == 0 and len(seen["verified"]) == 2
    assert run(ws, capsys, "contracts", "check")[0] == 0


def test_markdown_export_carries_the_exact_capsule_and_a_result_to_fill_in(ws, capsys):
    """DEV-336 AC-1"""
    out, capsule = packed(ws, capsys, "--format", "markdown", "-o", ws / "out" / "work.md")
    text = Path(out["export"]).read_text(encoding="utf-8")
    blocks = [json.loads(b) for b in re.findall(r"^```json\n(.*?)\n```$", text, re.S | re.M)]
    assert blocks[1] == capsule and blocks[0]["capsule_id"] == capsule["capsule_id"]
    assert run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, blocks[0]))[0] == 3  # still empty
    tricky = {**capsule, "title": "a ``` b\n# c", "acceptance": [{"id": "AC-1", "text": "```` end"}]}
    shown = cx.as_markdown(tricky)
    assert "\n# c" not in shown and "`````json" in shown
    assert json.loads(cx.EXPORTERS["json"](capsule)) == capsule


@pytest.mark.parametrize("change, kind", [
    ({"changed_files": ["a.py", "docs/Master-Plan.md"]}, "out-of-scope"),
    ({"evidence": []}, "missing-evidence"),
    ({"commands": []}, "verify-not-run"),
    ({"notes": "ghp_" + "b" * 36}, "secret"),
])
def test_a_result_that_fails_the_gate_is_refused(ws, capsys, change, kind):
    """DEV-336 AC-1"""
    _, capsule = packed(ws, capsys)
    before = sorted(p.name for p in (ws / ho.DIR).iterdir())
    code, out = run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, result_for(capsule, **change)))
    assert code == 1 and [p["kind"] for p in out["problems"]] == [kind]
    assert sorted(p.name for p in (ws / ho.DIR).iterdir()) == before


def test_a_changed_capsule_is_refused(ws, capsys):
    """DEV-336 AC-1: also when its id was recomputed to match."""
    out, capsule = packed(ws, capsys)
    path = Path(out["capsule"])
    result = handed_back(ws, result_for(capsule))
    widened = {**capsule, "owned_files": ["**"]}
    for tampered in (widened, {**widened, "capsule_id": ho._id(widened)}):
        path.write_text(json.dumps(tampered), encoding="utf-8")
        code, back = run(ws, capsys, "capsule", "return", "DEV-001", result)
        assert code == 3 and "changed after it was packed" in back["error"]
        code, seen = run(ws, capsys, "capsule", "verify", "DEV-001")
        assert code == 1 and seen["problems"][0]["kind"] == "tampered"
    path.write_text("{", encoding="utf-8")
    assert run(ws, capsys, "capsule", "verify", "DEV-001")[0] == 1


def test_a_result_changed_after_acceptance_is_found(ws, capsys):
    """DEV-336 AC-1"""
    _, capsule = packed(ws, capsys)
    result = result_for(capsule)
    assert run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, result))[0] == 0
    saved = ws / ho.DIR / f"DEV-001-{capsule['capsule_id']}.return.json"
    saved.write_text(json.dumps({**result, "evidence": [{"ac": "AC-1", "proof": "invented"}]}), encoding="utf-8")
    code, seen = run(ws, capsys, "capsule", "verify", "DEV-001")
    assert code == 1 and "changed after it was accepted" in seen["problems"][0]["detail"]
    saved.unlink()
    assert run(ws, capsys, "capsule", "verify", "DEV-001")[0] == 1


def test_capsule_input_errors(ws, capsys):
    """DEV-336 AC-1"""
    assert run(ws, capsys, "capsule", "verify", "DEV-001")[0] == 3
    assert run(ws, capsys, "capsule", "pack", "DEV-001")[0] == 3  # no owned files
    assert run(ws, capsys, "capsule", "return", "DEV-001")[0] == 3
    _, capsule = packed(ws, capsys)
    for wrong in ("0" * 16, "../../../etc/passwd"):
        assert run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, result_for(capsule, capsule_id=wrong)))[0] == 3
    assert main(["-C", str(ws), "capsule", "return", "DEV-001"]) == 3
    assert "give the result file" in capsys.readouterr().err


def test_an_import_run_record_still_verifies(ws, capsys):
    """DEV-336 AC-1: `agtoosa import` keeps working beside the new commands."""
    out, capsule = packed(ws, capsys)
    assert main(["-C", str(ws), "import", "run", out["capsule"], str(handed_back(ws, result_for(capsule)))]) == 0
    record = json.loads((ws / ho.DIR / "DEV-001.accepted.json").read_text(encoding="utf-8"))
    assert set(record) == {"capsule_id", "story", "changed_files"}
    assert run(ws, capsys, "capsule", "verify", "DEV-001")[0] == 0


# ---- AC-2: scenarios ----

def corpus_file(ws, *checks):
    path = ws / "corpus.json"
    path.write_text(json.dumps({"version": 1, "scenarios": [
        {"id": "sample", "title": "S", "description": "d", "platforms": ["codex", "zed"], "checks": list(checks)}]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("names,expected", [
    (["skip"], 1), (["pass"], 0), (["pass", "skip"], 0), (["pass", "fail"], 1),
])
def test_scenario_verdict_parity(ws, capsys, names, expected):
    """DEV-355 AC-1"""
    checks = {"skip": {"id": "rules", "check": "rules-installed"},
              "pass": {"id": "alpha", "check": "file-contains", "path": "a.py", "markers": ["alpha"]},
              "fail": {"id": "missing", "check": "file-contains", "path": "absent.py"}}
    corpus = corpus_file(ws, *(checks[name] for name in names))
    for action in ("run", "verify"):
        args = ["scenario", action, "--corpus", str(corpus)]
        code, doc = run(ws, capsys, *args)
        assert code == expected
        assert doc["passed" if action == "run" else "ok"] is (expected == 0)
        assert main(["-C", str(ws), *args]) == expected
        success = "Scenarios passed" if action == "run" else "saved run still holds"
        assert (success in capsys.readouterr().out) == (expected == 0)
    path = ws / sr.REPORT
    report = json.loads(path.read_text(encoding="utf-8"))
    report["passed"] = not report["passed"]
    path.write_text(json.dumps(report), encoding="utf-8")
    assert run(ws, capsys, "scenario", "verify", "--corpus", corpus)[0] == 1


def test_shipped_corpus_passes_on_a_set_up_project(ws, capsys):
    """DEV-336 AC-2"""
    adapters.install(ws, ["claude-code", "codex", "cursor"], journal=False)
    code, report = run(ws, capsys, "scenario", "run")
    assert code == 0, report
    assert {s["id"] for s in sc.read_artifact(sc.CORPUS_PATH)["scenarios"]} == {r["scenario"] for r in report["results"]}
    assert {r["status"] for r in report["results"] if r.get("platform") == "windsurf"} == {"skipped"}
    assert json.loads((ws / sr.REPORT).read_text(encoding="utf-8")) == report
    assert run(ws, capsys, "scenario", "verify")[0] == 0


def test_one_failing_scenario_fails_the_run_and_verify_sees_a_changed_outcome(ws, capsys):
    """DEV-336 AC-2"""
    corpus = corpus_file(ws, {"id": "good", "check": "file-contains", "path": "a.py", "markers": ["def alpha"]},
                         {"id": "bad", "check": "file-contains", "path": "a.py", "markers": ["def omega"]})
    code, report = run(ws, capsys, "scenario", "run", "--corpus", corpus)
    assert code == 1 and {r["check"]: r["status"] for r in report["results"]} == {"good": "passed", "bad": "failed"}
    assert run(ws, capsys, "scenario", "verify", "--corpus", corpus)[0] == 1
    (ws / "a.py").write_text("def alpha(): pass\ndef omega(): pass\n", encoding="utf-8")
    code, seen = run(ws, capsys, "scenario", "verify", "--corpus", corpus)
    assert code == 1 and any("saved as failed, now passed" in p for p in seen["problems"])
    assert run(ws, capsys, "scenario", "run", "--corpus", corpus)[0] == 0
    assert run(ws, capsys, "scenario", "verify", "--corpus", corpus)[0] == 0
    code, seen = run(ws, capsys, "scenario", "verify")  # the shipped corpus was not the one that ran
    assert code == 1 and "the saved run used a different corpus" in seen["problems"]


def test_a_corpus_cannot_bring_a_command_or_leave_the_workspace(ws, capsys):
    """DEV-336 AC-2"""
    for check in ({"id": "x", "check": "touch pwned"}, {"id": "x", "check": "state-line", "command": "touch pwned"}):
        code, out = run(ws, capsys, "scenario", "run", "--corpus", corpus_file(ws, check))
        assert code == 3 and "scenario-corpus-v1.schema.json" in out["error"]
    outside = ws.parent / f"{ws.name}-outside.txt"
    outside.write_text("secret", encoding="utf-8")
    for path in (f"../{outside.name}", str(outside)):
        code, out = run(ws, capsys, "scenario", "run", "--corpus",
                        corpus_file(ws, {"id": "x", "check": "file-contains", "path": path, "markers": ["secret"]}))
        assert code == 1 and "outside the workspace" in out["results"][0]["detail"]
    assert not (ws / "pwned").exists()


def test_every_check_kind_in_the_schema_is_implemented():
    """DEV-336 AC-2"""
    schema = sc.contract_schema("scenario-corpus")
    kinds = schema["properties"]["scenarios"]["items"]["properties"]["checks"]["items"]["properties"]["check"]["enum"]
    assert set(kinds) == set(sr.CHECKS)


def test_scenario_failure_details(ws, capsys):
    """DEV-336 AC-2"""
    adapters.install(ws, ["codex"], journal=False)
    agents = ws / "AGENTS.md"
    agents.write_text(agents.read_text(encoding="utf-8").replace("agtoosa graph build", "agtoosa nothing"), encoding="utf-8")
    checks = [{"id": "rules", "check": "rules-installed"}, {"id": "skill", "check": "skill-says", "skill": "nope"},
              {"id": "gone", "check": "file-contains", "path": "nope.txt"}, {"id": "state", "check": "state-line", "markers": ["DEV-001"]}]
    _, report = run(ws, capsys, "scenario", "run", "--corpus", corpus_file(ws, *checks))
    assert [r["status"] for r in report["results"]] == ["failed", "skipped", "failed", "failed", "passed"]
    skipped_only = corpus_file(ws, {"id": "rules", "check": "rules-installed"})
    agents.unlink()
    assert run(ws, capsys, "scenario", "run", "--corpus", skipped_only)[0] == 1  # nothing was proven
    (ws / sr.REPORT).write_text("[]", encoding="utf-8")
    assert run(ws, capsys, "scenario", "verify")[0] == 3
    (ws / sr.REPORT).unlink()
    assert run(ws, capsys, "scenario", "verify")[0] == 3


# ---- AC-3: proof graph ----

def record_run(ws, command="exit(0)"):
    (ws / "report.txt").write_text("1 passed", encoding="utf-8")
    script = ws / "job.py"
    script.write_text(f"{command}\n", encoding="utf-8")
    return ev.run(ws, "DEV-001", "AC-1", f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"', cite=["report.txt"])


def test_strict_proof_separates_integrity_execution_and_coverage(ws, capsys):
    """DEV-355 AC-2"""
    args = ("proof", "verify", "DEV-001")
    record_run(ws, "exit(1)")
    code, out = run(ws, capsys, *args, "--strict")
    assert code == 1 and out["integrity_ok"] and not out["execution_ok"] and out["coverage_ok"]
    spec = next((ws / "docs/specs").glob("spec-DEV-001*"))
    spec.write_text(spec.read_text(encoding="utf-8").replace("works", "works\n- **AC-2**: more"), encoding="utf-8")
    record_run(ws)
    assert run(ws, capsys, *args)[0] == 0
    code, out = run(ws, capsys, *args, "--strict")
    assert code == 1 and out["execution_ok"] and not out["coverage_ok"]
    ev.run(ws, "DEV-001", "AC-2", "git --version")
    assert run(ws, capsys, *args, "--strict")[0] == 0
    (ws / "report.txt").unlink()
    code, out = run(ws, capsys, *args, "--strict")
    assert code == 1 and not out["integrity_ok"] and out["execution_ok"]


def test_proof_holds_until_a_cited_file_changes(ws, capsys):
    """DEV-336 AC-3"""
    assert run(ws, capsys, "proof", "verify", "DEV-001")[0] == 1  # nothing recorded
    record_run(ws)
    code, out = run(ws, capsys, "proof", "verify", "DEV-001")
    assert code == 0 and out["artifacts"] == 1 and out["unproven"] == []
    graph = json.loads((ws / out["graph"]).read_text(encoding="utf-8"))
    assert [n["type"] for n in graph["nodes"]] == ["story", "criterion", "command-run", "artifact"]
    assert [e["type"] for e in graph["edges"]] == ["has-criterion", "verified-by", "cites"]
    (ws / "report.txt").write_text("2 passed", encoding="utf-8")
    (ws / out["graph"]).write_text("{}", encoding="utf-8")  # the saved graph is never trusted
    code, out = run(ws, capsys, "proof", "verify", "DEV-001")
    assert code == 1 and [p["kind"] for p in out["problems"]] == ["hash-mismatch"]
    (ws / "report.txt").unlink()
    code, out = run(ws, capsys, "proof", "verify", "DEV-001")
    assert code == 1 and "is missing" in out["problems"][0]["detail"]


def test_proof_fails_on_a_changed_spec_a_failed_run_and_an_escaping_path(ws, capsys):
    """DEV-336 AC-3"""
    record_run(ws, "exit(4)")
    assert [p["kind"] for p in run(ws, capsys, "proof", "verify", "DEV-001")[1]["problems"]] == ["failed-run"]
    record_run(ws)
    spec = next((ws / "docs" / "specs").glob("spec-DEV-001*"))
    spec.write_text(spec.read_text(encoding="utf-8").replace("works", "works well\n- **AC-2**: more"), encoding="utf-8")
    code, out = run(ws, capsys, "proof", "verify", "DEV-001")
    assert code == 1 and [p["kind"] for p in out["problems"]] == ["spec-changed"] and out["unproven"] == ["AC-2"]
    outside = ws.parent / f"{ws.name}-secret.txt"
    outside.write_text("x", encoding="utf-8")
    ledger = ev.ledger_path(ws, "DEV-001")
    entry = json.loads(ledger.read_text(encoding="utf-8").splitlines()[-1])
    entry["files"] = {f"../{outside.name}": "a" * 64}
    ledger.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    run(ws, capsys, "proof", "verify", "DEV-001")
    graph = json.loads((ws / pg.DIR / "DEV-001.json").read_text(encoding="utf-8"))
    assert [n["actual_sha256"] for n in graph["nodes"] if n["type"] == "artifact"] == [None]
    assert run(ws, capsys, "proof", "verify", "DEV-999")[0] == 3


# ---- AC-4: drift provider ----

def test_git_inventory_sees_project_files_only(ws, capsys):
    """DEV-336 AC-4"""
    (ws / ".gitignore").write_text("build/\n", encoding="utf-8")
    (ws / "build").mkdir()
    (ws / "build" / "old.bin").write_text("1", encoding="utf-8")
    (ws / "gone.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(ws), "add", "."], check=True)
    assert main(["-C", str(ws), "baseline", "freeze"]) == 0
    code, report = run(ws, capsys, "drift", "assess", "--provider", "git-inventory")
    assert code == 0 and report["drift"] == {"added": [], "changed": [], "removed": []}
    (ws / "a.py").write_text("def alpha():\n    return 2\n", encoding="utf-8")
    (ws / "né w.py").write_text("y = 1\n", encoding="utf-8")
    (ws / "gone.py").unlink()
    (ws / "build" / "old.bin").unlink()
    (ws / "build" / "new.bin").write_text("2", encoding="utf-8")
    code, report = run(ws, capsys, "drift", "assess", "--provider", "git-inventory")
    assert report["drift"] == {"added": ["né w.py"], "changed": ["a.py"], "removed": ["gone.py"]}
    assert report["provider"] == "git-inventory" and report["rigor"] == "deep"
    assert json.loads((ws / dp.REPORT).read_text(encoding="utf-8")) == report
    assert run(ws, capsys, "contracts", "check", ws / dp.REPORT)[0] == 0
    assert set(bl.drift(ws)["added"]) == {"né w.py", "build/new.bin"}  # the default counts every file


def test_without_a_provider_nothing_changes(ws, capsys):
    """DEV-336 AC-4"""
    assert main(["-C", str(ws), "baseline", "freeze"]) == 0
    code, report = run(ws, capsys, "drift", "assess")
    assert code == 0 and set(report) == {"drift", "impact", "rigor", "reasons", "blocking"}
    assert not (ws / dp.REPORT).exists()


def test_git_inventory_needs_git_a_baseline_and_a_known_provider(tmp_path, capsys):
    """DEV-336 AC-4"""
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    argv = ["-C", str(tmp_path), "drift", "assess", "--provider", "git-inventory"]
    assert main(argv) == 3 and "no baseline" in capsys.readouterr().err
    bl.freeze(tmp_path)
    assert main(argv) == 3 and "needs a git repository" in capsys.readouterr().err
    with pytest.raises(bl.BaselineError, match="unknown drift provider"):
        dp.assess_with(tmp_path, "other")


# ---- AC-5: product truth ----

def claims_file(ws, *claims):
    path = ws / pt.CLAIMS
    path.write_text(json.dumps({"version": 1, "claims": [
        {"id": i, "text": "t", "kind": kind, "target": target, "sha256": "0" * 64} for i, kind, target in claims]}), encoding="utf-8")
    return path


def states(out):
    return {c["id"]: c["state"] for c in out["claims"]}


def test_a_claim_goes_stale_with_its_code_and_fails_when_the_symbol_is_gone(tmp_path, capsys):
    """DEV-336 AC-5"""
    ws = make_workspace(tmp_path, build_graph=True)
    claims_file(ws, ("one", "symbol", "a.py:beta"), ("two", "file", "a.py"), ("three", "symbol", "a.py:alpha"))
    code, out = run(ws, capsys, "product-truth", "check")
    assert code == 1 and set(states(out).values()) == {"stale"}
    for claim in ("one", "two", "three"):
        assert run(ws, capsys, "product-truth", "accept", claim)[0] == 0
    assert run(ws, capsys, "product-truth", "check")[0] == 0
    source = (ws / "a.py").read_text(encoding="utf-8")
    (ws / "a.py").write_text("# moved down\n\n" + source, encoding="utf-8")
    code, out = run(ws, capsys, "product-truth", "check")
    assert code == 1 and states(out) == {"one": "fresh", "two": "stale", "three": "fresh"}
    (ws / "a.py").write_text(source.replace("return 1", "return 2"), encoding="utf-8")
    assert states(run(ws, capsys, "product-truth", "check")[1])["one"] == "stale"
    (ws / "a.py").write_text("def alpha():\n    return beta()\n", encoding="utf-8")
    code, out = run(ws, capsys, "product-truth", "check")
    assert code == 1 and states(out)["one"] == "gone"
    code, out = run(ws, capsys, "product-truth", "accept", "one")
    assert code == 3 and "is gone" in out["error"]


def test_product_truth_input_errors(ws, capsys):
    """DEV-336 AC-5"""
    assert run(ws, capsys, "product-truth", "check")[0] == 3  # no claims file
    claims_file(ws, ("one", "symbol", "a.py:beta"))
    code, out = run(ws, capsys, "product-truth", "check")
    assert code == 3 and "graph build" in out["error"]
    claims_file(ws, ("one", "file", "a.py"), ("one", "file", "b.py"))
    assert "two claims" in run(ws, capsys, "product-truth", "check")[1]["error"]
    claims_file(ws, ("one", "file", "../outside.txt"))
    assert states(run(ws, capsys, "product-truth", "check")[1]) == {"one": "gone"}
    assert run(ws, capsys, "product-truth", "accept")[0] == 3


def test_line_endings_do_not_make_a_claim_stale(ws):
    """DEV-336 AC-5"""
    claim = {"kind": "file", "target": "a.py"}
    (ws / "a.py").write_bytes(b"x = 1\ny = 2\n")
    unix = pt.current_hash(ws, claim, [])
    (ws / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    assert pt.current_hash(ws, claim, []) == unix


def test_this_repository_keeps_its_own_claims_fresh(tmp_path):
    """DEV-336 AC-5. If this fails, read the claim and its code again, then run `agtoosa product-truth accept ID`."""
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine

    claims = pt.read_claims(repo_root)["claims"]
    for rel in {c["target"].rpartition(":")[0] for c in claims} | {pt.CLAIMS.as_posix()}:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes((repo_root / rel).read_bytes())
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(tmp_path, store, clean=True)
    report = pt.assess_claims(tmp_path, store.get_all_nodes())
    assert report["claims"] and {c["id"]: c["state"] for c in report["claims"] if c["state"] != "fresh"} == {}


# ---- AC-6: contracts ----

def test_nothing_is_written_when_a_document_breaks_its_contract(tmp_path, capsys, monkeypatch):
    """DEV-336 AC-6"""
    ws = make_workspace(tmp_path, build_graph=True)
    record_run(ws)
    bl.freeze(ws)
    claims = claims_file(ws, ("one", "symbol", "a.py:beta"))
    before_claims = claims.read_bytes()
    commands = {"capsule": (["capsule", "pack", "DEV-001", "--files", "a.py"], ho.DIR), "scenario-run": (["scenario", "run"], sr.REPORT),
                "proof-graph": (["proof", "verify", "DEV-001"], pg.DIR), "product-truth": (["product-truth", "accept", "one"], None)}
    for name, (argv, target) in commands.items():
        with monkeypatch.context() as patched:
            refuse(patched, name)
            code, out = run(ws, capsys, *argv)
        assert code == 3 and f"{name}-v1.schema.json" in out["error"], name
        assert target is None or not (ws / target).exists()
    with monkeypatch.context() as patched:
        refuse(patched, "drift-report")
        assert main(["-C", str(ws), "drift", "assess", "--provider", "git-inventory"]) == 3
    assert not (ws / dp.REPORT).exists() and claims.read_bytes() == before_claims
    _, capsule = packed(ws, capsys)
    with monkeypatch.context() as patched:
        refuse(patched, "capsule-accepted")
        assert run(ws, capsys, "capsule", "return", "DEV-001", handed_back(ws, result_for(capsule)))[0] == 3
    assert len(list((ws / ho.DIR).iterdir())) == 1


def test_every_written_file_passes_contracts_check(tmp_path, capsys):
    """DEV-336 AC-6"""
    ws = make_workspace(tmp_path, build_graph=True)
    record_run(ws)
    bl.freeze(ws)
    claims_file(ws, ("one", "file", "a.py"))
    _, capsule = packed(ws, capsys)
    for argv in (["capsule", "return", "DEV-001", handed_back(ws, result_for(capsule))], ["scenario", "run"], ["proof", "verify", "DEV-001"],
                 ["drift", "assess", "--provider", "git-inventory"], ["product-truth", "accept", "one"]):
        run(ws, capsys, *argv)
    code, report = run(ws, capsys, "contracts", "check")
    assert code == 0, report
    assert {r["contract"] for r in report["files"]} >= {"capsule", "capsule-return", "capsule-accepted", "scenario-run", "proof-graph",
                                                        "drift-report", "drift-baseline", "product-truth", "scenario-corpus"}
    logged = [json.loads(line) for line in (ws / command_log.LOG).read_text(encoding="utf-8").splitlines()]
    assert {"capsule pack", "capsule return", "scenario run", "proof verify", "drift assess", "product-truth accept"} <= {r["command"] for r in logged}


def test_text_output(tmp_path, capsys):
    """DEV-336 AC-6"""
    ws = make_workspace(tmp_path, build_graph=True)
    record_run(ws)
    claims_file(ws, ("one", "file", "a.py"))
    expected = [(["capsule", "pack", "DEV-001", "--files", "a.py"], "packed"), (["capsule", "verify", "DEV-001"], "Unchanged"),
                (["scenario", "run"], "report in"), (["scenario", "verify"], "still holds"), (["proof", "verify", "DEV-001"], "Every recorded hash"),
                (["product-truth", "check"], "stale"), (["product-truth", "accept", "one"], "accepted")]
    capsys.readouterr()
    for argv, words in expected:
        main(["-C", str(ws), *argv])
        assert words in capsys.readouterr().out, argv
    bad = result_for(ho.build(ws, "DEV-001", ["a.py"]), changed_files=["b.py"])
    assert main(["-C", str(ws), "capsule", "return", "DEV-001", str(handed_back(ws, copy.deepcopy(bad)))]) == 1
    assert "the result was not accepted" in capsys.readouterr().out
