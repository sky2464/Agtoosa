"""Recover an interrupted dispatch (DEV-294). Dispatches are really killed, in a child process."""

import contextlib
import io
import json
import os
import signal
import socket
import subprocess
import sys
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

from agtoosa.cli.main import main
from agtoosa.security import approvals
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import dispatch_recovery as dr
from tests.test_orchestration import TEST_COMMAND, DispatchCase, git, write_unit

REPO = Path(__file__).resolve().parents[1]

# Runs a dispatch of the sample story and dies by SIGKILL at the stage named on the command line.
CHILD = """
import os, pathlib, signal, sys
sys.path.insert(0, sys.argv[3])
from agtoosa.cli.main import main
from agtoosa.security import approvals
approvals._key_path = lambda *a, **k: pathlib.Path(sys.argv[4])
from agtoosa.workflow import dispatch as dp, dispatch_recovery as dr
from agtoosa.workflow.agent_adapters import CommandAdapter

root, stage = pathlib.Path(sys.argv[1]), sys.argv[2]
def die(*a, **k):
    os.kill(os.getpid(), signal.SIGKILL)

def after(owner, name, when=lambda *a: True):
    real = getattr(owner, name)
    def wrapper(*a, **k):
        out = real(*a, **k)
        if when(*a):
            die()
        return out
    setattr(owner, name, wrapper)

agent = "import pathlib; pathlib.Path('one.txt').write_text('one')"
if stage == "agent":
    agent = ("import os, pathlib, time; pathlib.Path('one.txt').write_text('token = \\"ghp_' + 'a' * 36 + '\\"\\\\n');"
             "pathlib.Path('.env').write_text('SECRET=1');"
             "pathlib.Path(os.environ['PIDFILE']).write_text(str(os.getpid())); time.sleep(120)")
if stage == "lock":
    after(dr.DispatchLock, "take")
elif stage == "lane":
    after(dp.Dispatcher, "_lane")
elif stage == "started":
    after(dr.RunState, "open_unit")
elif stage == "checks":
    after(dp.Dispatcher, "_collect")
elif stage == "merged":
    after(dr.RunState, "integration_note", lambda self, key, value: key == "merged")
elif stage == "ticked":
    real = pathlib.Path.write_text
    def write_text(path, *a, **k):
        out = real(path, *a, **k)
        if path.name.startswith("spec-DEV-900") and "-story" in str(path):
            die()
        return out
    pathlib.Path.write_text = write_text
elif stage == "committed":
    after(dr.RunState, "integration", lambda self, info: info is None)
elif stage == "journalled":
    after(dp.Dispatcher, "_record")

dp.Dispatcher(root, "DEV-900", CommandAdapter("cmd", [sys.executable, "-c", agent]),
              dp.Settings(test_command=sys.argv[5]), gate=lambda tree, timeout: (True, "ok")).run()
"""


def run_cli(argv, root):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = main(["-C", str(root), *argv])
    return code, out.getvalue()


def running(pid):
    return not dr.owner_gone(pid, "", "")


@unittest.skipUnless(os.name == "posix", "process groups and pid checks are POSIX")
class RecoveryCase(DispatchCase):
    def setUp(self):
        super().setUp()
        self.tree = self.root / ".agtoosa" / "lanes" / "dev-900-story"
        self.pidfile = self.root.parent / "agent.pid"

    def killed_at(self, stage):
        env = dict(os.environ, PIDFILE=str(self.pidfile))
        child = subprocess.Popen([sys.executable, "-c", textwrap.dedent(CHILD), str(self.root), stage, str(REPO),
                                  str(approvals._key_path()), TEST_COMMAND], env=env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if stage == "agent":
            deadline = time.monotonic() + 60
            while not self.agent_recorded():  # the agent can write its pid before the dispatch records its group
                self.assertLess(time.monotonic(), deadline, "the agent never started or was never recorded")
                self.assertIsNone(child.poll())
                time.sleep(0.05)
            child.kill()
        _, err = child.communicate(timeout=90)
        self.assertEqual(child.returncode, -signal.SIGKILL, err.decode())
        self.assertTrue((self.root / dr.LOCK).is_dir())

    def agent_recorded(self):
        if not (self.pidfile.is_file() and self.pidfile.read_text(encoding="utf-8")):
            return False
        units = json.loads((self.root / dr.STATE).read_text(encoding="utf-8"))["units"].values()
        return int(self.pidfile.read_text(encoding="utf-8")) in [g["pgid"] for unit in units for g in unit["groups"]]

    def journal(self):
        path = self.root / dp.JOURNAL
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def assert_recovers_and_finishes(self, stage, interrupted):
        self.killed_at(stage)
        result = self.dispatch(write_unit)
        self.assertFalse(result["needs_human"], result)
        self.assertEqual(result["open_tasks"], [])
        self.assertIn("reclaimed the lock", result["recovered"][0])
        records = self.journal()
        self.assertEqual(sum(r["status"] == "interrupted" for r in records), interrupted, records)
        self.assertEqual(len({r["id"] for r in records}), len(records))
        for leftover in (dr.LOCK, dr.STATE, dp.ACTIVE):
            self.assertFalse((self.root / leftover).exists(), leftover)
        return result


class KilledAtEachStageTests(RecoveryCase):
    # DEV-294 AC-2 AC-4 AC-5
    def test_after_taking_the_lock(self):
        self.assert_recovers_and_finishes("lock", 0)

    def test_after_making_a_lane(self):
        self.assert_recovers_and_finishes("lane", 0)

    def test_after_recording_the_start(self):
        self.assert_recovers_and_finishes("started", 1)

    def test_during_checks(self):
        self.assert_recovers_and_finishes("checks", 1)

    def test_after_merging(self):
        self.assert_recovers_and_finishes("merged", 1)
        patch = next((self.root / dp.RUNS).glob("*.integration.patch")).read_text(encoding="utf-8")
        self.assertIn("one.txt", patch)

    def test_after_ticking_before_the_commit(self):
        self.assert_recovers_and_finishes("ticked", 1)
        patch = next((self.root / dp.RUNS).glob("*.integration.patch")).read_text(encoding="utf-8")
        self.assertIn("spec-DEV-900", patch)

    def test_after_the_commit_before_the_record(self):
        self.assert_recovers_and_finishes("committed", 1)
        self.assertIn("after this work was committed", self.journal()[0]["summary"])

    def test_after_the_record(self):
        self.assert_recovers_and_finishes("journalled", 0)


class KilledWhileTheAgentRunsTests(RecoveryCase):
    def test_recover_stops_the_agent_saves_its_work_and_asks(self):
        # DEV-294 AC-3 AC-4 AC-6
        self.killed_at("agent")
        pid = int(self.pidfile.read_text(encoding="utf-8"))
        self.assertTrue(running(pid))

        code, out = run_cli(["build", "DEV-900", "--dispatch", "--recover"], self.root)

        self.assertEqual(code, 0, out)
        for text in ("reclaimed the lock", f"stopped process group {pid}", "as interrupted"):
            self.assertIn(text, out)
        self.assertFalse(running(pid))
        [record] = self.journal()
        self.assertEqual(record["status"], "interrupted")
        diff = (self.root / record["diff"]).read_text(encoding="utf-8")
        self.assertIn("one.txt", diff)
        self.assertNotIn("ghp_" + "a" * 36, diff)
        self.assertNotIn("SECRET=1", diff)
        note = (self.root / record["handoff"]).read_text(encoding="utf-8")
        self.assertIn("Next action", note)
        card = json.loads((self.root / ".agtoosa/project-manager/pending/dispatch-DEV-900.json").read_text(encoding="utf-8"))
        self.assertIn("interrupted", card["question"])
        ledger = (self.root / ".agtoosa/evidence/DEV-900.jsonl").read_text(encoding="utf-8")
        self.assertIn('"status": "interrupted"', ledger)
        self.assertEqual(run_cli(["build", "DEV-900", "--dispatch", "--recover"], self.root)[1].strip(), "Nothing to recover.")

    def test_a_group_that_cannot_be_confirmed_stopped_refuses(self):
        # DEV-294 AC-3
        self.killed_at("agent")
        pid = int(self.pidfile.read_text(encoding="utf-8"))
        self.addCleanup(lambda: running(pid) and os.killpg(pid, signal.SIGKILL))
        lane = self.root / ".agtoosa/lanes/dev-900-t1.1"
        with mock.patch.object(dr, "stop_group", return_value=False):
            with self.assertRaisesRegex(dp.DispatchError, "could not be confirmed stopped"):
                self.dispatch(write_unit)
        self.assertEqual(self.adapter.requests, [])
        self.assertTrue((lane / "one.txt").exists())
        self.assertEqual(self.journal(), [])
        self.assertFalse(self.dispatch(write_unit)["needs_human"])


class UnownedChangeTests(RecoveryCase):
    def test_a_change_the_dead_run_did_not_make_is_named_and_kept(self):
        # DEV-294 AC-5
        self.killed_at("merged")
        (self.tree / "check.py").write_text("# mine\n", encoding="utf-8")
        (self.tree / "one.txt").write_text("edited by me\n", encoding="utf-8")
        with self.assertRaisesRegex(dp.DispatchError, "did not make: .*check.py.*one.txt|did not make: .*one.txt.*check.py"):
            self.dispatch(write_unit)
        self.assertEqual((self.tree / "check.py").read_text(encoding="utf-8"), "# mine\n")
        self.assertEqual((self.tree / "one.txt").read_text(encoding="utf-8"), "edited by me\n")
        self.assertEqual(self.adapter.requests, [])
        self.assertTrue((self.root / dr.STATE).exists())

        git(self.tree, "checkout", "-q", "HEAD", "--", "check.py")
        (self.tree / "one.txt").write_text("one", encoding="utf-8")
        self.assertFalse(self.dispatch(write_unit)["needs_human"])

    def test_changed_git_settings_stop_recovery(self):
        self.killed_at("started")
        hook = self.root / ".git" / "hooks" / "post-checkout"
        hook.write_text("#!/bin/sh\n", encoding="utf-8")
        report = dp.recover(self.root)
        self.assertIn("git settings changed", report["refused"][0])
        self.assertTrue((self.root / dr.STATE).exists())
        hook.unlink()
        self.assertEqual(dp.recover(self.root)["refused"], [])


class LockTests(DispatchCase):
    # DEV-294 AC-1 AC-2
    def held_by(self, **owner):
        lock = self.root / dr.LOCK
        lock.mkdir(parents=True)
        values = {"pid": os.getpid(), "start": dr.start_identity(os.getpid()), "boot": dr.boot_id(),
                  "host": socket.gethostname(), "started_at": "then", "heartbeat": "then"}
        values.update(owner)
        (lock / dr.OWNER).write_text(json.dumps(values), encoding="utf-8")

    def assert_refused(self, text):
        before = sorted(p.name for p in (self.root / dr.LOCK).iterdir())
        with self.assertRaisesRegex(dp.DispatchError, text):
            self.dispatch(write_unit)
        with self.assertRaisesRegex(dp.DispatchError, text):
            dp.recover(self.root)
        self.assertEqual(sorted(p.name for p in (self.root / dr.LOCK).iterdir()), before)
        self.assertEqual(self.adapter.requests, [])
        self.assertFalse((self.root / ".agtoosa" / "lanes").exists())

    def test_a_live_owner_is_refused_by_name(self):
        self.held_by()
        self.assert_refused(f"another dispatch is running: process {os.getpid()} ")

    def test_another_host_is_refused(self):
        self.held_by(host="elsewhere", pid=999999999)
        self.assert_refused("another host by process 999999999 on elsewhere")

    def test_an_unreadable_owner_is_refused(self):
        (self.root / dr.LOCK).mkdir(parents=True)
        self.assert_refused("no readable owner")

    @unittest.skipUnless(os.name == "posix", "pid checks are POSIX")
    def test_a_reused_pid_and_a_reboot_count_as_gone(self):
        for stale in ({"start": "1"}, {"boot": "an-earlier-boot"}):
            self.held_by(**stale)
            self.assertFalse(self.dispatch(write_unit)["needs_human"])

    def test_the_owner_is_recorded_and_the_heartbeat_refreshes(self):
        lock = dr.DispatchLock(self.root, heartbeat_seconds=0.02)
        lock.take()
        self.addCleanup(lock.release)
        read = lambda: json.loads((self.root / dr.LOCK / dr.OWNER).read_text(encoding="utf-8"))
        first = read()
        self.assertEqual((first["pid"], first["host"]), (os.getpid(), socket.gethostname()))
        self.assertTrue(first["start"] or os.name != "posix")
        deadline = time.monotonic() + 10
        while read()["heartbeat"] == first["heartbeat"]:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.02)

    def test_a_repository_cannot_supply_the_recovery_state(self):
        path = self.root / dr.STATE
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
        git(self.root, "add", "-f", dr.STATE.as_posix())
        with self.assertRaisesRegex(dp.DispatchError, "tracked by git"):
            dp.recover(self.root)

    def test_recover_flag_needs_dispatch(self):
        code, out = run_cli(["build", "DEV-900", "--recover"], self.root)
        self.assertEqual(code, 1, out)


if __name__ == "__main__":
    unittest.main()
