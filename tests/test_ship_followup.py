"""What is left after shipping (DEV-431)."""

import json
import subprocess

import pytest

from agtoosa.workflow import ship_followup as sf

CHECK = {"workflowName": "Tests", "name": "lint", "conclusion": "SUCCESS", "startedAt": "2027-01-02T10:00:00Z"}


def release(version, latest=True):
    return {"tagName": f"v{version}", "isLatest": latest, "publishedAt": "2027-01-01T00:00:00Z"}


def run(conclusion, status="completed", **more):
    return {"workflowName": "Publish", "status": status, "conclusion": conclusion, "event": "push",
            "createdAt": "2027-01-02T00:00:00Z", **more}


@pytest.fixture
def project(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.0.0"\n', encoding="utf-8")
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/release.yml").write_text("name: Publish\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "work", str(tmp_path)], check=True)
    return tmp_path


def gh(pr=None, releases=(release("1.0.0"),), main="1.0.0", runs=(), formula="1.0.0", fail=None):
    """Recorded answers; ``fail`` maps a subcommand such as "release" to (code, text)."""
    calls = []

    def runner(argv, text):
        calls.append(argv)
        area = argv[1]
        if fail and area in fail:
            return fail[area]
        if area == "repo":
            return 0, json.dumps({"nameWithOwner": "acme/shop", "defaultBranchRef": {"name": "main"}})
        if area == "pr":
            return (0, json.dumps(pr)) if pr else (1, 'no pull requests found for branch "work"')
        if area == "release":
            return 0, json.dumps(list(releases))
        if area == "run":
            return 0, json.dumps(list(runs))
        return 0, f'  version "{formula}"\n' if "/Formula/" in argv[-1] else f'[project]\nversion = "{main}"\n'
    runner.calls = calls
    return runner


def pull(*checks, state="OPEN"):
    return {"number": 7, "state": state, "statusCheckRollup": list(checks)}


def test_failed_checks_are_named(project):
    # DEV-431 AC-1
    facts = sf.follow_up(project, gh(pull(CHECK, {**CHECK, "name": "pytest", "conclusion": "FAILURE"},
                                          {"context": "deploy", "state": "ERROR"})))
    assert facts["pull_request"]["state"] == "failed" and facts["pull_request"]["failed"] == ["deploy", "pytest"]
    assert "deploy, pytest" in sf.follow_up_text(facts) and "Next: Fix them" in sf.follow_up_text(facts)


def test_a_rerun_replaces_the_failed_result(project):
    # DEV-431 AC-1
    old = {**CHECK, "conclusion": "FAILURE", "startedAt": "2027-01-02T09:00:00Z"}
    for order in ([old, CHECK], [CHECK, old]):
        assert sf.follow_up(project, gh(pull(*order)))["pull_request"]["failed"] == []


@pytest.mark.parametrize("pr,state,findings", [
    (pull({**CHECK, "conclusion": "", "status": "IN_PROGRESS"}), "waiting", 1), (pull(CHECK), "waiting", 1),
    (pull(CHECK, state="MERGED"), "merged", 0), (pull(CHECK, state="CLOSED"), "none", 0), (None, "none", 0)])
def test_waiting_merged_and_no_pull_request(project, pr, state, findings):
    # DEV-431 AC-1
    facts = sf.follow_up(project, gh(pr))
    assert facts["pull_request"]["state"] == state and len(facts["findings"]) == findings and facts["unread"] == []


@pytest.mark.parametrize("runs,state", [
    ([], "pending"), ([run("success"), run("skipped")], "pending"), ([run("failure"), run("success")], "failed"),
    ([run("failure"), run(None, "in_progress")], "pending"),
    ([run("failure", event="pull_request"), run("failure", workflowName="Tests"),
      run("failure", createdAt="2026-12-01T00:00:00Z")], "pending")])
def test_an_unpublished_version_on_main_is_pending_or_failed(project, runs, state):
    # DEV-431 AC-2
    facts = sf.follow_up(project, gh(main="1.1.0", runs=runs))
    assert (facts["release"]["state"], facts["release"]["version"], facts["release"]["latest"]) == (state, "1.1.0", "1.0.0")
    assert [f["area"] for f in facts["findings"]] == ["release"]


def test_only_the_version_on_main_counts(project):
    # DEV-431 AC-2
    (project / "pyproject.toml").write_text('[project]\nversion = "2.0.0"\n', encoding="utf-8")
    facts = sf.follow_up(project, gh())
    assert facts["release"]["state"] == "published" and facts["findings"] == []


def test_a_project_without_releases_has_nothing_to_report(project):
    # DEV-431 AC-2
    (project / ".github/workflows/release.yml").unlink()
    assert sf.follow_up(project, gh(releases=[]))["release"]["state"] == "none"


def test_an_older_formula_names_the_finish_command(project):
    # DEV-431 AC-3
    (project / "Formula").mkdir()
    (project / "Formula/shop.rb").write_text('  version "0.9.0"\n', encoding="utf-8")
    facts = sf.follow_up(project, gh(formula="0.9.0"))
    assert facts["homebrew"] == {"state": "behind", "version": "0.9.0", "latest": "1.0.0"}
    assert "/ag ship --finish v1.0.0" in sf.follow_up_text(facts)
    # only this checkout is old: main already has the new formula
    assert sf.follow_up(project, gh(formula="1.0.0"))["homebrew"]["state"] == "current"


@pytest.mark.parametrize("answer,words", [((sf.NO_GH, ""), "not installed"), ((sf.TOO_SLOW, ""), "did not answer within"),
                                          ((4, "To get started, please run: gh auth login"), "gh auth login")])
def test_without_github_it_says_unknown_after_one_call(project, answer, words):
    # DEV-431 AC-4
    runner = gh(fail={"repo": answer})
    facts = sf.follow_up(project, runner)
    assert len(runner.calls) == 1 and words in facts["unread"][0] and facts["findings"] == []
    assert {facts[k]["state"] for k in ("pull_request", "release", "homebrew")} == {"unknown"}


def test_one_failed_or_odd_answer_leaves_the_rest_readable(project):
    # DEV-431 AC-4
    facts = sf.follow_up(project, gh(pull(CHECK), fail={"release": (0, "<html>")}))
    assert facts["release"]["state"] == "unknown" and facts["pull_request"]["state"] == "waiting" and len(facts["unread"]) == 1
    assert sf.follow_up(project, gh(pull("odd")))["pull_request"]["state"] == "unknown"


def test_the_real_runner_has_a_time_limit_and_no_shell(project, monkeypatch):
    # DEV-431 AC-4
    seen = {}

    def slow(argv, **options):
        seen.update(options, argv=argv)
        raise subprocess.TimeoutExpired(argv, options["timeout"])
    monkeypatch.setattr(sf.subprocess, "run", slow)
    assert sf.github_runner(project)(["gh", "repo", "view"], "") == (sf.TOO_SLOW, "")
    assert seen["timeout"] == sf.CALL_SECONDS and not seen.get("shell")

    def missing(*_, **__):
        raise FileNotFoundError("gh")
    monkeypatch.setattr(sf.subprocess, "run", missing)
    assert sf.github_runner(project)(["gh"], "") == (sf.NO_GH, "")


def test_every_call_only_reads_and_nothing_changes(project):
    # DEV-431 AC-5
    (project / "Formula").mkdir()
    (project / "Formula/shop.rb").write_text('  version "0.9.0"\n', encoding="utf-8")

    def files():
        return {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    before, runner = files(), gh(pull(CHECK), main="1.1.0", formula="0.9.0", runs=[run("failure")])
    sf.follow_up(project, runner)
    assert files() == before
    assert {tuple(c[1:3]) for c in runner.calls} == {("repo", "view"), ("pr", "view"), ("release", "list"), ("run", "list"), ("api", "-H")}
    assert all("-X" not in c and "--method" not in c and "-f" not in c and "-F" not in c for c in runner.calls)


def test_text_from_github_is_cleaned_and_secrets_are_hidden(project):
    # DEV-431 AC-5
    token = "ghp_" + "a1B2" * 9
    facts = sf.follow_up(project, gh(pull({**CHECK, "name": "bad\x1b[31m\u202e\n" + "x" * 200, "conclusion": "FAILURE"}),
                                     fail={"release": (1, f"bad token {token}")}))
    name = facts["pull_request"]["failed"][0]
    assert name.isprintable() and len(name) <= 80 and token not in json.dumps(facts) + sf.follow_up_text(facts)
