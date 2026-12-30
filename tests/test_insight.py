import datetime
import json

import pytest

from agtoosa.cli.main import main
from agtoosa.core.findings import Finding
from agtoosa.security import approvals
from agtoosa.workflow import decision_step as ds
from agtoosa.workflow import evidence_logs as el
from agtoosa.workflow import experience as xp
from agtoosa.workflow import overrides as ov
from agtoosa.workflow import scaffold as sc
from agtoosa.workflow import stale_evidence as se

CI = """2026-12-01T10:00:01Z INFO request 123 from 10.0.0.1 took 45ms
2026-12-01T10:00:02Z INFO request 124 from 10.0.0.2 took 51ms
2026-12-01T10:00:03Z ERROR token ghp_{tok} rejected
FAILED tests/test_pay.py::test_charge - AssertionError
Traceback (most recent call last):
  File "app/billing.py", line 42, in charge
    raise ValueError("boom")
tests/test_pay.py:12: in test_charge
""".replace("{tok}", "a" * 36)


# ---- DEV-254 ----
def test_template_mining_is_deterministic_and_counts():
    a, b = el.ingest_text(CI, "ci", "ci.log"), el.ingest_text(CI, "ci", "ci.log")
    assert a == b
    top = a["templates"][0]
    assert top["count"] == 2 and "<TS>" in top["template"] and "<IP>" in top["template"] and "<N>" in top["template"]
    assert (top["first_line"], top["last_line"]) == (1, 2)
    assert a["failures"] == [{"name": "tests/test_pay.py::test_charge"}]


def test_secrets_are_redacted_before_storage(tmp_path):
    run = el.ingest_text(CI, "ci", "ci.log")
    assert "ghp_" + "a" * 36 not in json.dumps(run)
    assert el.save_run(tmp_path, run) and not el.save_run(tmp_path, run)
    assert "ghp_" + "a" * 36 not in (tmp_path / el.STORE).read_text(encoding="utf-8")


def test_failure_frames_link_to_graph_symbols_and_search_finds_templates(tmp_path):
    run = el.ingest_text(CI, "ci", "ci.log")
    assert {"file": "app/billing.py", "line": 42, "func": "charge"} in run["frames"]
    linked = el.attach_symbols(run["frames"], lambda f, fn: f"function:{f}:{fn}" if f == "app/billing.py" else None)
    assert [f["symbol"] for f in linked if f["func"] == "charge"] == ["function:app/billing.py:charge"]
    el.save_run(tmp_path, run)
    res = el.search(tmp_path, "request took")
    assert res and "request" in res[0]["template"] and res == el.search(tmp_path, "request took")
    assert el.search(tmp_path, "zzzz") == []
    with pytest.raises(el.EvidenceError):
        el.ingest_text("x", "nope", "x")


# ---- DEV-218 ----
def test_evidence_goes_stale_when_inputs_change(tmp_path):
    (tmp_path / "a.py").write_text("1", encoding="utf-8")
    (tmp_path / "b.py").write_text("2", encoding="utf-8")
    se.record(tmp_path, "review", ["a.py", "b.py"], "approved")
    assert se.stale(tmp_path) == []
    (tmp_path / "b.py").write_text("3", encoding="utf-8")
    res = se.stale(tmp_path)
    assert res[0]["key"] == "review" and res[0]["changed_inputs"] == ["b.py"]
    (tmp_path / "a.py").unlink()
    assert se.stale(tmp_path)[0]["changed_inputs"] == ["a.py", "b.py"]
    se.record(tmp_path, "review", ["b.py"], "approved again")
    assert se.stale(tmp_path) == [] and se.forget(tmp_path, "review") and not se.forget(tmp_path, "review")
    with pytest.raises(se.StaleError):
        se.record(tmp_path, "k", ["../x"], "r")


# ---- DEV-219 ----
def test_next_decision_is_one_question_with_at_most_two_options(tmp_path):
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-901-x.md").write_text(
        "# DEV-901: X\n\n> **Status:** 📝 Spec\n\n## 2. Acceptance Criteria\n\n- **AC-1**: The command prints 3 lines.\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: do\n\n[NEEDS CLARIFICATION: which format?]\n", encoding="utf-8")
    d = ds.next_decision(tmp_path, "DEV-901")
    assert d["kind"] == "question" and "which format" in d["question"] and len(d["options"]) == 2 and d["recommended"] == 0
    (tmp_path / "docs/specs/spec-DEV-901-x.md").write_text(
        "# DEV-901: X\n\n> **Status:** 📝 Spec\n\n## 2. Acceptance Criteria\n\n- **AC-1**: The command prints 3 lines.\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: do\n", encoding="utf-8")
    d = ds.next_decision(tmp_path, "DEV-901")
    assert d["kind"] == "step" and len(d["options"]) <= 2
    assert ds.next_decision(tmp_path / "nowhere")["kind"] == "none"


# ---- DEV-221 ----
def test_level_adapts_with_use_but_explicit_choice_sticks(tmp_path):
    assert xp.load(tmp_path)["level"] == "standard"
    assert xp.record_use(tmp_path, "build") == "beginner"
    for i in range(20):
        xp.record_use(tmp_path, f"c{i % 3}")
    assert xp.load(tmp_path)["level"] == "standard"
    for i in range(80):
        xp.record_use(tmp_path, f"cmd{i % 14}")
    assert xp.load(tmp_path)["level"] == "expert"
    xp.set_level(tmp_path, "beginner")
    xp.record_use(tmp_path, "x")
    assert xp.load(tmp_path)["level"] == "beginner"
    xp.set_level(tmp_path, "auto")
    assert xp.load(tmp_path)["level"] == "expert"
    with pytest.raises(xp.ExperienceError):
        xp.set_level(tmp_path, "wizard")


def test_shape_keeps_facts_and_limits_next_steps():
    steps = ["run tests", "open PR", "third"]
    b = xp.shape("beginner", "Done.", "Tests prove it works.", steps)
    e = xp.shape("expert", "Done.", "Tests prove it works.", steps)
    s = xp.shape("standard", "Done.", "Tests prove it works.", steps)
    assert "Tests prove it works." in b and "Tests prove" not in e and "third" not in b + e + s
    assert all("Done." in x for x in (b, e, s))


# ---- DEV-223 ----
def test_override_flow_is_proposal_then_human_approval_and_expires(tmp_path, monkeypatch):
    rec = ov.propose(tmp_path, "AGT-DEPS-VULN", "requirements.txt", "Upstream fix lands next week, tracked in the plan")
    assert ov.pending(tmp_path)[0]["id"] == rec["id"] and ov.active(tmp_path) == []
    with pytest.raises(ov.OverrideError):
        ov.propose(tmp_path, "AGT-X", "a", "short")
    monkeypatch.setattr(approvals, "caller_identity", lambda **k: approvals.AGENT)
    with pytest.raises(approvals.ApprovalError):
        ov.approve(tmp_path, rec["id"])
    monkeypatch.setattr(approvals, "caller_identity", lambda **k: approvals.HUMAN)
    day = datetime.date(2026, 1, 1)
    ov.approve(tmp_path, rec["id"], 10, today=day)
    assert ov.pending(tmp_path) == [] and ov.active(tmp_path, day)[0]["expires"] == "2026-01-11"
    f = [Finding("AGT-DEPS-VULN", "error", "bad", "requirements.txt"), Finding("AGT-DEPS-VULN", "error", "bad", "other.txt"), Finding("AGT-OTHER", "error", "x", "requirements.txt")]
    kept, covered = ov.partition_findings(tmp_path, f, day)
    assert [k.path for k in kept] == ["other.txt", "requirements.txt"] and covered[0]["override"] == rec["id"]
    assert len(ov.partition_findings(tmp_path, f, datetime.date(2026, 2, 1))[0]) == 3
    log = [json.loads(line)["event"] for line in (tmp_path / ov.LOG).read_text(encoding="utf-8").splitlines()]
    assert log == ["proposed", "approved"]
    with pytest.raises(ov.OverrideError):
        ov.approve(tmp_path, "nope")
    ov.revoke(tmp_path, rec["id"])
    assert ov.active(tmp_path, day) == []


def test_hook_guard_protects_override_records():
    from agtoosa.workflow import hook_guard as hg
    assert hg.PROTECTED_MENTION.search("echo '[]' > .agtoosa/overrides/approved.json")
    assert not hg.PROTECTED_MENTION.search("cat .agtoosa/overrides/pending/x.json")


# ---- DEV-210 ----
def test_scaffold_creates_pattern_and_validate_flags_outward_imports(tmp_path):
    files = sc.init(tmp_path, "layered", "shop")
    assert "docs/architecture.md" in files and (tmp_path / "src/shop/domain/README.md").is_file()
    assert sc.validate(tmp_path) == []
    (tmp_path / "src/shop/domain/order.py").write_text("from shop.infra import db\n", encoding="utf-8")
    (tmp_path / "src/shop/infra/db.py").write_text("from shop.domain import order\nimport shop.app.use\n", encoding="utf-8")
    (tmp_path / "src/shop/app/use.py").write_text("from ..domain import order\n", encoding="utf-8")
    msgs = [(f.path, f.message) for f in sc.validate(tmp_path)]
    assert len(msgs) == 1 and msgs[0][0] == "src/shop/domain/order.py" and "infra" in msgs[0][1]
    (tmp_path / "src/shop/domain/order.py").write_text("x = 1\n", encoding="utf-8")
    assert sc.validate(tmp_path) == []
    import shutil
    shutil.rmtree(tmp_path / "src/shop/app")
    assert [f.rule_id for f in sc.validate(tmp_path)] == ["AGT-PATTERN-MISSING"]
    with pytest.raises(sc.ScaffoldError, match="overwrite"):
        sc.init(tmp_path, "layered", "shop")
    with pytest.raises(sc.ScaffoldError):
        sc.plan("spaghetti", "x")
    assert [f.rule_id for f in sc.validate(tmp_path / "elsewhere")] == ["AGT-PATTERN-NONE"]


# ---- CLI ----
def test_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ci.log").write_text(CI, encoding="utf-8")
    assert main(["logs", "ingest", "ci", "ci.log"]) == 0 and main(["logs", "search", "request"]) == 0 and main(["logs", "ingest", "bad", "ci.log"]) == 3
    (tmp_path / "a.txt").write_text("1", encoding="utf-8")
    assert main(["freshness", "record", "k", "ok", "a.txt"]) == 0 and main(["freshness", "stale"]) == 0
    (tmp_path / "a.txt").write_text("2", encoding="utf-8")
    assert main(["freshness", "stale"]) == 1
    assert main(["decide", "--json"]) == 0 and main(["level", "set", "expert"]) == 0 and main(["level", "show"]) == 0 and main(["level", "set", "x"]) == 3
    assert main(["override", "propose", "AGT-DEPS-VULN", "*", "temporary, fix is tracked"]) == 0 and main(["override", "list"]) == 0
    assert main(["scaffold", "patterns"]) == 0 and main(["scaffold", "init", "cli", "tool"]) == 0 and main(["scaffold", "validate"]) == 0
    capsys.readouterr()
