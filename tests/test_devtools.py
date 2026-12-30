import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import devtools as dt
from agtoosa.workflow import doctor as dr
from agtoosa.workflow import economics as ec

ROOT = Path(__file__).resolve().parent.parent


# ---- DEV-196 ----
def test_keep_awake_wraps_when_available_and_is_a_noop_otherwise():
    argv, tool = dt.keep_awake_argv(["make"], "Darwin", lambda n: "/usr/bin/" + n)
    assert argv == ["caffeinate", "-i", "make"] and tool == "caffeinate"
    argv, tool = dt.keep_awake_argv(["make"], "Linux", lambda n: "/x/" + n)
    assert argv[0] == "systemd-inhibit" and argv[-1] == "make"
    assert dt.keep_awake_argv(["make"], "Windows", lambda n: None) == (["make"], None)
    assert dt.keep_awake_argv(["make"], "Linux", lambda n: None)[1] is None
    with pytest.raises(dt.ToolError):
        dt.keep_awake_argv([])


# ---- DEV-186 ----
def test_isolated_home_hides_real_home_and_credentials(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    monkeypatch.setenv("HOME", str(real))
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_secret")
    code = "import os,sys;h=os.environ['HOME'];open(h+'/probe','w').write('x');print(h);print(os.environ.get('GITHUB_TOKEN'))"
    res = dt.run_isolated([sys.executable, "-c", code])
    home, tok = res["stdout"].split()
    assert res["exit_code"] == 0 and home != str(real) and tok == "None"
    assert not (real / "probe").exists() and not Path(home).exists()


# ---- DEV-193 ----
def test_stack_checks(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"a": "1"}, "packageManager": "pnpm@9"}), encoding="utf-8")
    (tmp_path / "package-lock.json").write_text("{}", encoding="utf-8")
    (tmp_path / "yarn.lock").write_text("", encoding="utf-8")
    (tmp_path / "NOTES.md").write_text("x", encoding="utf-8")
    (tmp_path / "README.md").write_text("x", encoding="utf-8")
    rules = {f.rule_id for f in dt.stack_findings(tmp_path)}
    assert {"AGT-STACK-MULTILOCK", "AGT-STACK-MANAGER", "AGT-NOTES-PLACEMENT"} <= rules
    (tmp_path / "package-lock.json").unlink()
    (tmp_path / "yarn.lock").unlink()
    assert "AGT-STACK-NOLOCK" in {f.rule_id for f in dt.stack_findings(tmp_path)}
    clean = tmp_path / "clean"
    clean.mkdir()
    assert dt.stack_findings(clean) == []


# ---- DEV-194 ----
def test_architecture_map_detects_drift_and_the_repo_map_is_current(tmp_path):
    pkg = tmp_path / "agtoosa" / "core"
    pkg.mkdir(parents=True)
    (pkg / "a.py").write_text('"""Does a."""\n', encoding="utf-8")
    assert [f.rule_id for f in dt.map_findings(tmp_path)] == ["AGT-MAP-MISSING"]
    (tmp_path / "docs").mkdir()
    (tmp_path / dt.MAP_FILE).write_text(dt.map_text(tmp_path), encoding="utf-8")
    assert dt.map_findings(tmp_path) == [] and "Does a." in (tmp_path / dt.MAP_FILE).read_text(encoding="utf-8")
    (pkg / "b.py").write_text("x = 1\n", encoding="utf-8")
    (pkg / "a.py").unlink()
    assert {f.rule_id for f in dt.map_findings(tmp_path)} == {"AGT-MAP-UNMAPPED", "AGT-MAP-STALE"}
    assert dt.map_findings(ROOT) == [], "run `agtoosa arch-map init --update` after adding or removing a module"


# ---- DEV-195 ----
def test_typecheck_hook_is_off_by_default_and_never_uses_a_shell(tmp_path):
    assert dt.typecheck(tmp_path, [])["status"] == "off"
    cfg = tmp_path / dt.TYPECHECK
    cfg.parent.mkdir()
    cfg.write_text(json.dumps({"enabled": True, "command": "jev --check"}), encoding="utf-8")
    with pytest.raises(dt.ToolError):
        dt.typecheck(tmp_path, [])
    cfg.write_text(json.dumps({"enabled": True, "command": ["jev", "--check"]}), encoding="utf-8")
    assert dt.typecheck(tmp_path, ["a.ts"], which=lambda n: None)["status"] == "missing"
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 1, "bad types", "")
    res = dt.typecheck(tmp_path, ["a.ts"], runner=runner, which=lambda n: "/bin/jev")
    assert res["status"] == "fail" and calls == [["jev", "--check", "a.ts"]]


# ---- DEV-191 ----
def test_addons_load_only_for_their_commands(tmp_path):
    assert dt.addons_to_load(tmp_path, "build") == {"load": [], "skipped": []}
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / dt.ADDONS).write_text(json.dumps({"addons": {"jira": {"when": ["sync"]}, "lint": {"when": ["*"]}, "figma": {"when": ["design"]}}}), encoding="utf-8")
    assert dt.addons_to_load(tmp_path, "sync") == {"load": ["jira", "lint"], "skipped": ["figma"]}
    (tmp_path / dt.ADDONS).write_text("[]", encoding="utf-8")
    with pytest.raises(dt.ToolError):
        dt.addons_to_load(tmp_path, "x")


# ---- DEV-192 ----
def test_parity_detects_a_drifted_adapter(tmp_path, monkeypatch):
    from agtoosa.workflow import adapters
    adapters.install(tmp_path, ["claude-code", "codex", "gemini-cli"], journal=False)
    assert dt.parity(tmp_path)["consistent"]
    f = tmp_path / "GEMINI.md"
    f.write_text(f.read_text(encoding="utf-8").replace("agtoosa", "other", 3), encoding="utf-8")
    res = dt.parity(tmp_path)
    assert not res["consistent"] and res["needs_update"] == ["GEMINI.md"]


# ---- DEV-189 ----
def _git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


def test_dropped_stories_are_found_unless_done(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "T")
    (tmp_path / "docs/specs").mkdir(parents=True)
    plan = tmp_path / "docs/Master-Plan.md"
    plan.write_text("| 1 | DEV-001 | a |\n| 2 | DEV-002 | b |\n| 3 | DEV-003 | c |\n", encoding="utf-8")
    (tmp_path / "docs/specs/spec-DEV-002-b.md").write_text("# DEV-002\n\n> **Status:** ✅ Done\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "plan")
    plan.write_text("| 1 | DEV-001 | a |\n", encoding="utf-8")
    assert dt.dropped_stories(tmp_path, "HEAD") == ["DEV-003"]
    with pytest.raises(dt.ToolError):
        dt.dropped_stories(tmp_path, "--evil")


# ---- DEV-187 ----
def test_state_versions_refused_when_newer_and_stamped_when_old(tmp_path):
    (tmp_path / "docs/plan").mkdir(parents=True)
    f = tmp_path / "docs/plan/plan.json"
    f.write_text(json.dumps({"stories": {}}), encoding="utf-8")
    assert dr.check_state(tmp_path)["status"] == "ok"
    assert any("stamped" in a for a in dr.migrate_state(tmp_path)) and json.loads(f.read_text(encoding="utf-8"))["version"] == 1
    f.write_text(json.dumps({"version": 9, "stories": {}}), encoding="utf-8")
    assert dr.check_state(tmp_path)["status"] == "fail"
    with pytest.raises(ValueError, match="refusing"):
        dr.migrate_state(tmp_path)
    assert json.loads(f.read_text(encoding="utf-8"))["version"] == 9


# ---- DEV-183 ----
def test_cost_is_reported_by_model(tmp_path):
    def turn(model, out):
        return json.dumps({"type": "assistant", "timestamp": "2026-01-01T10:00:00Z", "message": {"model": model, "content": [{"type": "text", "text": "x"}],
                                                                                              "usage": {"input_tokens": 1, "output_tokens": out}}})
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join([turn("opus", 100), turn("haiku", 10), turn("haiku", 10)]) + "\n", encoding="utf-8")
    res = ec.report(p)
    assert res["by_model"]["haiku"]["turns"] == 2 and res["by_model"]["opus"]["output"] == 100
    assert sum(m["cost"] for m in res["by_model"].values()) == pytest.approx(res["cost_total"], abs=0.2)


# ---- CLI ----
def test_cli_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["stack"]) == 0 and main(["typecheck"]) == 0 and main(["addons", "build"]) == 0 and main(["parity"]) == 0
    assert main(["sandbox", "--", sys.executable, "-c", "print(1)"]) == 0
    assert main(["keep-awake", "--", sys.executable, "-c", "pass"]) == 0
    (tmp_path / "agtoosa").mkdir()
    (tmp_path / "agtoosa/m.py").write_text('"""M."""\n', encoding="utf-8")
    assert main(["arch-map", "check"]) == 1 and main(["arch-map", "init"]) == 0 and main(["arch-map", "check"]) == 0
    assert main(["arch-map", "init"]) == 3 and main(["arch-map", "init", "--update"]) == 0
