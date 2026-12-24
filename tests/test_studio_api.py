"""Studio's Home, Specs, Plan and Agents screens and its two actions (DEV-291)."""

import http.client
import json
import threading
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.server import run_studio_server
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.mcp.server import MCPServer
from agtoosa.security import approvals
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow.studio_data import StudioData

from interview_record import record_answers

WEB = Path(__file__).parent.parent / "agtoosa" / "graph" / "web"


class FakeProcess:
    def __init__(self, argv, **kwargs):
        self.argv = argv

    def poll(self):
        return None


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("AGTOOSA_APPROVAL_KEY_FILE", str(tmp_path / "key"))
    root = tmp_path / "repo"
    (root / "docs" / "specs").mkdir(parents=True)
    main(["-C", str(root), "spec", "new", "<img src=x onerror=alert(1)>", "--goal", "Say hello",
          "--proof", "A test", "--criterion", "It says hello", "--task", "Say it (AC-1)"])
    record_answers(root, "DEV-001")
    return root


def serve(root, can_act, spawned=None):
    store = GraphStore(root / ".agtoosa" / "graph.db")
    spawned = [] if spawned is None else spawned

    def spawn(argv, **kwargs):
        spawned.append(argv)
        return FakeProcess(argv)

    server = run_studio_server(store, root, port=0, studio=StudioData(root, store, spawn=spawn), can_act=can_act)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def call(server, path, token=True, cookie="", body=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=30)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Agtoosa-Token"] = server.session_token
    if cookie:
        headers["Cookie"] = cookie
    conn.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), headers)
    reply = conn.getresponse()
    raw = reply.read()
    data = json.loads(raw) if raw.startswith(b"{") else {}
    conn.close()
    return reply.status, data, reply.getheader("Set-Cookie") or ""


def claim(server):
    status, _, cookie = call(server, "/api/studio/session", body={"code": server.act_code})
    assert status == 200 and "HttpOnly" in cookie and "SameSite=Strict" in cookie
    return cookie.split(";")[0]


def story_id(root):
    return sorted((root / "docs" / "specs").glob("spec-DEV-*.md"))[0].name.split("-")[1:3]


def the_story(root):
    return "-".join(story_id(root))


def test_views_return_data_and_named_empty_states(tmp_path):
    # DEV-291 AC-1 AC-3
    (tmp_path / ".agtoosa").mkdir()
    server = serve(tmp_path, can_act=True)
    try:
        home = call(server, "/api/studio/home")[1]
        assert home["next"]["phase"] == "idle" and home["forecast"]["message"]
        assert home["running"] == 0 and home["waiting"] == 0 and home["graph"]["built"] in (True, False)
        assert call(server, "/api/studio/specs")[1]["empty"]
        assert call(server, "/api/studio/plan")[1]["empty"]
        agents = call(server, "/api/studio/agents")[1]
        assert agents["used"] == {"tokens": 0, "seconds": 0} and agents["stopped"] == []
    finally:
        server.shutdown()
        server.server_close()


def test_specs_show_criteria_proof_drift_and_approval(project):
    # DEV-291 AC-3
    server = serve(project, can_act=True)
    try:
        spec = call(server, "/api/studio/specs")[1]["stories"][0]
        assert spec["criteria"][0]["text"] == "It says hello" and spec["criteria"][0]["proof"] == []
        assert spec["drift"] == [] and spec["approval"]["approved"] is False
        assert call(server, "/api/studio/plan")[1]["rows"] is not None
    finally:
        server.shutdown()
        server.server_close()


def test_without_the_token_approvals_and_agent_data_stay_hidden(project):
    # DEV-291 AC-4
    server = serve(project, can_act=True)
    try:
        assert call(server, "/api/studio/specs", token=False)[1]["stories"][0]["approval"] is None
        assert call(server, "/api/studio/agents", token=False)[0] == 401
        assert call(server, "/api/studio/approve", token=False, body={"story": the_story(project)})[0] == 403
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("path", ["/api/studio/approve", "/api/studio/run"])
def test_approve_and_run_need_a_persons_session_link(project, path):
    # DEV-291 AC-4
    spawned = []
    agent_started = serve(project, can_act=False, spawned=spawned)
    person_started = serve(project, can_act=True, spawned=spawned)
    try:
        assert agent_started.act_code == ""
        assert call(agent_started, "/api/studio/session", body={"code": "guess"})[0] == 403
        assert call(agent_started, path, body={"story": the_story(project)})[0] == 403
        assert call(person_started, path, body={"story": the_story(project)})[0] == 403  # token, no cookie
        claim(person_started)
        assert call(person_started, "/api/studio/session", body={"code": person_started.act_code})[0] == 403  # once
        assert spawned == []
    finally:
        for server in (agent_started, person_started):
            server.shutdown()
            server.server_close()


def test_a_persons_session_approves_then_runs(project):
    # DEV-291 AC-3 AC-4
    story = the_story(project)
    spawned = []
    server = serve(project, can_act=True, spawned=spawned)
    try:
        cookie = claim(server)
        assert call(server, "/api/studio/run", cookie=cookie, body={"story": story})[0] == 400  # not approved
        status, data, _ = call(server, "/api/studio/approve", cookie=cookie, body={"story": story})
        assert status == 200, data
        check = approvals.verify(project, story, "spec", sa.find_spec(project, story))
        assert check.valid and check.record["made_by"] == "studio"
        assert call(server, "/api/studio/run", cookie=cookie, body={"story": story})[0] == 200
        assert spawned[0][-4:] == ["next", "auto", "--story", story]
        assert call(server, "/api/studio/run", cookie=cookie, body={"story": story})[0] == 400  # already running
        log = (project / ".agtoosa" / "studio-actions.jsonl").read_text(encoding="utf-8")
        assert '"outcome": "approved"' in log and server.act_code not in log
    finally:
        server.shutdown()
        server.server_close()


def test_studio_offers_no_merge_release_or_deploy_and_scans_offer_nothing(project):
    # DEV-291 AC-5
    scripts = "".join((WEB / "js" / name).read_text(encoding="utf-8")
                      for name in ("home_view.js", "specs_view.js", "plan_view.js", "agents_view.js"))
    assert not any(word in scripts for word in ("/merge", "/release", "/deploy", '"merge"', '"release"', '"deploy"'))
    store = GraphStore(project / ".agtoosa" / "graph.db")
    server = run_studio_server(store, project, port=0, read_only=True, studio=StudioData(project, store), can_act=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert server.act_code == ""
        assert call(server, "/api/studio/home")[0] == 404
        assert call(server, "/api/studio/approve", body={"story": the_story(project)})[0] == 403
    finally:
        server.shutdown()
        server.server_close()


def test_studio_next_and_the_mcp_tool_agree(project, capsys):
    # DEV-291 AC-6
    capsys.readouterr()
    studio = StudioData(project, GraphStore(project / ".agtoosa" / "graph.db")).home()["next"]
    main(["-C", str(project), "next", "dry", "--json"])
    shown = json.loads(capsys.readouterr().out)
    tool = json.loads(MCPServer(project).handle_tool_call("agtoosa_next_work_order", {}))
    for other in (shown, tool):
        assert (other["story"], other["phase"], other["reason"]) == (studio["story"], studio["phase"], studio["reason"])


def test_the_page_has_five_sections_with_advanced_views_under_graph(project):
    # DEV-291 AC-1 AC-2 AC-7
    html = (WEB / "index.html").read_text(encoding="utf-8")
    nav = html.split('<nav class="perspective-switcher"')[1].split("</nav>")[0]
    assert [part.split("</span>")[1].split("<")[0].strip() for part in nav.split("<button")[1:]] == \
        ["Home", "Graph", "Specs", "Plan", "Agents"]
    advanced = html.split('<details class="graph-advanced">')[1].split("</details>")[0]
    assert all(f'data-view="{view}"' in advanced for view in ("radar", "pipeline", "blast"))
    page = VisualizerEngine(GraphStore(project / ".agtoosa" / "graph.db"), workspace_root=project).generate_html()
    assert "function renderHome" in page and 'switchView((window.location?.protocol || "").startsWith("http") ? "home"' in page
