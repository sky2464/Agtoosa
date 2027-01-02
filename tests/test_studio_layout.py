"""How Studio is laid out and styled (DEV-427)."""

import html as markup
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine

WEB = Path(__file__).parent.parent / "agtoosa" / "graph" / "web"
PAGE = (WEB / "index.html").read_text(encoding="utf-8")
CSS = "\n".join(p.read_text(encoding="utf-8") for p in sorted((WEB / "css").glob("*.css")))
DESIGN = (Path(__file__).parent.parent / "docs" / "design" / "studio" / "DESIGN.md").read_text(encoding="utf-8")
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CHROME = next((c for c in (shutil.which("google-chrome"), shutil.which("chromium"), MAC_CHROME) if c and Path(c).exists()), None)


def token(name):
    return re.search(rf"--{name}:\s*(#[0-9a-f]{{6}});", CSS).group(1)


def luminance(colour):
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one, two):
    high, low = sorted((luminance(one), luminance(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_sections_are_in_the_sidebar_and_search_version_and_help_on_top():
    # DEV-427 AC-1
    side = PAGE.split('<aside class="side-nav">')[1].split("</aside>")[0]
    top = PAGE.split('<header class="topbar">')[1].split("</header>")[0]
    assert re.findall(r'data-view="(\w+)"', side) == ["home", "overview", "specs", "plan", "runs"]
    assert 'id="search-input"' in top and "{{AGTOOSA_VERSION}}" in top and 'id="btn-guide"' in top
    assert "@media (max-width: 899px)" in CSS


def test_styles_use_the_design_values_and_stay_flat():
    # DEV-427 AC-2
    for name in ("bg", "surface", "surface-elevated", "text", "text-muted", "surface-border", "primary", "on-primary", "danger", "warning"):
        assert token(name) in DESIGN, name
    for effect in ("gradient(", "backdrop-filter", "box-shadow", "text-shadow", "blur("):
        assert effect not in CSS, effect
    rest = re.sub(r":root \{.*?\n\}", "", CSS, flags=re.S)
    assert set(re.findall(r"border-radius: ([^;]+);", rest)) <= {"var(--radius)", "0", "50%"}


def test_every_colour_pair_for_text_is_readable():
    # DEV-427 AC-7
    for back in ("bg", "surface", "surface-elevated", "surface-hover"):
        for front in ("text", "text-muted", "text-dim", "primary", "warning", "danger"):
            assert contrast(token(front), token(back)) >= 4.5, (front, back)
    assert contrast(token("on-primary"), token("primary")) >= 4.5


def test_the_metrics_strip_is_gone_and_its_facts_are_on_the_graph_overview():
    # DEV-427 AC-4
    scripts = "".join(p.read_text(encoding="utf-8") for p in (WEB / "js").glob("*.js"))
    assert "kpi-" not in PAGE + CSS + scripts
    overview = scripts.split("function renderOverview()")[1].split("\n    }\n")[0]
    for fact in ("gradeText()", "gradeChangeText()", "cycleData.length", "topHubsData.slice"):
        assert fact in overview, fact


def test_the_page_asks_for_nothing_outside_its_own_server():
    # DEV-427 AC-7
    assert not re.findall(r'(?:src|href)="(?:https?:)?//', PAGE)
    assert not [u for u in re.findall(r"https?://[^\s'\")]+", CSS) if u != "http://www.w3.org/2000/svg"]
    assert "@import" not in CSS and "@font-face" not in CSS
    assert ":focus-visible" in CSS


def test_every_element_the_scripts_look_up_is_on_the_page():
    # DEV-427 AC-6
    missing = []
    for path in sorted((WEB / "js").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        made = set(re.findall(r'\.id = [`"]([\w-]+)', text))
        for name in re.findall(r'getElementById\("([\w-]+)"\)', text):
            if f'id="{name}"' not in PAGE and name not in made:
                missing.append(f"{path.name}: {name}")
    assert missing == []


def test_every_section_has_one_page_title():
    # DEV-427 AC-5
    for view in ("home", "specs", "plan", "runs"):
        panel = PAGE.split(f'id="view-{view}"')[1].split('class="view-panel')[0]
        assert panel.count("<h1") == 1, view
    assert PAGE.split('class="graph-head"')[1].split("<main")[0].count("<h1>Graph</h1>") == 1
    assert PAGE.count("<h1") == 5


def test_cards_are_not_stretched_to_match_their_neighbours():
    # DEV-427 AC-5
    for name in ("spec-columns", "tier-grid", "runs-layout", "blast-flow-canvas"):
        assert re.search(rf"\.{name} {{[^}}]*align-items: start", CSS), name


def test_the_page_has_no_emoji_of_its_own():
    # DEV-427 AC-2
    scripts = "".join(p.read_text(encoding="utf-8") for p in (WEB / "js").glob("*.js") if p.name != "playbooks.js")
    assert not re.findall("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", PAGE + scripts)


def test_a_copied_summary_has_real_line_breaks():
    # DEV-427 AC-6
    copy = (WEB / "js" / "drawer.js").read_text(encoding="utf-8").split("window.copyAiContext")[1]
    assert r"\\n" not in copy and r'")\n\n"' in copy


# Runs inside the page: opens every view and reports text that is cut off or runs off the side.
MEASURE = """
<script>
window.addEventListener("load", () => {
  const found = [];
  const review = { state: "blocked", at: "2027-01-02T10:00:00", reasons: [{ severity: "ERROR", category: "SPEC_DRIFT",
    message: "a_very_long_file_name_".repeat(8), path: "agtoosa/" + "deep_folder/".repeat(12) + "file.py" }] };
  const open = [{ story: "DEV-001", title: "A story with quite a long title that has to wrap on a phone", done: 1, total: 3, depends_on: [] }];
  const fill = {
    home: box => renderHome(box, { graph: { built: true, review }, next: { story: "DEV-001", title: "T", skill: "/ag-build", reason: "R" }, open, decisions: [] }),
    plan: box => renderPlan(box, { rows: [{ ...open[0], after: [], unestimated: true }], forecast: {} }),
    specs: box => renderSpecs(box, { stories: [{ ...open[0], open: true, status: "Build-ready", drift: [], approval: null,
      criteria: [{ id: "AC-1", text: "`agtoosa/" + "long_path/".repeat(14) + "`", proof: [] }] }] })
  };
  workspaceMetadata.review = review;
  renderOverview();
  ["home", "overview", "specs", "plan", "runs", "c4", "network", "radar", "pipeline", "blast"].forEach(view => {
    switchView(view);
    if (fill[view]) { const box = document.getElementById(view + "-content"); box.textContent = ""; fill[view](box); }
    if (document.documentElement.scrollWidth > innerWidth) found.push(view + ": page scrolls sideways");
    document.querySelectorAll(".view-panel.active *, .side-nav *, .topbar *, .graph-head *").forEach(el => {
      const box = el.getBoundingClientRect();
      if (!box.width || el.closest(".table-scroll, pre, select, canvas")) return;
      const cut = el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX !== "visible" && getComputedStyle(el).display !== "inline";
      if (box.right > innerWidth + 1 || cut) found.push(view + ": " + el.tagName + "." + el.className);
    });
  });
  const canvas = document.getElementById("network-container");
  switchView("network");
  resizeNetwork();
  if (document.getElementById("network-canvas").width !== Math.floor(canvas.clientWidth * devicePixelRatio)) found.push("the drawing does not fill its area");
  parent.postMessage({ width: innerWidth, found }, "*");
});
</script>
"""


@pytest.mark.skipif(CHROME is None, reason="needs Chrome")
def test_nothing_is_cut_off_at_desktop_tablet_or_phone_width(tmp_path):
    # DEV-427 AC-3 AC-6
    store = GraphStore(tmp_path / "graph.db")
    store.insert_batch([Node(id=f"func:a{i}", node_type=NodeType.FUNCTION, name=f"a_long_function_name_{i}", path="src/" + "folder/" * 9 + "a.py") for i in range(6)],
                       [Edge(source_id="func:a1", target_id="func:a2", edge_type=EdgeType.CALLS)])
    page = VisualizerEngine(store, workspace_root=tmp_path).generate_html().replace("</body>", MEASURE + "</body>")
    page = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', "", page)
    widths = (1440, 1024, 390)
    frames = "".join(f'<iframe style="width:{w}px;height:900px;border:0" srcdoc="{markup.escape(page)}"></iframe>' for w in widths)
    outer = tmp_path / "outer.html"
    outer.write_text("<body><pre id=out></pre><script>const all = []; addEventListener('message', e => { all.push(e.data);"
                     " document.getElementById('out').textContent = 'RESULT' + JSON.stringify(all) + 'END'; });</script>" + frames, encoding="utf-8")
    run = subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", f"--user-data-dir={tmp_path / 'chrome'}",
                          "--virtual-time-budget=8000", "--dump-dom", outer.as_uri()], capture_output=True, text=True, timeout=120)
    result = re.search(r"RESULT(.*?)END", run.stdout, re.S)
    assert result, run.stderr[-1500:]
    shown = {r["width"]: r["found"] for r in json.loads(markup.unescape(result.group(1)))}
    assert shown == {w: [] for w in widths}
