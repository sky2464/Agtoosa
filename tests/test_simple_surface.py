"""Six commands and a small chat surface (DEV-290)."""

import argparse
import json
import re
from pathlib import Path

import pytest

from agtoosa.cli import main as cli
from agtoosa.mcp.server import MCPServer
from agtoosa.workflow import start, workflow_skills

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "surface" / "commands.json").read_text(encoding="utf-8"))
SIX = ["onboard", "spec", "next", "query", "status", "ship"]


def parser_commands(monkeypatch):
    seen = {}

    def grab(self, argv=None, namespace=None):
        seen["parser"] = self
        raise SystemExit(0)

    with monkeypatch.context() as patch:
        patch.setattr(argparse.ArgumentParser, "parse_args", grab)
        with pytest.raises(SystemExit):
            cli.main(["version"])
    action = next(a for a in seen["parser"]._actions if isinstance(a, argparse._SubParsersAction))
    return set(action.choices)


def test_every_recorded_command_and_tool_still_exists(monkeypatch, tmp_path):
    # DEV-290 AC-2 AC-4
    assert len(FIXTURE["commands"]) == 95
    assert set(FIXTURE["commands"]) <= parser_commands(monkeypatch)
    names = {t["name"] for t in MCPServer(tmp_path).get_tool_definitions()}
    assert set(FIXTURE["mcp_tools"]) <= names


def run(tmp_path, capsys, *argv):
    code = cli.main(["-C", str(tmp_path), *argv])
    return code, capsys.readouterr().out


def write_story(root, story="DEV-001", title="Say hello", status="Build-ready"):
    specs = root / "docs" / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    (specs / f"spec-{story}-x.md").write_text(
        f"# {story}: {title}\n\n> **Cycle:** {story}  \n> **Status:** {status}\n\n"
        "## Acceptance Criteria\n\n- **AC-1**: It says hello\n\n## Tasks\n\n- [ ] **Task 1.1**: Say it (AC-1)\n",
        encoding="utf-8")


def test_help_lists_exactly_six_commands_and_points_to_help_all(tmp_path, capsys):
    # DEV-290 AC-1
    code, out = run(tmp_path, capsys, "--help")
    listed = [line.split()[0] for line in out.splitlines() if line.startswith("  ")]
    assert code == 0 and listed == SIX
    assert out.count("agtoosa help all") == 1


def test_help_all_groups_every_recorded_command(tmp_path, capsys):
    # DEV-290 AC-2
    code, out = run(tmp_path, capsys, "help", "all")
    assert code == 0
    for heading in ("Graph", "Specs", "Plan", "Agents", "Admin"):
        assert f"\n{heading}\n" in out
    shown = {word for line in out.splitlines() if line.startswith("  ") for word in line.split()}
    assert set(FIXTURE["commands"]) <= shown


def test_bare_command_prints_one_state_line_and_at_most_two_steps(tmp_path, capsys):
    # DEV-290 AC-3
    write_story(tmp_path, title="Say \x1b[31mhello")
    code, out = run(tmp_path, capsys)
    lines = [line for line in out.splitlines() if line]
    assert code == 0 and "DEV-001" in lines[0] and "\x1b" not in out
    assert 1 <= len([line for line in lines[1:-1]]) <= 2
    assert lines[-1].strip() == "agtoosa --help"


def test_mcp_lists_eight_tools_and_hidden_tools_still_run(tmp_path):
    # DEV-290 AC-4
    def listed(server):
        reply = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        return {t["name"] for t in reply["result"]["tools"]}

    server = MCPServer(tmp_path)
    assert len(listed(server)) <= 8
    assert set(FIXTURE["mcp_tools"]) <= listed(MCPServer(tmp_path, all_tools=True))
    assert "agtoosa_list_specs" not in listed(server)
    assert "Unknown tool" not in server.handle_tool_call("agtoosa_list_specs", {})


def test_next_work_order_tool_matches_next_json(tmp_path, capsys):
    # DEV-290 AC-4
    write_story(tmp_path)
    tool = json.loads(MCPServer(tmp_path).handle_tool_call("agtoosa_next_work_order", {}))
    _, out = run(tmp_path, capsys, "next", "dry", "--json")
    shown = json.loads(out)
    assert (tool["story"], tool["phase"], tool["reason"]) == (shown["story"], shown["phase"], shown["reason"])


def test_ag_skill_uses_only_the_six_commands():
    # DEV-290 AC-5
    body = next(w for w in workflow_skills.WORKFLOWS if w.name == "ag").body
    used = set(re.findall(r"agtoosa ([a-z][a-z-]*)", body))
    assert used <= set(SIX) and {"spec", "next"} <= used
    assert "spec new" in body and "approve" in body and "next auto" in body


TERMS = re.compile(r"pagerank|submodular|fiedler|laplacian|curvature|monte carlo", re.IGNORECASE)


def test_default_output_of_the_six_commands_has_no_method_terms(tmp_path, capsys):
    # DEV-290 AC-6
    (tmp_path / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    write_story(tmp_path)
    everything = ""
    for argv in (["onboard", "--no-git-hooks", "--no-mcp"], ["spec"], ["next", "dry"],
                 ["query", "hello"], ["status"], ["ship"]):
        everything += run(tmp_path, capsys, *argv)[1]
    assert not TERMS.search(everything), TERMS.search(everything).group(0)


def test_explain_shows_method_and_numbers(tmp_path, capsys):
    # DEV-290 AC-6
    (tmp_path / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    run(tmp_path, capsys, "graph", "build")
    _, query = run(tmp_path, capsys, "query", "hello", "--explain")
    assert "PageRank" in query and "submodular" in query and "Certified ratio" in query
    _, status = run(tmp_path, capsys, "status", "--explain")
    assert "Monte Carlo" in status
    _, nxt = run(tmp_path, capsys, "next", "dry", "--explain")
    assert "How this was chosen" in nxt


def test_advanced_command_appears_only_when_a_finding_needs_it(tmp_path, capsys):
    # DEV-290 AC-7
    write_story(tmp_path)
    _, unbuilt = run(tmp_path, capsys, "next", "dry")
    assert "agtoosa graph build" in unbuilt
    run(tmp_path, capsys, "graph", "build")
    for argv in (["next", "dry"], ["status"]):
        _, out = run(tmp_path, capsys, *argv)
        for command in ("agtoosa graph build", "agtoosa audit", "agtoosa refactor", "agtoosa graph report",
                        "agtoosa queue"):
            assert command not in out, (argv, command)
    assert start.advised_command({"graph": {"built": True, "review": {"verdict": "REJECTED"}}})[1] \
        == "agtoosa review"


def test_onboard_then_next_prints_a_runnable_first_step(tmp_path, capsys):
    # DEV-290 AC-8
    run(tmp_path, capsys, "onboard", "--no-git-hooks", "--no-mcp")
    code, out = run(tmp_path, capsys, "next")
    assert code == 0 and 'agtoosa spec new "My first change"' in out
    assert run(tmp_path, capsys, "spec", "new", "My first change")[0] == 0
