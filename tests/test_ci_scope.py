"""CI does as much as the change needs, and one check sums it up.

- DEV-400 AC-1: test_only_documents_and_the_formula_are_light, test_anything_unclear_runs_everything,
  test_code_moved_into_docs_is_a_code_change
- DEV-400 AC-2: test_a_commit_is_compared_with_the_last_green_one
- DEV-400 AC-3: test_every_test_file_is_in_exactly_one_shard
- DEV-400 AC-4: test_the_verdict_needs_every_job_that_should_have_run, test_the_workflow_uses_the_scope_and_one_verdict
- DEV-400 AC-5: test_open_pull_requests_keep_their_checks
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

from test_change_base import commit, git, write

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ci_scope", ROOT / "scripts/ci_scope.py")
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)


@pytest.fixture
def pull(tmp_path: Path, monkeypatch):
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "pkg/a.py", "A = 1\n" * 20)
    base = commit(tmp_path, "base")
    git(tmp_path, "switch", "-qc", "feat")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ci, "green_commits", lambda *_a: set())

    def mode(event="pull_request"):
        return ci.decide({"EVENT": event, "BASE_SHA": base, "HEAD_SHA": git(tmp_path, "rev-parse", "HEAD"),
                          "GITHUB_REPOSITORY": "o/r", "HEAD_BRANCH": "feat"})
    return tmp_path, mode


@pytest.mark.parametrize("path,mode", [
    ("docs/specs/a b é.md", "light"), ("Formula/agtoosa.rb", "light"), ("README.md", "light"),
    ("pkg/b.py", "full"), ("pyproject.toml", "full"), (".github/workflows/x.yml", "full"), ("tests/test_x.py", "full"),
    (".agents/skills/ag/SKILL.md", "full"), ("docsy/a.md", "full")])
def test_only_documents_and_the_formula_are_light(pull, path, mode):
    root, decide = pull
    write(root, "docs/plan.md")
    write(root, path)
    commit(root, "change")
    assert decide() == mode
    assert decide("push") == "full"


def test_code_moved_into_docs_is_a_code_change(pull):
    root, decide = pull
    (root / "docs").mkdir()
    git(root, "mv", "pkg/a.py", "docs/a.py")
    commit(root, "move")
    assert decide() == "full"


def test_a_commit_is_compared_with_the_last_green_one(pull, monkeypatch):
    root, decide = pull
    write(root, "pkg/b.py")
    code = commit(root, "code")
    write(root, "docs/archive.md")
    archive = commit(root, "archive")
    assert decide() == "full"  # nothing passed yet
    monkeypatch.setattr(ci, "green_commits", lambda *_a: {"f" * 40})
    assert decide() == "full"  # a commit that is not part of this pull request proves nothing
    monkeypatch.setattr(ci, "green_commits", lambda *_a: {archive})
    assert decide() == "full"  # nor does an earlier run of this same commit
    monkeypatch.setattr(ci, "green_commits", lambda *_a: {code})
    assert decide() == "light"
    write(root, "pkg/b.py", "late fix\n")
    commit(root, "fix")
    assert decide() == "full"


def test_anything_unclear_runs_everything(pull, monkeypatch, capsys):
    root, decide = pull
    assert decide() == "full"  # no change at all
    write(root, "docs/a.md")
    commit(root, "docs")

    def offline(*_a):
        raise subprocess.CalledProcessError(1, "gh")
    monkeypatch.setattr(ci, "green_commits", offline)
    assert decide() == "light"  # the whole pull request is documents, whatever passed before
    for name in ("BASE_SHA", "HEAD_SHA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("EVENT", "pull_request")
    assert ci.main(["scope"]) == 0
    monkeypatch.setenv("BASE_SHA", "0" * 40)
    monkeypatch.setenv("HEAD_SHA", "1" * 40)
    assert ci.main(["scope"]) == 0
    assert capsys.readouterr().out == 'mode=full\npythons=["3.11", "3.13"]\n' * 2


def test_every_test_file_is_in_exactly_one_shard(tmp_path, capsys):
    every = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test_*.py"))
    for n in range(1, 5):
        assert ci.main(["shard", f"{n}/4"]) == 0
    assert sorted(capsys.readouterr().out.split()) == every
    files = [tmp_path / f"test_{n}.py" for n in range(7)]
    for n, path in enumerate(files):
        path.write_text("def test_x(): pass\n" * n, encoding="utf-8")
    parts = [ci.shard(files, n, 3) for n in (1, 2, 3)]
    assert sorted(sum(parts, [])) == files and all(parts)
    with pytest.raises(ValueError):
        ci.shard(files, 4, 3)


def results(**changes):
    jobs = dict.fromkeys(("scope", "pytest", "windows", "grammars", "lint"), "success")
    return {job: {"result": result} for job, result in {**jobs, **changes}.items()}


def test_the_verdict_needs_every_job_that_should_have_run(monkeypatch, capsys):
    skipped = results(windows="skipped", grammars="skipped")
    assert ci.verdict(results(), "full") == {} and ci.verdict(skipped, "light") == {}
    assert set(ci.verdict(skipped, "full")) == {"windows", "grammars"}
    for mode in ("full", "light"):
        for job in results():
            for bad in ("failure", "cancelled"):
                assert ci.verdict(results(**{job: bad}), mode) == {job: bad}
        assert set(ci.verdict(results(pytest="skipped"), mode)) == {"pytest"}
    assert ci.verdict(results(), "") and ci.verdict({}, "light")
    monkeypatch.setenv("NEEDS", '{"scope": {"result": "failure"}}')
    assert ci.main(["verdict"]) == 1 and "Some jobs did not pass" in capsys.readouterr().out


def test_the_workflow_uses_the_scope_and_one_verdict():
    text = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    last = text.split("\n  passed:\n", 1)[1]
    assert "name: Tests passed" in last and "if: always()" in last and "ci_scope.py verdict" in last
    assert "needs: [scope, pytest, windows, grammars, lint]" in last
    assert "group: tests-${{ github.event.pull_request.number || github.run_id }}" in text  # main runs never share a group
    assert "write" not in text.split("jobs:", 1)[0]


def test_open_pull_requests_keep_their_checks():
    text = (ROOT / ".github/workflows/agtoosa-pr-heal.yml").read_text(encoding="utf-8")
    assert "merge-tree --write-tree origin/main HEAD" in text and "merges cleanly, left alone" in text
    assert text.index("merges cleanly") < text.index("took in main")
    guide = (ROOT / "docs/merge-driver.md").read_text(encoding="utf-8")
    assert all(f"`{check}`" in guide for check in ("Tests passed", "Verify Architectural Invariants", "verify"))
