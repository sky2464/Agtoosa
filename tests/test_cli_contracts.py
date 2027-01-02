"""Public CLI contracts shared by source and packaged entry points."""

import json
from unittest.mock import patch

import pytest

from agtoosa import __version__
from agtoosa.cli.main import main


def test_public_command_inventory(tmp_path, capsys):
    # DEV-376 AC-3: keep commands that are absent from the short help, including aliases.
    assert main(["-C", str(tmp_path), "help", "all"]) == 0
    names = [word for line in capsys.readouterr().out.splitlines() if line.startswith("  ")
             for word in line.split()]
    expected = """
        add arch-map attest audit benchmark build c4 content context deps drift extract freshness graph
        ingest integrity investigate parity query redact refactor review sbom scan structure synthesize
        telemetry typecheck wiki baseline checkpoint compliance constitution contracts debug decide
        evidence import interchange ledger override policy product-truth proof qa revert scenario ship
        spec task test verify budget economics goal init maintainer maintenance next plan release status
        track tracker adapters addons agent-init agent-memory autonomy autopilot capsule catalog ci guard handoff
        hook lane live-status logs mcp queue registry roles sandbox setup skill skills doctor global hello
        help install keep-awake level merge-driver migrate offboard onboard scaffold stack state undo
        uninstall update upgrade version workspace
    """
    assert sorted(names) == sorted(expected.split())


@pytest.mark.parametrize("command,handler", [
    ("agent-init", "lifecycle_cmd.cmd_agent_init"), ("autopilot", "lifecycle_cmd.cmd_agent_init"),
    ("setup", "lifecycle_cmd.cmd_agent_init"), ("update", "main.cmd_update"), ("upgrade", "main.cmd_update"),
    ("graph build", "graph_cmd.cmd_graph_build"), ("build", "graph_cmd.cmd_graph_build"),
    ("build DEV-123", "build_cmd.cmd_build_story"), ("ship 1.2.3", "release_cmd.cmd_ship_version"),
    ("ship DEV-123", "lifecycle_cmd.cmd_lifecycle_ship"),
    ("skill check", "hygiene_cmds.cmd_skill_route"), ("skill route inspect", "hygiene_cmds.cmd_skill_route"),
    ("telemetry heatmap --top 42 --json", "observability_cmd.cmd_telemetry"),
])
def test_route_and_exit_code(tmp_path, command, handler):
    # DEV-376 AC-3
    with patch("agtoosa.cli." + handler, return_value=17) as called:
        assert main(["--workspace", str(tmp_path), *command.split()]) == 17
    args, root = called.call_args.args
    assert root == tmp_path.resolve()
    assert args.command == command.split()[0]


def test_recursive_dispatch_preserves_entrypoint_and_namespace(tmp_path):
    # DEV-376 AC-3: next dispatches another command through the same main callable.
    with patch("agtoosa.cli.next_cmd.cmd_next", return_value=0) as called:
        assert main(["-C", str(tmp_path), "next", "dry", "--json"]) == 0
    assert called.call_args.kwargs["run"] is main
    args, root = called.call_args.args
    assert args.json and root == tmp_path.resolve()
    json.dumps(vars(args))  # no callable registration metadata in the parsed options


def test_json_and_errors(tmp_path, capsys):
    # DEV-376 AC-1
    base = ["-C", str(tmp_path)]
    assert main(base + ["version", "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["version"] == __version__
    assert info["workspace_root"] == str(tmp_path.resolve())
    assert info["graph"] == {"db_exists": False}
    assert main(base + ["build", "--dispatch"]) == 1
    assert "--dispatch needs a story id" in capsys.readouterr().err
    with pytest.raises(SystemExit) as invalid:
        main(base + ["benchmark", "run", "--iterations", "0"])
    assert invalid.value.code == 2
    assert "iterations must be at least 1" in capsys.readouterr().err
    assert main(["refactor", "rollback", *base]) == 1
    assert "Missing backup snapshot ID" in capsys.readouterr().out


def _agtoosa_like(root):
    (root / "AGENTS.md").write_text("x", encoding="utf-8")
    (root / "agtoosa" / "core").mkdir(parents=True)
    (root / "agtoosa" / "core" / "a.py").write_text("x = 1\n", encoding="utf-8")


def test_self_index_tip_on_first_or_clean_build(tmp_path, capsys):
    # DEV-425 AC-3
    _agtoosa_like(tmp_path)
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    assert "Self-indexing" in capsys.readouterr().out
    assert main(["-C", str(tmp_path), "graph", "build", "--clean"]) == 0
    assert "Self-indexing" in capsys.readouterr().out


def test_self_index_tip_hidden_when_graph_exists(tmp_path, capsys):
    # DEV-425 AC-4
    _agtoosa_like(tmp_path)
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    assert "Self-indexing" not in capsys.readouterr().out


def test_ship_follow_up_is_an_action_with_text_and_json(tmp_path, capsys, monkeypatch):
    # DEV-431 AC-1 AC-4 AC-5
    import json
    from agtoosa.workflow import ship_followup
    monkeypatch.setattr(ship_followup, "github_runner", lambda root: lambda argv, text: (ship_followup.NO_GH, ""))
    assert main(["-C", str(tmp_path), "ship", "follow-up"]) == 0
    text = capsys.readouterr().out
    assert "Pull request: unknown" in text and "not installed" in text
    assert main(["-C", str(tmp_path), "ship", "follow-up", "--json"]) == 0
    facts = json.loads(capsys.readouterr().out)
    assert facts["release"]["state"] == "unknown" and facts["findings"] == [] and facts["unread"][0] in text
    assert list(tmp_path.iterdir()) == []
