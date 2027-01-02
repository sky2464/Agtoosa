"""The bundled Studio script loads cleanly and never turns repository text into markup or code."""

from html.parser import HTMLParser
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.parser import ParserEngine

NODE = shutil.which("node")
STUB = Path(__file__).with_name("studio_dom_stub.js")
pytestmark = pytest.mark.skipif(NODE is None or sys.platform == "win32", reason="needs node and POSIX file names")

QUOTE = "q');pwn();('"
TAG = '"><img src=x onerror=pwn()>'


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.problems = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if tag == "img" or name == "onerror":
                self.problems.append(f"injected element: <{tag} {name}>")
            # Hostile text may only appear inside a double-quoted JavaScript string.
            if name.startswith("on") and "pwn" in re.sub(r'"(?:[^"\\]|\\.)*"', '""', value or ""):
                self.problems.append(f"injected code: {name}={value}")


def render(tmp_path, monkeypatch):
    root = tmp_path / "ws"
    (root / "docs" / "specs").mkdir(parents=True)
    (root / "docs" / "specs" / "DEV-001.md").write_text(
        f"# DEV-001: {TAG}\n\n## Acceptance Criteria\n- [ ] AC-1: {TAG}\n", encoding="utf-8")
    for name in (QUOTE, TAG):
        (root / f"{name}.py").write_text(f'def helper():\n    """{TAG}"""\n    return 1\n', encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(root, store)

    original = VisualizerEngine.extract_graph_data

    def hostile(self, filter_type=None):
        data = original(self, filter_type)
        data["cycleData"] = [[{"id": QUOTE, "name": TAG}]]
        data["topHubsData"] = [{"id": QUOTE, "name": TAG, "type": TAG, "score": 1}]
        data["deadCodeData"] = {"total_dead_candidates": 1, "zombies": [{
            "node_id": QUOTE, "path": QUOTE, "name": QUOTE, "reason": TAG, "confidence": "high",
            "start_line": 1, "end_line": 2, "estimated_lines": 2, "safe_to_delete": True}]}
        return data

    monkeypatch.setattr(VisualizerEngine, "extract_graph_data", hostile)
    page = tmp_path / "studio.html"
    page.write_text(VisualizerEngine(store, workspace_root=root).generate_html(), encoding="utf-8")
    return page


# DEV-292 AC-3: the script loads and repository text stays text
def test_studio_script_loads_and_escapes_repository_text(tmp_path, monkeypatch):
    page = render(tmp_path, monkeypatch)
    run = subprocess.run([NODE, str(STUB), str(page)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    written = json.loads(run.stdout)
    assert any("pwn" in chunk for chunk in written), "the hostile text never reached a view"
    inspector = Inspector()
    for chunk in written:
        inspector.feed(chunk)
    assert not inspector.problems, "\n".join(sorted(set(inspector.problems))[:12])


def test_graph_data_cannot_close_the_script_element(tmp_path, monkeypatch):
    html = render(tmp_path, monkeypatch).read_text(encoding="utf-8")
    data_line = next(line for line in html.splitlines() if "window.GRAPH_DATA = " in line)
    assert "<" not in data_line.split("window.GRAPH_DATA = ", 1)[1]


@pytest.mark.parametrize("status,reply,said,struck", [
    (409, {"error": "'_old' in a.py is in use"}, "is in use", False),
    # DEV-373 AC-3: only a confirmed apply can mark the row as deleted.
    (200, {"backup_id": "b1", "tests": "passed"}, "change not confirmed", False),
    (200, {"status": "applied", "backup_id": "b1", "tests": "passed"}, "Your tests pass", True),
    (200, {"status": "applied", "backup_id": "b1", "tests": "not run"}, "Tests were not run", True),
])
def test_the_page_reports_what_the_prune_did(tmp_path, monkeypatch, status, reply, said, struck):
    # DEV-312 AC-11
    page = render(tmp_path, monkeypatch)
    scenario = tmp_path / "scenario.js"
    scenario.write_text(f"""
        window.confirm = () => true;
        window.fetch = async () => ({{ok: {str(status == 200).lower()}, status: {status}, json: async () => ({json.dumps(reply)})}});
        window.triggerStudioPrune("n1", "a.py", "_old", 1, 2).then(() => [
            [document.getElementById("toast").textContent], document.getElementById("dead-row-n1").style.textDecoration || ""]);
    """, encoding="utf-8")
    run = subprocess.run([NODE, str(STUB), str(page), str(scenario)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    texts, decoration = json.loads(run.stdout)
    assert any(said in text for text in texts), texts
    assert (decoration == "line-through") is struck


@pytest.mark.parametrize("read_only", [True, False])
def test_a_scan_opens_on_the_graph_without_the_screens_it_cannot_load(tmp_path, monkeypatch, read_only):
    """DEV-341 AC-3"""
    # `agtoosa scan --serve` has no Home, Specs, Plan or Agents data, so the page must not open on Home.
    page = render(tmp_path, monkeypatch)
    session = {"read_only": read_only, "authorized": False, "runs": not read_only}
    scenario = tmp_path / "scenario.js"
    scenario.write_text(f"""
        const opened = [];
        window.switchView = view => opened.push(view);
        window.fetch = async () => ({{ok: true, status: 200, json: async () => ({json.dumps(session)})}});
        offerRunsTab().then(() => [opened, ["home", "specs", "plan", "runs"].map(
            view => document.getElementById("tab-" + view).hidden === true)]);
    """, encoding="utf-8")
    run = subprocess.run([NODE, str(STUB), str(page), str(scenario)], capture_output=True, text=True, timeout=60, check=False)
    assert run.returncode == 0, run.stderr[-2000:]
    opened, hidden = json.loads(run.stdout)
    assert opened == (["overview"] if read_only else [])
    assert hidden == [read_only] * 4


def test_a_hidden_tab_is_not_drawn():
    """DEV-341 AC-3"""
    # .tab-btn sets display, which beats the browser's own rule for the hidden attribute.
    web = Path(__file__).parents[1] / "agtoosa" / "graph" / "web"
    assert ".tab-btn[hidden]" in (web / "css" / "layout.css").read_text(encoding="utf-8")
    html = (web / "index.html").read_text(encoding="utf-8")
    assert all(f'id="tab-{view}"' in html for view in ("home", "specs", "plan", "runs"))


def page_says(page, tmp_path, code):
    """Run ``code`` in the page and return every text and class name it set, as one string."""
    scenario = tmp_path / "scenario.js"
    scenario.write_text(f"said.length = 0; {code}; said", encoding="utf-8")
    run = subprocess.run([NODE, str(STUB), str(page), str(scenario)], capture_output=True, text=True, timeout=60, check=False)
    assert run.returncode == 0, run.stderr[-2000:]
    return "\n".join(json.loads(run.stdout))


@pytest.mark.parametrize("review,title,tone", [
    ({"state": "passed"}, "Review passed", "ok"),
    ({"state": "warning"}, "Review has warnings", "warn"),
    ({"state": "blocked"}, "Review blocked", "bad"),
    ({"state": "outdated", "verdict": "APPROVED"}, "Review is out of date", "warn"),
    ({"state": "unknown", "verdict": "APPROVED"}, "Review needs to run again", "warn"),
    ({"state": "a new state"}, "Review needs to run again", "warn"),
    ({"state": "constructor"}, "Review needs to run again", "warn"),
    (None, "Not reviewed yet", "none"),
])
def test_home_and_graph_show_the_same_review(tmp_path, monkeypatch, review, title, tone):
    # DEV-426 AC-2 AC-3
    page = render(tmp_path, monkeypatch)
    home = {"graph": {"built": True, "review": review}, "decisions": []}
    shown = {
        "home": page_says(page, tmp_path, f"renderHome(document.createElement('div'), {json.dumps(home)})"),
        "graph": page_says(page, tmp_path, f"workspaceMetadata.review = {json.dumps(review)}; cycleData.length = 0; "
                                           "healthData.grade = 'A+'; healthData.score = 100; renderOverview()")}
    for text in shown.values():
        assert title in text and f"tone-{tone}" in text and f"icon-{tone}" in text
        if tone != "ok":
            assert not re.search(r"passed|clean|active|tone-ok|icon-ok|no action|APPROVED", text, re.IGNORECASE), text


@pytest.mark.parametrize("trust,said", [
    ('{freshness: {status: "current"}}', "Up to date when this page opened"),
    ('{freshness: {status: "stale"}}', "Out of date"), ('{freshness: {status: "unknown"}}', "Not known"), ("null", "Not known")])
def test_the_code_index_is_only_called_current_when_it_was_checked(tmp_path, monkeypatch, trust, said):
    # DEV-426 AC-9
    text = page_says(render(tmp_path, monkeypatch), tmp_path, f"DATA.graphTrust = {trust}; renderOverview()")
    assert said in text and ("Up to date" in text) == (said.startswith("Up to date"))


def test_a_missing_grade_is_not_shown_as_a_good_one(tmp_path, monkeypatch):
    # DEV-426 AC-2
    text = page_says(render(tmp_path, monkeypatch), tmp_path, "delete healthData.grade; renderOverview()")
    assert "Not graded yet" in text and "A+" not in text


def call(function, data, setup=""):
    return f"{setup}; {function}(document.createElement('div'), {json.dumps(data)})"


@pytest.mark.parametrize("step,command,where", [
    ({"story": None, "skill": "/ag-plan", "command": []}, "/ag-plan", "coding agent"),
    ({"story": "DEV-001", "title": "T", "skill": "/ag-build", "reason": "1 task(s) open."}, "/ag-build", "coding agent"),
    ({"story": "DEV-001", "title": "T", "command": ["agtoosa", "spec", "approve", "DEV-001"]}, "agtoosa spec approve DEV-001", "terminal")])
def test_home_gives_one_next_action_to_copy(tmp_path, monkeypatch, step, command, where):
    # DEV-428 AC-1
    data = {"graph": {"built": True, "review": {"state": "passed"}}, "next": step, "decisions": [], "open": []}
    said = page_says(render(tmp_path, monkeypatch), tmp_path, call("renderHome", data)).split("\n")
    assert said.count(command) == 1 and said.count("btn-copy-cmd") == 1
    assert any(where in text for text in said) and not any("task(s)" in text for text in said)


def test_a_blocked_review_says_why_and_what_helps(tmp_path, monkeypatch):
    # DEV-428 AC-2
    page = render(tmp_path, monkeypatch)
    review = {"state": "blocked", "reasons": [
        {"severity": "INFO", "category": "NOTE", "message": "Just so you know", "path": ""},
        {"severity": "WARNING", "category": "SPEC_DRIFT", "message": "No test", "path": "docs/a.md"},
        {"severity": "ERROR", "category": "STALE_GRAPH", "message": "The graph is old", "path": "src/b.py"}]}
    home = page_says(page, tmp_path, call("renderHome", {"graph": {"built": True, "review": review}, "decisions": []}))
    graph = page_says(page, tmp_path, f"workspaceMetadata.review = {json.dumps(review)}; renderOverview()")
    for text in (home, graph):
        assert text.index("The graph is old") < text.index("No test")
        assert all(part in text for part in ("src/b.py", "docs/a.md", "agtoosa graph build", "agtoosa review"))
        assert "Just so you know" not in text
    review["reasons"] = []
    text = page_says(page, tmp_path, call("renderHome", {"graph": {"built": True, "review": review}, "decisions": []}))
    assert "did not save its reasons. Run it again" in text and "agtoosa review" in text


@pytest.mark.parametrize("samples,missing", [(0, True), (2, False), (9, True)])
def test_plan_says_what_a_forecast_needs(tmp_path, monkeypatch, samples, missing):
    # DEV-428 AC-3
    page = render(tmp_path, monkeypatch)
    rows = [{"story": "DEV-001", "title": "A", "after": [], "total": 0, "done": 0, "unestimated": False},
            {"story": "DEV-002", "title": "B", "after": ["DEV-001"], "total": 0, "done": 0, "unestimated": missing}]
    text = page_says(page, tmp_path, call("renderPlan", {"rows": rows, "forecast": {"status": "short", "samples": samples}}))
    assert "No forecast yet" in text and (f"You have {samples}." in text) == (samples < 5)
    assert ("1 of 2 open stories have no estimate" in text) == missing
    assert ("agtoosa plan set DEV-002 estimate=2" in text) == missing
    home = page_says(page, tmp_path, call("renderHome", {"graph": {"built": True}, "decisions": [], "open": rows, "forecast": {"samples": samples}}))
    assert "forecast" not in home.lower() and "estimate" not in home


def test_the_overview_explains_the_grade_and_the_unmatched_references(tmp_path, monkeypatch):
    # DEV-428 AC-4 AC-5
    page = render(tmp_path, monkeypatch)
    setup = ("healthData.grade = 'B'; healthData.score = 88; healthData.deductions = [{reason: 'Few tests', points: 11, fix: 'Add tests'},"
             " {reason: 'One loop', points: 1, fix: 'Cut it'}]; DATA.graphTrust = {unresolved: 1200};")
    text = page_says(page, tmp_path, setup + "workspaceMetadata.unmatched = {outside: 1000, unclear: 200}; renderOverview()")
    assert all(part in text for part in ("Few tests: 11 points", "Add tests", "One loop: 1 point\n", "1,200", "1,000 are names", "200 share a name"))
    text = page_says(page, tmp_path, setup + "workspaceMetadata.unmatched = null; renderOverview()")
    assert "is not known" in text and "are names" not in text


SPECS = {"stories": [
    {"story": "DEV-002", "title": "Use `code` here", "open": True, "done": 1, "total": 2, "drift": [], "approval": None, "status": "Build-ready",
     "criteria": [{"id": "AC-1", "text": "Run `agtoosa review` **now**", "proof": ["tests/test_a.py"]}, {"id": "AC-2", "text": "Other", "proof": []}]},
    *({"story": f"DEV-{n}", "title": f"Old {n}", "open": False, "done": 1, "total": 1, "drift": [], "approval": None, "status": "Shipped",
       "criteria": []} for n in range(140, 100, -1))]}


def test_specs_show_a_list_with_one_story_open_beside_it(tmp_path, monkeypatch):
    # DEV-428 AC-6
    page = render(tmp_path, monkeypatch)
    text = page_says(page, tmp_path, call("renderSpecs", SPECS))
    assert "`" not in text and "**" not in text
    lines = text.split("\n")
    assert "agtoosa review" in lines and "code" in lines and "now" in lines
    assert "Tested in tests/test_a.py" in lines and "No test names it" in lines
    assert all(label in lines for label in ("Open 1", "Done 40", "All 41"))
    assert "Old 140" not in lines, "finished stories wait behind their own filter"


@pytest.mark.parametrize("show,query,found,missing", [
    ("done", "", ["Old 140", "10 more. Show 10"], ["Old 101", "Use code here"]),
    ("done", "old 101", ["Old 101"], ["Old 140"]), ("all", "dev-002", ["Use code here"], ["Old 140"]),
    ("all", "CODE", ["Use code here"], ["Old 140"]), ("open", "old", ["No story matches."], ["Use code here"])])
def test_specs_filter_by_id_title_and_state(tmp_path, monkeypatch, show, query, found, missing):
    # DEV-428 AC-6
    setup = f"specsScreen.show = {json.dumps(show)}; specsScreen.query = {json.dumps(query)}"
    lines = page_says(render(tmp_path, monkeypatch), tmp_path, call("renderSpecs", SPECS, setup)).split("\n")
    assert all(text in lines for text in found) and not any(text in lines for text in missing)


def test_studio_uses_plain_words_and_one_set_of_tabs():
    # DEV-428 AC-7
    web = Path(__file__).parents[1] / "agtoosa" / "graph" / "web"
    page = (web / "index.html").read_text(encoding="utf-8")
    config = json.dumps(VisualizerEngine.DOMAIN_CONFIG)
    shown = {path.name: path.read_text(encoding="utf-8") for path in (web / "js").glob("*.js")}
    for name, text in {**shown, "index.html": page, "parts": config}.items():
        found = re.findall(r"\bDAG\b|spaghetti|autopilot|dispatch(?!Event)|centrality", text, re.IGNORECASE)
        assert not found, (name, found)
    assert page.count('id="graph-subnav"') == 1
    assert not re.search(r">\s*(Simple|Advanced)\b", page) and "setMode" not in "".join(shown.values())


AGENTS = {"running": False, "used": {"tokens": 0, "seconds": 0}, "runnable": [], "can_act": False}


def test_agents_has_one_empty_message_with_the_next_action(tmp_path, monkeypatch):
    # DEV-428 AC-8
    page = render(tmp_path, monkeypatch)
    nothing = json.dumps({"running": False, "stories": [], "decisions": []})
    lines = page_says(page, tmp_path, call("renderAgents", AGENTS) + f"; renderRunList({nothing})").split("\n")
    assert lines.count("No agents are running.") == 1 and lines.count("/ag-plan") == 1
    assert len([line for line in lines if re.search(r"^(no|nothing)\b", line, re.IGNORECASE)]) == 2, lines


def test_agents_says_each_fact_once(tmp_path, monkeypatch):
    # DEV-428 AC-8
    page = render(tmp_path, monkeypatch)
    unit = {"unit": "1.1", "title": "Build it. Do: a long instruction", "run_id": "r1", "state": "passed", "agent": "codex", "attempts": 1,
            "seconds": 5, "tokens": 10, "switches": [], "summary": "", "earlier": []}
    idle = {**unit, "unit": "1.2", "title": "Second task", "run_id": ""}
    story = {"title": "S", "status": "Build-ready", "recover_command": "", "approval": None}
    runs = {"decisions": [], "stories": [{**story, "story": "DEV-001", "units": [unit, idle]}, {**story, "story": "DEV-002", "units": [idle]}]}
    ready = {**AGENTS, "runnable": [{"story": "DEV-002", "title": "S"}]}
    text = page_says(page, tmp_path, call("renderAgents", ready) + f"; renderRunList({json.dumps(runs)})")
    assert text.count("DEV-002 S") == 1 and text.count("DEV-001 S") == 1
    assert "1.1 Build it" in text and "long instruction" not in text
    assert "Second task" not in text and "1 more task not started." in text


@pytest.mark.parametrize("state,command", [("passed", "agtoosa ship DEV-001"), ("outdated", "agtoosa review"), ("blocked", "agtoosa review"),
                                           ("unknown", "agtoosa review")])
def test_home_only_says_to_ship_while_the_review_still_holds(tmp_path, monkeypatch, state, command):
    # DEV-426 AC-2
    data = {"graph": {"built": True, "review": {"state": state}}, "decisions": [], "open": [], "next": {
        "story": "DEV-001", "title": "T", "command": ["agtoosa", "ship", "DEV-001"],
        "reason": "Ready with the longest remaining dependent chain (2 stories): DEV-001 -> DEV-002. "
                  "All tasks are done and the last review was APPROVED."}}
    text = page_says(render(tmp_path, monkeypatch), tmp_path, call("renderHome", data))
    assert command in text and "APPROVED" not in text and "chain" not in text
    assert ("agtoosa ship" in text) == ("the review passed" in text) == (state == "passed")
