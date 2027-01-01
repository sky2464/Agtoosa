import sys
import pytest
from agtoosa.core import evidence
from agtoosa.workflow import legacy_migrate as lm


def test_conversion(tmp_path):  # DEV-393 AC-4
    path = tmp_path / "docs/specs/spec-DEV-005a-x.md"
    path.parent.mkdir(parents=True)
    text = "# DEV-005a: x\n## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| TRI-A-001 | live |\n"
    path.write_text(text)
    proof = tmp_path / "tests/test_demo.py"
    proof.parent.mkdir()
    proof.write_text("# DEV-005a TRI-A-001")
    evidence.run(tmp_path, "DEV-005a", "TRI-A-001", f'"{sys.executable}" -c "pass"')
    assert not lm.plan(tmp_path, keep_legacy_ids=True)
    plan = lm.plan(tmp_path)
    assert path.read_text() == text
    result = lm.apply(tmp_path, expected=plan)
    assert "AC-1" in path.read_text() and "AC-1" in proof.read_text()
    assert evidence.status(tmp_path, "DEV-005a")["counts"]["proven"] == 1
    assert not lm.plan(tmp_path)
    lm.revert(tmp_path, result["id"])
    assert path.read_text() == text and "TRI-A-001" in proof.read_text()
    signed = tmp_path / ".agtoosa/approvals/DEV-005a.spec.json"
    signed.parent.mkdir()
    signed.write_text("{}")
    with pytest.raises(lm.MigrateError, match="signed"):
        lm.plan(tmp_path)
