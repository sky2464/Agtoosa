import json
import sys

import pytest

from agtoosa.core import evidence
from agtoosa.workflow import legacy_migrate as lm
from test_criteria_conversion import two_specs


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".agtoosa" not in p.parts}


def test_conversion(tmp_path):  # DEV-393 AC-4, now opt-in: DEV-397 AC-1
    path = tmp_path / "docs/specs/spec-DEV-005a-x.md"
    path.parent.mkdir(parents=True)
    text = "# DEV-005a: x\n## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| TRI-A-001 | live |\n"
    path.write_text(text)
    proof = tmp_path / "tests/test_demo.py"
    proof.parent.mkdir()
    proof.write_text("# DEV-005a TRI-A-001")
    evidence.run(tmp_path, "DEV-005a", "TRI-A-001", f'"{sys.executable}" -c "pass"')
    assert not lm.plan(tmp_path, keep_legacy_ids=True) and not lm.plan(tmp_path)
    plan = lm.plan(tmp_path, convert_ids=True)
    assert path.read_text() == text
    result = lm.apply(tmp_path, expected=plan, convert_ids=True)
    assert "AC-1" in path.read_text() and "AC-1" in proof.read_text()
    assert evidence.status(tmp_path, "DEV-005a")["counts"]["proven"] == 1
    assert not lm.plan(tmp_path) and not lm.plan(tmp_path, convert_ids=True)
    lm.revert(tmp_path, result["id"])
    assert path.read_text() == text and "TRI-A-001" in proof.read_text()
    signed = tmp_path / ".agtoosa/approvals/DEV-005a.spec.json"
    signed.parent.mkdir()
    signed.write_text("{}")
    assert not lm.plan(tmp_path)
    with pytest.raises(lm.MigrateError, match="signed"):
        lm.plan(tmp_path, convert_ids=True)
    with pytest.raises(lm.MigrateError, match="conflicts"):
        lm.plan(tmp_path, convert_ids=True, keep_legacy_ids=True)


def test_two_specs_roundtrip_and_keep_their_evidence(tmp_path, monkeypatch, capsys):  # DEV-397 AC-1 AC-4
    from agtoosa.cli.main import main
    two_specs(tmp_path)
    for story, key in (("DEV-001", "TRI-A-001"), ("DEV-002", "TRI-B-002")):
        evidence.run(tmp_path, story, key, f'"{sys.executable}" -c "pass"')
    before = tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["migrate", "legacy", "--apply"]) == 0
    assert tree(tmp_path) == before and not lm.list_migrations(tmp_path)
    assert main(["migrate", "legacy", "--convert-ids"]) == 0
    assert "app/triage.py:1 TRI-A-001" in capsys.readouterr().out and tree(tmp_path) == before
    assert main(["migrate", "legacy", "--convert-ids", "--apply"]) == 0
    assert "app/triage.py:1 TRI-A-001" in capsys.readouterr().out
    after = tree(tmp_path)
    assert after["app/triage.py"] == before["app/triage.py"] and b"TRI-B" not in after["CHANGELOG.md"]
    assert all(evidence.status(tmp_path, story)["counts"]["proven"] == 1 for story in ("DEV-001", "DEV-002"))
    spec = tmp_path / "docs/specs/spec-DEV-002-x.md"
    spec.write_text(spec.read_text().replace("- [ ] 1.2", "- [x] 1.2"))  # work goes on; the proof still counts
    assert evidence.status(tmp_path, "DEV-002")["counts"]["proven"] == 1
    spec.write_bytes(after["docs/specs/spec-DEV-002-x.md"])
    mid, = lm.list_migrations(tmp_path)
    assert lm.apply(tmp_path, convert_ids=True)["id"] is None
    lm.revert(tmp_path, mid)
    assert tree(tmp_path) == before


def test_a_project_converted_by_0_1_1_stays_converted(tmp_path):  # DEV-397 AC-5
    path = tmp_path / "docs/specs/spec-DEV-001-x.md"
    path.parent.mkdir(parents=True)
    old = "# DEV-001: x\n## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| TRI-A-001 | live |\n"
    path.write_text(old)
    evidence.run(tmp_path, "DEV-001", "TRI-A-001", f'"{sys.executable}" -c "pass"')
    new = old.replace("TRI-A-001", "AC-1")
    path.write_text(new)
    alias = tmp_path / ".agtoosa/criterion-aliases/DEV-001.json"
    alias.parent.mkdir()
    alias.write_text(json.dumps({"story": "DEV-001", "ids": {"TRI-A-001": "AC-1"},  # no "lines" key
                                 "before": evidence.spec_fingerprint(old), "after": evidence.spec_fingerprint(new)}))
    assert not lm.plan(tmp_path) and not lm.plan(tmp_path, convert_ids=True)
    assert evidence.status(tmp_path, "DEV-001")["counts"]["proven"] == 1
