"""DEV-297: the Studio view of agent runs. Agents are stand-ins."""

import json
import os
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from argparse import Namespace
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.cli.graph_cmd import cmd_graph_view, get_default_db_path
from agtoosa.graph import server as studio_server
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.security import approvals
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import dispatch_recovery as dr
from agtoosa.workflow.run_view import FILE_LIMIT, RunView
from tests.test_dispatch_handoff import limited
from tests.test_orchestration import DispatchCase, write_unit

TAG = '<img src=x onerror="pwn()">'
SCRIPT = Path(studio_server.__file__).parent / "web" / "js" / "runs_view.js"
NODE = shutil.which("node")


class RunsCase(DispatchCase):
    def view(self):
        return RunView(self.root)

    def story(self):
        return next(s for s in self.view().run_overview()["stories"] if s["story"] == "DEV-900")

    def unit(self, unit_id="T1.1"):
        return next(u for u in self.story()["units"] if u["unit"] == unit_id)

    def serve(self, **kwargs):
        store = GraphStore(self.root / ".agtoosa" / "studio.db")
        server = studio_server.run_studio_server(store, self.root, port=0, runs=self.view(), **kwargs)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def get(self, server, path, token=True):
        headers = {"X-Agtoosa-Token": server.session_token} if token else {}
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}{path}", headers=headers)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as err:
            body = err.read()
            return err.code, json.loads(body) if body.startswith(b"{") else {}


class ScreenDataTests(RunsCase):
    def test_running(self):
        # DEV-297 AC-1
        seen = []

        def watch(request):
            if request.unit == "T1.1":
                story = self.story()
                seen.append((self.view().run_overview()["running"], story["units"][0], story["approval"]["command"],
                             self.view().run_detail(request.run_id)))
            write_unit(request)

        self.dispatch(watch)
        running, row, command, detail = seen[0]
        self.assertTrue(running)
        self.assertEqual((row["unit"], row["state"], row["agent"], row["attempts"]), ("T1.1", "running", "fake", 1))
        self.assertGreaterEqual(row["seconds"], 0)
        self.assertEqual(command, "", "no dispatch command while the story is being dispatched")
        self.assertTrue(detail["unfinished"])

    def test_passed_with_checks_files_diff_and_log(self):
        # DEV-297 AC-1 AC-2
        self.dispatch(write_unit)
        overview = self.view().run_overview()
        self.assertFalse(overview["running"])
        row = self.unit()
        self.assertEqual((row["state"], row["agent"], row["attempts"]), ("passed", "fake", 1))
        self.assertGreater(row["tokens"], 0)
        detail = self.view().run_detail(row["run_id"])
        self.assertEqual([(c["name"], c["ok"], c["stage"]) for c in detail["checks"]],
                         [("tests", True, "run"), ("gate", True, "run"), ("tests", True, "merged"), ("gate", True, "merged")])
        self.assertEqual(detail["files"], ["one.txt"])
        self.assertIn("one.txt", detail["diff"]["text"])
        self.assertIn("== tests exit 0", detail["log"]["text"])
        self.assertEqual(detail["handoff"]["text"], "")

    def test_stopped_shows_why_the_note_the_decision_and_the_command(self):
        # DEV-297 AC-1 AC-2 AC-3
        self.dispatch(write_unit, gate=lambda tree, timeout: (False, "LAYER_VIOLATION here"), max_attempts=1)
        row = self.unit()
        self.assertEqual(row["state"], "failed")
        self.assertEqual(self.unit("T1.2")["state"], "not started")
        detail = self.view().run_detail(row["run_id"])
        self.assertIn(("gate", False), [(c["name"], c["ok"]) for c in detail["checks"]])
        self.assertIn("## Why it stopped", detail["handoff"]["text"])
        card = self.view().run_overview()["decisions"][0]
        self.assertEqual(card["command"], "agtoosa build DEV-900 --dispatch")
        self.assertEqual(self.story()["approval"], {"approved": True, "required": False, "reason": "", "command": card["command"]})

    def test_fallback_switches(self):
        # DEV-297 AC-1
        first = dp.aa.FakeAdapter(limited, "first")
        dp.Dispatcher(self.root, "DEV-900", first, dp.Settings(test_command="true"),
                      gate=lambda tree, timeout: (True, "ok"), fallbacks=[dp.aa.FakeAdapter(write_unit, "second")]).run()
        row = self.unit()
        self.assertEqual(row["agent"], "second")
        self.assertEqual([(s["from"], s["to"]) for s in row["switches"]], [("first", "second")])

    def test_interrupted_before_and_after_recovery(self):
        # DEV-297 AC-1
        state = dr.RunState(self.root, "DEV-900", "fake", {})
        run_id = "DEV-900-T1.1-1"
        state.open_unit({"id": "T1.1", "title": "one"}, run_id, "agtoosa/run/x", ".agtoosa/lanes/x", "base", "link")
        state.progress("T1.1", agent="second", attempts=2, tokens=40)
        story = self.story()
        self.assertEqual((self.unit()["state"], self.unit()["agent"], self.unit()["tokens"]), ("interrupted", "second", 40))
        self.assertEqual(story["recover_command"], "agtoosa build DEV-900 --dispatch --recover")
        state.path.unlink()
        dr.write_interrupted(self.root, {
            "story": "DEV-900", "entry": state.data["units"]["T1.1"], "agent": "second", "diff": "", "files": [],
            "landed": False, "summary": "the dispatch died", "acceptance": [], "switches": []})
        row = self.unit()
        self.assertEqual((row["state"], row["attempts"], row["tokens"]), ("interrupted", 2, 40))
        self.assertIn("interrupted", self.view().run_detail(run_id)["handoff"]["text"])
        self.assertEqual(self.story()["recover_command"], "")


class ApprovalTests(RunsCase):
    def test_a_missing_approval_shows_the_exact_command(self):
        # DEV-297 AC-3, DEV-311 AC-7
        approvals.revoke(self.root, "DEV-900", "spec")
        self.assertEqual(self.story()["approval"], {"approved": False, "required": False, "reason": "no_approval",
                                                    "command": "agtoosa build DEV-900 --dispatch"})
        (self.root / ".agtoosa" / "policy.yml").write_text("version: 1\napprovals:\n  require_signature: true\n", encoding="utf-8")
        self.assertEqual(self.story()["approval"],
                         {"approved": False, "required": True, "reason": "no_approval", "command": "agtoosa spec approve DEV-900"})

    def test_gated_cards_get_a_quoted_command_and_odd_ones_get_none(self):
        # DEV-297 AC-3
        folder = self.root / ".agtoosa" / "project-manager" / "pending"
        folder.mkdir(parents=True)
        cards = [("merge", "#12"), ("merge", "x; rm -rf ."), ("merge", "--approve"), ("invent", "DEV-900")]
        for i, (action, target) in enumerate(cards):
            (folder / f"{i}.json").write_text(json.dumps({"action": action, "target": target, "question": "ok?"}), encoding="utf-8")
        self.assertEqual([c["command"] for c in self.view().run_overview()["decisions"]],
                         ["agtoosa plan act merge '#12' --approve", "", "", ""])


class EndpointTests(RunsCase):
    def setUp(self):
        super().setUp()
        self.dispatch(write_unit)
        self.run_id = self.unit()["run_id"]

    def test_the_token_is_required(self):
        # DEV-297 AC-4
        server = self.serve()
        for path in ("/api/runs", f"/api/runs/{self.run_id}"):
            self.assertEqual(self.get(server, path, token=False)[0], 401, path)
            self.assertEqual(self.get(server, path)[0], 200, path)
        self.assertTrue(self.get(server, "/api/studio/session")[1]["runs"])

    def test_read_only_studios_have_no_run_endpoints(self):
        # DEV-297 AC-4
        server = self.serve(read_only=True)
        for path in ("/api/runs", f"/api/runs/{self.run_id}"):
            self.assertEqual(self.get(server, path)[0], 404, path)
        self.assertFalse(self.get(server, "/api/studio/session")[1]["runs"])

    def test_only_known_ids_and_no_traversal(self):
        # DEV-297 AC-4
        (self.root / ".agtoosa" / "secret.log").write_text("top secret", encoding="utf-8")
        (self.root / dp.RUNS / "DEV-900-T9-1.log").write_text("no record names me", encoding="utf-8")
        server = self.serve()
        for run_id in ("DEV-900-T9-1", "..%2Fsecret", "../secret", "DEV-900-x%2F..%2F..%2Fsecret", "%2Fetc%2Fpasswd", ""):
            status, body = self.get(server, "/api/runs/" + run_id)
            self.assertEqual(status, 404, run_id)
            self.assertNotIn("secret", json.dumps(body))

    def test_a_record_cannot_point_at_another_file_and_links_are_not_followed(self):
        # DEV-297 AC-4
        outside = self.root / "outside.txt"
        outside.write_text("top secret", encoding="utf-8")
        record = {"id": "DEV-900-T1.1-9", "stories": ["DEV-900"], "unit": "T1.1", "status": "failed",
                  "diff": "outside.txt", "log": "../outside.txt"}
        with (self.root / dp.JOURNAL).open("a", encoding="utf-8") as fh:
            fh.write("not json\n" + json.dumps(record) + "\n")
        self.assertEqual(self.view().run_detail(record["id"])["diff"]["text"], "")
        os.symlink(outside, self.root / dp.RUNS / f"{record['id']}.log")
        self.assertEqual(self.view().run_detail(record["id"])["log"]["text"], "")

    def test_files_are_redacted_and_bounded(self):
        # DEV-297 AC-2
        secret = "ghp_" + "a" * 36
        (self.root / dp.RUNS / f"{self.run_id}.log").write_text("x\n" * FILE_LIMIT + secret + "\nend\n", encoding="utf-8")
        log = self.view().run_detail(self.run_id)["log"]
        self.assertTrue(log["truncated"])
        self.assertLessEqual(len(log["text"]), FILE_LIMIT + 100)
        self.assertIn("end", log["text"])
        self.assertNotIn(secret, log["text"])


class LaunchTests(RunsCase):
    def test_graph_view_serve_passes_the_read_model_in(self):
        # DEV-297 AC-1
        with mock.patch.object(studio_server, "run_studio_server", side_effect=OSError("stop here")) as start:
            args = Namespace(serve=True, open=False, port=8080, host="127.0.0.1", strict_port=False, output=None,
                             filter=None)
            GraphStore(get_default_db_path(self.root))
            cmd_graph_view(args, self.root)
        self.assertIsInstance(start.call_args.kwargs["runs"], RunView)


# A page with no markup support at all: any attempt to assign markup fails the run.
DOM = r"""
const vm = require("vm"), fs = require("fs");
const data = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const texts = [], buttons = [];
function makeEl(tag) {
  const el = { tag, children: [], listeners: {}, classList: { contains: () => true },
    appendChild(c) { this.children.push(c); return c; },
    addEventListener(t, fn) { this.listeners[t] = fn; if (this.tag === "button") buttons.push(this); },
    set textContent(v) { this.children = []; texts.push(String(v)); }, get textContent() { return ""; } };
  for (const key of ["innerHTML", "outerHTML"]) Object.defineProperty(el, key, { set() { throw new Error("markup assigned"); } });
  el.insertAdjacentHTML = () => { throw new Error("markup assigned"); };
  return el;
}
const byId = {};
const calls = [];
const sandbox = { console: { debug() {} }, clearTimeout() {}, setTimeout() {}, JSON, Math, encodeURIComponent,
  document: { getElementById: id => byId[id] || (byId[id] = makeEl("div")), createElement: makeEl },
  location: { protocol: "http:" },
  studioFetch: async (url, options) => {
    calls.push([url, options || null]);
    const body = url === "/api/studio/session" ? { runs: true } : url === "/api/runs" ? data.overview : data.detail;
    return { ok: true, status: 200, json: async () => body };
  } };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), sandbox);
(async () => {
  await sandbox.refreshRuns();
  buttons[0].listeners.click();
  await new Promise(done => setImmediate(done));
  process.stdout.write(JSON.stringify({ texts, calls, hidden: byId["tab-runs"].hidden }));
})().catch(err => { console.error(err); process.exit(1); });
"""


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_screen_shows_agent_text_as_text_and_only_reads(tmp_path):
    # DEV-297 AC-5 AC-3
    row = {"run_id": "DEV-900-T1-1", "state": "failed", "agent": TAG, "attempts": 1, "seconds": 2, "tokens": 3,
           "switches": [{"from": TAG, "to": TAG, "reason": TAG}], "summary": TAG}
    story = {"story": "DEV-900", "title": TAG, "status": TAG, "recover_command": TAG,
             "approval": {"approved": False, "reason": TAG, "command": TAG},
             "units": [dict(row, unit="T1", title=TAG, earlier=[{"run_id": "DEV-900-T1-0", "state": TAG}])]}
    blob = {"text": TAG, "truncated": False}
    detail = dict(row, story="DEV-900", unit="T1", branch=TAG, unfinished=False, files=[TAG],
                  checks=[{"name": TAG, "ok": False, "stage": "run", "attempt": 1}], diff=blob, log=blob, handoff=blob)
    payload = {"overview": {"running": False, "stories": [story], "decisions": [{"question": TAG, "command": TAG}]},
               "detail": detail}
    harness, data = tmp_path / "dom.js", tmp_path / "data.json"
    harness.write_text(DOM, encoding="utf-8")
    data.write_text(json.dumps(payload), encoding="utf-8")
    run = subprocess.run([NODE, str(harness), str(SCRIPT), str(data)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    assert out["hidden"] is False
    assert sum(TAG in text for text in out["texts"]) >= 15
    assert {url for url, _ in out["calls"]} == {"/api/studio/session", "/api/runs", "/api/runs/DEV-900-T1-1"}
    assert all(options is None for _, options in out["calls"]), "the screen only reads"


def test_the_served_page_has_the_screen_and_no_controls_that_act(tmp_path):
    # DEV-297 AC-3 AC-5
    html = VisualizerEngine(GraphStore(tmp_path / "g.db"), workspace_root=tmp_path).generate_html()
    assert 'data-view="runs" id="tab-runs" hidden' in html
    assert "function showRuns" in html
    source = SCRIPT.read_text(encoding="utf-8")
    for banned in ("innerHTML", "insertAdjacentHTML", "method:", "POST"):
        assert banned not in source.replace("textContent", "")
