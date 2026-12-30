"""The guides say what the code does (DEV-349)."""

import re
from pathlib import Path

import agtoosa
from agtoosa.mcp.server import MCPServer
from agtoosa.workflow import workflow_skills as ws

ROOT = Path(__file__).resolve().parents[1]


def doc(name):
    return (ROOT / name).read_text(encoding="utf-8")


def block(text, name="COMMANDS"):
    return text.split(f"<!-- AGTOOSA_{name}_START -->\n", 1)[1].split(f"\n<!-- AGTOOSA_{name}_END -->", 1)[0]


def test_the_command_tables_match_the_definitions():
    # DEV-349 AC-6: on a failure, paste the expected table between the markers.
    for name in ("README.md", "docs/simple-flow.md"):
        assert block(doc(name)) == ws.command_table(ws.WORKFLOWS), name
    assert block(doc("docs/simple-flow.md"), "ADVANCED_COMMANDS") == ws.command_table(ws.OPTIONAL_WORKFLOWS)


def test_a_changed_command_makes_the_table_differ():
    # DEV-349 AC-6
    changed = (ws.WorkflowSkill("ag", "Something else", ""),) + ws.WORKFLOWS[1:]
    assert ws.command_table(changed) != block(doc("README.md"))
    assert ws.command_table(ws.WORKFLOWS[1:]) != block(doc("README.md"))


def test_removed_commands_are_named_only_where_the_change_is_explained():
    # DEV-349 AC-7
    for name in ("README.md", "docs/power-users.md", "docs/setup-tools.md", "docs/how-it-works.md"):
        for old in ws.REMOVED:
            assert not re.search(rf"/{old}(?![\w-])", doc(name)), (name, old)
    explained = doc("docs/simple-flow.md").split("## Commands that were removed", 1)[1].split("\n## ", 1)[0]
    assert all(f"`/{old}`" in explained for old in ws.REMOVED)


def test_the_guides_name_every_tool_that_gets_slash_commands():
    # DEV-349 AC-7
    names = {"opencode": "OpenCode", "cursor": "Cursor", "copilot": "Copilot", "windsurf": "Windsurf", "gemini": "Gemini CLI"}
    assert set(names) == set(ws.COMMAND_HOSTS)
    for name in ("README.md", "docs/simple-flow.md"):
        for tool in ["Claude Code", *names.values()]:
            assert tool in doc(name), (name, tool)
    assert "Slash commands work in Claude Code and OpenCode" not in doc("README.md")


def test_the_guides_say_who_merges_and_which_tools_the_server_lists():
    # DEV-349 AC-7
    guide = doc("docs/how-it-works.md")
    assert "`/ag-ship` merges a finished story into `main` once CI is green" in guide
    assert "People stay in charge of merging" not in guide
    listed = doc("docs/power-users.md").split("tools are listed by default:", 1)[1].split("\n", 1)[0]
    assert re.findall(r"`(agtoosa_\w+)`", listed) == list(MCPServer.DEFAULT_TOOLS) and len(MCPServer.DEFAULT_TOOLS) == 8


def test_plans_and_architecture_state_no_other_current_version():
    # DEV-349 AC-8
    plan, matrix, design = doc("docs/Master-Plan.md"), doc("docs/Capability-Matrix.md"), doc("docs/Master-Architecture.md")
    charter = plan.split("## Project Charter", 1)[1].split("\n## ", 1)[0]
    assert "| Version | See [Releases](#releases) |" in charter and not re.search(r"\d+\.\d+\.\d+", charter)
    assert "Active Frontier" not in plan and f"| {agtoosa.__version__} |" in plan
    status = next(line for line in matrix.splitlines() if line.startswith("> **Status:**"))
    assert not re.search(r"\d+\.\d+\.\d+|tests passing", status) and "aligned to `" not in matrix
    assert "Agtoosa2" not in matrix and "Agtoosa2" not in design
    assert "Python 3.11+" in design and "3.14" not in design


def test_archived_milestones_kept_their_stories():
    # DEV-349 AC-8
    plan, archive = doc("docs/Master-Plan.md"), doc("docs/archive/Master-Plan-Archive.md")
    for story in ("DEV-038", "DEV-039", "DEV-052", "DEV-053", "DEV-054", "DEV-055", "DEV-062", "DEV-063", "DEV-070", "DEV-071"):
        assert story in plan and story in archive, story
    assert "### DEV-038:" not in plan and "### DEV-038:" in archive
