"""Local test passes are reused only for identical inputs (DEV-413)."""

import json
import subprocess

import pytest

from agtoosa.workflow import testing_scope as ts

RECORD = ".agtoosa/test-scope.json"


def put(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    put(tmp_path, ".gitignore", ".agtoosa/\n__pycache__/\n.pytest_cache/\n")
    put(tmp_path, "calc.py", "def one():\n    return 1\n")
    put(tmp_path, "docs/guide.md", "guide\n")
    put(tmp_path, "CHANGELOG.md", "log\n")
    put(tmp_path, "tests/test_calc.py", "from pathlib import Path\nfrom calc import one\n\ndef test_one():\n"
                                        "    assert one() == 1 and Path('docs/guide.md').is_file()\n")
    put(tmp_path, "conftest.py", "")
    return tmp_path


def run(root):
    return ts.run_tests(root, ["tests/test_calc.py"], quiet=True)


def test_an_identical_second_request_is_reported_as_reused(repo):
    # DEV-413 AC-3
    assert run(repo) == {"ran": True, "exit_code": 0}
    assert run(repo) == {"ran": False, "reused": True, "exit_code": 0}
    put(repo, "CHANGELOG.md", "unrelated\n")
    assert run(repo)["reused"]


@pytest.mark.parametrize("rel, text", [("calc.py", "def one():\n    return 1  # edited\n"), ("docs/guide.md", "changed\n"),
                                       (".agtoosa/policy.yml", "mode: strict\n"), ("conftest.py", "# edited\n"),
                                       ("settings.toml", "a = 1\n")])
def test_a_relevant_change_forces_a_new_run(repo, rel, text):
    # DEV-413 AC-3
    run(repo)
    put(repo, rel, text)
    assert run(repo)["ran"]


def test_a_different_environment_forces_a_new_run(repo, monkeypatch):
    # DEV-413 AC-3
    run(repo)
    monkeypatch.setattr(ts, "_environment", lambda python: "other interpreter")
    assert run(repo)["ran"]


@pytest.mark.parametrize("body", ["def test_one():\n    assert False\n",
                                  "import pytest\n\ndef test_one():\n    pytest.skip('no')\n\ndef test_two():\n    pass\n",
                                  "from pathlib import Path\n\ndef test_one():\n    Path('calc.py').write_text('# mid-run')\n"])
def test_failures_skips_and_mid_run_edits_are_never_a_pass(repo, body):
    # DEV-413 AC-4
    put(repo, "tests/test_calc.py", body)
    run(repo)
    assert not (repo / RECORD).exists()


def test_incomplete_identity_and_malformed_or_old_records_are_not_reused(repo, monkeypatch):
    # DEV-413 AC-4
    run(repo)
    assert json.loads((repo / RECORD).read_text(encoding="utf-8"))["scope"] == "local"
    for bad in ("not json", "[]", json.dumps({"passed": ts.fingerprint(repo, [ts._python(repo), "-m", "pytest", "-q", "tests/test_calc.py"])})):
        put(repo, RECORD, bad)
        assert run(repo)["ran"]
    monkeypatch.setattr(ts, "_environment", lambda python: "")
    assert run(repo)["ran"] and run(repo)["ran"]
