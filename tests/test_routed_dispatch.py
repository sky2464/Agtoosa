"""DEV-387: real git lanes, simulated native transports and local CLI fixtures only."""

import json
import sys
from unittest.mock import patch

from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import hybrid_agents as ha
from tests.test_orchestration import DispatchCase, TEST_COMMAND, TASKS, git, passing_gate

PATCH = "--- /dev/null\n+++ b/one.txt\n@@ -0,0 +1 @@\n+one\n"


def config():
    return {
        "test_command": TEST_COMMAND,
        "providers": {
            "default-builder": {"kind": "local", "model": "ignored"},
            "writer": {"kind": "local", "model": "test",
                       "profile": {"roles": ["docs"], "identity": "team1", "suitability": 5}},
            "spare": {"kind": "local", "model": "spare", "profile": {"roles": ["docs"]}},
        },
        "routing": {"attempt_tokens": 2000, "attempt_seconds": 30},
    }


class RoutedTests(DispatchCase):
    body = TASKS.replace("- [ ] **Task 1.2**: make two\n", "") + (
        "\n## Work packages\n\n- **WP-1**: one | files: one.txt | tasks: 1.1 | role: docs\n")

    def auto(self, data, **kwargs):
        (self.root / dp.CONFIG).write_text(json.dumps(data), encoding="utf-8")
        return dp.auto(self.root, "DEV-900", context_for=lambda *_: "", gate=passing_gate, **kwargs)

    def test_role_fallback_charge_and_resume(self):
        # DEV-387 AC-1, DEV-387 AC-2
        with patch.object(ha, "_native", side_effect=[ha._RateLimit(), (PATCH, 71)]) as transport:
            result = self.auto(config())
        self.assertFalse(result["needs_human"], result["runs"])
        run, = result["runs"]
        self.assertEqual([c.args[0].name for c in transport.call_args_list], ["writer", "spare"])
        self.assertEqual(run["switches"][0]["to"], "spare")
        self.assertEqual((run["attempts"], run["tokens"]), (2, 2071))
        self.assertIn("role=docs", run["routes"][0]["reason"])
        self.assertEqual(len(run["checks"]), 4)
        self.assertFalse((self.root / "one.txt").exists())
        self.assertEqual(git(self.root, "show", result["branch"] + ":one.txt"), "one\n")
        self.assertEqual(result["builders"], ["spare", "team1", "writer"])
        (self.root / dp.JOURNAL).unlink()
        with patch.object(ha, "_native", side_effect=AssertionError("resumed a complete unit")) as no_calls:
            resumed = self.auto(config())
            no_calls.assert_not_called()
        self.assertEqual(resumed["runs"], [])
        self.assertEqual(resumed["builders"], result["builders"])

    def test_override_and_privacy(self):
        # DEV-387 AC-1
        data = config()
        data["providers"]["cloud"] = {"kind": "custom", "endpoint": "https://example.invalid/test",
                                      "model": "test", "profile": {"roles": ["docs"]}}
        with patch.object(ha, "_native", return_value=(PATCH, 65)) as transport:
            for agent in ("missing", "cloud"):
                with self.assertRaises(dp.DispatchError):
                    self.auto(data, agent=agent)
            self.assertTrue(self.auto(data, agent="default-builder")["needs_human"])
            transport.assert_not_called()
            run, = self.auto(data, agent="spare")["runs"]
        self.assertEqual(run["agent"], "spare")
        self.assertIn("override", run["routes"][0]["reason"])
        self.assertNotIn("example.invalid", (self.root / dp.JOURNAL).read_text())

    def test_no_fallback_past_global_attempt_limit(self):
        # DEV-387 AC-2
        data = config()
        data["routing"]["limits"] = dict(max_attempts=1, max_tokens=9000, max_seconds=120, max_spend=0)
        with patch.object(ha, "_native", side_effect=ha._RateLimit()) as transport:
            run, = self.auto(data)["runs"]
        self.assertEqual(transport.call_count, 1)
        self.assertEqual((run["attempts"], run["tokens"]), (1, 2000))
        self.assertEqual(run["status"], "paused")

    def test_command_patch_still_requires_passing_checks(self):
        # DEV-387 AC-2
        data = config()
        data["providers"] = {"cli": {"kind": "command", "profile": {"roles": ["docs"]},
                                     "argv": [sys.executable, "-c", f"print({PATCH!r})"]}}
        data["privacy"] = {"mode": "external", "external_consent": True, "allowed_providers": ["cli"]}
        data.update(max_attempts=1, test_command=f"{sys.executable} -c \"exit(1)\"")
        run, = self.auto(data)["runs"]
        self.assertEqual(run["files"], ["one.txt"])
        self.assertEqual(run["status"], "failed")
        self.assertFalse(run["checks"][0]["ok"])
        self.assertNotIn("- [x]", self.story_spec())

    def test_legacy_auto_fallback(self):
        # DEV-387 AC-2
        data = {"test_command": TEST_COMMAND, "default": "first", "fallback": ["second"],
                "adapters": {"first": {"argv": [sys.executable, "-c", "print('usage limit');exit(1)"]},
                             "second": {"argv": [sys.executable, "-c", "open('one.txt','w').write('ok')"]}}}
        with self.assertRaises(dp.DispatchError):
            self.auto(dict(data, privacy={"mode": "offline"}))
        result = self.auto(data)
        self.assertFalse(result["needs_human"], result["runs"])
        self.assertEqual(result["builders"], ["first", "second"])
