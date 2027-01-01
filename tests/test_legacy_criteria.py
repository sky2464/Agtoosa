from agtoosa.core import criteria


def test_scoped_tables():  # DEV-393 AC-1
    table = "| ID | Criterion | Proof |\n|---|---|---|\n| TRI-A-001 | x \\| y | open |\n"
    text = "- **AC-1**: existing\n## Examples\n" + table + "## Acceptance Criteria\n~~~\n" + table + "~~~\n" + table
    assert criteria.pairs(text) == [("AC-1", "existing"), ("TRI-A-001", "x | y")]
    _, errors = criteria.parse(text + "| TRI-A-001 | again | x |\n| wrong |  | x |")
    assert "duplicate" in errors[0] and "malformed" in errors[1]


def test_epic_evidence_map():  # DEV-393 AC-1
    text = ("## 4. Acceptance and evidence map\n\n| Criterion | Required behavior | Owner |\n"
            "|---|---|---|\n| AC-01 | Validate inputs | DEV-040 |\n")
    assert criteria.pairs(text) == [("AC-01", "Validate inputs")]
