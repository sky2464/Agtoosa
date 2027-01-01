"""The project graph names the single tests a change can break.

- DEV-401 AC-1: test_a_changed_function_reaches_its_tests_only, test_a_command_reaches_the_tests_that_run_it,
  test_a_changed_constant_reaches_its_users, test_a_file_reaches_the_tests_that_read_it, test_a_helper_reaches_its_tests
- DEV-401 AC-2: test_comments_and_unread_files_need_no_test, test_no_answer_falls_back_to_names, test_only_chosen_tests_run
"""

from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import testing_scope as ts

from test_change_base import commit, git, write

CODE = '''"""Core."""

LIMIT = 3


def low():
    return 1


def mid():
    return low()


def other():
    return 2


def capped():
    return LIMIT
'''
CLI = '''from pkg import core


def cmd_show(args):
    return core.other()


def main(argv):
    args = argv
    if args.command == "show":
        return cmd_show(args)
    return 0
'''
TESTS = '''from pathlib import Path

from pkg import core
from pkg.cli.app import main

ROOT = Path(__file__).resolve().parents[1]


def helper():
    return 1


def test_mid():
    assert core.mid() == 1


def test_capped():
    assert core.capped() == 3


def test_show():
    main(["-C", "x", "show", "now"])


def test_list():
    main(["list", "show"])


def test_guide():
    assert (ROOT / "docs/guide.md").read_text()


def test_writes_a_guide(tmp_path):
    (tmp_path / "guide.md").write_text("x")


def test_helped():
    assert helper() == 1


def test_scan():
    assert list(ROOT.rglob("*.py"))
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, ".gitignore", ".agtoosa/\n__pycache__/\n.pytest_cache/\n")
    for name, text in {"pkg/__init__.py": "", "pkg/cli/__init__.py": "", "pkg/core.py": CODE, "pkg/cli/app.py": CLI,
                       "tests/test_core.py": TESTS, "docs/guide.md": "a\n", "docs/unread.md": "a\n"}.items():
        write(tmp_path, name, text)
    commit(tmp_path, "base")
    monkeypatch.chdir(tmp_path)
    assert main(["graph", "build"]) == 0
    return tmp_path


def chosen(root: Path, name: str, old: str, new: str) -> set:
    path = root / name
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    found = ts.decide(root)
    assert found["chosen_by"] == "graph", found
    return {t.split("::")[1] for t in found["tests"]}


def test_a_changed_function_reaches_its_tests_only(project):
    assert chosen(project, "pkg/core.py", "return 1", "return 1 + 0") == {"test_mid", "test_scan"}


def test_a_command_reaches_the_tests_that_run_it(project):
    assert chosen(project, "pkg/core.py", "return 2", "return 4") == {"test_show", "test_scan"}


def test_a_changed_constant_reaches_its_users(project):
    assert chosen(project, "pkg/core.py", "LIMIT = 3", "LIMIT = 4") == {"test_capped", "test_scan"}


def test_a_file_reaches_the_tests_that_read_it(project):
    assert chosen(project, "docs/guide.md", "a", "b") == {"test_guide"}


def test_a_helper_reaches_its_tests(project):
    assert chosen(project, "tests/test_core.py", "    return 1\n", "    return 1 * 1\n") == {"test_helped", "test_scan"}


def test_comments_and_unread_files_need_no_test(project, capsys):
    assert chosen(project, "docs/unread.md", "a", "b") == set()
    assert chosen(project, "pkg/core.py", "LIMIT = 3", "LIMIT = 3  # as agreed") == set()
    assert main(["test", "scope", "--run"]) == 0
    assert "not needed" in capsys.readouterr().out


def test_no_answer_falls_back_to_names(project):
    write(project, "web/app.js", "x\n")
    found = ts.decide(project)
    assert found["chosen_by"] == "names" and "web/app.js" in found["note"] and found["verdict"] == "required"
    (project / "web/app.js").unlink()
    write(project, "tests/conftest.py", "x = 1\n")
    assert "conftest.py shapes every test" in ts.decide(project)["note"]
    (project / "tests/conftest.py").unlink()
    write(project, "pkg/core.py", CODE.replace("return 1", "return 5"))
    (project / ".agtoosa/graph.db").unlink()
    found = ts.decide(project)
    assert found["tests"] == ["tests/test_core.py"] and "no project graph" in found["note"]


def test_only_chosen_tests_run(project, monkeypatch):
    write(project, "pkg/core.py", CODE.replace("return 1", "return 1 + 0"))
    ran = []
    monkeypatch.setattr(ts.subprocess, "run", lambda argv, real=ts.subprocess.run, **k: ran.append(argv) or real(argv, **k))
    assert main(["test", "scope", "--run"]) == 0
    started = [a for a in ran if "pytest" in a]
    assert len(started) == 1 and sorted(started[0][-2:]) == ["tests/test_core.py::test_mid", "tests/test_core.py::test_scan"]
