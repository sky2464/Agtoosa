"""Agent-host hook guard (DEV-200)."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from agtoosa.cli.hook_cmd import cmd_hook
from agtoosa.workflow import hook_guard


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


class TestEvaluate(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def test_dangerous_git_is_blocked(self):
        for cmd in (
            "git push --force origin main", "git push -f", "git push origin main --force-with-lease",
            "git reset --hard HEAD~3", "git clean -fd", "git branch -D feature",
            "git checkout .", "git commit -m x --no-verify", "git push --no-verify",
        ):
            self.assertFalse(hook_guard.evaluate(bash(cmd), self.root).allow, cmd)

    def test_ordinary_commands_are_allowed(self):
        for cmd in ("git status", "git push origin feature", "git commit -m 'fix'", "rm -rf build/", "rm -rf ./dist",
                    "python -m pytest -q", "git checkout -b topic", "git branch -d old"):
            self.assertTrue(hook_guard.evaluate(bash(cmd), self.root).allow, cmd)

    def test_destructive_rm_is_blocked(self):
        for cmd in ("rm -rf /", "rm -rf ~", "rm -fr $HOME", "rm -rf ."):
            self.assertFalse(hook_guard.evaluate(bash(cmd), self.root).allow, cmd)

    def test_write_outside_workspace_is_blocked(self):
        d = hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": "/etc/hosts", "content": "x"}}, self.root)
        self.assertEqual((d.allow, d.reason), (False, "path_outside_workspace"))
        d = hook_guard.evaluate({"tool_name": "Edit", "tool_input": {"file_path": "../escape.txt", "new_string": "x"}}, self.root)
        self.assertFalse(d.allow)

    def test_sensitive_files_and_git_internals_are_blocked(self):
        for name, reason in ((".env", "sensitive_file"), ("keys/server.pem", "sensitive_file"), (".git/config", "git_internals")):
            d = hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": str(self.root / name), "content": "x"}}, self.root)
            self.assertEqual(d.reason, reason, name)

    def test_secret_content_is_blocked_without_echoing_it(self):
        secret = "AKIA" + "ABCDEFGHIJKLMNOP"
        d = hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": str(self.root / "a.py"), "content": f"k='{secret}'"}}, self.root)
        self.assertEqual(d.reason, "secret_in_content")
        self.assertNotIn(secret, json.dumps(d.to_dict()))

    def test_normal_write_unknown_tool_and_garbage_are_allowed(self):
        self.assertTrue(hook_guard.evaluate({"tool_name": "Write", "tool_input": {"file_path": "src/a.py", "content": "x=1"}}, self.root).allow)
        self.assertTrue(hook_guard.evaluate({"tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}}, self.root).allow)
        self.assertTrue(hook_guard.evaluate({"tool_name": "Bash", "tool_input": "oops"}, self.root).allow)
        self.assertTrue(hook_guard.evaluate({}, self.root).allow)


class TestEntrypoint(unittest.TestCase):
    def run_hook(self, event, root):
        args = SimpleNamespace(hook_action="pre-tool-use")
        err = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(event if isinstance(event, str) else json.dumps(event))), redirect_stderr(err):
            code = cmd_hook(args, root)
        return code, err.getvalue()

    def test_exit_codes_and_secret_safe_message(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            code, msg = self.run_hook(bash("git push --force"), root)
            self.assertEqual(code, 2)
            self.assertIn("dangerous_git_push", msg)
            self.assertNotIn("--force", msg)
            self.assertEqual(self.run_hook(bash("git status"), root)[0], 0)
            self.assertEqual(self.run_hook("not json", root)[0], 0)


class TestInstall(unittest.TestCase):
    def test_install_merges_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / ".claude" / "settings.json"
            p.parent.mkdir()
            p.write_text(json.dumps({"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}], "Stop": []}}))
            self.assertTrue(hook_guard.install_claude_hooks(root))
            self.assertTrue(hook_guard.install_claude_hooks(root))
            data = json.loads(p.read_text())
            self.assertEqual(data["model"], "x")
            entries = data["hooks"]["PreToolUse"]
            self.assertEqual(len(entries), 2)
            self.assertEqual(sum(1 for e in entries if hook_guard._is_ours(e)), 1)
            self.assertTrue(hook_guard.claude_hooks_installed(root))

    def test_uninstall_leaves_other_hooks(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / ".claude" / "settings.json"
            p.parent.mkdir()
            p.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}]}}))
            hook_guard.install_claude_hooks(root)
            self.assertTrue(hook_guard.uninstall_claude_hooks(root))
            data = json.loads(p.read_text())
            self.assertEqual(len(data["hooks"]["PreToolUse"]), 1)
            self.assertFalse(hook_guard.claude_hooks_installed(root))

    def test_unparseable_settings_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / ".claude" / "settings.json"
            p.parent.mkdir()
            p.write_text("{ not json")
            self.assertFalse(hook_guard.install_claude_hooks(root))
            self.assertEqual(p.read_text(), "{ not json")

    def test_agent_init_installs_hook_for_claude_target(self):
        from agtoosa.cli.main import main
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["-C", d, "agent-init", "-t", "cursor", "--no-git-hooks"]), 0)
                self.assertFalse(hook_guard.claude_hooks_installed(root))
                self.assertEqual(main(["-C", d, "agent-init", "-t", "claude", "--no-git-hooks"]), 0)
            self.assertTrue(hook_guard.claude_hooks_installed(root))

if __name__ == "__main__":
    unittest.main()
