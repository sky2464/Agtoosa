"""Every story belongs to a release version (DEV-343)."""

import json
import subprocess
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.core import versioning as vr
from agtoosa.security import approvals
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import constitution as cn
from agtoosa.workflow import next_router as nr
from agtoosa.workflow import plan_health as ph
from agtoosa.workflow import plan_overview as po
from agtoosa.workflow import release_plan as rp
from agtoosa.workflow import ship_phase as sp
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import workflow_skills as ws

from interview_record import ANSWERS

OK = f'{sys.executable} -c "raise SystemExit(0)"'


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def cli(capsys, root, *argv):
    code = main(["-C", str(root), *argv])
    return code, capsys.readouterr().out


def spec(root, title, **extra):
    return sa.create(root, title, goal="g", proof="p", criteria=["a file is written"], tasks=["write it"], interview=ANSWERS, **extra)


def finish(root, story):
    """Build, prove and ship one story."""
    if not sa.is_approved(sa.find_spec(root, story).read_text(encoding="utf-8")):
        sa.approve(root, story, "Navid")
    name = f"{story.lower()}.py"
    (root / name).write_text(f"x = '{story}'\n", encoding="utf-8")
    git(root, "add", name)
    bl.complete_task(root, story, OK)
    ev.run(root, story, "AC-1", OK)
    return sp.release(root, story)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "readme.txt").write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    return tmp_path


@pytest.fixture
def ruled(repo):
    """0.3.1 is released, features raise the middle number, 0.3.2 is planned."""
    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## 0.3.1 - 2026-01-02\n\n- old\n", encoding="utf-8")
    rp.choose_rule(repo, "0.3.2", ["alpha", "beta"], "minor")
    return repo


# --- numbers -------------------------------------------------------------------------------------

@pytest.mark.parametrize("typed, read", [
    ("1.0.0a", "1.0.0-alpha"), ("1.00alpha", "1.0.0-alpha"), ("v1.0.0-alpha", "1.0.0-alpha"), ("1.0.0b2", "1.0.0-beta.2"),
    ("1.0.0-rc.1", "1.0.0-rc.1"), ("1.0.0 prod", "1.0.0"), ("0.1", "0.1.0"), ("2", "2.0.0")])
def test_typed_forms_are_read_as_one_version(typed, read):  # DEV-343 AC-1
    assert str(vr.read_version(typed)) == read and vr.read_version(read) == vr.read_version(typed)


@pytest.mark.parametrize("typed", ["", "abc", "1.2.3.4", "1.0.0-gamma", "1.0.0+build", "1.0.0 prod 2", "all", "DEV-001", "1.0.0\nx"])
def test_other_text_is_refused_with_an_example(typed):  # DEV-343 AC-1
    with pytest.raises(vr.VersionError, match="use a form like"):
        vr.read_version(typed)
    assert not vr.looks_like_version(typed)


def test_versions_are_ordered_alpha_beta_rc_final():  # DEV-343 AC-1
    names = ["0.9.9", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.10", "1.0.0-beta.1", "1.0.0-rc.1", "1.0.0", "1.0.1"]
    assert [str(v) for v in sorted(map(vr.read_version, reversed(names)), key=lambda v: v.order)] == names


@pytest.mark.parametrize("now, change, before, expected", [
    ("1.4.2", "fix", "minor", "1.4.3"), ("1.4.2", "feature", "patch", "1.5.0"), ("1.4.2", "breaking", "patch", "2.0.0"),
    ("0.0.6", "feature", "patch", "0.0.7"), ("0.3.1", "feature", "minor", "0.4.0"), ("0.0.6", "breaking", "patch", "0.1.0"),
    ("0.3.1", "breaking", "minor", "0.4.0"), ("1.0.0-beta.2", "breaking", "minor", "1.0.0-beta.3")])
def test_the_change_decides_which_number_goes_up(now, change, before, expected):  # DEV-343 AC-2
    current = vr.read_version(now)
    target = vr.smallest_for(current, change, before)
    assert str(target) == expected and vr.can_carry(target, current, change, before)
    assert not vr.can_carry(current, current, change, before)


def test_a_test_release_leads_to_its_final_version():  # DEV-343 AC-2
    beta = vr.read_version("1.0.0-beta.1")
    assert str(vr.raise_step(beta, "major")) == "1.0.0" and str(vr.with_stage(beta, beta, "rc")) == "1.0.0-rc.1"
    assert str(vr.raise_step(vr.read_version("1.2.1-rc.1"), "minor")) == "1.3.0"
    with pytest.raises(vr.VersionError, match="already past alpha"):
        vr.with_stage(beta, beta, "alpha")


@pytest.mark.parametrize("title, goal, change", [
    ("Fix the export crash", "g", "fix"), ("Export CSV", "g", "feature"), ("New config format", "a breaking change for old files", "breaking"),
    ("New config format", "read both, with no breaking change", "feature")])
def test_the_size_is_guessed_with_a_reason_unless_stated(title, goal, change):  # DEV-343 AC-2
    text = f"# DEV-001: {title}\n\n> **Status:** Planned\n\n- Outcome: {goal}\n"
    assert rp.change_size(text)["change"] == change and rp.change_size(text)["why"]
    assert rp.change_size(rp.set_header(text, "Change", "breaking")) == {"change": "breaking", "why": "the spec says so"}


# --- the rule ------------------------------------------------------------------------------------

def test_without_a_rule_nothing_changes(repo):  # DEV-343 AC-3
    made = spec(repo, "Export")
    text = (repo / made["path"]).read_text(encoding="utf-8")
    assert made["target_version"] is None and "agtoosa release rule" in made["version_note"]
    assert "Target version" not in text and "## Releases" not in (repo / rp.PLAN).read_text(encoding="utf-8")
    finish(repo, made["story"])
    assert "## Unreleased" in (repo / "CHANGELOG.md").read_text(encoding="utf-8") and not (repo / cn.PATH).exists()
    with pytest.raises(rp.ReleaseError, match="ask the person"):
        rp.add(repo, "0.2.0")


def test_onboard_takes_or_requests_the_rule(repo, capsys):  # DEV-343 AC-3
    quiet = ("onboard", "--no-git-hooks", "--no-mcp", "--no-graph", "--json")
    versions = json.loads(cli(capsys, repo, *quiet)[1])["versioning"]
    assert not versions["set"] and "Ask the person" in versions["note"] and not (repo / cn.PATH).exists()
    code, out = cli(capsys, repo, *quiet, "--first-version", "1.00alpha", "--stages", "alpha,beta")
    assert code == 0 and json.loads(out)["versioning"]["rule"]["first"] == "1.0.0-alpha"
    assert rp.rule(repo) == {"first": "1.0.0-alpha", "stages": ["alpha", "beta"], "before_one": "minor"}
    assert "(kept)" in json.loads(cli(capsys, repo, *quiet)[1])["versioning"]["note"]
    assert main(["-C", str(repo), "onboard", "--no-git-hooks", "--no-mcp", "--no-graph", "--first-version", "soon"]) == 1


def test_setup_asks_at_a_terminal(repo, monkeypatch):  # DEV-343 AC-3
    from types import SimpleNamespace

    from agtoosa.cli import release_cmd
    empty = SimpleNamespace(first_version=None, stages=None, before_one=None)
    asked = []
    monkeypatch.setattr("builtins.input", lambda q: asked.append(q) or "skip")
    assert not release_cmd.onboard_versions(empty, repo, True)["set"] and len(asked) == 1
    answers = iter(["", "none"])
    monkeypatch.setattr("builtins.input", lambda q: next(answers))
    assert release_cmd.onboard_versions(empty, repo, True)["rule"]["stages"] == []
    assert rp.rule(repo)["first"] == "0.1.0"


def test_the_suggestion_follows_what_the_project_does(repo):  # DEV-343 AC-3
    assert rp.suggest_rule(repo)["first"] == "0.1.0"
    (repo / "package.json").write_text('{"version": "0.4.0"}', encoding="utf-8")
    assert rp.suggest_rule(repo)["first"] == "0.4.0"
    git(repo, "tag", "v0.0.6")
    git(repo, "tag", "nightly")
    assert rp.suggest_rule(repo) == {"current": "0.0.6", "first": "0.0.7", "stages": ["alpha", "beta", "rc"], "before_one": "patch"}
    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## [1.2.0] - 2026-01-02\n\n- x\n", encoding="utf-8")
    assert rp.suggest_rule(repo)["first"] == "1.3.0"


def test_the_constitution_keeps_its_principles_and_logs_the_rule(repo):  # DEV-343 AC-3
    cn.init(repo)
    before = cn.load(repo)["principles"]
    rp.choose_rule(repo, "0.1.0")
    text = (repo / cn.PATH).read_text(encoding="utf-8")
    assert cn.load(repo)["principles"] == before and cn.load(repo)["version"] == 2 and "versioning rule: first version 0.1.0" in text
    rp.choose_rule(repo, "0.1.0")
    assert (repo / cn.PATH).read_text(encoding="utf-8") == text


def test_principles_can_join_a_constitution_that_holds_only_the_rule(repo):  # DEV-343 AC-3
    rp.choose_rule(repo, "0.1.0")
    assert cn.load(repo)["principles"] == []
    cn.init(repo)
    assert len(cn.load(repo)["principles"]) == 4 and rp.rule(repo)["first"] == "0.1.0"
    with pytest.raises(cn.ConstitutionError, match="already exists"):
        cn.init(repo)


def test_an_unreadable_rule_is_reported(ruled):  # DEV-343 AC-3
    path = ruled / cn.PATH
    path.write_text(path.read_text(encoding="utf-8").replace("alpha, beta", "alpha, gamma"), encoding="utf-8")
    with pytest.raises(rp.ReleaseError, match="unknown stage 'gamma'"):
        rp.rule(ruled)
    factor = ph.factor_versions(ruled)
    assert factor.value == 0.0 and "gamma" in factor.detail


# --- stories join versions -----------------------------------------------------------------------

def test_a_new_spec_joins_the_lowest_version_that_fits(ruled):  # DEV-343 AC-4 AC-5
    fix, feature = spec(ruled, "Fix the export"), spec(ruled, "Import CSV")
    assert (fix["target_version"], feature["target_version"]) == ("0.3.2", "0.4.0")
    assert "its title says 'Fix'" in fix["version_note"]
    assert "> **Target version:** 0.4.0" in (ruled / feature["path"]).read_text(encoding="utf-8")
    plan = (ruled / rp.PLAN).read_text(encoding="utf-8")
    assert "| 0.3.1 | Released | 2026-01-02 | — | — |" in plan
    assert "| 0.3.2 | Planned | — | 0 of 1 stories done | DEV-001 |" in plan
    assert "| 0.4.0 | Planned | — | 0 of 1 stories done | DEV-002 |" in plan
    assert plan.index("## Releases") < plan.index("## Next Development Queue") or plan.count("## Releases") == 1


def test_a_requested_version_is_checked_before_anything_is_written(ruled, capsys):  # DEV-343 AC-4
    before = (ruled / rp.PLAN).read_text(encoding="utf-8")
    for wanted, why in (("0.3.2", "needs 0.4.0 or later"), ("0.3.1", "not after the released version"), ("0.5.0-rc", "not one of this project's stages")):
        code, out = cli(capsys, ruled, "spec", "new", "Import CSV", "--target-version", wanted, "--no-links")
        assert code == 1 and why in out
    assert (ruled / rp.PLAN).read_text(encoding="utf-8") == before and not (ruled / "docs/specs").exists()
    code, out = cli(capsys, ruled, "spec", "quick", "Import CSV", "--target-version", "1.0.0", "--no-links", "--json")
    assert code == 0 and json.loads(out)["target_version"] == "1.0.0"
    assert spec(ruled, "New format", change="breaking", target_version="next")["target_version"] == "0.4.0"


def test_an_older_spec_gets_its_version_when_it_is_marked_ready(repo):  # DEV-343 AC-4
    story = spec(repo, "Export")["story"]
    rp.choose_rule(repo, "0.1.0")
    assert rp.problems(repo)[0]["item"] == f"{story} has no target version"
    sa.approve(repo, story, "Navid")
    assert str(rp.stories(repo)[story]["target"]) == "0.1.0" and rp.problems(repo) == []


def test_release_plan_moves_stories_and_shows_the_roadmap(ruled, capsys):  # DEV-343 AC-6
    fix, feature = spec(ruled, "Fix the export")["story"], spec(ruled, "Import CSV")["story"]
    code, out = cli(capsys, ruled, "release")
    assert code == 0 and "Released: 0.3.1" in out and f"{fix} Fix the export [fix, 0/1 tasks]" in out
    assert "the next version is 0.4.0 (minor step)" in out
    assert cli(capsys, ruled, "release", "plan", "next", fix, feature, "--stage", "beta")[0] == 0
    assert {str(s["target"]) for s in rp.stories(ruled).values()} == {"0.4.0-beta.1"}
    code, out = cli(capsys, ruled, "release", "plan", "0.3.2", fix, feature)
    assert code == 1 and "which needs 0.4.0" in out and {str(s["target"]) for s in rp.stories(ruled).values()} == {"0.4.0-beta.1"}
    assert cli(capsys, ruled, "release", "drop", "0.4.0-beta.1")[0] == 1
    assert cli(capsys, ruled, "release", "drop", "0.3.2")[0] == 0 and [str(v) for v in rp.planned(ruled)] == ["0.4.0-beta.1", "0.4.0"]
    assert cli(capsys, ruled, "release", "plan", "0.9.0", "DEV-999")[0] == 1
    assert cli(capsys, ruled, "release", "plan")[0] == 1


def test_moving_a_story_keeps_its_signed_approval(ruled):  # DEV-343 AC-6
    story = spec(ruled, "Fix the export")["story"]
    sa.approve(ruled, story, "Navid")
    rp.add(ruled, "0.5.0", [story])
    path = sa.find_spec(ruled, story)
    assert "0.5.0" in path.read_text(encoding="utf-8") and approvals.verify(ruled, story, "spec", path).valid
    path.write_text(path.read_text(encoding="utf-8").replace("a file is written", "two files are written"), encoding="utf-8")
    assert not approvals.verify(ruled, story, "spec", path).valid


# --- shipping ------------------------------------------------------------------------------------

def test_a_story_ships_under_its_version(ruled):  # DEV-343 AC-7
    story = spec(ruled, "Fix the export")["story"]
    with pytest.raises(sp.ShipError, match="this project plans its releases"):
        sp.release(ruled, story, "0.3.2")
    assert finish(ruled, story)["heading"] == "## 0.3.2 (unreleased)"
    assert "| 0.3.2 | Planned | — | 1 of 1 stories done | DEV-001 |" in (ruled / rp.PLAN).read_text(encoding="utf-8")


def test_shipping_refuses_a_story_whose_version_does_not_fit(ruled):  # DEV-343 AC-7
    story = spec(ruled, "Import CSV")["story"]
    sa.approve(ruled, story, "Navid")
    path = sa.find_spec(ruled, story)
    good = path.read_text(encoding="utf-8")
    for value, why in (("0.3.2", "needs 0.4.0"), ("0.3.1", "already released"), ("soon", "is not a version"), ("", "has no target version")):
        path.write_text(rp.set_header(good, "Target version", value), encoding="utf-8")
        assert any(why in i["message"] and i["severity"] == "critical" for i in sp.readiness(ruled, story)), value
    path.write_text(good, encoding="utf-8")
    assert not any("release:" in i["message"] for i in sp.readiness(ruled, story))


@pytest.mark.parametrize("failed", [rp.CHANGELOG, rp.PLAN])
def test_close_version_recovers_each_write(ruled, monkeypatch, failed):  # DEV-370 AC-2
    from agtoosa.workflow import release_transaction as rt

    story = spec(ruled, "Fix the export")["story"]
    finish(ruled, story)
    original = {path: (ruled / path).read_bytes() for path in (rp.CHANGELOG, rp.PLAN)}
    publish = rt._publish

    def fail_once(path, *args):
        publish(path, *args)
        if path == ruled / failed:
            monkeypatch.setattr(rt, "_publish", publish)
            raise OSError("interrupted")

    monkeypatch.setattr(rt, "_publish", fail_once)
    with pytest.raises(rp.ReleaseError, match="interrupted"):
        rp.close_version(ruled, "0.3.2")
    assert all((ruled / path).read_bytes() == data for path, data in original.items())
    rp.close_version(ruled, "0.3.2")
    assert (ruled / rp.CHANGELOG).read_bytes().count(b"## 0.3.2 - ") == 1
    assert (ruled / rp.PLAN).read_bytes().count(b"| 0.3.2 | Released") == 1


def test_a_version_closes_only_when_its_stories_are_done(ruled, capsys):  # DEV-343 AC-8 AC-9
    first, second = spec(ruled, "Fix the export")["story"], spec(ruled, "Fix the import")["story"]
    finish(ruled, first)
    log, plan = (ruled / "CHANGELOG.md").read_text(encoding="utf-8"), (ruled / rp.PLAN).read_text(encoding="utf-8")
    code, out = cli(capsys, ruled, "ship", "0.3.2")
    assert code == 1 and f"{second} is not finished" in out
    assert (ruled / "CHANGELOG.md").read_text(encoding="utf-8") == log and (ruled / rp.PLAN).read_text(encoding="utf-8") == plan
    assert nr.decide(ruled).story.id == second

    finish(ruled, second)
    (ruled / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "0.3.1"\n', encoding="utf-8")
    log = ruled / "CHANGELOG.md"
    log.write_text(log.read_text(encoding="utf-8").replace("# Changelog\n", "# Changelog\n\n## Unreleased\n\n- a loose note\n", 1), encoding="utf-8")
    step = nr.decide(ruled)
    assert (step.phase, step.command) == ("ship", ["ship", "0.3.2", "--readiness"])
    code, out = cli(capsys, ruled, "ship", "v0.3.2", "--readiness")
    assert code == 0 and "pyproject.toml says 0.3.1" in out and "(unreleased)" in log.read_text(encoding="utf-8")

    code, out = cli(capsys, ruled, "ship", "0.3.2", "--json")
    done = json.loads(out)
    assert code == 0 and done["stories"] == [first, second] and done["tag"].startswith("git tag v0.3.2")
    text = log.read_text(encoding="utf-8")
    body = text[text.index("## 0.3.2 - "):text.index("## 0.3.1 - ")]
    assert all(part in body for part in (first, second, "a loose note")) and "(unreleased)" not in text
    assert text.index("## Unreleased") < text.index("## 0.3.2 - ") and text.endswith("- old\n")
    assert f"| 0.3.2 | Released | {done['date']} | 2 of 2 stories done | {first}, {second} |" in (ruled / rp.PLAN).read_text(encoding="utf-8")
    assert git(ruled, "tag") == "" and str(rp.current(ruled)) == "0.3.2"
    assert "already released" in cli(capsys, ruled, "ship", "0.3.2")[1]


def test_a_version_needs_a_plan_row_and_changelog_entries(ruled, capsys):  # DEV-343 AC-8
    assert "not a planned version" in cli(capsys, ruled, "ship", "0.9.0")[1]
    assert "has no entries" in cli(capsys, ruled, "ship", "0.3.2")[1]
    assert cli(capsys, ruled, "ship", "0.3.2", "--deploy")[0] == 1


def test_a_release_dated_by_hand_counts_as_released(ruled):  # DEV-343 AC-8
    log = ruled / "CHANGELOG.md"
    log.write_text(log.read_text(encoding="utf-8").replace("## 0.3.1", "## 0.3.2 - 2026-02-03\n\n- by hand\n\n## 0.3.1"), encoding="utf-8")
    rp.refresh_table(ruled)
    assert "| 0.3.2 | Released | 2026-02-03 |" in (ruled / rp.PLAN).read_text(encoding="utf-8") and rp.planned(ruled) == []


def test_plan_health_and_status_show_versions(ruled, capsys):  # DEV-343 AC-9
    story = spec(ruled, "Fix the export")["story"]
    assert ph.factor_versions(ruled).value == 1.0
    path = sa.find_spec(ruled, story)
    path.write_text(rp.set_header(path.read_text(encoding="utf-8"), "Change", "breaking"), encoding="utf-8")
    factor = ph.factor_versions(ruled)
    assert factor.value == 0.0 and factor.items[0]["fix"] == f"agtoosa release plan next {story}"
    assert po.overview(ruled)["releases"] == [{"version": "0.3.2", "done": 0, "stories": [story]}]
    assert "0.3.2: 0 of 1 stories done" in cli(capsys, ruled, "status", "plan")[1]


def test_the_releases_table_does_not_confuse_other_plan_readers(ruled):  # DEV-343 AC-5
    from agtoosa.workflow import plan_sync, spec_quality
    story = spec(ruled, "Fix the export")["story"]
    assert spec_quality.analyze(ruled, story) == []
    assert [r["id"] for r in ph.parse_plan(ruled)["rows"]] == [story]
    assert set(plan_sync.collect(ruled)) == {story} and nr.load_stories(ruled)[story].queue_rank == 1


def test_the_slash_commands_ask_for_and_name_the_version():  # DEV-343 AC-10
    bodies = {w.name: w.body for w in ws.WORKFLOWS}
    assert "Ask which version comes first" in bodies["ag-plan"] and "agtoosa release rule --first" in bodies["ag-plan"]
    assert "target version" in bodies["ag-plan"] and "agtoosa release" in bodies["ag-status"]
    assert "agtoosa ship <version> --readiness" in bodies["ag-ship"] and "Publishing the version is part of shipping" in bodies["ag-ship"]  # DEV-405 AC-1
