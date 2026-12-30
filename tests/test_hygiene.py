import json
import subprocess
import urllib.error

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import compliance as cp
from agtoosa.workflow import deps as dp
from agtoosa.workflow import structure_rules as sr


# ---- deps (DEV-206) ----
def _reqs(tmp_path, text):
    (tmp_path / "requirements.txt").write_text(text, encoding="utf-8")


def fake(table):
    def fetch(eco, name, version):
        return table[name]
    return fetch


def test_parse_manifests_pins_and_ranges(tmp_path):
    _reqs(tmp_path, "requests==2.0.0\nflask>=2\n# c\n")
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"left-pad": "1.0.0", "x": "^2.0.0"}}), encoding="utf-8")
    deps, bad = dp.parse_manifests(tmp_path)
    got = {(d["name"], d["version"]) for d in deps}
    assert ("requests", "2.0.0") in got and ("flask", None) in got and ("left-pad", "1.0.0") in got and ("x", None) in got and not bad


def test_vulnerable_stale_and_unpinned(tmp_path):
    _reqs(tmp_path, "requests==2.0.0\nflask>=2\nfine==3.1.0\n")
    table = {"requests": {"latest": "4.0.0", "advisories": [{"id": "OSV-1", "summary": "bad"}]},
             "flask": {"latest": "3.0.0", "advisories": []}, "fine": {"latest": "3.2.0", "advisories": []}}
    res = dp.check(tmp_path, fetch=fake(table))
    rules = {(f.rule_id, f.level) for f in res["findings"]}
    assert ("AGT-DEPS-VULN", "error") in rules and ("AGT-DEPS-STALE", "warning") in rules and ("AGT-DEPS-UNPINNED", "warning") in rules
    assert not [f for f in res["findings"] if "fine" in f.message]


def test_unreachable_registry_is_unexamined_not_clean(tmp_path):
    _reqs(tmp_path, "requests==2.0.0\n")

    def boom(*a):
        raise urllib.error.URLError("no network")
    res = dp.check(tmp_path, fetch=boom)
    assert res["checked"] == 0 and res["unexamined"] and not res["findings"]


def test_offline_uses_cache_only(tmp_path):
    _reqs(tmp_path, "requests==2.0.0\n")
    dp.check(tmp_path, fetch=fake({"requests": {"latest": "2.0.0", "advisories": []}}))
    assert dp.check(tmp_path, offline=True)["checked"] == 1
    (tmp_path / ".agtoosa" / "deps-cache.json").unlink()
    assert dp.check(tmp_path, offline=True)["unexamined"][0]["reason"] == "offline and not in cache"


def test_policy_denied_host_is_unexamined(tmp_path):
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / ".agtoosa/policy.yml").write_text("version: 1\nnetwork:\n  allow_hosts: [example.com]\n", encoding="utf-8")
    _reqs(tmp_path, "requests==2.0.0\n")
    res = dp.check(tmp_path, fetch=fake({"requests": {"latest": "2.0.0", "advisories": []}}))
    assert "policy denies" in res["unexamined"][0]["reason"]


# ---- structure (DEV-207) ----
def _cfg(tmp_path, body):
    (tmp_path / ".agtoosa").mkdir(exist_ok=True)
    (tmp_path / ".agtoosa/structure.yml").write_text("version: 1\nrules:\n" + body, encoding="utf-8")


LONG = "def f(a, b, c):\n" + "    x = 1\n" * 12 + "    return x\n"


def test_levels_map_to_finding_levels(tmp_path):
    _cfg(tmp_path, "  max_function_lines:\n    level: error\n    limit: 5\n  max_params:\n    level: warn\n    limit: 2\n")
    (tmp_path / "a.py").write_text(LONG, encoding="utf-8")
    levels = {f.rule_id: f.level for f in sr.run(tmp_path)["findings"]}
    assert levels == {"AGT-STRUCT-FUNC": "error", "AGT-STRUCT-PARAMS": "warning"}


def test_off_rule_reports_nothing_and_forbidden_import(tmp_path):
    _cfg(tmp_path, "  max_function_lines:\n    level: off\n    limit: 1\n  forbidden_imports:\n    level: error\n    modules: [pickle]\n")
    (tmp_path / "a.py").write_text("import pickle\nfrom os import path\n" + LONG, encoding="utf-8")
    res = sr.run(tmp_path)
    assert [f.rule_id for f in res["findings"]] == ["AGT-STRUCT-IMPORT"]


def test_exclude_and_unparseable_file_is_unexamined(tmp_path):
    _cfg(tmp_path, "  max_file_lines:\n    level: error\n    limit: 1\n")
    (tmp_path / ".agtoosa/structure.yml").write_text((tmp_path / ".agtoosa/structure.yml").read_text(encoding="utf-8") + "exclude:\n  - skip/**\n", encoding="utf-8")
    (tmp_path / "skip").mkdir()
    (tmp_path / "skip/a.py").write_text("x=1\ny=2\n", encoding="utf-8")
    (tmp_path / "bad.py").write_text("def (:\n", encoding="utf-8")
    res = sr.run(tmp_path)
    assert not res["findings"] and res["unexamined"] == ["bad.py"]


def test_invalid_config_names_the_problem(tmp_path):
    _cfg(tmp_path, "  nope:\n    level: warn\n")
    with pytest.raises(sr.StructureError, match="unknown rule"):
        sr.load(tmp_path)


def test_structure_cli_exit_codes(tmp_path, capsys):
    _cfg(tmp_path, "  max_function_lines:\n    level: error\n    limit: 5\n")
    (tmp_path / "a.py").write_text(LONG, encoding="utf-8")
    assert main(["--workspace", str(tmp_path), "structure", "check"]) == 1
    _cfg(tmp_path, "  max_function_lines:\n    level: warn\n    limit: 5\n")
    assert main(["--workspace", str(tmp_path), "structure", "check"]) == 0
    assert main(["--workspace", str(tmp_path), "structure", "check", "--strict"]) == 1


def test_structure_init_does_not_overwrite(tmp_path):
    assert main(["--workspace", str(tmp_path), "structure", "init"]) == 0
    assert main(["--workspace", str(tmp_path), "structure", "init"]) != 0


# ---- compliance (DEV-208) ----
def _repo(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)


def test_secret_in_source_fails_build_stage_and_allow_marker(tmp_path):
    _repo(tmp_path)
    (tmp_path / "a.py").write_text('API = "AKIAABCDEFGHIJKLMNOP"\nOK = "AKIAABCDEFGHIJKLMNOQ"  # agtoosa: allow-secret\n', encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    rep = cp.run_stages(tmp_path, ["build"])
    assert rep["stages"]["build"]["status"] == "fail"
    assert [f.line for f in rep["result"].findings] == [1] and rep["result"].exit_code == 1


def test_skipped_stages_are_not_passes(tmp_path):
    _repo(tmp_path)
    rep = cp.run_stages(tmp_path)
    assert rep["stages"]["spec"]["status"] == "skipped" and rep["stages"]["ship"]["status"] == "skipped"
    assert rep["result"].exit_code == 2  # incomplete
    assert "not** checked" in cp.markdown(rep)


def test_ship_stage_uses_cached_advisories(tmp_path):
    _repo(tmp_path)
    _reqs(tmp_path, "requests==2.0.0\n")
    dp.check(tmp_path, fetch=fake({"requests": {"latest": "2.0.0", "advisories": [{"id": "OSV-9", "summary": "x"}]}}))
    rep = cp.run_stages(tmp_path, ["ship"])
    assert rep["stages"]["ship"]["status"] == "fail"


def test_invalid_policy_fails_review_stage(tmp_path):
    _repo(tmp_path)
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / ".agtoosa/policy.yml").write_text("version: 1\nbogus: 1\n", encoding="utf-8")
    assert cp.run_stages(tmp_path, ["review"])["stages"]["review"]["status"] == "fail"


def test_compliance_cli_json_and_file(tmp_path, capsys):
    _repo(tmp_path)
    out = tmp_path / "r.md"
    main(["--workspace", str(tmp_path), "compliance", "--stage", "review", "-o", str(out)])
    assert out.read_text(encoding="utf-8").startswith("# Compliance report")
    main(["--workspace", str(tmp_path), "compliance", "--stage", "review", "--format", "json"])
    assert json.loads(capsys.readouterr().out)["tool"] == "compliance"
