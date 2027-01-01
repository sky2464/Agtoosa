"""A branch review asks for dependents once per changed symbol, so it must not load the whole graph each time.

- DEV-399 AC-1: every test in this file
"""

from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.graph import spectral
from agtoosa.graph.query import compute_impact
from agtoosa.graph.store import GraphStore
from agtoosa.review.intelligence import ReviewIntelligenceEngine
from agtoosa.review.pr_bot import PRReviewEngine

from test_change_base import commit, git, write

CODE = "def low():\n    return {0}\n\n\ndef mid():\n    return low()\n\n\ndef top():\n    return mid()\n"


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, ".gitignore", ".agtoosa/\n")
    write(tmp_path, "pkg/core.py", CODE.format(1))
    commit(tmp_path, "base")
    git(tmp_path, "switch", "-qc", "feat")
    write(tmp_path, "pkg/core.py", CODE.format(2))
    commit(tmp_path, "change low")
    monkeypatch.chdir(tmp_path)
    assert main(["graph", "build"]) == 0
    return tmp_path


def store_of(root: Path) -> GraphStore:
    return GraphStore(root / ".agtoosa" / "graph.db")


def test_dependents_are_the_same_without_the_spectral_part(project):
    store = store_of(project)
    full = compute_impact(store, "low")
    quick = compute_impact(store, "low", spectral=False)
    assert full["spectral_blast_radius"] and quick["spectral_blast_radius"] is None
    assert all("shockwave_intensity" in item for item in full["impacted"])
    plain = [{k: v for k, v in item.items() if k != "shockwave_intensity"} for item in full["impacted"]]
    assert quick["impacted"] == plain and quick["impacted_count"] == full["impacted_count"] >= 2


def test_branch_review_and_pr_bot_never_build_a_spectral_engine(project, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("the review does not use this result")

    built = []
    monkeypatch.setattr(spectral.SpectralEngine, "__init__", lambda self, *a: built.append(a) or refuse())
    store = store_of(project)
    review = ReviewIntelligenceEngine(store, project).diff_against_git("main")
    changed = {s["name"]: s for s in review["directly_modified_symbols"]}
    assert not review["error"] and changed["low"]["impacted_count"] >= 2 and "mid" in changed["low"]["top_dependents"]
    analysis = PRReviewEngine(store, project).analyze("main")
    assert "low" in [s["name"] for s in analysis["modified_symbols"]]
    assert built == []
