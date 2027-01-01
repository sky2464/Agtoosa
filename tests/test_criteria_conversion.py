import pytest
from agtoosa.workflow.criteria_conversion import mappings, _rewrite


def test_mapping_scope():  # DEV-393 AC-3
    table = "## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| TRI-A-001 | done |\n- **AC-1**: keep"
    assert mappings(table) == {"TRI-A-001": "AC-2"}
    row = "| TRI-A-001 | DEV-001 and DEV-002 must agree |"
    assert _rewrite(row, {"DEV-001": mappings(table)}, "DEV-001").startswith("| AC-2 |")
    maps = {"DEV-001": mappings(table), "DEV-002": {"TRI-A-001": "AC-3"}}
    assert _rewrite("DEV-001 TRI-A-001\nDEV-002 TRI-A-001", maps) == "DEV-001 AC-2\nDEV-002 AC-3"
    with pytest.raises(ValueError, match="ambiguous"):
        _rewrite("DEV-001 DEV-002 TRI-A-001", maps)
