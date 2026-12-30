import datetime
import json

import pytest

from agtoosa.cli.main import main
from agtoosa.core import safe_write as sw
from agtoosa.security import approvals
from agtoosa.security import maintenance as mt
from agtoosa.workflow import adapters, hook_guard
from agtoosa.workflow import testing_scope as ts


# ---- DEV-184 ----
@pytest.mark.parametrize("rel,kind", [("docs/a.md", "docs"), ("README.md", "docs"), ("pyproject.toml", "config"),
                                       ("tests/test_x.py", "test"), ("src/test_helpers.py", "test"), ("src/x.py", "code"),
                                       ("Makefile", "code")])
def test_classify(rel, kind):
    assert ts.classify(rel) == kind


def test_docs_only_change_needs_no_tests(tmp_path):
    res = ts.decide(tmp_path, ["docs/a.md", "pyproject.toml"])
    assert res["verdict"] == "not needed" and res["run"] == ""


def test_code_change_requires_related_tests(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_widget.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (tmp_path / "tests/test_other.py").write_text("def test_b(): pass\n", encoding="utf-8")
    res = ts.decide(tmp_path, ["src/widget.py"])
    assert res["verdict"] == "required" and res["tests"] == ["tests/test_widget.py"] and "test_other" not in res["run"]


def test_import_fallback_and_full_suite_hint(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_all.py").write_text("from pkg.mod import f\n", encoding="utf-8")
    assert ts.decide(tmp_path, ["pkg/mod.py"])["tests"] == ["tests/test_all.py"]
    assert "full suite" in ts.decide(tmp_path, ["zzz/none.py"])["run"]


def test_ask_overrides_and_skip_is_explicit(tmp_path):
    assert ts.decide(tmp_path, ["docs/a.md"], ask=True)["verdict"] == "required"
    assert ts.decide(tmp_path, ["src/a.py"], skip=True)["verdict"] == "skipped"


def test_unknown_without_git_or_files(tmp_path):
    assert ts.decide(tmp_path)["verdict"] == "unknown"


# ---- DEV-185 ----
def test_framework_files_blocked_until_a_person_opens_a_window(tmp_path):
    ev = {"tool_name": "Write", "tool_input": {"file_path": ".claude/skills/agtoosa-review/SKILL.md", "content": "x"}}
    assert hook_guard.evaluate(ev, tmp_path).reason == "framework_file_protected"
    assert hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": "src/a.py", "content": "x"}}, tmp_path).allow
    mt.open_window(tmp_path, 30, "upgrade skills")
    assert hook_guard.evaluate(ev, tmp_path).allow


def test_window_expires_and_damaged_state_is_closed(tmp_path):
    mt.open_window(tmp_path, 5, "x")
    later = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=6)
    assert mt.status(tmp_path, now=later)["open"] is False
    (tmp_path / mt.STATE).write_text("{not json", encoding="utf-8")
    assert mt.status(tmp_path)["open"] is False


def test_agent_cannot_open_the_window_or_edit_its_state(tmp_path, monkeypatch):
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.AGENT)
    with pytest.raises(mt.MaintenanceError):
        mt.open_window(tmp_path, 30, "sneaky")
    assert hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": ".agtoosa/maintenance.json", "content": "{}"}},
                               tmp_path).reason == "protected_state"
    assert not hook_guard.evaluate({"tool_name": "Bash", "tool_input": {"command": "agtoosa maintenance on because"}}, tmp_path).allow


def test_window_needs_reason_and_sane_length(tmp_path):
    with pytest.raises(mt.MaintenanceError):
        mt.open_window(tmp_path, 30, "  ")
    with pytest.raises(mt.MaintenanceError):
        mt.open_window(tmp_path, 100000, "x")


# ---- DEV-190 ----
def test_write_journals_and_undo_restores(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("old", encoding="utf-8")
    uid = sw.write(f, "new", root=tmp_path)
    assert f.read_text(encoding="utf-8") == "new" and sw.entries(tmp_path)[0]["id"] == uid
    sw.undo(tmp_path)
    assert f.read_text(encoding="utf-8") == "old" and not sw.entries(tmp_path)


def test_undo_removes_a_file_the_command_created(tmp_path):
    f = tmp_path / "sub" / "new.txt"
    sw.write(f, "hi", root=tmp_path)
    assert sw.undo(tmp_path)["action"] == "removed" and not f.exists()


def test_undo_refuses_after_later_edit_unless_forced(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("old", encoding="utf-8")
    sw.write(f, "new", root=tmp_path)
    f.write_text("hand edited", encoding="utf-8")
    with pytest.raises(sw.SafeWriteError, match="edited"):
        sw.undo(tmp_path)
    sw.undo(tmp_path, force=True)
    assert f.read_text(encoding="utf-8") == "old"


def test_undo_goes_newest_first_per_file(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("v0", encoding="utf-8")
    first = sw.write(f, "v1", root=tmp_path)
    sw.write(f, "v2", root=tmp_path)
    with pytest.raises(sw.SafeWriteError, match="later command"):
        sw.undo(tmp_path, first)
    sw.undo(tmp_path)
    sw.undo(tmp_path)
    assert f.read_text(encoding="utf-8") == "v0"


def test_secrets_are_refused_and_nothing_is_written(tmp_path):
    f = tmp_path / "a.txt"
    with pytest.raises(sw.SafeWriteError, match="credential"):
        sw.write(f, 'key = "AKIAABCDEFGHIJKLMNOP"\n', root=tmp_path)
    assert not f.exists() and not sw.entries(tmp_path)
    sw.write(f, 'key = "AKIAABCDEFGHIJKLMNOP"  # agtoosa: allow-secret\n', root=tmp_path)
    assert f.exists()


def test_journal_is_capped(tmp_path):
    f = tmp_path / "a.txt"
    for i in range(sw.KEEP + 5):
        sw.write(f, str(i), root=tmp_path)
    assert len(sw.entries(tmp_path)) == sw.KEEP


def test_commands_are_undoable_end_to_end(tmp_path):
    adapters.install(tmp_path, ["claude-code"])
    assert (tmp_path / "CLAUDE.md").is_file()
    assert main(["--workspace", str(tmp_path), "undo"]) == 0
    assert not (tmp_path / "CLAUDE.md").exists()
    assert main(["--workspace", str(tmp_path), "undo"]) == 1


def test_cli_test_scope_and_maintenance(tmp_path, capsys):
    assert main(["--workspace", str(tmp_path), "test", "scope", "docs/a.md", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "not needed"
    assert main(["--workspace", str(tmp_path), "maintenance", "on", "fixing", "skills"]) == 0
    assert mt.status(tmp_path)["open"]
    assert main(["--workspace", str(tmp_path), "maintenance", "off"]) == 0
    assert not mt.status(tmp_path)["open"]
