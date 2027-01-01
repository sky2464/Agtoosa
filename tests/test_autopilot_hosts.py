"""Hosts that read instructions route plain requests; others say they cannot (DEV-410)."""

import json

from agtoosa.cli.main import main
from agtoosa.core import agent_rules as ar
from agtoosa.workflow import autopilot as ap


def setup(root, capsys, *extra):
    assert main(["-C", str(root), "onboard", "--no-graph", "--no-git-hooks", *extra]) == 0
    return capsys.readouterr().out


def test_instruction_hosts_route_a_plain_edit_and_others_report_the_fallback(tmp_path, capsys):
    # DEV-410 AC-3
    out = setup(tmp_path, capsys, "--target", "agents")
    assert "auto, plain requests work" in out
    block = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "no slash command needed" in block and "agtoosa skill route" in block and "interview" in block
    assert main(["-C", str(tmp_path), "skill", "route", "add a dark mode toggle", "--json"]) == 0
    assert "edit" in json.loads(capsys.readouterr().out)["intent"]["effects"]
    assert ar.host_support("claude")["plain_requests"] and not ar.host_support("gemini")["plain_requests"]
    assert "not enforcement" in ar.host_support("agents")["note"] and "/ag" in ar.host_support("gemini")["note"]


def test_switching_mode_reinstalls_nothing(tmp_path, capsys):
    # DEV-410 AC-3
    setup(tmp_path, capsys, "--target", "agents", "--autopilot", "guided")
    assert ap.mode(tmp_path) == "guided"
    (tmp_path / "AGENTS.md").write_text("# only mine\n", encoding="utf-8")
    assert "guided -> manual" in setup(tmp_path, capsys, "--autopilot", "manual")
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# only mine\n"


def test_offboard_removes_the_block_and_setting_and_keeps_own_text(tmp_path, capsys):
    # DEV-410 AC-4
    (tmp_path / "AGENTS.md").write_text("# Mine\n\nKeep tabs.\n", encoding="utf-8")
    setup(tmp_path, capsys, "--target", "agents")
    assert main(["-C", str(tmp_path), "offboard", "--yes", "--backup-dir", str(tmp_path.parent / (tmp_path.name + "-bk"))]) == 0
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Keep tabs." in text and ar.RULES_START_TAG not in text
    assert ap.mode(tmp_path) is None
