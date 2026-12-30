"""DEV-335: published contract schemas, validation on write, `agtoosa contracts` and the scenario corpus."""

import copy
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from cli_capture import make_workspace

from agtoosa.cli.main import main
from agtoosa.core import context_compiler as cc
from agtoosa.core import schema_check as sc
from agtoosa.graph import export as ex
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import baseline as bl
from agtoosa.workflow import command_log
from agtoosa.workflow import context_evidence as ce
from agtoosa.workflow import doctor as dr
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import interchange as ix

HEX = "a" * 64
CITATION = {"path": "a.py", "start_line": 1, "end_line": None, "revision": "abc", "reason": "target", "freshness": "fresh", "score": None}
MANIFEST = {"title": "T", "status": "", "acceptance": ["works"], "tasks": [{"text": "do", "done": False}, {"text": "next", "done": False, "depends": ["1"]}],
            "notes": []}

# contract -> (a valid document, the path of a field to break, a wrong value)
SAMPLES = {
    "capsule": ({"version": 1, "capsule_id": "0" * 16, "story": "DEV-1", "title": "T", "spec_sha": "1" * 16,
                 "acceptance": [{"id": "AC-1", "text": "works"}], "tasks": [{"id": "1", "text": "do", "done": False}],
                 "owned_files": ["a.py"], "budget": {"max_files": 1, "max_minutes": 2}, "verify": ["agtoosa verify"]},
                ("budget", "max_files"), "many"),
    "capsule-return": ({"capsule_id": "0" * 16, "changed_files": ["a.py"], "evidence": [{"ac": "AC-1", "proof": "t"}],
                        "commands": [{"cmd": "pytest", "exit_code": 0}], "notes": "extra is fine"}, ("commands", 0, "exit_code"), True),
    "capsule-accepted": ({"capsule_id": "0" * 16, "story": "DEV-1", "changed_files": []}, ("story",), "nope"),
    "context-compilation": ({"target": "f", "included": [{"id": "f", "name": "f", "node_type": "function", "citation": CITATION}],
                             "excluded": [{"id": "g", "name": "g", "path": "b.py", "reason": "over budget"}]},
                            ("included", 0, "citation", "freshness"), "ripe"),
    "drift-baseline": ({"version": 1, "files": {"a.py": "b" * 20}}, ("files", "a.py"), "short"),
    "drift-report": ({"drift": {"added": [], "removed": [], "changed": ["a.py"]}, "impact": {"a.py": 2}, "rigor": "deep",
                      "reasons": ["x"], "blocking": False}, ("rigor",), "extreme"),
    "interchange-manifest": (MANIFEST, ("tasks", 0, "done"), "yes"),
    "interchange-proposal": ({"status": "pending", "framework": "kiro", "proposal": MANIFEST, "apply_with": "x"}, ("proposal", "title"), 3),
    "interchange-loss-report": ({"framework": "bmad", "lost": ["notes"], "unsupported_by_framework": ["notes"]}, ("framework",), "other"),
    "proof-graph": ({"version": 1, "story": "DEV-1", "provider": "local-hash",
                     "nodes": [{"id": "DEV-1", "type": "story"}, {"id": "a", "type": "artifact", "sha256": HEX, "actual_sha256": None}],
                     "edges": [{"from": "DEV-1", "to": "a", "type": "cites"}]}, ("nodes", 1, "sha256"), "zz"),
    "scenario-corpus": ({"version": 1, "scenarios": [{"id": "s", "title": "S", "description": "d",
                                                     "checks": [{"id": "c", "check": "state-line"}]}]},
                        ("scenarios", 0, "checks", 0, "check"), "rm -rf /"),
    "scenario-run": ({"version": 1, "agtoosa_version": "0", "corpus_sha256": HEX, "run_at": "now", "passed": True,
                      "results": [{"scenario": "s", "check": "c", "status": "passed", "detail": ""}]}, ("results", 0, "status"), "maybe"),
    "product-truth": ({"version": 1, "claims": [{"id": "c", "text": "t", "kind": "file", "target": "a.py", "sha256": HEX}]},
                      ("claims", 0, "kind"), "rumour"),
}


def _broken(doc, path, value):
    doc = copy.deepcopy(doc)
    at = doc
    for step in path[:-1]:
        at = at[step]
    at[path[-1]] = value
    return doc


# ---- AC-1: the schemas and the package ----

def test_every_contract_has_a_sample():
    """DEV-335 AC-1"""
    assert sc.contract_names() == sorted(SAMPLES)


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_valid_sample_passes_and_broken_one_names_schema_and_field(name):
    """DEV-335 AC-1"""
    doc, path, wrong = SAMPLES[name]
    sc.require_contract(name, doc)
    assert sc.guess_contract(doc) == name
    with pytest.raises(sc.SchemaError) as err:
        sc.require_contract(name, _broken(doc, path, wrong))
    last = [p for p in path if isinstance(p, str)][-1]
    assert str(err.value).startswith(f"contracts/{name}-v1.schema.json: $.") and last in str(err.value)
    assert repr(wrong) not in str(err.value)
    first = next(k for k in sc.contract_schema(name)["required"])
    with pytest.raises(sc.SchemaError, match=f"missing '{first}'"):
        sc.require_contract(name, {k: v for k, v in doc.items() if k != first})


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_schemas_use_only_supported_keywords(name):
    """DEV-335 AC-1: an unsupported keyword would be ignored without a word."""
    schema = sc.contract_schema(name)
    assert schema["$id"].endswith(f"{name}-v1.schema.json")
    for node in sc.schema_nodes(schema):
        assert set(node) <= sc.KEYWORDS | sc.ANNOTATIONS


def test_package_configuration_names_every_data_file():
    """DEV-335 AC-1"""
    config = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = config["tool"]["setuptools"]["package-data"]["agtoosa"]
    package = repo_root / "agtoosa"
    data = [p.relative_to(package).as_posix() for folder in ("contracts", "scenarios") for p in (package / "core" / folder).iterdir()]
    assert len(data) == len(SAMPLES) + 1
    assert [f for f in data if not any(fnmatch.fnmatch(f, pat) for pat in patterns)] == []
    frozen = (repo_root / "scripts" / "agtoosa.spec").read_text(encoding="utf-8")
    assert "agtoosa/core/contracts" in frozen and "agtoosa/core/scenarios" in frozen


def test_built_wheel_contains_every_schema(tmp_path):
    """DEV-335 AC-1. CI also runs `agtoosa contracts check` from the installed package in the container image."""
    setuptools = pytest.importorskip("setuptools", minversion="70.1")
    if "dist-packages" in str(setuptools.__file__):
        pytest.skip("Debian's patched setuptools cannot build a wheel here")

    source = tmp_path / "source"
    source.mkdir()
    for name in ("pyproject.toml", "README.md", "MANIFEST.in"):
        shutil.copy(repo_root / name, source / name)
    shutil.copytree(repo_root / "agtoosa", source / "agtoosa", ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run([sys.executable, "-c", "import sys; from setuptools import build_meta; build_meta.build_wheel(sys.argv[1])",
                    str(tmp_path)], cwd=source, check=True, capture_output=True, timeout=300)
    with zipfile.ZipFile(next(tmp_path.glob("*.whl"))) as archive:
        names = set(archive.namelist())
    assert {f"agtoosa/core/contracts/{n}-v1.schema.json" for n in SAMPLES} <= names
    assert "agtoosa/core/scenarios/corpus-v1.json" in names


# ---- the checker ----

@pytest.mark.parametrize("value, schema, message", [
    (True, {"const": 1}, "expected 1"),
    (True, {"type": "integer"}, "expected integer"),
    (0, {"minimum": 1}, "below minimum 1"),
    ("", {"minLength": 1}, "shorter than 1"),
    ("x", {"pattern": "^y"}, "does not match"),
    ([], {"minItems": 1}, "at least 1 item"),
    ({"b": 1}, {"properties": {}, "additionalProperties": False}, "unexpected 'b'"),
    ({"b": 1}, {"additionalProperties": {"type": "string"}}, "expected string"),
    ({"a": 1}, {"$ref": "#/$defs/n", "$defs": {"n": {"required": ["z"]}}}, "missing 'z'"),
])
def test_checker_keywords(value, schema, message):
    """DEV-335 AC-3"""
    with pytest.raises(sc.SchemaError, match=message):
        sc.verify_value(value, schema, "$")


def test_an_unexpected_key_is_printed_safely():
    """DEV-335 AC-3"""
    key = "ghp_" + "a" * 36 + "\x1b[31m\n"
    with pytest.raises(sc.SchemaError) as err:
        sc.verify_value({key: 1}, {"additionalProperties": False}, "$")
    assert "ghp_a" not in str(err.value) and "\x1b" not in str(err.value) and "\n" not in str(err.value)


# ---- AC-2: validate before writing ----

@pytest.fixture
def ws(tmp_path):
    return make_workspace(tmp_path)


def _refuse(monkeypatch, name):
    """Make one contract impossible to satisfy, as if the writer had produced a wrong document."""
    real = sc.contract_schema

    def schema(asked):
        return {**real(asked), "required": ["never_there"]} if asked == name else real(asked)

    monkeypatch.setattr(sc, "contract_schema", schema)


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".git/" not in p.as_posix() and "graph.db" not in p.name and p.name != "refresh.log"}


WRITERS = {
    "capsule": ["handoff", "DEV-001", "--files", "a.py"],
    "drift-baseline": ["baseline", "freeze"],
    "interchange-manifest": ["interchange", "export", "kiro", "DEV-001", "-o", "out"],
    "interchange-loss-report": ["interchange", "export", "kiro", "DEV-001", "-o", "out"],
    "interchange-proposal": ["interchange", "import", "bmad", "stories"],
    "context-compilation": ["context", "compile", "DEV-001", "-o", "pack.md"],
}


@pytest.mark.parametrize("name", sorted(WRITERS))
def test_a_mismatch_writes_nothing_and_names_the_field(name, tmp_path, monkeypatch, capsys):
    """DEV-335 AC-2"""
    ws = make_workspace(tmp_path, build_graph=name == "context-compilation")
    (ws / "stories").mkdir()
    (ws / "stories" / "s.md").write_text("# Story: Sample\n\n## Acceptance Criteria\n\n1. works\n", encoding="utf-8")
    monkeypatch.chdir(ws)
    argv = ["-C", str(ws), *WRITERS[name]]
    before = _files(ws)
    with monkeypatch.context() as patched:
        _refuse(patched, name)
        capsys.readouterr()
        assert main(argv) != 0
    captured = capsys.readouterr()
    assert f"contracts/{name}-v1.schema.json: $: missing 'never_there'" in captured.out + captured.err
    assert _files(ws) == before
    assert main(argv) == 0  # the same command writes once the document is right
    assert _files(ws) != before


def test_drift_report_and_accepted_result_are_checked(ws, monkeypatch):
    """DEV-335 AC-2"""
    bl.freeze(ws)
    capsule = ho.build(ws, "DEV-001", ["a.py"])
    result = {"capsule_id": capsule["capsule_id"], "changed_files": ["a.py"], "evidence": [{"ac": "AC-1", "proof": "t"}],
              "commands": [{"cmd": c, "exit_code": 0} for c in capsule["verify"]]}
    sc.require_contract("capsule-return", result)
    with monkeypatch.context() as patched:
        _refuse(patched, "drift-report")
        with pytest.raises(sc.SchemaError, match="contracts/drift-report-v1"):
            bl.assess(ws)
    with monkeypatch.context() as patched:
        _refuse(patched, "capsule-accepted")
        with pytest.raises(sc.SchemaError, match="contracts/capsule-accepted-v1"):
            ho.accept(ws, capsule, result)
    assert not (ws / ho.DIR).exists()
    assert ho.accept(ws, capsule, result).is_file()
    sc.require_contract("drift-report", bl.assess(ws, lambda f: ["x"]))


def test_context_records_match_for_stories_and_symbols(tmp_path):
    """DEV-335 AC-2"""
    ws = make_workspace(tmp_path, build_graph=True)
    store = GraphStore(ws / ".agtoosa" / "graph.db")
    for target in ("DEV-001", "beta"):
        report = ce.explain(store, ws, target)
        assert report["included"] and sc.guess_contract(json.loads(json.dumps(report))) == "context-compilation"
    assert cc.ContextCompiler(store, ws).compile_context("no-such-thing") is None


# ---- AC-3: agtoosa contracts check ----

def _check(ws, capsys, *argv):
    capsys.readouterr()
    code = main(["-C", str(ws), "contracts", "check", *map(str, argv), "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_check_reports_valid_invalid_and_unknown_files(ws, capsys):
    """DEV-335 AC-3"""
    target = ws / "x.json"
    for name, (doc, path, wrong) in SAMPLES.items():
        target.write_text(json.dumps(doc), encoding="utf-8")
        code, report = _check(ws, capsys, target)
        assert (code, report["ok"], report["files"][0]["contract"]) == (0, True, name)
        target.write_text(json.dumps(_broken(doc, path, wrong)), encoding="utf-8")
        code, report = _check(ws, capsys, target)
        assert code == 1 and f"{name}-v1.schema.json" in report["files"][0]["error"]
    for text, why in (('{"hello": 1}', "not a format"), ("[]", "not a format"), ("{", "not valid JSON"), ('{"version": 1}', "not a format")):
        target.write_text(text, encoding="utf-8")
        code, report = _check(ws, capsys, target)
        assert code == 3 and why in report["files"][0]["error"]
    target.write_bytes(b'"\xff"')
    assert _check(ws, capsys, target)[0] == 3
    assert _check(ws, capsys, ws / "missing.json")[0] == 3
    assert _check(ws, capsys, target.name, "--contract", "nope")[0] == 3


def test_contract_can_be_named(ws, capsys):
    """DEV-335 AC-3"""
    (ws / "x.json").write_text('{"version": 1}', encoding="utf-8")
    code, report = _check(ws, capsys, "x.json", "--contract", "drift-baseline")
    assert code == 1 and "missing 'files'" in report["files"][0]["error"]


def test_deep_and_large_files_are_refused_before_parsing(ws, capsys, monkeypatch):
    """DEV-335 AC-3"""
    target = ws / "x.json"
    target.write_text("[" * 64 + "]" * 64, encoding="utf-8")
    assert "not a format" in _check(ws, capsys, target)[1]["files"][0]["error"]
    for text in ("[" * 65 + "]" * 65, "[" * 200_000, '{"a":' * 65 + "1" + "}" * 65):
        target.write_text(text, encoding="utf-8")
        code, report = _check(ws, capsys, target)
        assert code == 3 and "deeper than 64" in report["files"][0]["error"]
    assert sc.nesting_depth(json.dumps({"a": "[[[[\"[[\\"})) == 1  # brackets inside a string do not count
    target.write_bytes(b'"' + b"x" * (sc.MAX_BYTES - 2) + b'"')
    assert "not a format" in _check(ws, capsys, target)[1]["files"][0]["error"]
    target.write_bytes(b'"' + b"x" * (sc.MAX_BYTES - 1) + b'"')
    code, report = _check(ws, capsys, target)
    assert code == 3 and "larger than 5 MB" in report["files"][0]["error"]


def test_check_without_a_file_covers_what_agtoosa_wrote(ws, capsys, monkeypatch):
    """DEV-335 AC-3"""
    monkeypatch.chdir(ws)
    for argv in (["handoff", "DEV-001", "--files", "a.py"], ["baseline", "freeze"], ["graph", "build"], ["graph", "export", "--bundle"]):
        assert main(["-C", str(ws), *argv]) == 0
    code, report = _check(ws, capsys)
    assert code == 0
    assert sorted(r["contract"] for r in report["files"]) == ["capsule", "drift-baseline", "graph", "scenario-corpus"]
    (ws / bl.BASELINE).write_text('{"version": 1, "files": {"a.py": 3}}', encoding="utf-8")
    assert _check(ws, capsys)[0] == 1
    monkeypatch.setattr(sc, "MAX_BYTES", 100)
    assert "graph" not in {r["contract"] for r in _check(ws, capsys)[1]["files"]}


def test_proof_artifacts_are_discovered_and_checked_once(ws, capsys):
    """DEV-355 AC-5"""
    assert _check(ws, capsys)[0] == 0
    for rel, name in [(".agtoosa/scenarios/run.json", "scenario-run"),
                      (".agtoosa/drift-report.json", "drift-report"),
                      (".agtoosa/proof/DEV-1.json", "proof-graph"),
                      (".agtoosa/proof/DEV-2.json", "proof-graph"),
                      ("docs/product-truth.json", "product-truth")]:
        path = ws / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        doc, field, bad = SAMPLES[name]
        path.write_text(json.dumps(_broken(doc, field, bad)), encoding="utf-8")
        assert _check(ws, capsys)[0] == _check(ws, capsys, path)[0] == 1
        path.write_text(json.dumps(doc), encoding="utf-8")
        code, report = _check(ws, capsys)
        assert code == 0 and [row["file"] for row in report["files"]].count(str(path)) == 1


def test_list_and_plain_output(ws, capsys):
    """DEV-335 AC-3"""
    assert main(["-C", str(ws), "contracts", "list"]) == 0
    assert "capsule: " in capsys.readouterr().out
    assert main(["-C", str(ws), "contracts", "list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)["contracts"]
    assert [r["contract"] for r in rows] == sorted(SAMPLES) and all(Path(r["schema"]).is_file() for r in rows)
    assert main(["-C", str(ws), "contracts", "check"]) == 0
    assert "matches scenario-corpus" in capsys.readouterr().out


def test_runs_are_logged_without_content_and_failures_show_in_doctor(ws, capsys):
    """DEV-335 AC-3"""
    assert main(["-C", str(ws), "contracts", "check"]) == 0
    assert not (ws / command_log.LOG).exists()  # not an Agtoosa folder yet
    (ws / ".agtoosa").mkdir()
    (ws / "secret-name.json").write_text("{", encoding="utf-8")
    main(["-C", str(ws), "contracts", "check", str(ws / "secret-name.json")])
    log = (ws / command_log.LOG).read_text(encoding="utf-8")
    row = json.loads(log)
    assert set(row) == {"at", "command", "story", "status", "duration_ms", "engine", "inputs"} and row["status"] == "error"
    assert "secret-name" not in log
    assert dr.check_commands(ws)["status"] == "info" and "contracts check" in dr.check_commands(ws)["message"]
    main(["-C", str(ws), "contracts", "check"])
    assert dr.check_commands(ws)["status"] == "ok"
    (ws / command_log.LOG).write_text("not json\n[]\n" * 300, encoding="utf-8")
    command_log.note_run(ws, "x", 0.0, 0)
    assert dr.check_commands(ws)["status"] == "ok"


# ---- AC-4: the corpus ----

def test_corpus_passes_its_schema_and_ports_both_proofs():
    """DEV-335 AC-4"""
    corpus = sc.read_artifact(sc.CORPUS_PATH)
    sc.require_contract("scenario-corpus", corpus)
    by_id = {s["id"]: s for s in corpus["scenarios"]}
    assert set(by_id) == {"lifecycle-compass-proof", "progress-continuation-proof"}
    for scenario in by_id.values():
        assert len(scenario["platforms"]) == 6
        assert not re.search(r"\.sh\b|agtoosa-(?:status|next)", json.dumps(scenario))  # no legacy command names


# ---- AC-5: the graph export ----

def test_graph_export_uses_the_shared_checker(monkeypatch):
    """DEV-335 AC-5: same results and messages as before."""
    doc = {"schema_version": 1, "agtoosa_version": "0", "generated_at": "T",
           "nodes": [{"id": "a", "name": "a", "node_type": "function", "path": None}], "edges": []}
    ex.validate_graph_document(doc)
    with pytest.raises(ex.BundleSchemaError, match=re.escape("graph.json.nodes[0].id: expected string")):
        ex.validate_graph_document({**doc, "nodes": [{"id": 1, "name": "a", "node_type": "f"}]})
    with pytest.raises(ex.BundleSchemaError, match="graph.json.schema_version: below minimum 1"):
        ex.validate_graph_document({**doc, "schema_version": 0})
    calls = []
    monkeypatch.setattr(sc, "verify_value", lambda *a, **k: calls.append(a[2]))
    ex.validate_graph_document(doc)
    assert calls == ["graph.json"]
