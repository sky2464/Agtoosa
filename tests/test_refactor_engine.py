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
        self.assertEqual(backups[0]["plan_id"], backup_id)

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
    (tmp_path / "good.py").write_text("def fine():\n    return 1\n")
    plan = PatchPlan("p1", "d", [PatchAction("DELETE_SYMBOL", "good.py", "fine", 1, 2),
                                 PatchAction("DELETE_SYMBOL", "a.py", name, start, end)])
    res = RefactorEngine(tmp_path).apply_plan(plan, dry_run=dry_run)
    assert (res["status"], res["files_affected"], res["diffs"]) == ("stale_target", 0, {}) and "backup_id" not in res
    assert all(part in res["error"] for part in ("a.py", "'old'", "1-2", "agtoosa graph build"))
    assert (tmp_path / "a.py").read_bytes() == text.encode() and "fine" in (tmp_path / "good.py").read_text()
    assert not (tmp_path / ".agtoosa").exists()


def test_other_languages_and_missing_files_are_refused(tmp_path):
    # DEV-312 AC-2, DEV-312 AC-3
    (tmp_path / "a.js").write_text("function old() {\n}\n")
    for path in ("a.js", "missing.py"):
        plan = PatchPlan("p1", "d", [PatchAction("DELETE_SYMBOL", path, "old", 1, 2)])
        assert RefactorEngine(tmp_path).apply_plan(plan)["status"] == "stale_target"
    assert (tmp_path / "a.js").read_text() == "function old() {\n}\n"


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
    assert engine.apply_plan(plan)["status"] == "applied"
    left = "\n\n\n\nclass Kept:\n\n    def stays(self):\n        return 4\n".replace("\n", newline)
    assert (tmp_path / "a.py").read_bytes() == left.encode()
    assert engine.rollback("p1") and (tmp_path / "a.py").read_bytes() == text.encode()


if __name__ == "__main__":
    unittest.main()
