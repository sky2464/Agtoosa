"""Spec-to-code drift gate (DEV-279): unowned code, lost proof, allowlist, override, malformed spec.

Proof map (one line cites the story and the criterion, which is what the gate reads):
- DEV-279 AC-1: test_ac1_unowned_code_is_reported_as_unspecified, test_ac1_allowlist_skips_generated_and_vendor_paths
- DEV-279 AC-2: test_ac2_lost_proof_blocks_and_names_the_criterion, test_ac2_failing_proof_from_junit_blocks
- DEV-279 AC-3: test_ac3_spec_drift_proposes_amendment_and_never_edits_a_spec
- DEV-279 AC-4: test_ac4_override_needs_a_recorded_decision_and_expires, test_pr_comment_carries_the_drift_summary
"""

import datetime
import json
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import spec_drift as drift

SPEC = """# DEV-901: Demo feature

> **Status:** {status}

## 2. Acceptance Criteria

- **AC-1**: it adds
- **AC-2**: it subtracts

## 3. Tasks

- [ ] **Task 1.1**: Build `pkg/calc.py` and the `pkg/ops/` package.
"""
TEST = '"""Proves DEV-901 AC-1 and AC-2."""\n\n\ndef test_it():\n    assert True\n'


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True,
                   capture_output=True)


def _workspace(tmp_path: Path, status: str = "Build-ready", tests: bool = True) -> Path:
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "docs" / "specs" / "spec-DEV-901-demo.md").write_text(SPEC.format(status=status), encoding="utf-8")
    (tmp_path / "pkg" / "ops").mkdir(parents=True)
    (tmp_path / "pkg" / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    if tests:
        (tmp_path / "tests" / "test_calc.py").write_text(TEST, encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def _blocked(root: Path, base: str = "HEAD") -> dict:
    return drift.run(root, base_ref=base)


def test_owned_change_with_proof_passes(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
    result = _blocked(root)
    assert not result["blocked"], drift.summary_lines(result)
    assert result["affected"][0]["story"] == "DEV-901"
    assert {c["state"] for c in result["affected"][0]["criteria"]} == {"proven"}


def test_ac1_unowned_code_is_reported_as_unspecified(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    (root / "pkg" / "ops" / "mul.py").write_text("y = 2\n", encoding="utf-8")  # inside an owned directory
    result = _blocked(root)
    assert result["blocked"]
    assert result["unspecified"] == ["pkg/rogue.py"]
    assert "no owning spec" in result["findings"][0].message


def test_ac1_allowlist_skips_generated_and_vendor_paths(tmp_path):
    root = _workspace(tmp_path)
    for rel in ("build/lib/gen.py", "vendor/lib.py", "pkg/api_pb2.py", "docs/tool.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("z = 1\n", encoding="utf-8")
    assert not _blocked(root)["blocked"]
    (root / "gen").mkdir()
    (root / "gen" / "out.py").write_text("q = 1\n", encoding="utf-8")
    assert _blocked(root)["unspecified"] == ["gen/out.py"]
    (root / "docs" / "spec-drift.json").write_text(json.dumps({"allowlist": ["gen/*"]}), encoding="utf-8")
    assert not _blocked(root)["blocked"]


def test_unapproved_owner_does_not_count(tmp_path):
    root = _workspace(tmp_path, status="Planned")
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"] and result["unapproved_owner"][0]["specs"] == ["DEV-901"]


def test_ac2_lost_proof_blocks_and_names_the_criterion(tmp_path):
    root = _workspace(tmp_path)
    (root / "tests" / "test_calc.py").write_text('"""Proves DEV-901 AC-1."""\n\n\ndef test_it():\n    assert True\n',
                                                 encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"]
    assert [(i["story"], i["criterion"]) for i in result["lost_proof"]] == [("DEV-901", "AC-2")]
    states = {c["id"]: c["state"] for c in result["affected"][0]["criteria"]}
    assert states == {"AC-1": "proven", "AC-2": "lost"}


def test_ac2_failing_proof_from_junit_blocks(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "calc.py").write_text("def add(a, b):\n    return 1\n", encoding="utf-8")
    junit = tmp_path.parent / f"{tmp_path.name}-junit.xml"
    junit.write_text('<testsuite><testcase classname="tests.test_calc" name="test_it"><failure message="x"/></testcase>'
                     "</testsuite>", encoding="utf-8")
    result = drift.run(root, base_ref="HEAD", junit_path=str(junit))
    assert result["blocked"] and {i["criterion"] for i in result["failing_proof"]} == {"AC-1", "AC-2"}
    junit.write_text("<not xml", encoding="utf-8")
    with pytest.raises(drift.DriftConfigError):
        drift.run(root, base_ref="HEAD", junit_path=str(junit))


def test_edited_spec_with_unproven_criterion_blocks(tmp_path):
    root = _workspace(tmp_path, tests=False)
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "\nNote.\n", encoding="utf-8")
    result = _blocked(root)
    assert {i["criterion"] for i in result["unproven"]} == {"AC-1", "AC-2"} and result["blocked"]


def test_proof_pairing_rules():
    one = drift.proof_pairs({"tests/a.py": "# DEV-1\n# AC-1 AC-2"})
    assert ("DEV-1", "AC-2") in one
    many = drift.proof_pairs({"tests/a.py": "DEV-1 AC-1\nDEV-2\nAC-2"})
    assert ("DEV-1", "AC-1") in many and ("DEV-2", "AC-2") not in many and ("DEV-1", "AC-2") not in many


def test_ac4_override_needs_a_recorded_decision_and_expires(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    assert _blocked(root)["blocked"]
    approved = root / ".agtoosa" / "overrides" / "approved.json"
    approved.parent.mkdir(parents=True)
    record = {"id": "abc123", "rule": drift.RULE_ID, "scope": "pkg/rogue.py", "reason": "prototype for the demo",
              "approved_by": "navid", "approved_on": "2026-12-01",
              "expires": (datetime.date.today() + datetime.timedelta(days=5)).isoformat()}
    approved.write_text(json.dumps([record]), encoding="utf-8")
    result = _blocked(root)
    assert not result["blocked"] and result["overridden"][0]["approved_by"] == "navid"
    assert any("overridden by navid" in line for line in drift.summary_lines(result))
    record["expires"] = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    approved.write_text(json.dumps([record]), encoding="utf-8")
    assert _blocked(root)["blocked"]
    record.update(expires=(datetime.date.today() + datetime.timedelta(days=5)).isoformat(), scope="other/*")
    approved.write_text(json.dumps([record]), encoding="utf-8")
    assert _blocked(root)["blocked"]


def test_malformed_spec_blocks_only_when_changed(tmp_path):
    root = _workspace(tmp_path)
    bad = root / "docs" / "specs" / "spec-DEV-902-bad.md"
    bad.write_text("no heading here\n- `pkg/x.py`\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "bad spec")
    clean = _blocked(root)
    assert not clean["blocked"] and clean["skipped_malformed"][0]["path"].endswith("spec-DEV-902-bad.md")
    bad.write_text("# DEV-902: Bad\n\n> **Status:** Done\n\nno criteria\n", encoding="utf-8")
    result = _blocked(root)
    assert result["blocked"] and "no acceptance criteria" in result["malformed"][0]["problem"]


def test_unreadable_allowlist_is_a_config_error(tmp_path):
    root = _workspace(tmp_path)
    (root / "docs" / "spec-drift.json").write_text("{nope", encoding="utf-8")
    with pytest.raises(drift.DriftConfigError):
        drift.run(root, base_ref="HEAD")


def test_diff_base_finds_committed_changes(tmp_path):
    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "rogue")
    assert not _blocked(root)["blocked"]  # nothing differs from HEAD
    assert _blocked(root, base="HEAD~1")["unspecified"] == ["pkg/rogue.py"]


def test_review_strict_fails_then_passes_when_specs_are_in_sync(tmp_path, capsys):
    root = _workspace(tmp_path)
    assert main(["-C", str(root), "graph", "build"]) == 0
    capsys.readouterr()
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    assert main(["-C", str(root), "review", "--strict"]) == 1
    out = capsys.readouterr().out
    assert "SPEC_DRIFT" in out and "no owning spec" in out
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    spec.write_text(spec.read_text(encoding="utf-8").replace("Build `pkg/calc.py`", "Build `pkg/calc.py`, `pkg/rogue.py`"),
                    encoding="utf-8")
    assert main(["-C", str(root), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "review", "--strict", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["spec_drift"]["blocked"] is False


def test_review_skips_the_gate_when_a_project_has_no_specs(tmp_path, capsys):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "init", "-q")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "review", "--strict", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["spec_drift"] is None


def test_ac3_spec_drift_proposes_amendment_and_never_edits_a_spec(tmp_path, capsys):
    root = _workspace(tmp_path)
    spec = root / "docs" / "specs" / "spec-DEV-901-demo.md"
    before = spec.read_text(encoding="utf-8")
    (root / "pkg" / "extra.py").write_text("x = 1\n", encoding="utf-8")
    (root / "other").mkdir()
    (root / "other" / "tool.py").write_text("y = 1\n", encoding="utf-8")
    assert main(["-C", str(root), "spec", "drift", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    by_story = {p["story"]: p for p in data["proposals"]}
    assert by_story["DEV-901"]["paths"] == ["pkg/extra.py"]
    assert by_story["DEV-901"]["command"].startswith("agtoosa spec amend DEV-901")
    assert by_story[""]["action"] == "new" and by_story[""]["paths"] == ["other/tool.py"]
    assert spec.read_text(encoding="utf-8") == before
    assert main(["-C", str(root), "spec", "drift"]) == 1
    assert "Proposal (amend DEV-901)" in capsys.readouterr().out


def test_pr_comment_carries_the_drift_summary(tmp_path):
    from agtoosa.review.ci import spec_drift_markdown

    root = _workspace(tmp_path)
    (root / "pkg" / "rogue.py").write_text("x = 1\n", encoding="utf-8")
    text = "\n".join(spec_drift_markdown(drift.public_view(_blocked(root))))
    assert "Spec Drift (🚫 blocked)" in text and "pkg/rogue.py" in text and "override propose AGT-SPEC_DRIFT" in text
