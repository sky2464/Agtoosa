"""Agent-host hook guard (DEV-200)."""

import errno
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from agtoosa.cli.hook_cmd import cmd_hook
from agtoosa.watcher import hooks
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


def slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


class TestClaudeFolders(unittest.TestCase):
    """DEV-298: memory notes and session scratch files live outside the repository."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "work" / "repo"
        (self.root / ".git").mkdir(parents=True)
        self.config = base / "home" / ".claude"
        self.memory = self.config / "projects" / slug(self.root) / "memory"
        self.memory.mkdir(parents=True)
        self.temp = base / "tmp"
        self.scratch = self.temp / "claude-501" / slug(self.root) / "abc-123" / "scratchpad"
        self.scratch.mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.config)})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CLAUDE_PROJECT_DIR", None)

    def decide(self, path, content="x", tool="Write", root=None, **extra):
        event = {"tool_name": tool, "tool_input": {"file_path": str(path), "content": content},
                 "session_id": "abc-123", "scratchpad_dir": str(self.scratch), **extra}
        return hook_guard.evaluate(event, root or self.root)

    def assert_denied(self, path, reason="path_outside_workspace", **kwargs):
        decision = self.decide(path, **kwargs)
        self.assertEqual((decision.allow, decision.reason), (False, reason), str(path))

    def test_memory_and_scratch_writes_are_allowed(self):  # DEV-298 AC-1, AC-2
        for path in (self.memory / "MEMORY.md", self.memory / "topics" / "a.md", self.scratch / "run.py"):
            self.assertTrue(self.decide(path).allow, path)
            self.assertTrue(self.decide(path, tool="Edit").allow, path)

    def test_default_policy_file_does_not_close_the_folders(self):
        from agtoosa.security import policy
        (self.root / ".agtoosa").mkdir()
        (self.root / ".agtoosa" / "policy.yml").write_text(policy.default_text(), encoding="utf-8")
        self.assertTrue(self.decide(self.memory / "a.md").allow)
        self.assertTrue(self.decide(self.scratch / "a.txt").allow)
        self.assert_denied(self.memory / "secrets" / "a.md", "policy_path_denied[paths.deny:secrets/**]")
        (self.root / ".agtoosa" / "policy.yml").write_text("version: 1\npaths:\n  allow: [src/**]\n", encoding="utf-8")
        self.assertTrue(self.decide(self.memory / "a.md").allow)
        self.assertFalse(self.decide(self.root / "other.py").allow)

    def test_other_outside_paths_stay_denied(self):  # DEV-298 AC-3
        other = self.config / "projects" / slug(self.root.parent / "other")
        for path in (
            other / "memory" / "a.md", self.config / "settings.json", self.config / "CLAUDE.md",
            self.config / "projects" / slug(self.root) / "session.jsonl", self.memory,
            self.memory / ".." / ".." / ".." / "settings.json", self.scratch / ".." / "other.txt",
            self.scratch.parent.parent / "other-session.txt",
            self.temp / "claude-501" / slug(self.root.parent) / "abc-123" / "scratchpad" / "a",
        ):
            self.assert_denied(path)

    def test_reported_scratch_folder_must_look_like_this_projects(self):
        for reported in (self.config, self.temp / "claude-501" / "-elsewhere" / "s" / "scratchpad"):
            self.assert_denied(reported / "a.txt", scratchpad_dir=str(reported))

    def directory_link(self, link, target):
        try:
            link.symlink_to(target, target_is_directory=True)
        except NotImplementedError:
            self.skipTest("directory symlinks are not implemented")
        except OSError as exc:
            if exc.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP) or getattr(exc, "winerror", None) == 1314:
                self.skipTest(f"directory symlinks unavailable: {exc}")
            raise

    def test_denied_symlink_creation_does_not_skip_other_path_checks(self):
        # DEV-351 AC-3
        with mock.patch.object(Path, "symlink_to", side_effect=PermissionError(errno.EPERM, "denied")):
            with self.assertRaises(unittest.SkipTest):
                self.directory_link(self.root / "link", self.config)
        self.assert_denied(self.config / "settings.json")

    def test_symlinks_cannot_escape(self):
        self.directory_link(self.memory / "out", self.config)
        self.directory_link(self.scratch / "out", self.config)
        self.directory_link(self.root / "into", self.memory)
        self.assert_denied(self.memory / "out" / "settings.json")
        self.assert_denied(self.scratch / "out" / "settings.json")
        # Lexically this is <repo>/x; on disk it is beside the memory folder. Windows itself opens <repo>/x.
        if os.name != "nt":
            self.assert_denied(self.root / "into" / ".." / "x")

    def test_a_memory_folder_that_is_itself_a_link_is_denied(self):
        self.memory.rmdir()
        self.directory_link(self.memory, self.config)
        self.assert_denied(self.memory / "settings.json")

    def test_sensitive_names_and_secrets_stay_blocked(self):  # DEV-298 AC-4
        secret = "AKIA" + "ABCDEFGHIJKLMNOP"
        for folder in (self.memory, self.scratch):
            self.assert_denied(folder / ".env", "sensitive_file")
            self.assert_denied(folder / "id.pem", "sensitive_file")
            self.assert_denied(folder / "a.md", "secret_in_content", content=secret)

    def test_worktree_uses_the_main_checkout_memory_only_when_linked_back(self):
        tree = self.root.parent / "tree"
        tree.mkdir()
        gitdir = self.root / ".git" / "worktrees" / "tree"
        gitdir.mkdir(parents=True)
        (tree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        self.assert_denied(self.memory / "a.md", root=tree)
        (gitdir / "gitdir").write_text(f"{tree / '.git'}\n", encoding="utf-8")
        self.assertTrue(self.decide(self.memory / "a.md", root=tree).allow)
        self.assertTrue(self.decide(self.memory / "a.md", root=self.root / "work").allow)

    def test_docs_state_the_shell_limit(self):  # DEV-298 AC-5
        docs = (Path(__file__).resolve().parents[1] / "docs" / "power-users.md").read_text(encoding="utf-8")
        self.assertIn("Shell commands are not path-checked", docs)

    @unittest.skipUnless(hasattr(os, "getuid"), "POSIX layout")
    def test_scratch_folder_is_derived_when_not_reported(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_TMPDIR": str(self.temp)}):
            mine = self.temp / f"claude-{os.getuid()}" / slug(self.root) / "abc-123" / "scratchpad"
            self.assertTrue(self.decide(mine / "a.txt", scratchpad_dir=None).allow)
            self.assert_denied(mine / "a.txt", scratchpad_dir=None, session_id="other")


class TestEntrypoint(unittest.TestCase):
    def test_hook_entrypoint_works_without_sh(self):
        # DEV-351 AC-3
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PATH": d}):
            root = Path(d)
            self.assertIsNone(shutil.which("sh"))
            self.assertTrue(hook_guard.install_claude_hooks(root))
            self.assertTrue(hook_guard.claude_hooks_installed(root))
            self.assertEqual(self.run_hook(bash("git status"), root)[0], 0)
            self.assertEqual(self.run_hook(bash("git push --force"), root)[0], 2)

    def test_generated_git_hooks_parse_when_sh_is_available(self):
        # DEV-351 AC-3
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("no sh interpreter for shell syntax checking")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".git").mkdir()
            installed = hooks.install_git_hooks(root)
            self.assertEqual(set(installed), set(hooks.HOOK_SCRIPTS))
            for name, ok in installed.items():
                self.assertTrue(ok, name)
                data = (root / ".git" / "hooks" / name).read_bytes()
                self.assertTrue(data.startswith(b"#!/bin/sh\n"))
                subprocess.run([shell, "-n"], input=data, check=True, timeout=10)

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
            p.write_text(json.dumps({"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}], "Stop": []}}), encoding="utf-8")
            self.assertTrue(hook_guard.install_claude_hooks(root))
            self.assertTrue(hook_guard.install_claude_hooks(root))
            data = json.loads(p.read_text(encoding="utf-8"))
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
            p.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}]}}), encoding="utf-8")
            hook_guard.install_claude_hooks(root)
            self.assertTrue(hook_guard.uninstall_claude_hooks(root))
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(len(data["hooks"]["PreToolUse"]), 1)
            self.assertFalse(hook_guard.claude_hooks_installed(root))

    def test_unparseable_settings_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / ".claude" / "settings.json"
            p.parent.mkdir()
            p.write_text("{ not json", encoding="utf-8")
            self.assertFalse(hook_guard.install_claude_hooks(root))
            self.assertEqual(p.read_text(encoding="utf-8"), "{ not json")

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
