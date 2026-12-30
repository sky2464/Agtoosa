"""Workflows as on-demand skills (DEV-201)."""

import json
import re
import tempfile
from pathlib import Path

from agtoosa.workflow import workflow_skills as ws


def test_catalog_is_valid_and_within_budget():
    assert ws.validate() == []
    assert ws.upfront_cost() <= ws.UPFRONT_BUDGET_CHARS


def test_bodies_stay_out_of_the_upfront_cost():
    assert ws.upfront_cost() < sum(len(w.body) for w in ws.WORKFLOWS)


def test_validate_rejects_bad_skills():
    long = ws.WorkflowSkill("agtoosa-x", "d" * (ws.MAX_DESCRIPTION_CHARS + 1), "b")
    bad_name = ws.WorkflowSkill("other", "ok", "b")
    problems = ws.validate((long, bad_name, ws.WorkflowSkill("other", "ok", "b")))
    assert any("description" in p for p in problems)
    assert any("must start with" in p for p in problems)
    assert any("duplicate" in p for p in problems)


def test_every_command_in_a_body_exists_in_the_cli(capsys):
    """Run `<command> --help` for each documented command; argparse exits 2 on an unknown one."""
    from agtoosa.cli.main import main
    seen = set()
    for w in ws.WORKFLOWS:
        for span in re.findall(r"`(agtoosa [^`]+)`", w.body):
            words = []
            for word in span.split()[1:]:
                if not re.fullmatch(r"[a-z][a-z0-9-]*", word):
                    break
                words.append(word)
            # a trailing bare word may be a positional argument; try the longest valid prefix
            while words:
                try:
                    main(words + ["--help"])
                except SystemExit as exc:
                    ok = exc.code in (0, None)
                else:
                    ok = True
                if ok:
                    break
                words.pop()
            assert words, f"{w.name} references unknown command: {span}"
            seen.add(" ".join(words))
    capsys.readouterr()
    assert {"query", "review", "ship", "spec", "refactor dead-code", "wiki build"} <= seen


# What a project other than Agtoosa itself receives: every workflow except the internal agi track.
PRODUCT = tuple(w for w in ws.WORKFLOWS if not w.name.startswith("agi"))


def test_install_writes_one_skill_per_workflow_for_each_host():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        res = ws.install_workflows(root)
        assert len(res["installed_files"]) == 3 * len(PRODUCT)
        text = (root / ".claude/skills/agtoosa-review/SKILL.md").read_text(encoding="utf-8")
        assert text.startswith("---\nname: agtoosa-review\ndescription: ")
        assert (root / ".agents/skills/agtoosa-spec/SKILL.md").exists()
        assert (root / ".opencode/skills/agtoosa-review/SKILL.md").exists()


def test_opencode_installs_slash_commands_for_every_workflow(tmp_path):
    res = ws.install_workflows(tmp_path)
    assert len(res["installed_commands"]) == len(ws.COMMAND_HOSTS) * len(PRODUCT)
    for w in PRODUCT:
        cmd = tmp_path / ".opencode/commands" / f"{w.name}.md"
        assert cmd.is_file(), f"missing OpenCode command for {w.name}"
        text = cmd.read_text(encoding="utf-8")
        assert text.startswith("---\ndescription: ")
        assert ws.COMMAND_MARKER in text
        assert w.body.strip() in text
    plan = (tmp_path / ".opencode/commands/ag-plan.md").read_text(encoding="utf-8")
    assert "spec analyze" in plan and "spec approve" in plan

    only_agents = tmp_path / "agents-only"
    only_agents.mkdir()
    res_agents = ws.install_workflows(only_agents, target="agents")
    assert res_agents["installed_commands"] == []
    assert not (only_agents / ".opencode/commands").exists()

    only_opencode = tmp_path / "opencode-only"
    only_opencode.mkdir()
    res_opencode = ws.install_workflows(only_opencode, target="opencode")
    assert len(res_opencode["installed_files"]) == len(PRODUCT)
    assert len(res_opencode["installed_commands"]) == len(PRODUCT)
    assert (only_opencode / ".opencode/commands/ag.md").is_file()
    assert not (only_opencode / ".agents").exists()
    assert not (only_opencode / ".claude").exists()


def test_opencode_commands_keep_user_files_and_rerun_is_idempotent(tmp_path):
    mine = tmp_path / ".opencode/commands/ag.md"
    mine.parent.mkdir(parents=True)
    mine.write_text("---\ndescription: mine\n---\n\nmy own command\n", encoding="utf-8")
    first = ws.install_workflows(tmp_path, target="opencode")
    assert str(mine) in first["skipped_user_files"]
    assert "my own command" in mine.read_text(encoding="utf-8")
    second = ws.install_workflows(tmp_path, target="opencode")
    assert first["installed_files"] == second["installed_files"]
    assert first["installed_commands"] == second["installed_commands"]
    assert len(second["installed_commands"]) == len(PRODUCT) - 1


def test_install_is_idempotent_and_keeps_user_files():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        mine = root / ".claude/skills/agtoosa-review/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("my own skill", encoding="utf-8")
        res = ws.install_workflows(root, target="claude")
        assert str(mine) in res["skipped_user_files"]
        assert mine.read_text(encoding="utf-8") == "my own skill"
        first = ws.install_workflows(root, target="claude")
        second = ws.install_workflows(root, target="claude")
        assert first["installed_files"] == second["installed_files"]


def test_cli_list_and_install(capsys):
    from agtoosa.cli.main import main
    with tempfile.TemporaryDirectory() as d:
        assert main(["--workspace", d, "skill", "list", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert len(data["skills"]) == len(ws.WORKFLOWS)
        assert main(["--workspace", d, "skill", "install", "--workflows", "-t", "agents", "--json"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert len(out["installed_files"]) == len(PRODUCT)
        assert out["installed_commands"] == []
        assert (Path(d) / ".agents/skills/ag-handoff/SKILL.md").exists()
        assert not (Path(d) / ".claude/skills/ag-handoff/SKILL.md").exists()
        assert main(["--workspace", d, "skill", "install", "--workflows", "--json"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert len(out["installed_files"]) == 3 * len(PRODUCT)
        assert len(out["installed_commands"]) == len(ws.COMMAND_HOSTS) * len(PRODUCT)
        assert (Path(d) / ".opencode/commands/ag-ship.md").is_file()


def test_setup_installs_opencode_slash_commands_and_dogfood_repo_has_them(tmp_path, capsys):
    from agtoosa.cli.main import main
    assert main(["-C", str(tmp_path), "setup", "-t", "opencode", "--no-git-hooks", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "AGENTS.md" in data["installed_files"]
    assert len(data["slash_commands"]) == len(PRODUCT)
    assert (tmp_path / ".opencode/commands/ag-plan.md").is_file()
    assert (tmp_path / ".opencode/skills/ag-plan/SKILL.md").is_file()

    repo = Path(__file__).resolve().parent.parent
    for name in ("ag", "ag-plan", "ag-build", "ag-ship", "ag-handoff"):
        assert (repo / ".opencode/commands" / f"{name}.md").is_file()


def test_simple_flow_skills_exist_and_install(tmp_path):
    names = {w.name for w in ws.WORKFLOWS}
    assert {"ag", "ag-plan", "ag-build", "ag-ship", "ag-handoff"} <= names
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".agents/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".opencode/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".claude/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".agents/skills/ag-handoff/SKILL.md").exists()
    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship")
    assert "never run it yourself" in ship.body.lower()
    for name in ("ag-ship", "agi-ship"):  # DEV-293 AC-1
        body = next(w for w in ws.WORKFLOWS if w.name == name).body
        assert "go-ahead:" not in body and "without asking for approval" in body
        assert "when green" in body or "when CI is green" in body
        assert "--readiness" in body and "bypass branch protection" in body
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec approve" in plan.body and "never by you" not in plan.body
    handoff = next(w for w in ws.WORKFLOWS if w.name == "ag-handoff")
    assert "agtoosa handoff --session" in handoff.body
    assert "Never include secrets" in handoff.body


def test_plan_skills_check_quality_before_approval_and_verify_after():
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec clarify" in plan.body and "spec checklist" in plan.body and "spec analyze" in plan.body
    assert plan.body.index("spec analyze") < plan.body.index("spec approve") < plan.body.index("spec verify")
    internal = next(w for w in ws.WORKFLOWS if w.name == "agi-plan")
    assert internal.body.index("spec analyze") < internal.body.index("spec approve") < internal.body.index("spec verify")


def test_internal_agi_skills_force_the_engine_track_and_refuse_elsewhere(tmp_path):
    names = {w.name for w in ws.WORKFLOWS}
    assert {"agi", "agi-plan", "agi-build", "agi-ship"} <= names
    for w in ws.WORKFLOWS:
        if w.name.startswith("agi"):
            assert "agtoosa track --request engine" in w.body and "stop" in w.body
    build = next(w for w in ws.WORKFLOWS if w.name == "agi-build")
    assert "Never lower a floor" in build.body
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "agtoosa"\n', encoding="utf-8")
    (tmp_path / "agtoosa" / "graph").mkdir(parents=True)
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".claude/skills/agi-plan/SKILL.md").exists()


PLANNING = ("ag", "ag-plan", "agi-plan")


def planning_bodies():
    return {w.name: w.body for w in ws.WORKFLOWS if w.name in PLANNING}


def test_planning_skills_share_one_interview():
    # DEV-316 AC-1
    bodies = planning_bodies()
    assert set(bodies) == set(PLANNING)
    for body in bodies.values():
        assert body.count(ws.SMART_INTERVIEW) == 1 and "interview below" in body
    assert not any("at most two questions" in w.body for w in ws.WORKFLOWS)
    assert len(ws.SMART_INTERVIEW.strip().splitlines()) <= 45


def test_the_interview_researches_first_and_asks_one_question_at_a_time():
    # DEV-316 AC-2
    text = ws.SMART_INTERVIEW
    assert text.index("Research first") < text.index("Ask one question at a time")
    assert "the code, the plan and the specs" in text and "at least 80% sure" in text and "as a finding" in text
    assert "end your turn and wait for the answer" in text


def test_each_question_builds_on_the_last_answer():
    # DEV-316 AC-3
    text = ws.SMART_INTERVIEW
    assert "Build each question on the last answer" in text and "Say what in that answer led to this question" in text
    assert "Never work through a fixed list of questions" in text
    assert "An answer in the person's own words can open new questions" in text


def test_the_interview_limits():
    # DEV-316 AC-4
    rows = dict(re.findall(r"^\| ([^|]+?) \| ([^|]+?) \|$", ws.SMART_INTERVIEW, re.MULTILINE))
    assert rows["Full spec"].startswith("at least 2, normally up to 8;") and "written assumptions" in rows["Full spec"]
    assert rows["Small task"].startswith("0 to 3")
    assert rows["Setup, existing project"] == "up to 12" and rows["Setup, empty project"] == "2"


def test_nothing_is_written_before_the_interview_ends():
    # DEV-316 AC-5
    text = ws.SMART_INTERVIEW
    assert "no spec, plan row or task until it ends" in text
    assert "does not replace the interview of a full spec" in text
    plan = planning_bodies()["ag-plan"]
    assert plan.index("Run the interview below") < plan.index("agtoosa init --no-input") < plan.index("task add \"<work order")
    assert all(option in plan for option in ("--users", "--proof", "--workflow", "--epic"))


def test_every_request_becomes_a_work_order():
    # DEV-316 AC-6
    text = ws.SMART_INTERVIEW
    order = [text.index(f"**{part}**") for part in ("Do", "Change only", "Leave alone", "Test", "Done when")]
    assert order == sorted(order) and "its criteria (AC-n)" in text
    assert "even when it was clear" in text and "show the work order and add it in the same turn" in text
    assert "Show the spec, mark it ready, and do not wait for a reply" in text


def test_installed_planning_skills_match_the_source():
    # DEV-316 AC-1
    repo = Path(__file__).resolve().parents[1]
    for w in ws.WORKFLOWS:
        if w.name in PLANNING:
            for host in (".claude", ".agents", ".opencode"):
                assert (repo / host / "skills" / w.name / "SKILL.md").read_text(encoding="utf-8") == w.render(), (host, w.name)
            assert (repo / ".opencode" / "commands" / f"{w.name}.md").read_text(encoding="utf-8") == w.render_command()


def test_install_writes_slash_commands_for_every_agent_host(tmp_path):
    # DEV-318 AC-1 AC-2 AC-3
    import tomllib
    res = ws.install_workflows(tmp_path)
    for folder, suffix in [(".opencode/commands", ".md"), (".cursor/commands", ".md"),
                           (".github/prompts", ".prompt.md"), (".windsurf/workflows", ".md"),
                           (".gemini/commands", ".toml")]:
        path = tmp_path / folder / f"ag-next{suffix}"
        assert path.is_file() and ws.COMMAND_MARKER in path.read_text(encoding="utf-8"), path
        assert str(path) in res["installed_commands"]
    data = tomllib.loads((tmp_path / ".gemini/commands/ag-next.toml").read_text(encoding="utf-8"))
    assert "{{args}}" in data["prompt"] and data["description"]
    assert not (tmp_path / ".claude/commands").exists()  # Claude Code uses .claude/skills


def test_install_keeps_user_written_command(tmp_path):
    # DEV-318 AC-4
    mine = tmp_path / ".cursor/commands/ag-next.md"
    mine.parent.mkdir(parents=True)
    mine.write_text("my own command\n", encoding="utf-8")
    res = ws.install_workflows(tmp_path)
    assert mine.read_text(encoding="utf-8") == "my own command\n" and str(mine) in res["skipped_user_files"]


def test_single_target_installs_only_that_tools_commands(tmp_path):
    # DEV-318 AC-5
    res = ws.install_workflows(tmp_path, target="cursor")
    assert res["installed_commands"] and all("/.cursor/commands/" in Path(p).as_posix() for p in res["installed_commands"])
    assert not (tmp_path / ".gemini").exists() and not (tmp_path / ".windsurf").exists()
