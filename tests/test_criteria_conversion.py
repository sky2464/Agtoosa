import subprocess

import pytest

from agtoosa.workflow import criteria_conversion as cc
from agtoosa.workflow.criteria_conversion import _rewrite, mappings

MAPS = {"DEV-001": {"TRI-A-001": "AC-1", "TRI-A-002": "AC-2"}, "DEV-002": {"TRI-B-001": "AC-1", "TRI-B-002": "AC-2", "TRI-B-003": "AC-3"}}
SHARED = {"DEV-001": {"OLD-1": "AC-1"}, "DEV-002": {"OLD-1": "AC-3"}}


def test_mapping_scope():  # DEV-393 AC-3
    table = "## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| TRI-A-001 | done |\n- **AC-1**: keep"
    assert mappings(table) == {"TRI-A-001": "AC-2"}
    row = "| TRI-A-001 | DEV-001 and DEV-002 must agree |"
    assert _rewrite(row, {"DEV-001": mappings(table)}, "DEV-001").startswith("| AC-2 |")
    maps = {"DEV-001": mappings(table), "DEV-002": {"TRI-A-001": "AC-3"}}
    assert _rewrite("DEV-001 TRI-A-001\nDEV-002 TRI-A-001", maps) == "DEV-001 AC-2\nDEV-002 AC-3"
    with pytest.raises(ValueError, match="ambiguous"):
        _rewrite("DEV-001 DEV-002 TRI-A-001", maps)


def test_the_defining_spec_decides_not_the_stories_around_it():  # DEV-397 AC-2
    text = '"""DEV-001 and DEV-002."""\ndef test_x():  # TRI-B-002: no field of DEV-001\n    pass\n'
    assert "# DEV-002 AC-2: no field of DEV-001" in _rewrite(text, MAPS, test=True)


@pytest.mark.parametrize("line,wanted", [
    ("(TRI-B-001, 002, 003).", "(DEV-002 AC-1, DEV-002 AC-2, DEV-002 AC-3)."),
    ("TRI-B-001/002 and 003", "DEV-002 AC-1/DEV-002 AC-2 and DEV-002 AC-3"),
    ("TRI-B-001, 200 tests", "DEV-002 AC-1, 200 tests"),
    ("DEV-002 TRI-B-001", "DEV-002 AC-1"), ("DEV-002: TRI-B-001", "DEV-002: AC-1"),
])
def test_short_lists_and_named_stories(line, wanted):  # DEV-397 AC-3
    assert _rewrite("DEV-001 DEV-002\n" + line, MAPS).splitlines()[1] == wanted


def test_a_file_about_one_story_stays_bare():  # DEV-397 AC-3
    assert _rewrite("DEV-002\nTRI-B-001, 002", MAPS) == "DEV-002\nAC-1, AC-2"
    assert _rewrite("no story here: TRI-B-001", MAPS) == "no story here: DEV-002 AC-1"


def test_a_spec_keeps_its_own_references_bare():  # DEV-397 AC-3
    text = "| TRI-B-001 | as DEV-001 TRI-A-001 |\n- [ ] x — _Requirements: TRI-B-001, TRI-B-002_\nsee TRI-A-002 and TRI-B-003"
    assert _rewrite(text, MAPS, "DEV-002") == (
        "| AC-1 | as DEV-001 AC-1 |\n- [ ] x — _Requirements: AC-1, AC-2_\nsee DEV-001 AC-2 and AC-3")


def test_every_unclear_line_is_listed_at_once():  # DEV-397 AC-2
    text = "DEV-001 DEV-002\nOLD-1 here\nDEV-001 OLD-1 is clear\nDEV-001 or DEV-002 OLD-1"
    with pytest.raises(cc.ConversionError) as stop:
        _rewrite(text, SHARED, path="notes.md")
    assert [p for p, _ in stop.value.problems] == ["notes.md:2", "notes.md:4"] and "DEV-001, DEV-002" in str(stop.value)


def test_generic_ids_need_their_story():  # DEV-397 AC-2
    maps = {"DEV-001": {"AC-01": "AC-1"}}
    assert _rewrite("AC-01 in a general guide", maps) == "AC-01 in a general guide"
    assert _rewrite("DEV-001\nAC-01", maps) == "DEV-001\nAC-1"
    with pytest.raises(ValueError, match="ambiguous"):
        _rewrite("DEV-001 DEV-002\nAC-01", maps)


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_fenced_examples_stay(fence):  # DEV-397 AC-3
    text = f"DEV-001\n{fence}\nTRI-A-001\n{fence}\nTRI-A-001\n"
    assert _rewrite(text, MAPS) == f"DEV-001\n{fence}\nTRI-A-001\n{fence}\nAC-1\n"


def two_specs(root):
    """Two specs with custom IDs that share tests, a changelog and source code."""
    def write(rel, text):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for story, prefix, other in (("DEV-001", "TRI-A", "DEV-002 TRI-B-001"), ("DEV-002", "TRI-B", "TRI-A-002")):
        write(f"docs/specs/spec-{story}-x.md",
              f"# {story}: x\n\n> **Status:** Build-ready\n\n## Acceptance Criteria\n\n| ID | EARS | Priority |\n|---|---|---|\n"
              f"| {prefix}-001 | returns one | Must |\n| {prefix}-002 | shows two, like {other} | Must |\n\n"
              f"## Tasks\n\n- [x] 1.1 First — _Requirements: {prefix}-001_\n- [ ] 1.2 Second — _Requirements: {prefix}-002_\n")
    write("docs/Master-Plan.md", "# Plan\n\n| ID | Title |\n|---|---|\n| DEV-001 | x |\n| DEV-002 | golden (TRI-B-001/002) |\n")
    write("CHANGELOG.md", "# Changelog\n\n- Golden fixes (TRI-B-001, 002).\n")
    write("tests/test_shared.py", '"""DEV-001 and DEV-002."""\n\n\ndef test_x():  # TRI-B-001\n    pass\n')
    write("tests/fixtures/old.md", "TRI-A-001\n")
    write("docs/archive/old.md", "TRI-A-001\n")
    write("app/triage.py", "# TRI-A-001 and DEV-002 TRI-B-002\nVALUE = 1\n")


def test_edits_cover_markdown_and_tests_and_list_source(tmp_path):  # DEV-397 AC-3 AC-4
    two_specs(tmp_path)
    out, left = cc.edits(tmp_path, tmp_path / "docs", lambda *a: None)
    text = {path.relative_to(tmp_path).as_posix(): body for path, body in out.items()}
    assert sorted(text) == [".agtoosa/criterion-aliases/DEV-001.json", ".agtoosa/criterion-aliases/DEV-002.json", "CHANGELOG.md",
                            "docs/Master-Plan.md", "docs/specs/spec-DEV-001-x.md", "docs/specs/spec-DEV-002-x.md", "tests/test_shared.py"]
    assert "(DEV-002 AC-1, DEV-002 AC-2)" in text["CHANGELOG.md"] and "# DEV-002 AC-1" in text["tests/test_shared.py"]
    assert "like DEV-001 AC-2" in text["docs/specs/spec-DEV-002-x.md"]
    assert left == [{"path": "app/triage.py", "line": 1, "id": "TRI-A-001"}, {"path": "app/triage.py", "line": 1, "id": "TRI-B-002"}]


def test_only_tracked_files_are_read(tmp_path):  # DEV-397 AC-3
    two_specs(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    (tmp_path / "scratch.md").write_text("TRI-A-001")
    assert tmp_path / "scratch.md" not in cc.edits(tmp_path, tmp_path / "docs", lambda *a: None)[0]
