"""Spec model parsing for criteria, tasks and work packages (DEV-267)."""

from agtoosa.workflow import spec_model as sm


def test_spec_model_parses_criteria_tasks_and_packages(tmp_path):
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "docs" / "specs" / "spec-DEV-910-format.md").write_text(
        "# DEV-910: Format story\n\n"
        "> **Status:** Planned\n\n"
        "## 2. Acceptance Criteria\n\n"
        "- **AC-1**: The parser returns one criterion.\n"
        "- **AC-2**: The parser returns two tasks.\n\n"
        "## 3. Tasks\n\n"
        "- [ ] **Task 1.1**: First slice\n"
        "- [x] **Task 1.2**: Second slice\n\n"
        "## 4. Work packages\n\n"
        "- **WP-1.1**: Parse | files: agtoosa/workflow/spec_model.py | depends_on: WP-1\n"
    , encoding="utf-8")
    spec = sm.read(tmp_path, "DEV-910")
    assert [a["id"] for a in spec["acs"]] == ["AC-1", "AC-2"]
    assert [(t["id"], t["done"]) for t in spec["tasks"]] == [("1.1", False), ("1.2", True)]
    assert spec["packages"] == [{"id": "WP-1.1", "title": "Parse",
                                 "files": ["agtoosa/workflow/spec_model.py"], "depends": ["WP-1"]}]
