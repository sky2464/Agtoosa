"""Workflows as on-demand skills (DEV-201)."""

import json
import re
import tempfile
from pathlib import Path

from agtoosa.workflow import workflow_skills as ws


def test_maintenance_precedes_product_routing():  # DEV-395 AC-2
    body = next(w.body for w in ws.WORKFLOWS if w.name == "ag")
    assert body.index("/ag update --check") < body.index("agtoosa onboard")
    for phrase in ("/ag upgrade", "/ag update agtoosa", "update the cart", "never add --yes", "Forward explicit"):
        assert phrase in body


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
    for w in ws.WORKFLOWS + ws.OPTIONAL_WORKFLOWS:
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


# What setup writes: the everyday commands.
PRODUCT = ws.WORKFLOWS


def test_install_writes_one_skill_per_workflow_for_each_host():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        res = ws.install_workflows(root)
        assert len(res["installed_files"]) == 3 * len(PRODUCT)
        text = (root / ".claude/skills/ag-build/SKILL.md").read_text(encoding="utf-8")
        assert text.startswith("---\nname: ag-build\ndescription: ")
        assert (root / ".agents/skills/ag-plan/SKILL.md").exists()
        assert (root / ".opencode/skills/ag-build/SKILL.md").exists()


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
        mine = root / ".claude/skills/ag-build/SKILL.md"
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
        assert (Path(d) / ".agents/skills/ag-ship/SKILL.md").exists()
        assert not (Path(d) / ".claude/skills/ag-ship/SKILL.md").exists()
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
    for name in ("ag", "ag-plan", "ag-build", "ag-ship", "ag-status"):
        assert (repo / ".opencode/commands" / f"{name}.md").is_file()


def test_simple_flow_skills_exist_and_install(tmp_path):
    names = {w.name for w in ws.WORKFLOWS}
    assert names == {"ag", "ag-plan", "ag-build", "ag-ship", "ag-status"}
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".agents/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".opencode/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".claude/skills/ag/SKILL.md").exists()
    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship")
    assert "never run it yourself" in ship.body.lower()
    # DEV-293 AC-1
    assert "go-ahead:" not in ship.body and "without asking for approval" in ship.body and "when green" in ship.body
    assert "--readiness" in ship.body and "bypass branch protection" in ship.body
    # DEV-399 AC-5
    assert "Do not run the full test suite locally" in ship.body
    # DEV-402 AC-1 AC-2
    order = ("--readiness", "ci review --base-ref", "test scope --base-ref origin/main --run", "--release", "Push once",
             "gh pr merge --auto", "Never watch, poll or loop on CI", "If a check fails later", "no required checks, do not wait for CI")
    assert [ship.body.index(step) for step in order] == sorted(ship.body.index(step) for step in order)
    # DEV-405 AC-1
    order = ("gh pr merge --auto", "in the same pull request", "CI on the merged commit", "push the tag", "gh release view <tag>")
    assert [ship.body.index(step) for step in order] == sorted(ship.body.index(step) for step in order)
    assert "offer to release" not in ship.body and "After a yes" not in ship.body
    # DEV-405 AC-2
    assert "without tagging if that run is not green or the tag exists" in ship.body
    assert "Never move, reuse or delete a tag" in ship.body and "keep publishing for a person" in ship.body
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec approve" in plan.body and "never by you" not in plan.body
    handoff = next(w for w in ws.OPTIONAL_WORKFLOWS if w.name == "ag-handoff")
    assert "agtoosa handoff --session" in handoff.body
    assert "Never include secrets" in handoff.body


def test_ship_returns_once_auto_merge_is_on():
    # DEV-419 AC-1 AC-2
    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship").body
    assert "gh pr checks --watch" not in ship
    assert ship.index("gh pr merge --auto") < ship.index("Then stop and report")
    assert "report the pull request link" in ship
    assert "stop once auto-merge is on: report the pull request link" in ship


def test_ship_alias_and_background_release(tmp_path):
    from agtoosa.workflow import skill_router

    ws.install_workflows(tmp_path)
    for spelling in ("ag-ship", "ag ship", "/ag-ship", "/ag ship"):
        assert skill_router.route(tmp_path, spelling)["skill"] == "ag-ship"
    entry = (tmp_path / ".agents/skills/ag/SKILL.md").read_text()
    assert entry.index("route `/ag ship` directly") < entry.index("Anything else is a request")
    assert "/ag ship a new button" in entry
    for folder, suffix, _ in ws.COMMAND_HOSTS.values():
        body = (tmp_path / folder / ("ag-ship" + suffix)).read_text()
        assert "Never create or change tags in this mode" in body
        assert body.index("push the tag") < body.index("return immediately after the push")
        assert "pending, not shipped" in body and "/ag ship --finish <tag>" in body
        assert "With `--wait`" in body and "stop on failure" in body


def test_plan_skills_check_quality_before_approval_and_verify_after():
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec clarify" in plan.body and "spec checklist" in plan.body and "spec analyze" in plan.body
    assert plan.body.index("spec analyze") < plan.body.index("spec approve") < plan.body.index("spec verify")


PLANNING = ("ag", "ag-plan")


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


def test_the_interview_stops_on_decisions_not_counts():
    # DEV-316 AC-4; DEV-412 AC-5 AC-6 AC-8
    text = ws.SMART_INTERVIEW
    assert "There is no minimum or maximum number of questions" in text and "| Questions |" not in text
    assert not re.search(r"\b(at least \d+(?![0-9%])|up to \d+|0 to 3)\b", text)
    assert "One answer can be enough" in text and "say what is blocked once and pause" in text
    assert all(f"**{name}**:" in text for name in ("Scope", "Excluded", "Constraints", "Proof", "Risks", "Open"))
    assert "written assumptions" in text or "go ahead with your assumptions" in text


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
            assert (repo / ".opencode" / "commands" / f"{w.name}.md").read_text(encoding="utf-8") == w.render_command("opencode")


def test_install_writes_slash_commands_for_every_agent_host(tmp_path):
    # DEV-318 AC-1 AC-2 AC-3
    import tomllib
    res = ws.install_workflows(tmp_path)
    for folder, suffix in [(".opencode/commands", ".md"), (".cursor/commands", ".md"),
                           (".github/prompts", ".prompt.md"), (".windsurf/workflows", ".md"),
                           (".gemini/commands", ".toml")]:
        path = tmp_path / folder / f"ag-status{suffix}"
        assert path.is_file() and ws.COMMAND_MARKER in path.read_text(encoding="utf-8"), path
        assert str(path) in res["installed_commands"]
    data = tomllib.loads((tmp_path / ".gemini/commands/ag-status.toml").read_text(encoding="utf-8"))
    assert "{{args}}" in data["prompt"] and data["description"]
    assert not (tmp_path / ".claude/commands").exists()  # Claude Code uses .claude/skills


def test_install_keeps_user_written_command(tmp_path):
    # DEV-318 AC-4
    mine = tmp_path / ".cursor/commands/ag-status.md"
    mine.parent.mkdir(parents=True)
    mine.write_text("my own command\n", encoding="utf-8")
    res = ws.install_workflows(tmp_path)
    assert mine.read_text(encoding="utf-8") == "my own command\n" and str(mine) in res["skipped_user_files"]


def test_single_target_installs_only_that_tools_commands(tmp_path):
    # DEV-318 AC-5
    res = ws.install_workflows(tmp_path, target="cursor")
    assert res["installed_commands"] and all("/.cursor/commands/" in Path(p).as_posix() for p in res["installed_commands"])
    assert not (tmp_path / ".gemini").exists() and not (tmp_path / ".windsurf").exists()


def test_a_small_request_is_built_and_a_plan_is_only_planned(tmp_path, capsys):
    # DEV-412 AC-3 AC-4
    import json as _json
    from agtoosa.cli.main import main

    body = next(w for w in ws.WORKFLOWS if w.name == "ag").body
    assert "agtoosa next step" in body and "no spec is written" in body

    def step(*words):
        assert main(["-C", str(tmp_path), "next", "step", *words, "--json"]) == 0
        return _json.loads(capsys.readouterr().out)

    assert step("/ag add a search field")["action"] == "edit"
    assert step("/ag plan a search feature")["action"] == "interview"
    assert step("/ag migrate the database")["action"] == "interview"
    assert step("/ag add a footer", "--need", "push")["action"] == "authorize"
    assert main(["-C", str(tmp_path), "next", "dry", "stray"]) == 2
    installed = ws.install_workflows(tmp_path)
    assert installed and "There is no minimum or maximum" in (tmp_path / ".gemini/commands/ag-plan.toml").read_text(encoding="utf-8")


def test_both_ship_spellings_check_the_facts_before_a_tag(tmp_path, capsys):
    # DEV-415 AC-3 AC-4
    import json as _json
    from agtoosa.cli.main import main
    from agtoosa.workflow import intent, skill_router

    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship").body
    assert "`/ag-ship` and `/ag ship` are equivalent" in ship and "Only explicit `all`" in ship
    assert ship.index("--release-facts") < ship.index("push the tag") and "ready to tag" in ship
    assert "is not a draft" in ship and "checking for existing PRs and tap updates first" in ship
    assert "Never create or change tags in this mode" in ship and "stop on failure" in ship
    assert {skill_router.route(tmp_path, c)["skill"] for c in ("/ag-ship", "/ag ship")} == {"ag-ship"}
    assert intent.RELEASE not in intent.classify("ship a new button").effects

    facts = tmp_path / "facts.json"
    facts.write_text(_json.dumps({"tag": "v1.0.0"}), encoding="utf-8")
    assert main(["-C", str(tmp_path), "next", "step", "release it", "--release-facts", str(facts), "--json"]) == 1
    assert _json.loads(capsys.readouterr().out)["outcome"] == "blocked"
    assert main(["-C", str(tmp_path), "next", "step", "x", "--release-facts", str(tmp_path / "none"), "--json"]) == 1


def test_build_finishes_a_task_with_one_command():
    # DEV-429 AC-6
    body = next(w for w in ws.WORKFLOWS if w.name == "ag-build").body
    assert body.count("--done --test") == 1 and "Build one task only" in body
    assert "agtoosa review --strict" not in body and "Stage the change" not in body
    start, loop = body.split("\n1. ", 1)
    assert "`agtoosa graph build`, once" in start and "agtoosa graph build" not in loop


def test_start_and_status_check_once_what_shipping_left():
    # DEV-431 AC-6
    for name in ("ag", "ag-status"):
        body = next(w for w in ws.WORKFLOWS if w.name == name).body
        assert body.count("agtoosa ship follow-up") == 1, name
        assert "failed or unfinished item" in body and "finished or unknown" in body, name
