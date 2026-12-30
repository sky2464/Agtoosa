"""DEV-324 Task 5.2 (AC-3): BENCHMARKS.md is generated from reports and drift fails."""

import json
import shutil
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.benchmark import claims


def _copy(tmp_path: Path) -> Path:
    shutil.copytree(repo_root / "docs" / "evidence", tmp_path / "docs" / "evidence")
    shutil.copy(repo_root / "BENCHMARKS.md", tmp_path / "BENCHMARKS.md")
    return tmp_path


def test_ac3_committed_benchmarks_match_reports_and_ledger():
    """DEV-324 AC-3: this test is the CI gate for benchmark drift."""
    res = claims.check_benchmarks(repo_root)
    assert res["ok"], res["problems"]
    assert res["reports"] >= 2


def test_ac3_edited_number_is_drift(tmp_path):
    """DEV-324 AC-3"""
    root = _copy(tmp_path)
    md = root / "BENCHMARKS.md"
    report = claims.load_retrieval_reports(root)[0]
    md.write_text(md.read_text(encoding="utf-8").replace(f"{report['recall_at_k']:.4f}", "0.9999", 1), encoding="utf-8")
    res = claims.check_benchmarks(root)
    assert not res["ok"] and any("does not match" in p for p in res["problems"])


def test_ac3_stale_ledger_value_is_drift(tmp_path):
    """DEV-324 AC-3"""
    root = _copy(tmp_path)
    ledger = root / "docs" / "evidence" / "claims-ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8"))
    cid = next(k for k in data["claims"] if k.startswith("retrieval-"))
    data["claims"][cid]["value"] = 0.0
    ledger.write_text(json.dumps(data), encoding="utf-8")
    res = claims.check_benchmarks(root)
    assert not res["ok"] and any("stale" in p for p in res["problems"])


def test_ac3_new_report_without_ledger_entry_fails(tmp_path):
    """DEV-324 AC-3"""
    root = _copy(tmp_path)
    report = dict(claims.load_retrieval_reports(root)[0], k=99)
    (root / "docs/evidence/retrieval-bench/extra.json").write_text(json.dumps(report), encoding="utf-8")
    res = claims.check_benchmarks(root)
    assert not res["ok"]
    assert any("no ledger entry" in p for p in res["problems"])


def test_render_is_deterministic():
    reports = claims.load_retrieval_reports(repo_root)
    assert claims.render_benchmarks_md(reports) == claims.render_benchmarks_md(reports)
