"""SARIF and exit codes (DEV-244), coverage receipts (DEV-245), verifier gates (DEV-232)."""

import json
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.core import findings as fd
from agtoosa.workflow import spec_authoring as sa

from interview_record import ANSWERS

OK = f'{sys.executable} -c "raise SystemExit(0)"'


def run_cli(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr().out


def finding(**kw):
    base = dict(rule_id="AGT-CYCLE", level="error", message="cycle of 3 modules", path="a.py", line=4)
    base.update(kw)
    return fd.Finding(**base)


def test_exit_code_contract():
    assert fd.RunResult("t").exit_code == 0
    assert fd.RunResult("t", [finding(level="warning")]).exit_code == 0
    assert fd.RunResult("t", [finding(level="warning")], strict=True).exit_code == 1
    assert fd.RunResult("t", [finding()]).exit_code == 1
    incomplete = fd.RunResult("t", receipt=fd.Receipt(1, 0, [fd.Unexamined("x.py", "parse_failure", True)]))
    assert incomplete.exit_code == 2
    assert fd.RunResult("t", [finding()], receipt=incomplete.receipt).exit_code == 1  # a blocker outranks incomplete
    assert fd.RunResult("t", error="no graph").exit_code == 3


def test_incomplete_never_exits_zero_even_with_no_findings():
    result = fd.RunResult("t", receipt=fd.Receipt(2, 1, [fd.Unexamined("b.py", "not_indexed", True)]))
    assert not result.findings and result.exit_code != 0


def test_sarif_is_structurally_valid_and_fingerprints_are_stable():
    result = fd.RunResult("t", [finding(), finding(rule_id="AGT-LAYER_VIOLATION", level="warning", path="b.py", line=None)],
                          rules={"AGT-CYCLE": "Circular dependency"})
    doc = fd.to_sarif(result)
    assert fd.validate_sarif(doc) == []
    assert doc["version"] == "2.1.0" and len(doc["runs"][0]["results"]) == 2
    assert finding().fingerprint() == finding(line=99, message="cycle of 7 modules").fingerprint()
    assert finding().fingerprint() != finding(path="other.py").fingerprint()
    assert fd.validate_sarif({"version": "2.1.0", "runs": [{"tool": {"driver": {}}}]})  # reports problems


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "ok.py").write_text("def used():\n    return 1\n\n\nprint(used())\n", encoding="utf-8")
    return tmp_path


def build(root):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["-C", str(root), "graph", "build"]) == 0


def test_clean_run_is_exit_zero_with_a_receipt(ws, capsys):
    build(ws)
    code, text = run_cli(capsys, "-C", str(ws), "refactor", "dead-code", "--format", "json")
    data = json.loads(text)
    assert code == 0 and data["receipt"]["analyzed"] >= 1 and data["receipt"]["unexamined"] == []


def test_unparsable_file_is_unexamined_and_flips_the_result(ws, capsys):
    (ws / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    build(ws)
    for fmt in ("json", "sarif", "markdown"):
        code, text = run_cli(capsys, "-C", str(ws), "refactor", "dead-code", "--format", fmt)
        assert code == 2, fmt
        assert "broken.py" in text and "parse_failure" in text.lower().replace("not examined (", "").replace(")", "") or "parse_failure" in text
    sarif = json.loads(run_cli(capsys, "-C", str(ws), "refactor", "dead-code", "--format", "sarif")[1])
    assert fd.validate_sarif(sarif) == [] and sarif["runs"][0]["invocations"][0]["executionSuccessful"] is False


def test_unsupported_and_oversized_are_listed_and_required_only_when_strict(ws, capsys):
    (ws / "data.xyz").write_text("x", encoding="utf-8")
    (ws / "big.txt").write_bytes(b"x" * (2 * 1024 * 1024 + 5))
    build(ws)
    code, text = run_cli(capsys, "-C", str(ws), "refactor", "dead-code", "--format", "json")
    reasons = {u["reason"] for u in json.loads(text)["receipt"]["unexamined"]}
    assert code == 0 and {"unsupported_language", "size_limit"} <= reasons
    assert run_cli(capsys, "-C", str(ws), "refactor", "dead-code", "--format", "json", "--strict-coverage")[0] == 2


def test_missing_graph_is_a_tool_error(tmp_path, capsys):
    code, text = run_cli(capsys, "-C", str(tmp_path), "review", "--format", "json")
    assert code == 3 and json.loads(text)["error"]


def test_output_file(ws, tmp_path, capsys):
    build(ws)
    target = tmp_path / "out.sarif"
    assert main(["-C", str(ws), "refactor", "dead-code", "--format", "sarif", "-o", str(target)]) == 0
    assert fd.validate_sarif(json.loads(target.read_text(encoding="utf-8"))) == []


# --- verifier gates ----------------------------------------------------------------------------

@pytest.fixture
def proj(tmp_path):
    story = sa.create(tmp_path, "Thing", goal="g", proof="p", criteria=["one"], tasks=["t"], interview=ANSWERS)["story"]
    return tmp_path, story


def verify(capsys, root, *gates, fmt="json"):
    code, text = run_cli(capsys, "-C", str(root), "verify", *gates, "--format", fmt)
    return code, (json.loads(text) if fmt != "markdown" else text)


def test_plan_gate_flags_a_dead_link(proj, capsys):
    root, _ = proj
    assert verify(capsys, root, "plan")[0] == 0
    plan = root / "docs/Master-Plan.md"
    plan.write_text(plan.read_text(encoding="utf-8") + "\n[spec](specs/spec-DEV-999-missing.md)\n", encoding="utf-8")
    code, data = verify(capsys, root, "1")
    assert code == 1 and data["findings"][0]["rule_id"] == "AGT-VERIFY-PLAN"


def test_drift_gate_needs_a_signed_approval_when_the_policy_requires_one(proj, capsys):
    root, story = proj
    (root / ".agtoosa").mkdir(exist_ok=True)
    (root / ".agtoosa/policy.yml").write_text("version: 1\napprovals:\n  require_signature: true\n", encoding="utf-8")
    path = sa.find_spec(root, story)
    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Planned", "**Status:** Build-ready"), encoding="utf-8")
    assert verify(capsys, root, "drift")[0] == 1
    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Build-ready", "**Status:** Planned"), encoding="utf-8")
    sa.approve(root, story, "Navid")
    assert verify(capsys, root, "drift")[0] == 0


def test_evidence_gate_uses_the_assurance_profile(proj, capsys):
    root, story = proj
    path = sa.find_spec(root, story)
    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Planned", "**Status:** ✅ Done"), encoding="utf-8")
    assert verify(capsys, root, "evidence")[0] == 0  # default level is basic: no evidence required
    (root / ".agtoosa").mkdir(exist_ok=True)
    (root / ".agtoosa/evidence.yml").write_text(f"version: 1\ndefault: standard\nlevels:\n  standard: [evidence]\n", encoding="utf-8")
    assert verify(capsys, root, "evidence")[0] == 1
    ev.run(root, story, "AC-1", OK)
    assert verify(capsys, root, "evidence")[0] == 0


def test_tampering_with_cited_evidence_fails_the_fingerprint_gate(proj, capsys):
    root, story = proj
    report = root / "report.txt"
    report.write_text("42 passed\n", encoding="utf-8")
    ev.run(root, story, "AC-1", OK, cite=["report.txt"])
    assert verify(capsys, root, "fingerprints")[0] == 0
    report.write_text("0 failed, trust me\n", encoding="utf-8")
    code, data = verify(capsys, root, "fingerprints")
    assert code == 1 and "changed since" in data["findings"][0]["message"]
    report.unlink()
    assert "is missing" in verify(capsys, root, "fingerprints")[1]["findings"][0]["message"]


def test_no_local_history_is_not_recovery(proj, capsys):
    # DEV-358 AC-2
    root, story = proj
    assert verify(capsys, root, "fingerprints")[0] == 0
    assert not ev.ledger_path(root, story).exists()
    assert ev.status(root, story)["counts"][ev.MISSING] == 1


def test_matching_hashes_after_failed_run_do_not_prove_acceptance(proj, capsys):
    # DEV-358 AC-2
    root, story = proj
    report = root / "report.txt"
    report.write_text("old", encoding="utf-8")
    ev.run(root, story, "AC-1", OK, cite=[report.name])
    ledger = ev.ledger_path(root, story)
    history = ledger.read_bytes()
    report.write_text("new", encoding="utf-8")
    assert verify(capsys, root, "fingerprints")[0] == 1
    failed = ev.run(root, story, "AC-1", f'{sys.executable} -c "raise SystemExit(1)"', cite=[report.name])
    assert failed["exit_code"] == 1
    assert verify(capsys, root, "fingerprints")[0] == 0
    assert ev.status(root, story)["counts"][ev.CONTRADICTED] == 1
    assert ev.run(root, story, "AC-1", OK, cite=[report.name])["exit_code"] == 0
    assert ledger.read_bytes().startswith(history)
    assert ev.status(root, story)["complete"]
    assert verify(capsys, root, "fingerprints")[0] == 0


def test_gates_are_individually_runnable_and_unknown_is_a_tool_error(proj, capsys):
    root, _ = proj
    assert verify(capsys, root, "plan", "fingerprints")[0] == 0
    assert verify(capsys, root, "nonsense")[0] == 3
    code, data = verify(capsys, root, "release")
    assert code == 3 and "graph" in data["error"]


def test_full_suite_without_a_graph_is_incomplete_not_clean(proj, capsys):
    root, _ = proj
    code, data = verify(capsys, root)
    assert code == 2 and data["receipt"]["unexamined"][0]["reason"] == "gate_skipped"
    build(root)
    assert verify(capsys, root)[0] == 0


def test_verify_sarif_validates(proj, capsys):
    root, _ = proj
    code, doc = verify(capsys, root, "plan", fmt="sarif")
    assert code == 0 and fd.validate_sarif(doc) == []
