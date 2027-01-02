"""One-command onboarding for a new repo (0.0.3)."""

import json
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import doctor, intake
from agtoosa.workflow import onboard as ob


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def test_onboard_paths_resolve_in_workspace_with_spaces(tmp_path, capsys):
    # DEV-351 AC-1
    from agtoosa.graph.store import GraphStore

    root = tmp_path / "my project"
    rel = "service code/src/main.py"
    source = root / rel
    source.parent.mkdir(parents=True)
    source.write_text("def start(): return 1\n", encoding="utf-8")
    assert main(["-C", str(root), "onboard", "--json", "--name", "Demo", "--goal", "Run"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["graph"]["db"] == ".agtoosa/graph.db"
    assert report["agents"]["claude_hook"]
    assert ".claude/settings.json" in report["agents"]["installed_files"]
    for path in report["init"]["created"] + report["agents"]["installed_files"]:
        assert "\\" not in path and not Path(path).is_absolute() and (root / path).is_file()
    store = GraphStore(root / report["graph"]["db"])
    assert rel in store.get_fingerprints()
    assert store.get_node("file:" + rel)["path"] == rel


def test_onboard_sets_up_a_new_repo_in_one_command(tmp_path, capsys):
    (tmp_path / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("fastapi\n", encoding="utf-8")

    rc = main(["-C", str(tmp_path), "onboard", "--json", "--name", "Demo", "--goal", "Ship a demo"])

    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["mode"] == "brownfield"
    assert report["init"]["created"] == [
        "docs/context/product.md",
        "docs/context/tech-stack.md",
        "docs/context/workflow.md",
        "docs/Master-Plan.md",
    ]
    assert "docs/specs" not in report["init"]["created"]  # directory exists on disk
    assert (tmp_path / "docs/specs").is_dir()
    assert "AGENTS.md" in report["agents"]["installed_files"]
    assert "CLAUDE.md" in report["agents"]["installed_files"]
    assert report["agents"]["workflow_files"]
    assert report["agents"]["slash_commands"]
    assert report["mcp"] == {"file": ".mcp.json", "status": "created"}
    assert report["graph"]["built"] is True
    assert report["graph"]["files_indexed"] >= 1
    assert report["graph"]["nodes"] >= 1
    assert (tmp_path / ".agtoosa" / "graph.db").is_file()

    mcp = json.loads((tmp_path / ".mcp.json").read_text(encoding="utf-8"))
    assert mcp == {"mcpServers": {"agtoosa": {"command": "agtoosa", "args": ["mcp"]}}}
    assert "Ship a demo" in (tmp_path / "docs/context/product.md").read_text(encoding="utf-8")


def test_onboard_is_idempotent_and_preserves_user_edits(tmp_path, capsys):
    (tmp_path / "AGENTS.md").write_text("# My repo\n\nKeep this line.\n", encoding="utf-8")
    (tmp_path / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"other": {"command": "other"}}}), encoding="utf-8"
    )
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--json"]) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["mcp"]["status"] == "updated"
    mcp = json.loads((tmp_path / ".mcp.json").read_text(encoding="utf-8"))
    assert mcp["mcpServers"]["other"] == {"command": "other"}
    assert mcp["mcpServers"]["agtoosa"] == {"command": "agtoosa", "args": ["mcp"]}
    agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Keep this line." in agents and "AGTOOSA_AGENT_RULES_START" in agents
    product = tmp_path / "docs/context/product.md"
    product.write_text("# Product: Edited\n\nMy own goal.\n", encoding="utf-8")

    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--json"]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["init"]["created"] == []
    assert "docs/context/product.md" in second["init"]["kept"]
    assert second["mcp"]["status"] == "kept"
    assert product.read_text(encoding="utf-8") == "# Product: Edited\n\nMy own goal.\n"


def test_onboard_installs_git_hooks_and_skips_mcp_when_asked(tmp_path, capsys):
    _git(tmp_path, "init", "-q")
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")

    rc = main(["-C", str(tmp_path), "onboard", "--git-hooks", "--no-mcp", "--json"])

    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["mcp"]["status"] == "skipped"
    assert not (tmp_path / ".mcp.json").exists()
    assert report["agents"]["git_hooks"]["pre-commit"] is True
    assert (tmp_path / ".git/hooks/pre-commit").is_file()


def test_onboard_opencode_target_writes_slash_commands(tmp_path, capsys):
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")

    assert main(["-C", str(tmp_path), "onboard", "-t", "opencode", "--no-graph", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)

    assert report["agents"]["installed_files"] == ["AGENTS.md"]
    assert (tmp_path / ".opencode/commands/ag.md").is_file()
    assert (tmp_path / ".opencode/skills/ag/SKILL.md").is_file()
    assert report["graph"] == {"built": False}
    assert not (tmp_path / ".agtoosa/graph.db").exists()


def test_mcp_config_refuses_to_clobber_invalid_or_unrelated_json(tmp_path):
    (tmp_path / ".mcp.json").write_text("{not json", encoding="utf-8")
    assert ob.write_mcp_config(tmp_path) == "skipped"
    assert (tmp_path / ".mcp.json").read_text(encoding="utf-8") == "{not json"

    (tmp_path / ".mcp.json").write_text(json.dumps({"mcpServers": []}), encoding="utf-8")
    assert ob.write_mcp_config(tmp_path) == "skipped"
    assert json.loads((tmp_path / ".mcp.json").read_text(encoding="utf-8")) == {"mcpServers": []}


def test_onboard_human_output_names_next_steps(tmp_path, capsys):
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks"]) == 0
    out = capsys.readouterr().out
    assert "AgToosa onboarding" in out
    assert "agtoosa graph view --serve --open" in out
    assert "agtoosa status readiness" in out


def test_onboard_report_names_placeholders_and_blocking_hooks(tmp_path, capsys):
    # DEV-299 AC-1 AC-2
    _git(tmp_path, "init", "-q")

    assert main(["-C", str(tmp_path), "onboard", "--no-graph", "--git-hooks"]) == 0

    out = capsys.readouterr().out
    for name in ("product.md", "tech-stack.md", "workflow.md"):
        assert f"- docs/context/{name} (" in out
    assert "- docs/Master-Plan.md (" in out
    assert "pre-commit can block a commit and pre-push can block a push" in out
    assert "every worktree" in out
    assert "agtoosa guard --uninstall-hooks" in out


def test_onboard_report_omits_filled_files_and_hooks_it_did_not_install(tmp_path, capsys):
    # DEV-299 AC-1 AC-2
    _git(tmp_path, "init", "-q")
    own_hook = tmp_path / ".git" / "hooks" / "pre-commit"
    own_hook.parent.mkdir(parents=True, exist_ok=True)
    own_hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    product = tmp_path / "docs/context/product.md"
    product.parent.mkdir(parents=True)
    product.write_text("# Product\n\nFilled in.\n", encoding="utf-8")

    assert main(["-C", str(tmp_path), "onboard", "--no-graph"]) == 0

    out = capsys.readouterr().out
    assert "- docs/context/product.md (" not in out
    assert "pre-commit can block" not in out
    assert "pre-push can block a push" in out


def test_readiness_fix_hints_name_onboard(tmp_path):
    # DEV-299 AC-3
    fixes = {g["gate"]: g["fix"] for g in intake.readiness(tmp_path)["gates"]}
    for gate in ("context:product.md", "context:tech-stack.md", "context:workflow.md", "specs-dir", "guardrails"):
        assert fixes[gate] == "agtoosa onboard"


def test_readme_section_two_says_what_onboarding_changes():
    # DEV-299 AC-4
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    section = readme.split("## 🧭 2.", 1)[1].split("## 🔄 3.", 1)[0]
    for phrase in ("AGENTS.md", "git hooks that can block a commit or push", "[TODO]"):
        assert phrase in section


def test_onboard_offers_detected_dispatch_presets_and_writes_only_after_accept(tmp_path, capsys, monkeypatch):
    # DEV-289 AC-4
    monkeypatch.setattr("shutil.which", lambda name: f"/fake/bin/{name}" if name in ("claude", "codex") else None)
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    base = ["-C", str(tmp_path), "onboard", "--no-graph", "--no-git-hooks", "--no-mcp", "--json"]
    assert main(base) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["dispatch"]["status"] == "offered" and report["dispatch"]["written"] is False
    offers = {o["tool"]: o for o in report["dispatch"]["offers"]}
    assert {"claude-code", "codex"} <= set(offers)
    assert offers["claude-code"]["argv"] == ["claude", "-p"]
    assert ob.unsafe_flags(offers["claude-code"]["argv"]) == []
    assert not (tmp_path / ".agtoosa" / "dispatch.json").exists()

    assert main(base + ["--dispatch-preset", "claude-code"]) == 0
    accepted = json.loads(capsys.readouterr().out)
    assert accepted["dispatch"]["written"] is True and accepted["dispatch"]["status"] == "created"
    config = json.loads((tmp_path / ".agtoosa" / "dispatch.json").read_text(encoding="utf-8"))
    assert config["default"] == "claude-code"
    assert config["adapters"]["claude-code"]["argv"] == ["claude", "-p"]
    for argv in (a["argv"] for a in config["adapters"].values()):
        assert ob.unsafe_flags(argv) == []
    assert main(base + ["--dispatch-preset", "claude-code"]) == 0
    kept = json.loads(capsys.readouterr().out)
    assert kept["dispatch"]["status"] == "kept" and kept["dispatch"]["written"] is False


def test_dispatch_preset_refuses_flags_that_turn_permission_checks_off(monkeypatch):
    # DEV-289 AC-4
    for spec in ob.DISPATCH_PRESETS.values():
        assert ob.unsafe_flags(spec["argv"]) == []
    assert ob.unsafe_flags(["claude", "--dangerously-skip-permissions"])
    assert ob.unsafe_flags(["codex", "--full-auto"])
    assert ob.unsafe_flags(["gemini", "--yolo"])
    monkeypatch.setattr(ob, "DISPATCH_PRESETS", {**ob.DISPATCH_PRESETS,
                                                 "bad": {"label": "Bad", "binaries": ["bad"], "argv": ["bad", "--yolo"]}})
    with pytest.raises(ob.DispatchPresetError, match="unsafe"):
        ob.dispatch_preset(Path("/tmp"), "bad")


def test_doctor_reports_detected_dispatch_tools_and_unsafe_config(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: "/fake/bin/gemini" if name == "gemini" else None)
    found = doctor.check_dispatch(tmp_path)
    assert found["status"] == "info" and "gemini-cli" in found["message"]
    assert "--dispatch-preset gemini-cli" in found["fix"]
    path = tmp_path / ".agtoosa" / "dispatch.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"default": "gemini-cli", "adapters": {"gemini-cli": {"argv": ["gemini"]}}}), encoding="utf-8")
    assert doctor.check_dispatch(tmp_path)["status"] == "ok"
    path.write_text(json.dumps({"default": "gemini-cli", "adapters": {"gemini-cli": {"argv": ["gemini", "--yolo"]}}}),
                    encoding="utf-8")
    unsafe = doctor.check_dispatch(tmp_path)
    assert unsafe["status"] == "fail" and "--yolo" in unsafe["message"]


def test_setup_enables_auto_once_and_reading_a_folder_writes_nothing(tmp_path):
    # DEV-410 AC-1
    from agtoosa.workflow import autopilot as ap

    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    assert ap.mode(tmp_path) is None and ap.project_kind(tmp_path) == "existing"
    ap.missing_foundations(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["app.py"]
    first = ob.onboard(tmp_path, build_graph=False, with_git_hooks=False, prompt=False)
    assert first["autopilot"]["mode"] == "auto" and first["autopilot"]["changed"]
    again = ob.onboard(tmp_path, build_graph=False, with_git_hooks=False, prompt=False)
    assert not again["autopilot"]["changed"] and not again["changes"]["new"]


def test_modes_switch_without_touching_user_files(tmp_path):
    # DEV-410 AC-2
    from agtoosa.workflow import autopilot as ap

    (tmp_path / "AGENTS.md").write_text("# Mine\n\nKeep tabs.\n", encoding="utf-8")
    ap.set_mode(tmp_path)
    for wanted in ("guided", "manual", "off", "auto"):
        assert ap.set_mode(tmp_path, wanted)["mode"] == wanted
        assert ap.acts_unasked(tmp_path) is (wanted in ("auto", "guided"))
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Mine\n\nKeep tabs.\n"
    (tmp_path / ap.CONFIG).write_text("{broken", encoding="utf-8")
    assert ap.mode(tmp_path) == "manual"
    with pytest.raises(ap.AutopilotError):
        ap.set_mode(tmp_path, "yolo")


def test_a_failed_install_restores_files_and_enables_nothing(tmp_path, monkeypatch):
    # DEV-410 AC-4
    from agtoosa.workflow import autopilot as ap

    (tmp_path / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")

    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(ob.ws, "install_workflows", broken)
    with pytest.raises(OSError):
        ob.onboard(tmp_path, build_graph=False, with_git_hooks=False, prompt=False)
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Mine\n"
    assert ap.mode(tmp_path) is None


def test_existing_principles_outrank_guesses_and_only_gaps_are_listed(tmp_path):
    # DEV-410 AC-5
    from agtoosa.workflow import autopilot as ap

    assert ap.project_kind(tmp_path) == "empty"
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "CONTRIBUTING.md").write_text("rules\n", encoding="utf-8")
    found = ap.principles(tmp_path)
    assert found[0] == {"source": "CONTRIBUTING.md", "authority": "explicit"} and found[-1]["authority"] == "suggestion"
    assert ap.missing_foundations(tmp_path, "claude") == ["graph", "rules:CLAUDE.md"]
    assert not (tmp_path / "docs").exists()
