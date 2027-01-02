"""Studio's Home, Specs, Plan and Agents screens and its two actions (DEV-291)."""

import http.client
import json
import subprocess
import threading
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.server import run_studio_server
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.mcp.server import MCPServer
from agtoosa.review.intelligence import DriftFinding, DriftReport
from agtoosa.security import approvals
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow.review_record import record_review, review_state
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


def test_the_page_has_five_sections_with_the_code_views_under_graph(project):
    # DEV-291 AC-1 AC-2 AC-7
    html = (WEB / "index.html").read_text(encoding="utf-8")
    nav = html.split('<nav class="perspective-switcher"')[1].split("</nav>")[0]
    assert [part.split("</span>")[1].split("<")[0].strip() for part in nav.split("<button")[1:]] == \
        ["Home", "Graph", "Specs", "Plan", "Agents"]
    tabs = html.split('<nav id="graph-subnav"')[1].split("</nav>")[0]
    assert all(f'data-view="{view}"' in tabs for view in ("overview", "c4", "network", "radar", "pipeline", "blast"))
    page = VisualizerEngine(GraphStore(project / ".agtoosa" / "graph.db"), workspace_root=project).generate_html()
    assert "function renderHome" in page and 'switchView((window.location?.protocol || "").startsWith("http") ? "home"' in page


def reviewed_repo(tmp_path):
    root = tmp_path / "reviewed"
    root.mkdir()
    (root / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(root, "init", "-q")
    save(root, "first")
    main(["-C", str(root), "graph", "build"])
    return root, GraphStore(root / ".agtoosa" / "graph.db")


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=root, check=True,
                   capture_output=True)


def save(root, message):
    (root / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)


def test_a_review_keeps_its_reasons_without_secrets(tmp_path):
    # DEV-426 AC-1
    root, store = reviewed_repo(tmp_path)
    secret = "ghp_" + "a1B2" * 9
    notes = [DriftFinding("INFO", "BLAST_RADIUS", "note", "a.py")] * 25
    record_review(store, root, DriftReport("BLOCKED", notes + [DriftFinding("ERROR", "CYCLE", f"loop {secret}", "a.py")]))
    review = StudioData(root, store).home()["graph"]["review"]
    assert (review["state"], review["verdict"], review["findings"]) == ("blocked", "BLOCKED", 26)
    assert len(review["reasons"]) == 20 and review["reasons"][0]["category"] == "CYCLE"
    assert secret not in json.dumps(review) and "loop" in review["reasons"][0]["message"]


def test_text_and_json_reviews_are_both_saved(tmp_path, capsys):
    # DEV-426 AC-1
    root, store = reviewed_repo(tmp_path)
    for flags in ([], ["--json"]):
        store.set_metadata("last_review_verdict", "")
        assert review_state(store, root)["state"] == "missing"
        main(["-C", str(root), "review", *flags])
        assert review_state(store, root)["state"] == "passed" and review_state(store, root)["at"]
    capsys.readouterr()


def test_an_older_graph_or_damaged_reasons_still_open(tmp_path):
    # DEV-426 AC-1
    root, store = reviewed_repo(tmp_path)
    assert review_state(None, root)["state"] == review_state(store, root)["state"] == "missing"
    store.set_metadata("last_review_verdict", "APPROVED")
    assert StudioData(root, store).home()["graph"]["review"]["state"] == "unknown"
    record_review(store, root, DriftReport("BLOCKED", []))
    store.set_metadata("last_review_reasons", "{broken")
    assert review_state(store, root)["state"] == "blocked" and review_state(store, root)["reasons"] == []


def test_a_review_goes_out_of_date_with_the_commit_or_the_indexed_code(tmp_path):
    # DEV-426 AC-3
    root, store = reviewed_repo(tmp_path)
    record_review(store, root, DriftReport("APPROVED", []))
    main(["-C", str(root), "graph", "build", "--clean"])
    assert review_state(store, root)["state"] == "passed"  # rebuilding the same code changes nothing
    (root / "a.py").write_text("x = 2\n", encoding="utf-8")
    main(["-C", str(root), "graph", "build"])
    assert review_state(store, root)["state"] == "outdated"
    record_review(store, root, DriftReport("APPROVED", []))
    save(root, "second")
    assert review_state(store, root)["state"] == "outdated"
    assert StudioData(root, store).home()["graph"]["review"]["state"] == "outdated"


def write_spec(folder, number, title, status="Build-ready", done=False):
    folder.mkdir(parents=True, exist_ok=True)
    story = f"DEV-{number:03d}"
    (folder / f"spec-{story}-x.md").write_text(
        f"# {story}: {title}\n\n> **Status:** {status}\n\n## 2. Acceptance Criteria\n\n- **AC-1**: It works.\n\n"
        f"## 3. Tasks\n\n- [{'x' if done else ' '}] **Task 1.1**: Do it.\n", encoding="utf-8")


def write_plan(root, stories):
    (root / "docs" / "plan").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "plan" / "plan.json").write_text(json.dumps({"version": 1, "stories": stories}), encoding="utf-8")


def test_home_and_plan_show_the_same_open_work(tmp_path):
    # DEV-426 AC-4
    write_spec(tmp_path / "docs" / "specs", 1, "Has a spec")
    write_plan(tmp_path, {"DEV-001": {"title": "Has a spec", "status": "ready"},
                          "DEV-002": {"title": "Only planned", "status": "backlog"},
                          "DEV-003": {"title": "Finished", "status": "done"}})
    studio = StudioData(tmp_path)
    home, plan = studio.home()["open"], studio.plan()["rows"]
    assert [s["story"] for s in home] == [r["story"] for r in plan] == ["DEV-001", "DEV-002"]
    assert [s["needs_spec"] for s in home] == [r["needs_spec"] for r in plan] == [False, True]
    assert [s["story"] for s in studio.specs()["needs_spec"]] == ["DEV-002"]


def test_open_work_lists_a_story_after_the_ones_it_depends_on(tmp_path):
    # DEV-426 AC-4
    write_plan(tmp_path, {"DEV-001": {"title": "Second", "status": "ready", "depends_on": ["DEV-002"]},
                          "DEV-002": {"title": "First", "status": "ready"}})
    assert [r["story"] for r in StudioData(tmp_path).plan()["rows"]] == ["DEV-002", "DEV-001"]


def test_this_project_has_closed_the_measured_parity_rows():
    # DEV-426 AC-4
    plan = json.loads((Path(__file__).parent.parent / "docs" / "plan" / "plan.json").read_text(encoding="utf-8"))
    assert {plan["stories"][f"DEV-0{n}"]["status"] for n in range(64, 70)} == {"done"}


def test_plan_dates_need_an_estimate_for_the_story_and_everything_before_it(tmp_path):
    # DEV-426 AC-5
    write_plan(tmp_path, {"DEV-001": {"title": "Sized", "status": "ready", "estimate": 2},
                          "DEV-002": {"title": "After sized", "status": "ready", "estimate": 1, "depends_on": ["DEV-001"]},
                          "DEV-003": {"title": "Not sized", "status": "ready"},
                          "DEV-004": {"title": "After a guess", "status": "ready", "estimate": 1, "depends_on": ["DEV-003"]},
                          "DEV-005": {"title": "Two steps after", "status": "ready", "estimate": 1, "depends_on": ["DEV-004"]}})
    plan = StudioData(tmp_path).plan()
    dated = {r["story"]: bool(r["start"] and r["finish"]) for r in plan["rows"]}
    assert dated == {"DEV-001": True, "DEV-002": True, "DEV-003": False, "DEV-004": False, "DEV-005": False}
    assert plan["critical_path"] == [] and plan["finish"] is None
    assert next(r for r in plan["rows"] if r["story"] == "DEV-004")["after"] == ["DEV-003"]


def test_plan_shows_the_critical_path_once_everything_is_estimated(tmp_path):
    # DEV-426 AC-5
    write_plan(tmp_path, {"DEV-001": {"title": "A", "status": "ready", "estimate": 2},
                          "DEV-002": {"title": "B", "status": "ready", "estimate": 1, "depends_on": ["DEV-001"]}})
    plan = StudioData(tmp_path).plan()
    assert plan["critical_path"] == ["DEV-001", "DEV-002"] and plan["finish"] == plan["rows"][1]["finish"]


def test_specs_list_open_work_then_every_finished_story_newest_first(tmp_path):
    # DEV-426 AC-8
    write_spec(tmp_path / "docs" / "specs", 4, "Open")
    write_spec(tmp_path / "docs" / "specs", 2, "Finished", "Shipped", done=True)
    for number in (1, 3, 9):
        write_spec(tmp_path / "docs" / "archive" / "specs", number, f"Old {number}", "Shipped", done=True)
    stories = StudioData(tmp_path).specs(private=True)["stories"]
    assert [s["story"] for s in stories] == ["DEV-004", "DEV-009", "DEV-003", "DEV-002", "DEV-001"]
    assert [s["archived"] for s in stories] == [False, True, True, False, True]
    assert stories[1]["criteria"][0]["text"] == "It works." and stories[1]["approval"] is None


def test_home_lists_what_shipped_most_recently_first(tmp_path):
    # DEV-428 AC-1
    (tmp_path / "docs").mkdir()
    rows = [f"| DEV-00{n} | **S{n}** | Shipped 2026-12-0{day} |" for n, day in ((1, 3), (2, 9), (3, 1))]
    (tmp_path / "docs" / "Master-Plan.md").write_text("\n".join(rows), encoding="utf-8")
    home = StudioData(tmp_path).home()
    assert home["open"] == [] and home["next"]["skill"] == "/ag-plan"
    assert [r["story"] for r in home["recent"]] == ["DEV-002", "DEV-001", "DEV-003"]


def test_references_without_a_match_are_split_by_whether_the_project_defines_the_name(tmp_path):
    # DEV-428 AC-5
    store = GraphStore(tmp_path / "g.db")
    store.insert_batch(
        [Node(id="func:a.py:run", name="run", node_type=NodeType.FUNCTION, path="a.py")],
        [Edge(source_id="func:a.py:run", target_id=target, edge_type=EdgeType.CALLS, provenance="unresolved")
         for target in ("func:json.dumps", "func:print", "func:other.run")])
    engine = VisualizerEngine(store, workspace_root=tmp_path)
    assert engine.extract_graph_data()["workspaceMetadata"]["unmatched"] == {"outside": 2, "unclear": 1}
