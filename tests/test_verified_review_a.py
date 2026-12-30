"""Direct proofs for review package units (DEV-272)."""

import json
import subprocess
from pathlib import Path

from agtoosa.graph.store import GraphStore
from agtoosa.review.ci import PRCommentFormatter
from agtoosa.review.guard import ArchitecturalGuard, GuardFinding, GuardReport
from agtoosa.review.intelligence import DriftFinding, DriftReport, ReviewIntelligenceEngine
from agtoosa.review.memory import ArchitecturalMemory
from agtoosa.review.monorepo import (
    BoundaryViolation,
    MonorepoBoundaryEngine,
    MonorepoReport,
    WorkspacePackage,
)
from agtoosa.review.pr_bot import PRBotCommentFormatter, PRReviewEngine
from agtoosa.review.socratic_audit import CrossModalityLatentCoupling, GodNode, SocraticAuditEngine


def _git_ws(tmp_path):
    (tmp_path / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "init"],
        check=True,
    )
    return tmp_path


def test_pr_comment_formatter_badges_and_tests(tmp_path):
    for verdict, word in (("APPROVED", "APPROVED"), ("WARNING", "WARNING"), ("BLOCKED", "BLOCKED")):
        formatter = PRCommentFormatter(DriftReport(verdict=verdict), tmp_path)
        assert word in formatter._get_verdict_badge()
    report = DriftReport(
        verdict="APPROVED",
        modified_files=["agtoosa/watcher/x.py", "agtoosa/cli/y.py", "agtoosa/parser/p.py", "agtoosa/graph/g.py"],
        pr_diff_summary={"directly_modified_symbols": [{"path": "agtoosa/security/s.py"}]},
    )
    formatter = PRCommentFormatter(report)
    tests = formatter._determine_recommended_tests()
    assert "pytest tests/test_watcher.py" in tests
    assert "pytest tests/test_cli.py" in tests
    assert "pytest tests/test_security.py" in tests
    assert PRCommentFormatter(DriftReport(verdict="APPROVED"))._determine_recommended_tests() == ["uv run pytest"]


def test_drift_and_guard_reports_serialize():
    finding = DriftFinding("ERROR", "CYCLE", "boom", "a.py")
    assert finding.to_dict()["category"] == "CYCLE"
    report = DriftReport(verdict="BLOCKED", findings=[finding], modified_files=["a.py"])
    assert report.to_dict()["findings"][0]["symbol_or_path"] == "a.py"
    guard_finding = GuardFinding("WARNING", "BLAST_RADIUS", "wide", "a.py", "split it")
    assert guard_finding.to_dict()["remediation"] == "split it"
    guard_report = GuardReport(verdict="WARNING", findings=[guard_finding])
    assert guard_report.to_dict()["stats"]["cycles"] == 0


def test_guard_status_cache_and_changed_files(tmp_path):
    ws = _git_ws(tmp_path)
    store = GraphStore(ws / "g.db")
    guard = ArchitecturalGuard(store, ws)
    assert guard.status_file_path == ws.resolve() / ".agtoosa" / "guard_status.json"
    guard.write_status_cache(GuardReport(verdict="PASSED"))
    assert json.loads(guard.status_file_path.read_text(encoding="utf-8"))["verdict"] == "PASSED"
    (ws / "b.py").write_text("x = 1\n", encoding="utf-8")
    assert "b.py" in guard._get_changed_files()
    assert isinstance(guard._get_changed_files("HEAD"), list)


def test_review_intelligence_git_helpers(tmp_path):
    ws = _git_ws(tmp_path)
    store = GraphStore(ws / "g.db")
    engine = ReviewIntelligenceEngine(store, ws)
    assert engine._get_path_tier("agtoosa/core/model.py") == 3
    assert engine._get_path_tier("agtoosa/core/lifecycle.py") == 2
    assert engine._get_path_tier("agtoosa/cli/main.py") == 1
    assert engine._get_path_tier("misc/readme.txt") is None
    (ws / "c.py").write_text("y = 2\n", encoding="utf-8")
    assert "c.py" in engine.get_git_modified_files()
    findings = engine.check_unlinked_debt(["c.py", ".hidden.py"])
    assert [f.symbol_or_path for f in findings] == ["c.py"]
    result = engine.diff_against_git("HEAD")
    assert isinstance(result, dict)


def test_architectural_memory_slugify(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    memory = ArchitecturalMemory(store)
    assert memory._slugify("  Use Hexagonal Ports!  ") == "use_hexagonal_ports"
    assert len(memory._slugify("x" * 100)) == 40


def test_pr_bot_diff_ranges_and_badges(tmp_path):
    ws = _git_ws(tmp_path)
    (ws / "a.py").write_text("def alpha():\n    return 2\n\n\ndef gamma():\n    return 3\n", encoding="utf-8")
    store = GraphStore(ws / "g.db")
    engine = PRReviewEngine(store, ws)
    ranges = engine.get_git_diff_ranges("HEAD")
    assert "a.py" in ranges and ranges["a.py"]
    formatter = PRBotCommentFormatter({"verdict": "BLOCKED", "production_risk_tier": "P0_CRITICAL"})
    assert "BLOCKED" in formatter._badge()
    assert "ef4444" in formatter._tier_badge()
    assert "APPROVED" in PRBotCommentFormatter({})._badge()
    assert "WARNING" in PRBotCommentFormatter({"verdict": "WARNING"})._badge()
    assert "P4_DORMANT" in PRBotCommentFormatter({})._tier_badge()


def test_socratic_audit_models_and_report(tmp_path):
    god = GodNode("n", "N", "function", "a.py", 3, 2, 5, "BALANCED_GOD_NODE")
    assert god.to_dict()["total_degree"] == 5
    coupling = CrossModalityLatentCoupling("d", "D", "d.md", "c", "C", "c.py", False, "HIGH")
    assert coupling.to_dict()["risk_level"] == "HIGH"
    store = GraphStore(tmp_path / "g.db")
    engine = SocraticAuditEngine(store, tmp_path)
    audit = engine.run_full_audit(generate_blueprints=False)
    assert "total_alarms" in audit
    assert "Socratic Architecture Audit" in engine.generate_markdown_report(audit)


def _monorepo(tmp_path):
    (tmp_path / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n", encoding="utf-8")
    for name, dep in (("ui", "core"), ("core", None)):
        pdir = tmp_path / "packages" / name
        (pdir / "src").mkdir(parents=True)
        manifest = {"name": name, "main": "src/index.js"}
        if dep:
            manifest["dependencies"] = {dep: "1.0.0"}
        (pdir / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
        (pdir / "src" / "index.js").write_text("export const x = 1;\n", encoding="utf-8")
    return tmp_path


def test_monorepo_models_serialize(tmp_path):
    pkg = WorkspacePackage("ui", "packages/ui", tmp_path, declared_dependencies={"core", "app"})
    assert pkg.to_dict()["declared_dependencies"] == ["app", "core"]
    violation = BoundaryViolation("SCOPE_VIOLATION", "ERROR", "a", "b", "a.ts", "b.ts", "msg", "fix")
    assert violation.to_dict()["rule"] == "SCOPE_VIOLATION"
    report = MonorepoReport(is_monorepo=True, violations=[violation])
    assert report.to_dict()["violations_count"] == 1


def test_monorepo_engine_helpers(tmp_path):
    ws = _monorepo(tmp_path)
    engine = MonorepoBoundaryEngine(ws)
    assert engine.packages == {} and engine.custom_rules == []
    assert engine._parse_pnpm_workspace(ws / "pnpm-workspace.yaml") == ["packages/*"]
    (ws / "package.json").write_text(json.dumps({"workspaces": ["apps/*"]}), encoding="utf-8")
    assert engine._parse_npm_workspaces(ws / "package.json") == ["apps/*"]
    (ws / "package.json").write_text(json.dumps({"workspaces": {"packages": ["x/*"]}}), encoding="utf-8")
    assert engine._parse_npm_workspaces(ws / "package.json") == ["x/*"]
    (ws / "Cargo.toml").write_text('[workspace]\nmembers = ["crates/a", "crates/b"]\n', encoding="utf-8")
    assert engine._parse_cargo_workspace(ws / "Cargo.toml") == ["crates/a", "crates/b"]
    pkg = engine._inspect_package_dir(ws / "packages" / "ui")
    assert pkg is not None and pkg.manifest_type == "npm" and "core" in pkg.declared_dependencies
    engine.packages = {p.name: p for p in (pkg, engine._inspect_package_dir(ws / "packages" / "core"))}
    assert engine._find_package_for_file("packages/ui/src/index.js").name == "ui"
    assert engine._find_package_for_file("elsewhere/x.js") is None
    assert engine._is_internal_module(pkg, "packages/ui/src/internal/x.js") is True
    assert engine._extract_imports_from_text("import a from 'core';\nconst b = require('ui');", ".js") == ["core", "ui"]
    assert "agtoosa.core" in engine._extract_imports_from_text("from agtoosa.core import x\n", ".py")
    target, target_file = engine._resolve_import_target(pkg, "core/lib", ws / "packages" / "ui" / "src" / "index.js")
    assert target.name == "core" and target_file == "packages/core/lib"
    assert engine._find_package_cycles({"a": {"b"}, "b": {"a"}})
    assert engine._find_package_cycles({"a": {"b"}, "b": set()}) == []
    assert engine._scan_source_imports() == [] or isinstance(engine._scan_source_imports(), list)
    assert isinstance(engine._extract_cross_package_edges(), list)
    rule = {"source_package": "*", "disallow_packages": ["core"]}
    assert engine._violates_custom_rule(rule, pkg, engine.packages["core"]) is True
    (ws / ".agtoosa").mkdir()
    (ws / ".agtoosa" / "boundaries.json").write_text(json.dumps({"rules": [rule]}), encoding="utf-8")
    engine._load_custom_config()
    assert engine.custom_rules == [rule]
