"""One-command onboarding for a new repo (0.0.3)."""

import json
import subprocess

from agtoosa.cli.main import main
from agtoosa.workflow import onboard as ob


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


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

    rc = main(["-C", str(tmp_path), "onboard", "--no-mcp", "--json"])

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
