"""Related tests for a whole branch, and no second run of a pass on the same code.

- DEV-399 AC-2: test_the_branch_and_uncommitted_files_both_count, test_a_deleted_test_or_a_helper_is_not_run,
  test_an_unknown_base_is_unknown
- DEV-399 AC-3: test_a_pass_is_not_repeated_until_the_code_changes, test_a_failure_is_never_remembered,
  test_nothing_to_run_starts_nothing
"""

import json
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import testing_scope as ts

from test_change_base import commit, git, write

GOOD = "from pathlib import Path\n\n\ndef test_it():\n    with Path('runs.log').open('a') as log:\n        log.write('x')\n    assert {}\n"


@pytest.fixture
def branch(tmp_path: Path, monkeypatch) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, ".gitignore", ".agtoosa/\nruns.log\n__pycache__/\n.pytest_cache/\n")
    write(tmp_path, "docs/a.md")
    write(tmp_path, "tests/test_gone.py", "")
    commit(tmp_path, "base")
    git(tmp_path, "switch", "-qc", "feat")
    write(tmp_path, "pkg/alpha.py", "A = 1\n")
    write(tmp_path, "tests/test_alpha.py", GOOD.format(True))
    commit(tmp_path, "alpha")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def runs(root: Path) -> int:
    log = root / "runs.log"
    return len(log.read_text(encoding="utf-8")) if log.exists() else 0


def scope(*extra: str) -> int:
    return main(["test", "scope", "--base-ref", "main", *extra])


def test_the_branch_and_uncommitted_files_both_count(branch):
    assert ts.decide(branch)["reason"] == "nothing changed"
    write(branch, "pkg/beta.py")
    write(branch, "tests/test_beta.py", "")
    found = ts.decide(branch, base_ref="main")
    assert found["verdict"] == "required" and found["tests"] == ["tests/test_alpha.py", "tests/test_beta.py"]


def test_a_deleted_test_or_a_helper_is_not_run(branch):
    (branch / "tests/test_gone.py").unlink()
    write(branch, "tests/conftest.py", "")
    assert ts.decide(branch, base_ref="main")["tests"] == ["tests/test_alpha.py"]


def test_an_unknown_base_is_unknown(branch, capsys):
    assert main(["test", "scope", "--base-ref", "no-such-ref", "--run"]) == 2
    assert "unknown" in capsys.readouterr().out and runs(branch) == 0


def test_a_pass_is_not_repeated_until_the_code_changes(branch, capsys):
    assert scope("--run") == 0 and runs(branch) == 1
    write(branch, "docs/a.md", "only words\n")
    assert scope("--run") == 0 and runs(branch) == 1
    assert "already passed on exactly this code" in capsys.readouterr().out
    write(branch, "pkg/alpha.py", "A = 2\n")
    assert scope("--run") == 0 and runs(branch) == 2
    write(branch, "settings.toml", "a = 1\n")
    capsys.readouterr()
    assert scope("--run", "--json") == 0 and runs(branch) == 3
    assert json.loads(capsys.readouterr().out)["result"] == {"ran": True, "exit_code": 0}


def test_a_failure_is_never_remembered(branch):
    write(branch, "tests/test_alpha.py", GOOD.format(False))
    assert scope("--run") == 1 and scope("--run") == 1
    assert runs(branch) == 2 and not (branch / ".agtoosa/test-scope.json").exists()


def test_nothing_to_run_starts_nothing(branch):
    git(branch, "switch", "-q", "main")
    write(branch, "docs/a.md", "only words\n")
    assert scope("--run") == 0 and runs(branch) == 0


def test_no_linked_test_is_reported_as_missing_and_fallbacks_say_why(branch):
    # DEV-411 AC-3
    found = ts.decide(branch, base_ref="main")
    assert found["tests"] == ["tests/test_alpha.py"] and found["coverage"] == "linked"
    (branch / "tests/test_alpha.py").unlink()
    bare = ts.decide(branch, base_ref="main")
    assert bare["coverage"] == "missing" and "not a pass" in bare["reason"] and bare["risk"]["level"] != "quick"
    assert "chosen by file name because" in ts.decide(branch)["reason"] or ts.decide(branch)["chosen_by"] == "graph"


def test_a_broader_edit_is_classified_again_and_keeps_the_gates(branch):
    # DEV-411 AC-4
    assert ts.decide(branch, ["pkg/alpha.py"])["risk"]["level"] == "standard"
    grown = ts.decide(branch, ["pkg/alpha.py", "pkg/auth.py"])["risk"]
    assert grown["level"] == "critical"
    assert {"architecture_review", "independent_ci", "authorization_for_external_effects"} <= set(grown["checks"])
