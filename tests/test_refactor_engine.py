"""Tests for Autonomous AST Patch Engine (DEV-022 / Stage 22)."""

import json
from pathlib import Path
import tempfile
import unittest

import pytest

from agtoosa.refactor.dead_code import ZombieSymbol
from agtoosa.refactor.decoupler import DecouplingStrategy
from agtoosa.refactor.engine import RefactorEngine, PatchPlan, PatchAction


class TestRefactorEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name)
        self.engine = RefactorEngine(self.workspace)

        # Create sample target file
        self.sample_file = self.workspace / "sample_service.py"
        self.sample_code = """class UserService:
    def active_method(self):
        return True

    def unused_helper(self):
        # Dead function
        return "deprecated"

    def final_method(self):
        return 42
"""
        self.sample_file.write_text(self.sample_code, encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_dead_code_plan(self):
        zombie = ZombieSymbol(
            node_id="func:sample_service.py:unused_helper",
            name="unused_helper",
            node_type="function",
            path="sample_service.py",
            start_line=5,
            end_line=7,
            confidence="high",
            reason="Zero incoming callers",
            estimated_lines=3,
            safe_to_delete=True,
            deletion_steps=["Remove unused_helper definition"]
        )

        plan = self.engine.create_dead_code_plan([zombie], min_confidence="high")
        self.assertEqual(len(plan.actions), 1)
        self.assertEqual(plan.actions[0].action_type, "DELETE_SYMBOL")
        self.assertEqual(plan.actions[0].file_path, "sample_service.py")
        self.assertEqual(plan.actions[0].symbol_name, "unused_helper")

    def test_dry_run_diff_generation(self):
        zombie = ZombieSymbol(
            node_id="func:sample_service.py:unused_helper",
            name="unused_helper",
            node_type="function",
            path="sample_service.py",
            start_line=5,
            end_line=7,
            confidence="high",
            reason="Zero incoming callers",
            estimated_lines=3,
            safe_to_delete=True,
            deletion_steps=[]
        )

        plan = self.engine.create_dead_code_plan([zombie], min_confidence="high")
        res = self.engine.apply_plan(plan, dry_run=True)

        self.assertEqual(res["status"], "dry_run")
        self.assertEqual(res["files_affected"], 1)
        self.assertIn("sample_service.py", res["diffs"])
        self.assertIn("-    def unused_helper(self):", res["diffs"]["sample_service.py"])

        # Ensure file was not modified on disk
        self.assertEqual(self.sample_file.read_text(encoding="utf-8"), self.sample_code)

    def test_apply_and_rollback(self):
        zombie = ZombieSymbol(
            node_id="func:sample_service.py:unused_helper",
            name="unused_helper",
            node_type="function",
            path="sample_service.py",
            start_line=5,
            end_line=7,
            confidence="high",
            reason="Zero incoming callers",
            estimated_lines=3,
            safe_to_delete=True,
            deletion_steps=[]
        )

        plan = self.engine.create_dead_code_plan([zombie], min_confidence="high")
        apply_res = self.engine.apply_plan(plan, dry_run=False)

        self.assertEqual(apply_res["status"], "applied")
        backup_id = apply_res["backup_id"]

        # Verify file on disk was modified (symbol removed)
        modified_code = self.sample_file.read_text(encoding="utf-8")
        self.assertNotIn("def unused_helper", modified_code)
        self.assertIn("def active_method", modified_code)
        self.assertIn("def final_method", modified_code)

        # Verify backup exists
        backups = self.engine.list_backups()
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0]["backup_id"], backup_id)

        # Roll back
        rolled_back = self.engine.rollback(backup_id)
        self.assertTrue(rolled_back)

        # Verify file content is completely restored
        restored_code = self.sample_file.read_text(encoding="utf-8")
        self.assertEqual(restored_code, self.sample_code)

    def test_create_decouple_plan(self):
        strategy = DecouplingStrategy(
            strategy_type="DEPENDENCY_INVERSION",
            cycle=["A", "B", "A"],
            cut_edge=("A", "B"),
            rationale="Break cycle by inverting B -> A dependency",
            proposed_interface_name="UserServiceProtocol",
            generated_code_stub="class UserServiceProtocol:\n    def active_method(self) -> bool: ...\n",
            refactor_steps=["Inject interface"]
        )

        plan = self.engine.create_decouple_plan(strategy, target_path="interfaces/user_service.py")
        self.assertEqual(len(plan.actions), 1)
        self.assertEqual(plan.actions[0].action_type, "INSERT_INTERFACE")

        apply_res = self.engine.apply_plan(plan, dry_run=False)
        self.assertEqual(apply_res["status"], "applied")

        interface_file = self.workspace / "interfaces" / "user_service.py"
        self.assertTrue(interface_file.exists())
        self.assertIn("class UserServiceProtocol:", interface_file.read_text(encoding="utf-8"))

        # Rollback creation of new file
        self.engine.rollback(apply_res["backup_id"])
        self.assertFalse(interface_file.exists())

    def test_auto_rollback_on_broken_code(self):
        """If a patch creates an invalid syntax or compilation failure, apply_plan must automatically roll back."""
        # Insert syntactically invalid code stub
        action = PatchAction(
            action_type="INSERT_INTERFACE",
            file_path="sample_service.py",
            symbol_name="broken",
            code_content="def this is totally invalid python code !!! syntax error :::"
        )
        plan = PatchPlan(
            plan_id="test_broken_plan",
            description="Test broken patch",
            actions=[action]
        )

        orig_content = self.sample_file.read_text(encoding="utf-8")
        res = self.engine.apply_plan(plan, dry_run=False, verify=True)

        self.assertEqual(res["status"], "rolled_back_on_failure")
        self.assertIn("Syntax/compilation error", res.get("error", ""))
        # Verify file is restored to original content immediately
        self.assertEqual(self.sample_file.read_text(encoding="utf-8"), orig_content)


@pytest.mark.parametrize("text,name,start,end", [
    ("import os\n\ndef old():\n    return 1\n", "old", 1, 2),            # moved
    ("def renamed():\n    return 1\n", "old", 1, 2),
    ("def old():\n    x = 1\n    return x\n", "old", 1, 2),              # grew
    ("", "old", 1, 2),
    ("def old():\n    return 1\ndef broken(:\n", "old", 1, 2),
])
@pytest.mark.parametrize("dry_run", [False, True])
def test_a_target_that_is_not_there_changes_nothing(tmp_path, text, name, start, end, dry_run):
    # DEV-312 AC-2
    (tmp_path / "a.py").write_bytes(text.encode())
    (tmp_path / "good.py").write_text("def fine():\n    return 1\n", encoding="utf-8")
    plan = PatchPlan("p1", "d", [PatchAction("DELETE_SYMBOL", "good.py", "fine", 1, 2),
                                 PatchAction("DELETE_SYMBOL", "a.py", name, start, end)])
    res = RefactorEngine(tmp_path).apply_plan(plan, dry_run=dry_run)
    assert (res["status"], res["files_affected"], res["diffs"]) == ("stale_target", 0, {}) and "backup_id" not in res
    assert all(part in res["error"] for part in ("a.py", "'old'", "1-2", "agtoosa graph build"))
    assert (tmp_path / "a.py").read_bytes() == text.encode() and "fine" in (tmp_path / "good.py").read_text(encoding="utf-8")
    assert not (tmp_path / ".agtoosa").exists()


def test_other_languages_and_missing_files_are_refused(tmp_path):
    # DEV-312 AC-2, DEV-312 AC-3
    (tmp_path / "a.js").write_text("function old() {\n}\n", encoding="utf-8")
    for path in ("a.js", "missing.py"):
        plan = PatchPlan("p1", "d", [PatchAction("DELETE_SYMBOL", path, "old", 1, 2)])
        assert RefactorEngine(tmp_path).apply_plan(plan)["status"] == "stale_target"
    assert (tmp_path / "a.js").read_text(encoding="utf-8") == "function old() {\n}\n"


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_decorators_nested_symbols_and_line_endings(tmp_path, newline):
    # DEV-312 AC-5
    text = ("@wrap(\n    1,\n)\ndef old():\n    return '\u2028'\n\n\n"
            "class Box:\n    def inner(self):\n        return 1\n\n    def other(self):\n        return 2\n\n\n"
            "class Kept:\n    def gone(self):\n        return 3\n\n    def stays(self):\n        return 4\n").replace("\n", newline)
    (tmp_path / "a.py").write_bytes(text.encode())
    plan = PatchPlan("p1", "d", [PatchAction("DELETE_SYMBOL", "a.py", *t) for t in
                                 (("old", 4, 5), ("Box", 8, 13), ("inner", 9, 10), ("gone", 17, 18))])
    engine = RefactorEngine(tmp_path)
    applied = engine.apply_plan(plan)
    assert applied["status"] == "applied"
    left = "\n\n\n\nclass Kept:\n\n    def stays(self):\n        return 4\n".replace("\n", newline)
    assert (tmp_path / "a.py").read_bytes() == left.encode()
    assert engine.rollback(applied["backup_id"]) and (tmp_path / "a.py").read_bytes() == text.encode()


if __name__ == "__main__":
    unittest.main()


class TestEveryApplyKeepsItsOwnBackup(unittest.TestCase):
    """DEV-313: each apply has its own backup, whatever its plan id."""

    CODE = ("class UserService:\n    def active_method(self):\n        return True\n\n"
            "    def unused_helper(self):\n        return \"deprecated\"\n\n"
            "    def final_method(self):\n        return 42\n")

    def setUp(self):
        import datetime
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name)
        self.file = self.workspace / "svc.py"
        self.file.write_bytes(self.CODE.encode("utf-8"))
        self.engine = RefactorEngine(self.workspace)
        fixed = datetime.datetime(2026, 12, 25, 10, 0, 0, 123456, tzinfo=datetime.timezone.utc)
        self.engine._now = lambda: fixed

    def tearDown(self):
        self.temp_dir.cleanup()

    def _plan(self, name, start, end, plan_id="same_plan"):
        return PatchPlan(plan_id=plan_id, description="d", actions=[
            PatchAction("DELETE_SYMBOL", "svc.py", name, start_line=start, end_line=end)])

    def test_same_plan_id_twice_makes_two_backups_and_rolls_back_in_order(self):
        # DEV-313 AC-1 AC-2 AC-3
        first = self.engine.apply_plan(self._plan("final_method", 8, 9), verify=False)
        self.assertEqual(first["status"], "applied")
        manifest = self.engine.backups_dir / first["backup_id"] / "manifest.json"
        before = manifest.read_bytes()
        after_first = self.file.read_bytes()
        second = self.engine.apply_plan(self._plan("unused_helper", 5, 6), verify=False)
        self.assertEqual(second["status"], "applied")
        self.assertNotEqual(first["backup_id"], second["backup_id"])
        self.assertEqual(first["backup_id"], "same_plan_20261225T100000123456")
        self.assertEqual(second["backup_id"], "same_plan_20261225T100000123456_2")
        self.assertEqual(manifest.read_bytes(), before)
        self.assertEqual(json.loads(before)["backup_id"], first["backup_id"])
        self.assertTrue(self.engine.rollback(second["backup_id"]))
        self.assertEqual(self.file.read_bytes(), after_first)
        self.assertTrue(self.engine.rollback(first["backup_id"]))
        self.assertEqual(self.file.read_bytes(), self.CODE.encode("utf-8"))

    def test_automatic_rollback_after_syntax_error_uses_the_new_backup(self):
        # DEV-313 AC-3
        bad = PatchPlan(plan_id="bad", description="d", actions=[
            PatchAction("INSERT_INTERFACE", "svc.py", "broken", code_content="def (:\n")])
        result = self.engine.apply_plan(bad, verify=False)
        self.assertEqual(result["status"], "rolled_back_on_failure")
        self.assertTrue(result["backup_id"].startswith("bad_2026"))
        self.assertTrue((self.engine.backups_dir / result["backup_id"]).is_dir())
        self.assertEqual(self.file.read_bytes(), self.CODE.encode("utf-8"))

    def test_old_format_backup_still_rolls_back(self):
        # DEV-313 AC-4
        old = self.engine.backups_dir / "dead_code_prune"
        old.mkdir(parents=True)
        (old / "svc.py").write_bytes(b"original\n")
        (old / "manifest.json").write_text(json.dumps({
            "plan_id": "dead_code_prune", "description": "d", "created_at": "2026-01-01T00:00:00+00:00",
            "files": [{"path": "svc.py", "existed": True}]}), encoding="utf-8")
        self.assertTrue(self.engine.rollback("dead_code_prune"))
        self.assertEqual(self.file.read_bytes(), b"original\n")


def _backup(engine, name, created_at=None, plan_id=None):
    folder = engine.backups_dir / name
    folder.mkdir(parents=True)
    data = {"plan_id": plan_id or name, "description": "d", "files": []}
    if created_at:
        data["created_at"] = created_at
    (folder / "manifest.json").write_text(json.dumps(data), encoding="utf-8")


def test_list_backups_newest_first_with_ids(tmp_path, capsys):
    # DEV-313 AC-5
    from types import SimpleNamespace
    from agtoosa.cli.refactor_cmd import cmd_refactor_backups
    engine = RefactorEngine(tmp_path)
    _backup(engine, "a_new", "2026-12-25T10:00:00+00:00", plan_id="p")
    _backup(engine, "z_old", "2026-01-01T00:00:00+00:00", plan_id="p")
    _backup(engine, "dead_code_prune")  # old format, no time
    _backup(engine, "m_mid", "2026-06-01T00:00:00+00:00", plan_id="p")
    assert [b["backup_id"] for b in engine.list_backups()] == ["a_new", "m_mid", "z_old", "dead_code_prune"]
    assert cmd_refactor_backups(SimpleNamespace(), tmp_path) == 0
    out = capsys.readouterr().out
    assert out.index("a_new") < out.index("m_mid") < out.index("z_old") < out.index("dead_code_prune")


@pytest.mark.parametrize("use_dir_flag", [False, True])
def test_rollback_without_id_lists_and_restores_nothing(tmp_path, monkeypatch, capsys, use_dir_flag):
    # DEV-313 AC-6
    from agtoosa.cli.main import main
    (tmp_path / "f.py").write_text("x = 1\n", encoding="utf-8")
    engine = RefactorEngine(tmp_path)
    for name, when in (("first", "2026-01-01T00:00:00+00:00"), ("second", "2026-02-01T00:00:00+00:00")):
        _backup(engine, name, when)
        (engine.backups_dir / name / "f.py").write_text("old\n", encoding="utf-8")
    if use_dir_flag:
        monkeypatch.chdir(tmp_path.parent)
        code = main(["-C", str(tmp_path), "refactor", "rollback"])
    else:
        monkeypatch.chdir(tmp_path)
        code = main(["refactor", "rollback"])
    out = capsys.readouterr().out
    assert code == 1
    assert out.index("agtoosa refactor rollback second") < out.index("agtoosa refactor rollback first")
    assert (tmp_path / "f.py").read_text(encoding="utf-8") == "x = 1\n"


def test_rollback_without_id_and_no_backups(tmp_path, monkeypatch, capsys):
    # DEV-313 AC-6
    from agtoosa.cli.main import main
    monkeypatch.chdir(tmp_path)
    assert main(["refactor", "rollback"]) == 1
    assert "no refactoring backups" in capsys.readouterr().out
