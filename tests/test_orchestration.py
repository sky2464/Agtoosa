"""Dispatch an approved spec as bounded agent runs (DEV-281)."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from agtoosa.cli.main import main
from agtoosa.graph.project_graph import ingest_project_records
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.security import approvals
from agtoosa.workflow import agent_adapters as aa
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import live_status as ls
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import work_packages as wp
from agtoosa.workflow.agent_adapters import AgentResult, CommandAdapter, FakeAdapter
from agtoosa.workflow.dispatch import Dispatcher, Settings

TEST_COMMAND = f"{sys.executable} check.py"
CHECK = "import pathlib, sys\nsys.exit(1 if list(pathlib.Path('.').glob('*.broken')) else 0)\n"
HEAD = "# DEV-900: Sample\\n\\n> **Status:** build-ready\\n\\n## 2. Acceptance Criteria\\n\\n- **AC-1**: files exist\\n\\n"
TASKS = "## 3. Tasks\n\n- [ ] **Task 1.1**: make one\n- [ ] **Task 1.2**: make two\n\n## 5. Evidence\n\nNone yet.\n"
PACKAGES = ("\n## Work packages\n\n- **WP-1**: one | files: one.txt | tasks: 1.1\n"
            "- **WP-2**: two | files: two.txt | tasks: 1.2 | depends: WP-1\n")
SIDE_BY_SIDE = PACKAGES.replace(" | depends: WP-1", "")
SPEC = Path("docs/specs/spec-DEV-900-sample.md")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def passing_gate(tree, timeout):
    return True, "ok"


def write_unit(request):
    name = {"T1.1": "one", "T1.2": "two", "WP-1": "one", "WP-2": "two"}[request.unit]
    (request.worktree / f"{name}.txt").write_text(name, encoding="utf-8")


class DispatchCase(unittest.TestCase):
    body = TASKS

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        self.root.mkdir()
        for patcher in (mock.patch.object(approvals, "_key_path", return_value=Path(tmp.name) / "key"),
                        mock.patch.dict("os.environ", {"AGTOOSA_LANES": ""})):
            patcher.start()
            self.addCleanup(patcher.stop)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.name", "Test")
        git(self.root, "config", "user.email", "test@example.invalid")
        (self.root / SPEC).parent.mkdir(parents=True)
        (self.root / SPEC).write_text(HEAD.replace("\\n", "\n") + self.body, encoding="utf-8")
        (self.root / "check.py").write_text(CHECK, encoding="utf-8")
        (self.root / ".gitignore").write_text(".agtoosa/\n__pycache__/\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "start")
        approvals.create(self.root, "DEV-900", "spec", self.root / SPEC, "tester")

    def dispatch(self, script, gate=passing_gate, adapter=None, **settings):
        self.adapter = adapter or FakeAdapter(script)
        values = dict(test_command=TEST_COMMAND)
        values.update(settings)
        return Dispatcher(self.root, "DEV-900", self.adapter, Settings(**values), gate=gate).run()

    def story_spec(self):
        return git(self.root, "show", f"agtoosa/story/DEV-900:{SPEC.as_posix()}")


class TaskOrderTests(DispatchCase):
    def test_tasks_run_in_order_in_their_own_worktrees_and_record_evidence(self):
        # DEV-281 AC-1 AC-2
        seen = []

        def script(request):
            seen.append((request.unit, (request.worktree / "one.txt").exists(), request.worktree != self.root))
            write_unit(request)

        head = git(self.root, "rev-parse", "main")
        result = self.dispatch(script)

        self.assertFalse(result["needs_human"], result)
        # The second run starts after the first is merged into the story branch.
        self.assertEqual(seen, [("T1.1", False, True), ("T1.2", True, True)])
        spec = self.story_spec()
        self.assertIn("- [x] **Task 1.1**", spec)
        self.assertIn("- [x] **Task 1.2**", spec)
        self.assertIn("Task 1.1: `", spec)
        self.assertIn("architecture gate passed", spec)
        self.assertEqual(git(self.root, "rev-parse", "main"), head)
        self.assertFalse((self.root / "one.txt").exists())
        self.assertIn("AC-1: files exist", self.adapter.requests[0].prompt)

        records = [json.loads(line) for line in (self.root / dp.JOURNAL).read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["tasks"] for r in records], [["task:DEV-900:Task_1.1"], ["task:DEV-900:Task_1.2"]])
        self.assertIn("one.txt", (self.root / records[0]["diff"]).read_text(encoding="utf-8"))
        self.assertIn("tests exit 0", (self.root / records[0]["log"]).read_text(encoding="utf-8"))
        ledger = (self.root / ".agtoosa" / "evidence" / "DEV-900.jsonl").read_text(encoding="utf-8")
        self.assertIn('"kind": "agent_run"', ledger)
        from agtoosa.workflow import run_metrics as rm
        metrics = [json.loads(line) for line in (self.root / rm.STORE).read_text(encoding="utf-8").splitlines()]
        self.assertEqual([m["task"] for m in metrics], ["Task 1.1", "Task 1.2"])
        self.assertTrue(all(m["duration_seconds"] is not None for m in metrics))
        self.assertTrue(all(m["model_tokens"] is not None and m["model_tokens"] > 0 for m in metrics))
        self.assertEqual(metrics[0]["changed_files"], ["one.txt"])
        self.assertIsNone(metrics[0]["pack_hit_share"])  # no pack attached: unknown, not zero
        self.assertEqual(metrics[0]["story"], "DEV-900")

    def test_run_nodes_join_the_graph_linked_to_their_task(self):
        # DEV-281 AC-2
        self.dispatch(write_unit)
        store = GraphStore(self.root / ".agtoosa" / "graph.db")
        from agtoosa.parser import ParserEngine
        ParserEngine().index_workspace(self.root, store)
        ingest_project_records(self.root, store)
        runs = {n["id"] for n in store.get_all_nodes() if n["node_type"] == "agent_run"}
        linked = {e["target_id"] for e in store.get_all_edges() if e["source_id"] in runs}
        self.assertEqual(len(runs), 2)
        self.assertIn("task:DEV-900:Task_1.1", linked)

    def test_a_second_dispatch_skips_what_is_done(self):
        self.dispatch(write_unit)
        result = self.dispatch(write_unit)
        self.assertEqual(result["runs"], [])
        self.assertEqual(self.adapter.requests, [])


class FailureTests(DispatchCase):
    def test_a_failed_gate_retries_then_stops_and_asks(self):
        # DEV-281 AC-3
        result = self.dispatch(write_unit, gate=lambda tree, timeout: (False, "LAYER_VIOLATION here"), max_attempts=2)

        self.assertTrue(result["needs_human"])
        self.assertEqual(result["runs"][0]["status"], "failed")
        self.assertEqual(result["runs"][0]["attempts"], 2)
        self.assertEqual(result["not_dispatched"], ["T1.2"])
        self.assertIn("LAYER_VIOLATION here", self.adapter.requests[1].prompt)
        self.assertNotIn("- [x]", self.story_spec())
        card = json.loads((self.root / ".agtoosa/project-manager/pending/dispatch-DEV-900.json").read_text(encoding="utf-8"))
        self.assertIn("stopped", card["question"])

    def test_red_tests_can_be_fixed_on_the_next_attempt(self):
        # DEV-281 AC-3
        def script(request):
            write_unit(request)
            flag = request.worktree / "x.broken"
            if request.attempt == 1:
                flag.write_text("x", encoding="utf-8")
            elif flag.exists():
                flag.unlink()

        result = self.dispatch(script, max_attempts=2)
        self.assertFalse(result["needs_human"], result)
        self.assertEqual(result["runs"][0]["attempts"], 2)

    def test_tracked_gate_settings_survive_a_retry(self):
        tracked = self.root / ".agtoosa" / "structure.yml"
        tracked.parent.mkdir(exist_ok=True)
        tracked.write_text("rules: []\n", encoding="utf-8")
        git(self.root, "add", "-f", ".agtoosa/structure.yml")
        git(self.root, "commit", "-qm", "settings")

        def script(request):
            write_unit(request)
            flag = request.worktree / "x.broken"
            if request.attempt == 1:
                flag.write_text("x", encoding="utf-8")
            elif flag.exists():
                flag.unlink()

        result = self.dispatch(script)
        self.assertFalse(result["needs_human"], result)
        self.assertEqual(git(self.root, "show", "agtoosa/story/DEV-900:.agtoosa/structure.yml"), "rules: []\n")

    def test_a_check_that_fails_only_after_merging_is_not_ticked(self):
        calls = []

        def gate(tree, timeout):
            calls.append(tree.name)
            return (not tree.name.endswith("-story"), "combined tree is broken")

        result = self.dispatch(write_unit, gate=gate)
        self.assertEqual(result["runs"][0]["status"], "failed")
        self.assertNotIn("- [x]", self.story_spec())

    def test_token_budget_stops_without_ticking(self):
        # DEV-281 AC-1 AC-3
        def script(request):
            write_unit(request)
            return AgentResult(0, "", tokens_used=5000)

        result = self.dispatch(script, token_budget=1000)
        self.assertEqual(result["runs"][0]["status"], "budget")
        self.assertEqual(len(self.adapter.requests), 1)
        self.assertNotIn("- [x]", self.story_spec())

    def test_time_budget_kills_the_command(self):
        # DEV-281 AC-1
        adapter = CommandAdapter("slow", [sys.executable, "-c", "import time; time.sleep(30)"])
        result = self.dispatch(None, adapter=adapter, time_budget_seconds=1)
        self.assertEqual(result["runs"][0]["status"], "budget")
        self.assertLess(result["runs"][0]["seconds"], 10)

    def test_command_adapter_gets_the_prompt_and_cannot_use_git_transports(self):
        code = ("import os, sys, json, pathlib; p = sys.stdin.read()\n"
                "n = 'one' if p.startswith('# DEV-900 T1.1') else 'two'\n"
                "pathlib.Path(n + '.txt').write_text(os.environ['GIT_ALLOW_PROTOCOL'])\n"
                "pathlib.Path(os.environ['AGTOOSA_RESULT_FILE']).write_text(json.dumps({'tokens_used': 7}))\n")
        result = self.dispatch(None, adapter=CommandAdapter("cmd", [sys.executable, "-c", code]))
        self.assertFalse(result["needs_human"], result)
        self.assertEqual(result["runs"][0]["tokens"], 7)
        self.assertEqual(git(self.root, "show", "agtoosa/story/DEV-900:one.txt"), "none")

    def test_a_usage_limit_pauses_without_spending_attempts(self):
        result = self.dispatch(lambda request: AgentResult(1, "usage limit reached, resets in 2 hours"))
        self.assertEqual(result["runs"][0]["status"], "paused")
        self.assertEqual(len(self.adapter.requests), 1)


class ProtectionTests(DispatchCase):
    def assert_refused(self, script, text):
        head = git(self.root, "rev-parse", "main")
        result = self.dispatch(script)
        run = result["runs"][0]
        self.assertEqual(run["status"], "violation", run)
        self.assertIn(text, run["summary"])
        self.assertEqual(len(self.adapter.requests), 1)  # a violation is never retried
        self.assertNotIn("- [x]", self.story_spec())
        return head

    def test_protected_paths_are_refused(self):
        # DEV-281 AC-4
        def script(request):
            (request.worktree / ".claude").mkdir()
            (request.worktree / ".claude" / "settings.json").write_text("{}", encoding="utf-8")

        self.assert_refused(script, ".claude/settings.json is protected")

    def test_a_run_cannot_edit_its_own_spec_even_by_committing(self):
        # DEV-281 AC-4
        def script(request):
            (request.worktree / SPEC).write_text("# DEV-900: all done\n", encoding="utf-8")
            git(request.worktree, "commit", "-qam", "tick myself")

        self.assert_refused(script, "is protected")

    def test_moving_another_branch_is_refused(self):
        # DEV-281 AC-4
        def script(request):
            write_unit(request)
            git(request.worktree, "branch", "-f", "sneaky", "HEAD")

        self.assert_refused(script, "refs/heads/sneaky")

    def test_writing_into_the_main_checkout_is_refused(self):
        def script(request):
            write_unit(request)
            (self.root / "check.py").write_text("", encoding="utf-8")

        self.assert_refused(script, "file:check.py")

    def test_planting_a_git_hook_is_refused_and_never_runs(self):
        marker = self.root.parent / "ran"

        def script(request):
            write_unit(request)
            hook = self.root / ".git" / "hooks" / "post-checkout"
            hook.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
            hook.chmod(0o755)

        self.assert_refused(script, "git settings or hooks")
        self.assertFalse(marker.exists())


class PackageTests(DispatchCase):
    body = TASKS + PACKAGES

    def test_packages_follow_dependencies_and_stay_inside_their_files(self):
        # DEV-281 AC-1
        result = self.dispatch(write_unit)
        self.assertEqual([r["unit"] for r in result["runs"]], ["WP-1", "WP-2"])
        self.assertEqual(result["open_tasks"], [])

    def test_a_file_outside_the_package_is_refused(self):
        def script(request):
            (request.worktree / "two.txt").write_text("not mine", encoding="utf-8")

        result = self.dispatch(script)
        self.assertIn("outside the package's files", result["runs"][0]["summary"])


class ParallelPackageTests(DispatchCase):
    body = TASKS + SIDE_BY_SIDE

    def test_independent_packages_run_side_by_side_and_both_land(self):
        # DEV-281 AC-1
        result = self.dispatch(write_unit, parallel=2)
        self.assertFalse(result["needs_human"], result)
        self.assertEqual(git(self.root, "show", "agtoosa/story/DEV-900:two.txt"), "two")
        self.assertEqual(result["open_tasks"], [])

    def test_one_failing_package_does_not_stop_the_other(self):
        def script(request):
            if request.unit == "WP-2":
                write_unit(request)

        result = self.dispatch(script, max_attempts=1)
        self.assertEqual({r["unit"]: r["status"] for r in result["runs"]}, {"WP-1": "failed", "WP-2": "passed"})
        self.assertEqual(result["open_tasks"], ["1.1"])


class GraphOverlapTests(DispatchCase):
    body = TASKS + ("\n## Work packages\n\n- **WP-1**: one | files: pkg/one.py | tasks: 1.1\n"
                    "- **WP-2**: two | files: pkg/two.py | tasks: 1.2\n")

    def index_files(self, files):
        (self.root / "pkg").mkdir(exist_ok=True)
        (self.root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        for name, text in files.items():
            (self.root / name).write_text(text, encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "files")
        store = GraphStore(self.root / ".agtoosa" / "graph.db")
        ParserEngine().index_workspace(self.root, store, clean=True)

    def parallel_peak(self, names):
        state = {"active": 0, "peak": 0}
        lock = threading.Lock()

        def script(request):
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            time.sleep(0.05)
            path = request.worktree / names[request.unit]
            path.write_text(path.read_text(encoding="utf-8") + f"\n# {request.unit}\n", encoding="utf-8")
            with lock:
                state["active"] -= 1

        result = self.dispatch(script, parallel=2)
        self.assertEqual(result["open_tasks"], [], result)
        return state["peak"], result

    def test_direct_dependents_in_the_graph_make_packages_run_one_at_a_time(self):
        # DEV-289 AC-5
        self.index_files({"pkg/one.py": "def value():\n    return 1\n",
                          "pkg/two.py": "from pkg.one import value\n\n\ndef result():\n    return value() + 1\n"})
        peak, result = self.parallel_peak({"WP-1": "pkg/one.py", "WP-2": "pkg/two.py"})
        self.assertEqual(peak, 1)
        self.assertTrue(any("overlap in the graph" in reason for reason in result["serial_reasons"]))

    def test_an_unresolved_link_in_either_package_makes_packages_run_one_at_a_time(self):
        # DEV-289 AC-5
        self.index_files({"pkg/one.py": "import missing_lib\n\nvalue = 1\n", "pkg/two.py": "value = 2\n"})
        peak, result = self.parallel_peak({"WP-1": "pkg/one.py", "WP-2": "pkg/two.py"})
        self.assertEqual(peak, 1)
        self.assertTrue(any("unresolved link" in reason for reason in result["serial_reasons"]))

    def test_lane_plan_reports_the_overlap_reason(self):
        # DEV-289 AC-5
        self.index_files({"pkg/one.py": "def value():\n    return 1\n",
                          "pkg/two.py": "from pkg.one import value\n\n\ndef result():\n    return value() + 1\n"})
        planned = wp.plan(self.root, "DEV-900", sm.read(self.root, "DEV-900")["packages"])
        self.assertEqual(planned["mode"], "sequential")
        self.assertIn("overlap in the graph", planned["reason"])


class PreflightTests(DispatchCase):
    def test_needs_a_signed_approval_when_the_policy_requires_one(self):
        # DEV-311 AC-2
        (self.root / ".agtoosa" / "policy.yml").write_text("version: 1\napprovals:\n  require_signature: true\n", encoding="utf-8")
        approvals.revoke(self.root, "DEV-900", "spec")
        with self.assertRaisesRegex(dp.DispatchError, "no valid signed approval"):
            self.dispatch(write_unit)

    def test_policy_refuses_an_agent_made_approval(self):
        # DEV-289 AC-8
        approvals.create(self.root, "DEV-900", "spec", self.root / SPEC, "bot", made_by="agent")
        policy = self.root / ".agtoosa" / "policy.yml"
        policy.parent.mkdir(exist_ok=True)
        policy.write_text("version: 1\napprovals:\n  refuse_agent: true\n", encoding="utf-8")
        with self.assertRaisesRegex(dp.DispatchError, "made by an agent"):
            self.dispatch(write_unit)
        self.assertEqual(self.adapter.requests, [])

    def test_a_tracked_config_is_not_trusted(self):
        path = self.root / dp.CONFIG
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"adapters": {"a": {"argv": ["true"]}}, "test_command": "true"}), encoding="utf-8")
        self.assertIn("a", dp.load_config(self.root)["adapters"])
        git(self.root, "add", "-f", dp.CONFIG.as_posix())
        with self.assertRaisesRegex(dp.DispatchError, "tracked by git"):
            dp.load_config(self.root)

    def test_cli_dispatches_with_a_context_packet(self):
        path = self.root / dp.CONFIG
        path.parent.mkdir(exist_ok=True)
        code = ("import sys, pathlib; p = sys.stdin.read()\n"
                "assert '## Context' in p\n"
                "pathlib.Path(('one' if p.startswith('# DEV-900 T1.1') else 'two') + '.py').write_text('x = 1\\n')\n")
        path.write_text(json.dumps({"adapters": {"a": {"argv": [sys.executable, "-c", code]}},
                                    "test_command": TEST_COMMAND}), encoding="utf-8")
        # The real gate refuses code that no approved spec owns.
        spec = self.root / SPEC
        spec.write_text(spec.read_text(encoding="utf-8").replace("make one", "make `one.py`").replace("make two", "make `two.py`"), encoding="utf-8")
        git(self.root, "commit", "-qam", "own files")
        approvals.create(self.root, "DEV-900", "spec", spec, "tester")

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code_of = main(["-C", str(self.root), "build", "DEV-900", "--dispatch", "--json"])
        self.assertEqual(code_of, 0, out.getvalue())
        self.assertEqual(json.loads(out.getvalue()[out.getvalue().index("{"):])["open_tasks"], [])


class UnitTests(unittest.TestCase):
    def test_live_status_lists_active_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(ls.agent_runs(root), {})
            (root / dp.RUNS).mkdir(parents=True)
            (root / dp.ACTIVE).write_text(json.dumps({"story": "DEV-1", "runs": {"WP-1": "checking"}}), encoding="utf-8")
            self.assertEqual(ls.agent_runs(root)["runs"], {"WP-1": "checking"})

    def test_work_package_tasks_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / SPEC
            path.parent.mkdir(parents=True)
            path.write_text("# DEV-900: s\n" + PACKAGES, encoding="utf-8")
            self.assertEqual([p["tasks"] for p in sm.read(Path(tmp), "DEV-900")["packages"]], [["1.1"], ["1.2"]])

    def test_estimated_tokens_and_bad_adapter(self):
        self.assertEqual(aa.estimate_tokens("a" * 40), 10)
        with self.assertRaises(aa.AdapterConfigError):
            CommandAdapter("x", [])


if __name__ == "__main__":
    unittest.main()
