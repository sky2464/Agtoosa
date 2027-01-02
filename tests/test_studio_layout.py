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
    for fact in ("gradeText()", "gradeChangeText()", "cycleData.length", "topHubsData.length"):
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
