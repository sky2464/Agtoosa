"""Dogfood tracks: engine (internal logic) versus product (next specs) inside the Agtoosa repo."""

import json

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import dogfood as dg


def make_self(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "agtoosa"\n', encoding="utf-8")
    (tmp_path / "agtoosa" / "graph").mkdir(parents=True)
    return tmp_path


def test_only_the_agtoosa_repo_has_tracks(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "pyproject.toml").write_text('[project]\nname = "someapp"\n', encoding="utf-8")
    assert not dg.is_agtoosa_repo(other)
    assert dg.current(other)["track"] == "product" and not dg.current(other)["dogfood"]
    with pytest.raises(dg.TrackError):
        dg.set_track(other, "engine")
    assert dg.request_track(other, "improve the engine logic") == "product"
    assert dg.is_agtoosa_repo(make_self(tmp_path))


def test_default_set_and_clear(tmp_path):
    root = make_self(tmp_path)
    assert dg.current(root)["track"] == "product" and dg.current(root)["dogfood"]
    assert dg.set_track(root, "engine")["track"] == "engine"
    assert json.loads((root / dg.CONFIG).read_text(encoding="utf-8")) == {"track": "engine"}
    assert dg.set_track(root, "auto")["track"] == "product" and not (root / dg.CONFIG).exists()
    with pytest.raises(dg.TrackError):
        dg.set_track(root, "nonsense")


def test_request_words_override_for_one_request_without_changing_the_setting(tmp_path):
    root = make_self(tmp_path)
    assert dg.request_track(root, "build the next spec") == "product"
    assert dg.request_track(root, "improve the parser logic") == "engine"
    assert dg.current(root)["track"] == "product"
    dg.set_track(root, "engine")
    assert dg.request_track(root, "build the next spec") == "engine"


def test_engine_rules_protect_the_measurements():
    text = " ".join(dg.guidance("engine")["build"])
    assert "do not lower a floor" in text and "evaluate_graph_quality" in text
    # DEV-349 AC-4
    assert set(dg.guidance("engine")) == set(dg.guidance("product")) >= {"plan", "build", "ship", "status"}
    assert "EPIC-002" in " ".join(dg.guidance("engine")["status"])
    assert dg.guidance("product")["source"] == "docs/Master-Plan.md"


def test_cli_track(tmp_path, capsys):
    root = make_self(tmp_path)
    assert main(["-C", str(root), "track", "engine"]) == 0
    out = capsys.readouterr().out
    assert "Track: engine" in out and "build:" in out
    assert main(["-C", str(root), "track", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["track"] == "engine"
    assert main(["-C", str(root), "track", "--request", "next", "spec"]) == 0
    assert main(["-C", str(root), "track", "auto"]) == 0
    assert "Track: product" in capsys.readouterr().out
