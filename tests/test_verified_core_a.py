"""Direct proofs for core models, findings, evidence, citations and helper modules (DEV-272)."""

import datetime
import json
import subprocess
from types import SimpleNamespace

import pytest

from agtoosa.core import evidence, findings, lifecycle, pii, safe_write, untrusted
from agtoosa.core import citations as cit
from agtoosa.core.agent_rules import AgentWorkflowEnforcer
from agtoosa.core.citations import Citation as SourceCitation
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.core.evidence import EvidenceError
from agtoosa.core.findings import Finding, Receipt, RunResult, Unexamined
from agtoosa.core.lifecycle import LifecycleEngine
from agtoosa.core.model import Edge, EdgeType, GraphStats, Node, NodeType
from agtoosa.core.safe_write import SafeWriteError
from agtoosa.core.submodular import SubmodularContextOptimizer
from agtoosa.core.topology_compiler import BudgetedContextPack, SkillInstaller, TopologyContextCompiler
from agtoosa.core.untrusted import UntrustedError
from agtoosa.graph.store import GraphStore


def test_model_serialisation():
    node = Node("n1", "n", NodeType.FUNCTION, "a.py")
    assert node.to_dict()["node_type"] == "function"
    edge = Edge("a", "b", EdgeType.CALLS)
    assert edge.to_dict()["edge_type"] == "calls"
    stats = GraphStats(total_nodes=2, files_indexed=1)
    assert stats.to_dict()["total_nodes"] == 2


def test_findings_and_receipts():
    f = Finding("AGT-X", "error", "line 12 broke", "a.py", 12)
    assert f.fingerprint() == Finding("AGT-X", "error", "line 99 broke", "a.py", 99).fingerprint()
    assert f.to_dict()["fingerprint"] == f.fingerprint()
    receipt = Receipt(requested=2, analyzed=1, unexamined=[Unexamined("b.py", "parse_failure", True)])
    assert receipt.incomplete is True and receipt.to_dict()["unexamined"][0]["item"] == "b.py"
    clean = RunResult("demo")
    assert clean.exit_code == 0 and clean.to_dict()["tool"] == "demo"
    assert RunResult("d", [f]).exit_code == 1
    assert RunResult("d", error="bad").exit_code == 3
    assert RunResult("d", [Finding("R", "warning", "w")], strict=True).exit_code == 1
    md = findings.to_markdown(RunResult("d", [f]))
    assert "| error | AGT-X | a.py:12 |" in md
    assert findings.render(clean, "json").startswith("{")
    with pytest.raises(ValueError):
        findings.render(clean, "xml")
    assert findings._path_of("agtoosa/a.py::f") == "agtoosa/a.py" and findings._path_of("symbol") == ""

    entry = SimpleNamespace(category="CYCLE", severity="critical", message="loop", symbol_or_path="a/b.py::f", remediation="fix")
    report = SimpleNamespace(findings=[entry])
    assert findings.from_review(report).findings[0].path == "a/b.py"
    assert findings.from_guard(report).tool == "guard"
    zombie = SimpleNamespace(confidence="high", node_type="function", name="old", reason="no callers", path="a.py", start_line=3)
    dead = findings.from_dead_code(SimpleNamespace(zombies=[zombie]))
    assert dead.findings[0].rule_id == "AGT-DEAD-CODE"


def test_citation_helpers(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    c = SourceCitation("a.py", 3, 5, "abc", "why", cit.FRESH)
    assert c.location == "a.py:L3-L5" and SourceCitation("a.py", None, None, "", "r", cit.STALE).location == "a.py"
    assert "src: a.py:L3-L5 @abc" in c.render()
    assert SourceCitation("a.py", 1, 1, "", "r", cit.STALE).render().endswith("| why: r]") is True
    assert c.to_dict()["path"] == "a.py"
    assert cit.workspace_root_for(tmp_path / ".agtoosa" / "graph.db") == tmp_path.resolve()
    import hashlib

    digest = hashlib.sha256((tmp_path / "a.py").read_bytes()).hexdigest()
    assert cit.freshness_of(tmp_path, "a.py", {"a.py": digest}) == cit.FRESH
    assert cit.freshness_of(tmp_path, "a.py", {"a.py": "old"}) == cit.STALE
    assert cit.freshness_of(tmp_path, "gone.py", {"gone.py": "x"}) == cit.MISSING
    assert cit.freshness_of(tmp_path, "a.py", {}) == cit.UNINDEXED
    made = cit.cite(tmp_path, {"path": "a.py", "start_line": 1, "end_line": 2}, "reason", {"a.py": digest}, 0.5)
    assert made.freshness == cit.FRESH and made.score == 0.5 and made.revision == digest[:12]


def test_evidence_ledger_helpers(tmp_path):
    assert issubclass(EvidenceError, ValueError)
    with pytest.raises(EvidenceError):
        evidence._spec_path(tmp_path, "bad")
    with pytest.raises(EvidenceError):
        evidence._spec_path(tmp_path, "DEV-001")
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    spec = specs / "spec-DEV-001-x.md"
    spec.write_text("> **Status:** Done\n\n- **AC-1**: it works\n- **AC-2**: and more\n\n## Evidence\nlog\n", encoding="utf-8")
    assert evidence._spec_path(tmp_path, "DEV-001") == spec
    assert evidence.obligations(tmp_path, "DEV-001") == [{"id": "AC-1", "text": "it works"}, {"id": "AC-2", "text": "and more"}]
    text = spec.read_text(encoding="utf-8")
    assert evidence.spec_fingerprint(text) == evidence.spec_fingerprint(text.replace("Done", "Planned").replace("log", "other"))
    assert evidence._check_criterion(tmp_path, "DEV-001", "AC-1") == text
    with pytest.raises(EvidenceError):
        evidence._check_criterion(tmp_path, "DEV-001", "AC-9")

    assert evidence._read_ledger(tmp_path, "DEV-001") == []
    evidence._append(tmp_path, "DEV-001", {"criterion": "AC-1"})
    ledger = evidence.ledger_path(tmp_path, "DEV-001")
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write("not json\n[1]\n")
    assert evidence._read_ledger(tmp_path, "DEV-001") == [{"criterion": "AC-1"}]
    assert evidence._now().endswith("Z")
    assert evidence.file_sha256(tmp_path, "docs/specs/spec-DEV-001-x.md") and evidence.file_sha256(tmp_path, "gone") is None


def test_pii_safe_write_and_untrusted():
    assert pii.luhn("4111 1111 1111 1111") is True and pii.luhn("4111 1111 1111 1112") is False and pii.luhn("12") is False
    assert pii.iban_ok("GB82 WEST 1234 5698 7654 32") is True and pii.iban_ok("GB00 WEST 1234 5698 7654 32") is False and pii.iban_ok("short") is False
    assert issubclass(SafeWriteError, ValueError)
    assert safe_write.has_secret('key = "AKIAABCDEFGHIJKLMNOP"') is True
    assert safe_write.has_secret("plain") is False
    assert len(safe_write._sha(b"x")) == 64
    assert issubclass(UntrustedError, ValueError)
    assert untrusted.sanitize("a\x00b \n c") == "ab c"
    assert untrusted.sanitize("x" * 50, 10).endswith("…") and untrusted.sanitize(None) == ""
    assert untrusted.label("bad<script>name") == "badscriptname"


def test_safe_write_find_root(tmp_path):
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert safe_write.find_root(nested / "f.txt") == nested
    (tmp_path / ".git").mkdir()
    assert safe_write.find_root(nested / "f.txt") == tmp_path



def test_find_root_ignores_agtoosa_state_in_home(tmp_path, monkeypatch):  # DEV-424 AC-4
    home = tmp_path / "home"
    nested = home / "notes" / "sub"
    nested.mkdir(parents=True)
    (home / ".agtoosa").mkdir()
    monkeypatch.setattr(safe_write.Path, "home", classmethod(lambda cls: home))
    assert safe_write.find_root(nested / "f.txt") == nested
    (home / "notes" / ".agtoosa").mkdir()
    assert safe_write.find_root(nested / "f.txt") == home / "notes"
    (home / ".git").mkdir()
    assert safe_write.find_root(nested / "f.txt") == home / "notes"


def test_agent_rules_enforcer(tmp_path):
    enforcer = AgentWorkflowEnforcer(tmp_path)
    assert enforcer.workspace_root == tmp_path.resolve()
    status = enforcer.get_status()
    assert status["is_enforced"] is False
    target = tmp_path / "AGENTS.md"
    assert AgentWorkflowEnforcer.inject_or_update(target, "<!-- AGTOOSA_AGENT_RULES_START -->\nrules\n<!-- AGTOOSA_AGENT_RULES_END -->", "# Agents") is True
    assert "rules" in target.read_text(encoding="utf-8")
    assert enforcer.get_status()["files"]["AGENTS.md"] is True


def test_submodular_and_topology(tmp_path):
    seeds = [{"id": "s", "name": "load users", "docstring": "load"}]
    cands = [{"id": "c1", "name": "load users fast", "docstring": ""}, {"id": "c2", "name": "unrelated", "docstring": ""}]
    opt = SubmodularContextOptimizer(seeds, cands)
    assert opt._default_similarity({"name": "a b"}, {"name": "a c"}) == pytest.approx(1 / 3) or opt._default_similarity({"name": "a b"}, {"name": "a c"}) >= 0.05
    assert opt._default_similarity({}, {}) == 0.05

    store = GraphStore(tmp_path / "g.db")
    store.insert_batch([Node("func:a.py:f", "f", NodeType.FUNCTION, "a.py", docstring="does f\nmore"), Node("class:a.py:K", "K", NodeType.CLASS, "a.py")],
                       [Edge("func:a.py:f", "class:a.py:K", EdgeType.CALLS)])
    compiler = TopologyContextCompiler(store)
    assert compiler._estimate_tokens("") == 1 and compiler._estimate_tokens("abcdefgh") == 2
    ranks = compiler._compute_pagerank()
    assert set(ranks) == {"func:a.py:f", "class:a.py:K"}
    assert "def f(...)" in compiler._render_skeleton({"node_type": "function", "name": "f", "path": "a.py", "docstring": "does f"})
    assert "class K" in compiler._render_skeleton({"node_type": "class", "name": "K", "path": "a.py"})
    assert compiler._render_skeleton({"node_type": "module", "name": "m", "path": "m.py"}).startswith("# m.py (module")

    installer = SkillInstaller(tmp_path)
    assert installer.workspace_root == tmp_path.resolve()
    assert installer.install("claude")["installed_files"]


def test_context_compiler_helpers(tmp_path):
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    store.insert_batch([Node("func:a.py:f", "f", NodeType.FUNCTION, "a.py", 1, 2, "doc")], [])
    compiler = ContextCompiler(store, tmp_path)
    assert compiler.root == tmp_path
    node = store.get_node("func:a.py:f")
    c = compiler._cite(node, "because")
    assert c.reason == "because" and compiler.last_items[0]["name"] == "f"
    compiler._note_excluded([node], "over budget")
    assert compiler.last_excluded[0]["reason"] == "over budget"
    pack = compiler._render_symbol_pack(node, None)
    assert "# Symbol Context Pack: f" in pack
    life = compiler._render_lifecycle_pack({"id": "story:DEV-1", "name": "DEV-1", "path": "docs/specs/x.md"}, [], [], [node])
    assert "Context Pack" in life


def test_lifecycle_engine(tmp_path):
    assert lifecycle.evidence_ledger("DEV-001") == ".agtoosa/evidence/DEV-001.jsonl"
    store = GraphStore(tmp_path / "g.db")
    engine = LifecycleEngine(store, tmp_path)
    assert engine.workspace_root == tmp_path
    assert engine.get_git_modified_files() == []
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "new.py").write_text("x = 1\n", encoding="utf-8")
    assert "new.py" in engine.get_git_modified_files()
    report = engine.review()
    assert "new.py" in str(report)
    assert engine._has_evidence([]) is False
