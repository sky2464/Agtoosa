"""CI runs the tests a change can break, and one check sums it up.

- DEV-400 AC-1, DEV-401 AC-3: test_a_pull_request_runs_only_linked_tests, test_the_test_setup_runs_everything,
  test_anything_unclear_runs_everything
- DEV-400 AC-2: test_a_commit_is_compared_with_the_last_green_one
- DEV-400 AC-3: test_every_test_file_is_in_exactly_one_shard
- DEV-400 AC-4: test_the_verdict_needs_every_job_that_should_have_run, test_the_workflow_uses_the_scope_and_one_verdict
- DEV-400 AC-5: test_open_pull_requests_keep_their_checks
- DEV-401 AC-4: test_main_runs_everything_after_a_code_change, test_a_broken_main_asks_everything_of_a_pull_request
"""

import importlib.util
import json
import re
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
    write(tmp_path, "pyproject.toml", 'version = "1"\n[tool]\n')
    base = commit(tmp_path, "base")
    git(tmp_path, "switch", "-qc", "feat")
    monkeypatch.chdir(tmp_path)
    asked = []
    monkeypatch.setattr(ci, "select", lambda start: asked.append(start) or ["tests/test_a.py::test_x"])
    finished = {"push": [], "pull_request": []}
    monkeypatch.setattr(ci, "runs", lambda repo, event, branch: finished[event])

    def plan(event="pull_request"):
        return ci.decide({"EVENT": event, "BASE_SHA": base, "HEAD_SHA": git(tmp_path, "rev-parse", "HEAD"),
                          "GITHUB_REPOSITORY": "o/r", "HEAD_BRANCH": "feat"})
    return tmp_path, plan, finished, asked


def done(sha, conclusion="success"):
    return [{"head_sha": sha, "conclusion": conclusion}]


@pytest.mark.parametrize("path,text,windows,grammars", [
    ("docs/specs/a b é.md", "x\n", False, False), ("Formula/agtoosa.rb", "x\n", False, False), ("pkg/b.py", "x = 1\n", False, False),
    ("pkg/b.py", "import os\nx = os.name\n", False, False), ("install.ps1", "x\n", False, False),
    ("agtoosa/parser/b.py", "x = 1\n", False, True)])
def test_a_pull_request_runs_only_linked_tests(pull, path, text, windows, grammars):
    root, plan, _finished, _asked = pull
    write(root, path, text)
    commit(root, "change")
    found = plan()
    assert (found["mode"], found["tests"], found["pythons"]) == ("related", ["tests/test_a.py::test_x"], ["3.13"])
    assert (found["windows"], found["grammars"]) == (windows, grammars)


def test_no_linked_test_means_no_test_job(pull, monkeypatch):  # DEV-401 AC-3
    root, plan, _finished, _asked = pull
    monkeypatch.setattr(ci, "select", lambda start: [])
    write(root, "install.ps1")
    commit(root, "change")
    assert plan() == ci.plan("related", [], False, False)


@pytest.mark.parametrize("path,text,mode", [
    ("tests/conftest.py", "x = 1\n", "full"), (".github/workflows/pytest.yml", "on: push\n", "full"), ("scripts/ci_scope.py", "x = 1\n", "full"),
    ("pyproject.toml", 'version = "1"\n[tool]\na = 1\n', "full"), ("pyproject.toml", 'version = "2"\n[tool]\n', "related")])
def test_the_test_setup_runs_everything(pull, path, text, mode):
    root, plan, _finished, _asked = pull
    write(root, path, text)
    commit(root, "change")
    assert plan()["mode"] == mode


def test_a_commit_is_compared_with_the_last_green_one(pull):
    root, plan, finished, asked = pull
    base = git(root, "rev-parse", "HEAD")
    write(root, "pkg/b.py")
    code = commit(root, "code")
    write(root, "docs/archive.md")
    archive = commit(root, "archive")
    for sha, start in (("f" * 40, base), (archive, base), (code, code)):  # a foreign commit or this one proves nothing
        finished["pull_request"] = done(sha)
        plan()
        assert asked[-1] == start
    finished["pull_request"] = done(code, "failure")
    plan()
    assert asked[-1] == base


def test_main_runs_everything_after_a_code_change(pull):
    root, plan, finished, _asked = pull
    assert plan("push")["mode"] == "full"
    green = git(root, "rev-parse", "HEAD")
    finished["push"] = done(green)
    write(root, "docs/a.md")
    commit(root, "docs")
    assert plan("push")["mode"] == "related"
    write(root, "pkg/a.py", "A = 2\n")
    commit(root, "code")
    assert plan("push")["mode"] == "full" and plan("workflow_dispatch")["mode"] == "full"


def test_a_broken_main_asks_everything_of_a_pull_request(pull):
    root, plan, finished, _asked = pull
    write(root, "pkg/b.py")
    commit(root, "code")
    finished["push"] = done("a" * 40, "failure") + done("b" * 40)
    assert plan()["mode"] == "full"
    finished["push"].reverse()
    assert plan()["mode"] == "related"


def test_anything_unclear_runs_everything(pull, monkeypatch, capsys):
    root, plan, _finished, _asked = pull
    assert plan()["mode"] == "full"  # no change at all
    write(root, "pkg/b.py")
    head = commit(root, "code")
    monkeypatch.setattr(ci, "select", lambda start: None)
    assert plan()["mode"] == "full"
    for key, value in {"EVENT": "pull_request", "HEAD_SHA": head, "GITHUB_REPOSITORY": "o/r", "HEAD_BRANCH": "feat", "BASE_SHA": "0" * 40}.items():
        monkeypatch.setenv(key, value)
    capsys.readouterr()
    assert ci.main(["scope", "out.txt"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "mode=full" in out and "any=true" in out and 'pythons=["3.11", "3.13"]' in out and "shards=[1, 2, 3, 4]" in out
    assert (root / "out.txt").read_text(encoding="utf-8") == "tests\n"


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


def results(mode="full", flags="true", **changes):
    jobs = dict.fromkeys(("scope", "pytest", "windows", "grammars", "lint"), "success")
    needs = {job: {"result": result, "outputs": {}} for job, result in {**jobs, **changes}.items()}
    needs["scope"]["outputs"] = {"mode": mode, "any": "true", "windows": flags, "grammars": flags}
    return needs


def test_the_verdict_needs_every_job_that_should_have_run(monkeypatch, capsys):
    skipped = {"windows": "skipped", "grammars": "skipped"}
    assert ci.verdict(results()) == {} and ci.verdict(results("related", "false", **skipped)) == {}
    assert ci.verdict(results(**skipped)) == skipped
    for mode, flags in (("full", "true"), ("related", "false")):
        for job in results():
            for bad in ("failure", "cancelled"):
                assert ci.verdict(results(mode, flags, **{job: bad})) == {job: bad}
        assert set(ci.verdict(results(mode, flags, pytest="skipped"))) == {"pytest"}
    none = results("related", "false", pytest="skipped", **skipped)
    none["scope"]["outputs"]["any"] = "false"
    assert ci.verdict(none) == {} and ci.verdict(results("")) and ci.verdict({})
    monkeypatch.setenv("NEEDS", json.dumps({"scope": {"result": "failure"}}))
    assert ci.main(["verdict"]) == 1 and "Some jobs did not pass" in capsys.readouterr().out


def test_the_workflow_uses_the_scope_and_one_verdict():
    text = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    last = text.split("\n  passed:\n", 1)[1]
    assert "name: Tests passed" in last and "if: always()" in last and "ci_scope.py verdict" in last
    assert "needs: [scope, pytest, windows, grammars, lint, dependencies]" in last
    assert "group: tests-${{ github.event.pull_request.number || github.run_id }}" in text  # main runs never share a group
    assert "write" not in text.split("jobs:", 1)[0]
    assert text.count('pytest -q -n auto --dist loadfile "@tests.txt"') == 2 and "agtoosa graph build" in text  # DEV-401 AC-3


def test_a_known_vulnerability_blocks_the_pull_request():
    text = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    job = text[text.index("\n  dependencies:\n"):text.index("\n  passed:\n")]
    assert "if: github.event_name == 'pull_request'" in job and "actions/dependency-review-action@" in job
    assert "fail-on-severity: low" in job and "fail-on-scopes: runtime, development, unknown" in job
    assert "warn-only" not in job and "continue-on-error" not in job
    needs = {name: {"result": "success"} for name in ("pytest", "windows", "grammars", "lint")}
    needs["scope"] = {"result": "success", "outputs": {"mode": "full"}}
    assert set(ci.verdict({**needs, "dependencies": {"result": "failure"}})) == {"dependencies"}
    assert ci.verdict({**needs, "dependencies": {"result": "skipped"}}) == {}  # main has no pull request to compare


def test_every_lockfile_gets_weekly_updates():
    config = (ROOT / ".github/dependabot.yml").read_text(encoding="utf-8")
    found = set(re.findall(r"package-ecosystem: (\S+)\n\s+directory: (\S+)", config))
    assert found == {("uv", "/"), ("npm", "/video"), ("github-actions", "/")}
    locks = subprocess.run(["git", "ls-files", "*uv.lock", "*package-lock.json"], cwd=ROOT, capture_output=True, text=True, check=True)
    assert set(locks.stdout.split()) == {"uv.lock", "video/package-lock.json"}


def test_open_pull_requests_keep_their_checks():
    text = (ROOT / ".github/workflows/agtoosa-pr-heal.yml").read_text(encoding="utf-8")
    assert "merge-tree --write-tree origin/main HEAD" in text and "merges cleanly, left alone" in text
    assert text.index("merges cleanly") < text.index("took in main")
    guide = (ROOT / "docs/merge-driver.md").read_text(encoding="utf-8")
    assert all(f"`{check}`" in guide for check in ("Tests passed", "Verify Architectural Invariants", "verify"))


def test_windows_never_blocks_a_pull_request(pull):
    # DEV-421 AC-1
    root, plan, _finished, _asked = pull
    write(root, "install.ps1", "x\n")
    commit(root, "change")
    assert plan()["windows"] is False
    needs = {job: {"result": "success"} for job in ("pytest", "grammars", "lint")}
    needs["windows"] = {"result": "skipped"}
    needs["scope"] = {"result": "success", "outputs": {"mode": "full", "any": "true", "windows": "false", "grammars": "true"}}
    assert ci.verdict(needs) == {}
    bench = (ROOT / ".github/workflows/agtoosa-benchmark.yml").read_text(encoding="utf-8")
    assert "continue-on-error: true" in bench


def test_windows_and_benchmark_run_on_main_after_merge(pull):
    # DEV-421 AC-2
    _root, plan, _finished, _asked = pull
    assert plan("push")["windows"] is True and plan("push")["shards"] == [1, 2, 3, 4]
    bench = (ROOT / ".github/workflows/agtoosa-benchmark.yml").read_text(encoding="utf-8")
    assert "push:\n    branches: [main]" in bench and "github.event.before" in bench


def test_linux_lint_and_architecture_gate_stay_required():
    # DEV-421 AC-3
    tests = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    assert "needs: [scope, pytest, windows, grammars, lint, dependencies]" in tests and "name: Tests passed" in tests
    assert {"scope", "pytest", "lint"} <= ci.ALWAYS | {"pytest"}
    gate = (ROOT / ".github/workflows/agtoosa-ci-gate.yml").read_text(encoding="utf-8")
    review = gate[gate.index("  architecture-review:"):gate.index("  action-in-another-repo:")]
    assert "pull_request:" in gate and "continue-on-error" not in review
