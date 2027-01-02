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
