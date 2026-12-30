"""Five everyday slash commands, six opt-in ones, and nothing left of the removed ones (DEV-349)."""

import json
import tomllib

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import dogfood
from agtoosa.workflow import workflow_skills as ws

EVERYDAY = ["ag", "ag-plan", "ag-build", "ag-ship", "ag-status"]
ADVANCED = ["ag-handoff", "ag-sync", "agtoosa-explore", "agtoosa-review", "agtoosa-refactor", "agtoosa-architecture"]
REMOVED = ["ag-next", "agtoosa-spec", "agi", "agi-status", "agi-plan", "agi-build", "agi-ship"]
SKILL_DIRS = [".agents/skills", ".claude/skills", ".opencode/skills"]


def places(root, name):
    return [root / d / name / "SKILL.md" for d in SKILL_DIRS] + [
        root / folder / f"{name}{suffix}" for folder, suffix, _fmt in ws.COMMAND_HOSTS.values()]


def present(root):
    names = EVERYDAY + ADVANCED + REMOVED
    return {name for name in names if any(p.exists() for p in places(root, name))}


def old_install(root, names, text=""):
    for name in names:
        for path in places(root, name):
            path.parent.mkdir(parents=True, exist_ok=True)
            marker = ws.MANAGED_MARKER if path.name == "SKILL.md" else ws.COMMAND_MARKER
            path.write_text(text or f"{marker}\nold text\n", encoding="utf-8")


def test_onboarding_a_new_project_installs_exactly_the_five_everyday_commands(tmp_path):
    # DEV-349 AC-1
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph", "--no-mcp"]) == 0
    for folder in SKILL_DIRS:
        assert sorted(p.name for p in (tmp_path / folder).iterdir()) == sorted(EVERYDAY), folder
    for folder, suffix, _fmt in ws.COMMAND_HOSTS.values():
        assert sorted(p.name for p in (tmp_path / folder).iterdir()) == sorted(f"{n}{suffix}" for n in EVERYDAY), folder


@pytest.mark.parametrize("target", ["agents", "opencode", "claude", "cursor", "windsurf", "copilot"])
def test_one_tool_gets_the_same_five(tmp_path, target):
    # DEV-349 AC-1
    assert main(["-C", str(tmp_path), "setup", "-t", target, "--no-git-hooks"]) == 0
    assert present(tmp_path) == set(EVERYDAY)


def test_advanced_commands_are_added_refreshed_and_removed_on_request(tmp_path, capsys):
    # DEV-349 AC-2
    assert main(["-C", str(tmp_path), "skill", "install", "--workflows", "--advanced"]) == 0
    assert present(tmp_path) == set(EVERYDAY + ADVANCED)
    assert all(p.exists() for name in ADVANCED for p in places(tmp_path, name))
    stale = tmp_path / ".claude/skills/ag-handoff/SKILL.md"
    stale.write_text(ws.MANAGED_MARKER + " stale", encoding="utf-8")
    assert main(["-C", str(tmp_path), "skill", "install", "--workflows"]) == 0
    assert "handoff --session" in stale.read_text(encoding="utf-8")
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "skill", "remove", "--advanced", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["removed_files"]) == len(ADVANCED) * 8
    assert present(tmp_path) == set(EVERYDAY)
    assert main(["-C", str(tmp_path), "skill", "install", "--workflows"]) == 0
    assert present(tmp_path) == set(EVERYDAY)


def test_a_refresh_adds_no_copy_in_a_folder_that_had_none(tmp_path):
    # DEV-349 AC-2
    ws.install_workflows(tmp_path, target="claude", optional=["ag-handoff"])
    ws.install_workflows(tmp_path)
    assert [p for p in places(tmp_path, "ag-handoff") if p.exists()] == [tmp_path / ".claude/skills/ag-handoff/SKILL.md"]


def test_remove_keeps_a_command_the_person_wrote(tmp_path, capsys):
    # DEV-349 AC-2
    old_install(tmp_path, ["ag-handoff"], text="mine")
    assert main(["-C", str(tmp_path), "skill", "remove", "--advanced"]) == 0
    assert "No advanced commands are installed here." in capsys.readouterr().out
    assert all(p.read_text(encoding="utf-8") == "mine" for p in places(tmp_path, "ag-handoff"))


@pytest.mark.parametrize("target", ["all", "cursor"])
def test_setup_deletes_old_copies_of_removed_commands_in_every_folder(tmp_path, target):
    # DEV-349 AC-3
    old_install(tmp_path, REMOVED)
    res = ws.install_workflows(tmp_path, target=target)
    assert len(res["removed_files"]) == len(REMOVED) * 8 and present(tmp_path) == set(EVERYDAY)
    assert not (tmp_path / ".claude/skills/agi-plan").exists()


def test_setup_keeps_a_file_the_person_wrote_under_a_removed_name(tmp_path):
    # DEV-349 AC-3
    old_install(tmp_path, ["ag-next", "agtoosa-spec"], text="my own command")
    notes = tmp_path / ".claude/skills/agi/notes.md"
    old_install(tmp_path, ["agi"])
    notes.write_text("my notes", encoding="utf-8")
    ws.install_workflows(tmp_path)
    for name in ("ag-next", "agtoosa-spec"):
        assert all(p.read_text(encoding="utf-8") == "my own command" for p in places(tmp_path, name))
    assert notes.exists() and not (notes.parent / "SKILL.md").exists()


def test_a_link_out_of_the_project_is_not_followed(tmp_path):
    # DEV-349 AC-3
    root, outside = tmp_path / "app", tmp_path / "shared"
    for folder in (root / ".claude", outside / "agi"):
        folder.mkdir(parents=True)
    kept = outside / "agi/SKILL.md"
    kept.write_text(ws.MANAGED_MARKER, encoding="utf-8")
    try:
        (root / ".claude/skills").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("links need extra rights here")
    assert ws.remove_commands(root, ["agi"]) == [] and kept.exists()


def test_engine_requests_get_the_engine_rules_in_every_command_that_works_on_a_story(tmp_path, capsys):
    # DEV-349 AC-4
    bodies = {w.name: w.body for w in ws.WORKFLOWS}
    for name in ("ag-plan", "ag-build", "ag-ship", "ag-status"):
        assert '0. `agtoosa track --request "<request>"` first' in bodies[name], name
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "agtoosa"\n', encoding="utf-8")
    (tmp_path / "agtoosa/graph").mkdir(parents=True)
    assert main(["-C", str(tmp_path), "track", "--request", "improve the engine"]) == 0
    shown = capsys.readouterr().out
    for text in ("Track: engine", "scripts/evaluate_graph_quality.py", "do not lower a floor", "agtoosa spec EPIC-002",
                 "agtoosa ledger", "ship: Update docs/knowledge-coverage.md"):
        assert text in shown, text
    assert main(["-C", str(tmp_path), "track", "--request", "add a button"]) == 0
    assert "Track: product" in capsys.readouterr().out
    assert dogfood.request_track(tmp_path / "agtoosa", "improve the engine") == "product"  # not the Agtoosa repository


def test_each_tool_can_see_the_words_typed_after_ag(tmp_path):
    # DEV-349 AC-9
    ws.install_workflows(tmp_path)
    for path in places(tmp_path, "ag"):
        text = path.read_text(encoding="utf-8")
        assert "First read the words typed after `/ag` in the same message." in text, path
    assert "Words typed after the command: $ARGUMENTS" in (tmp_path / ".opencode/commands/ag.md").read_text(encoding="utf-8")
    assert "{{args}}" in tomllib.loads((tmp_path / ".gemini/commands/ag.toml").read_text(encoding="utf-8"))["prompt"]
    for path in (".cursor/commands/ag.md", ".github/prompts/ag.prompt.md", ".windsurf/workflows/ag.md", ".claude/skills/ag/SKILL.md"):
        assert "$ARGUMENTS" not in (tmp_path / path).read_text(encoding="utf-8")


def test_taking_a_setup_back_restores_removed_commands_and_a_clean_run_keeps_opt_in_ones(tmp_path, capsys):
    # DEV-349 AC-2, DEV-349 AC-3
    old_install(tmp_path, REMOVED + ADVANCED)
    before = {p: p.read_bytes() for name in REMOVED + ADVANCED for p in places(tmp_path, name)}
    assert main(["-C", str(tmp_path), "setup", "--only", "skills", "--clean", "--json"]) == 0
    tx = json.loads(capsys.readouterr().out)["transaction"]
    assert present(tmp_path) == set(EVERYDAY + ADVANCED)
    assert main(["-C", str(tmp_path), "setup", "transaction", "recover", tx]) == 0
    assert present(tmp_path) == set(REMOVED + ADVANCED)
    assert {p: p.read_bytes() for p in before} == before
