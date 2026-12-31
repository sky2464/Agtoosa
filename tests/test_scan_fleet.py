"""DEV-285: scan baselines, multi-repo fleets, scheduled rescans and shareable reports.

# DEV-285 AC-1: baseline diff
# DEV-285 AC-2: fleet and cross-repo links
# DEV-285 AC-3: scheduled rescan, breaker, no writes
# DEV-285 AC-4: shareable report
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import scan as sc
from agtoosa.workflow import scan_diff as sd
from agtoosa.workflow import scan_export as sx
from agtoosa.workflow import scan_fleet as sf


@pytest.fixture(autouse=True)
def scan_home(tmp_path, monkeypatch):
    home = tmp_path / "scans"
    monkeypatch.setenv(sc.SCAN_HOME_ENV, str(home))
    return home


def _write(root: Path, files: dict) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _cyclic(root: Path) -> Path:
    return _write(root, {
        "pkg/__init__.py": "",
        "pkg/a.py": "from pkg import b\n\ndef one():\n    return b.two()\n",
        "pkg/b.py": "from pkg import a\n\ndef two():\n    return a.one()\n",
    })


def _snapshot(root: Path):
    out = {}
    for base, dirs, files in os.walk(root):
        for name in dirs + files:
            p = Path(base) / name
            out[str(p.relative_to(root))] = (p.lstat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "")
    return out


def _provider(root: Path) -> Path:
    spec = {"openapi": "3.0.0", "info": {"title": "Users", "version": "1"},
            "paths": {"/api/users": {"get": {"operationId": "list_users", "summary": "List users"}}}}
    return _write(root, {"openapi.json": json.dumps(spec), "server.py": "def list_users():\n    return []\n"})


def _consumer(root: Path) -> Path:
    return _write(root, {"client.py": 'import requests\n\ndef load_users():\n    return requests.get("https://users.internal/api/users").json()\n'})


# ---- AC-1: baselines ----------------------------------------------------------------------------------------

def test_baseline_reports_new_and_resolved_cycles_and_coverage(tmp_path, capsys):
    repo = _cyclic(tmp_path / "repo")
    first = sc.run_scan(str(repo))
    scan_id = first["meta"]["id"]
    assert len(first["report"]["cycles"]) == 1

    _write(repo, {"pkg/b.py": "def two():\n    return 2\n", "pkg/c.py": "from pkg import d\n\ndef cc():\n    return d.dd()\n",
                  "pkg/d.py": "from pkg import c\n\ndef dd():\n    return c.cc()\n"})
    assert main(["scan", str(repo), "--baseline", scan_id, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    diff = payload["baseline_diff"]
    assert len(diff["cycles"]["new"]) == 1 and len(diff["cycles"]["resolved"]) == 1
    assert {"pkg/c.py", "pkg/d.py"} == set(diff["cycles"]["new"][0]["files"])
    assert diff["coverage"]["files_scanned"]["delta"] == 2
    assert sd.has_changes(diff)
    assert sd.counts(diff) == {"new_cycles": 1, "resolved_cycles": 1, "hotspots_changed": sd.counts(diff)["hotspots_changed"]}


def test_baseline_text_output_and_unchanged_scan(tmp_path, capsys):
    repo = _cyclic(tmp_path / "repo")
    scan_id = sc.run_scan(str(repo))["meta"]["id"]
    assert main(["scan", str(repo), "--baseline", scan_id]) == 0
    out = capsys.readouterr().out
    assert "Changes since the baseline scan" in out and "0 new, 0 resolved, 1 unchanged" in out
    result = sc.run_scan(str(repo))
    assert not sd.has_changes(sd.diff_reports(result["report"], result["report"]))


def test_baseline_missing_scan_is_a_clear_failure_and_truncation_is_flagged(tmp_path, capsys):
    repo = _cyclic(tmp_path / "repo")
    assert main(["scan", str(repo), "--baseline", "no-such-scan"]) == 1
    assert "no scan 'no-such-scan'" in capsys.readouterr().err
    full = sc.run_scan(str(repo))["report"]
    cut = sc.run_scan(str(repo), out_dir=tmp_path / "cut", limits=sf.repo_limits({"max_files": 1}))["report"]
    assert any("stopped early" in c for c in sd.diff_reports(full, cut)["caveats"])


# ---- AC-2: fleet ----------------------------------------------------------------------------------------------

def _manifest(tmp_path: Path, extra: str = "") -> Path:
    _provider(tmp_path / "users-api")
    _consumer(tmp_path / "web")
    path = tmp_path / "fleet.yml"
    path.write_text("defaults:\n  max_files: 100\nrepos:\n  users-api:\n    target: users-api\n  web:\n    target: web\n" + extra, encoding="utf-8")
    return path


def test_fleet_keeps_relative_caller_path_in_graph_and_reports(tmp_path):
    # DEV-351 AC-1
    manifest = _manifest(tmp_path)
    rel = "client code/src/client.py"
    nested = tmp_path / "web" / rel
    nested.parent.mkdir(parents=True)
    (tmp_path / "web/client.py").rename(nested)
    out = tmp_path / "fleet output"
    summary = sf.run_fleet(manifest, out_dir=out)
    link, = summary["cross_repo"]
    assert link["from_path"] == rel
    assert rel in (out / sf.FLEET_MD).read_text(encoding="utf-8")
    store = GraphStore(Path(summary["graph_db"]))
    caller, = [n for n in store.get_all_nodes() if n["name"] == "load_users" and n["id"].startswith("repo:web:func:")]
    assert caller["path"] == rel and caller["id"] == f"repo:web:func:{rel}:load_users"


def test_fleet_finds_cross_repo_call_through_federation(tmp_path):
    summary = sf.run_fleet(_manifest(tmp_path), out_dir=tmp_path / "fleet")
    assert summary["totals"] == {"repos": 2, "ok": 2, "failed": 0, "cross_repo_links": 1}
    link = summary["cross_repo"][0]
    assert (link["from_repo"], link["from_symbol"], link["to_repo"]) == ("web", "load_users", "users-api")
    store = GraphStore(Path(summary["graph_db"]))
    cross = [e for e in store.get_all_edges() if e["metadata"].get("cross_repo")]
    assert len(cross) == 1 and cross[0]["source_id"].startswith("repo:web:") and cross[0]["target_id"].startswith("repo:users-api:")
    assert any(n["id"].startswith("repo:users-api:") for n in store.get_all_nodes())
    assert "calls" in (tmp_path / "fleet" / sf.FLEET_MD).read_text(encoding="utf-8")


def test_one_failing_repo_does_not_stop_the_fleet_and_limits_are_per_repo(tmp_path, capsys):
    manifest = _manifest(tmp_path, "  gone:\n    target: does-not-exist\n  tiny:\n    target: tiny\n    max_files: 1\n")
    _write(tmp_path / "tiny", {"a.py": "def a():\n    return 1\n", "b.py": "def b():\n    return 2\n"})
    summary = sf.run_fleet(manifest, out_dir=tmp_path / "fleet")
    by = {r["name"]: r for r in summary["repos"]}
    assert by["gone"]["status"] == "failed" and "neither an existing directory" in by["gone"]["error"]
    assert by["users-api"]["status"] == by["web"]["status"] == "ok"
    assert by["tiny"]["truncated"] and by["tiny"]["files"] == 1 and not by["web"]["truncated"]
    assert summary["totals"]["cross_repo_links"] == 1
    assert main(["scan", "fleet", str(manifest), "--out", str(tmp_path / "fleet2")]) == 0
    assert "failed" in capsys.readouterr().out


def test_fleet_with_every_repo_failing_exits_nonzero(tmp_path, capsys):
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"repos": {"x": {"target": "nowhere-at-all"}}}), encoding="utf-8")
    assert main(["scan", "fleet", str(path), "--out", str(tmp_path / "out")]) == 1


@pytest.mark.parametrize("body,message", [
    ("repos: {}\n", "non-empty 'repos'"),
    ("repos:\n  Bad Name:\n    target: x\n", "repository name"),
    ("repos:\n  a:\n    target: x\n    max_files: -3\n", "max_files must be a positive number"),
    ("repos:\n  a:\n    target: x\n    run: rm -rf /\n", "unknown keys"),
    ("repos:\n  a:\n    path: x\n", "needs a 'target'"),
    ("repos:\n  a:\n    target: x\n    file_issues: maybe\n", "file_issues must be true or false"),
])
def test_manifest_validation(tmp_path, body, message):
    path = tmp_path / "m.yml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(sc.ScanError, match=message):
        sf.load_fleet_manifest(path)


def test_fleet_never_writes_into_a_target(tmp_path):
    manifest = _manifest(tmp_path)
    before = {n: _snapshot(tmp_path / n) for n in ("users-api", "web")}
    sf.run_fleet(manifest, out_dir=tmp_path / "fleet")
    assert before == {n: _snapshot(tmp_path / n) for n in ("users-api", "web")}
    with pytest.raises(sc.ScanError, match="inside web"):
        sf.run_fleet(manifest, out_dir=tmp_path / "web" / "out")


# ---- AC-3: scheduled rescan -----------------------------------------------------------------------------------

NOW = datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc)


def _git_stub(root: Path, sha: str) -> None:
    (root / ".git").mkdir(exist_ok=True)
    (root / ".git" / "HEAD").write_text(sha + "\n", encoding="utf-8")


def test_rescan_compares_with_last_scan_and_skips_unchanged(tmp_path):
    repo = _cyclic(tmp_path / "repo")
    _git_stub(repo, "a" * 40)
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  repo:\n    target: repo\n", encoding="utf-8")
    first = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    assert first["counts"]["scanned"] == 1 and "First scan" in first["digest"]
    again = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    assert again["counts"]["unchanged"] == 1 and "no new commits" in again["digest"]

    _write(repo, {"pkg/c.py": "from pkg import d\n\ndef cc():\n    return d.dd()\n", "pkg/d.py": "from pkg import c\n\ndef dd():\n    return c.cc()\n"})
    _git_stub(repo, "b" * 40)
    third = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    assert third["counts"]["scanned"] == 1
    row = third["repos"][0]
    assert len(row["diff"]["cycles"]["new"]) == 1
    assert "1 new" in third["digest"] and (tmp_path / "fleet" / sf.DIGEST_MD).read_text(encoding="utf-8") == third["digest"]


def test_rescan_never_writes_to_targets_or_proposes_issues_unless_enabled(tmp_path):
    repo = _cyclic(tmp_path / "repo")
    _git_stub(repo, "a" * 40)
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  repo:\n    target: repo\n", encoding="utf-8")
    before = _snapshot(repo)
    sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    _write(repo, {"pkg/c.py": "from pkg import d\n\ndef cc():\n    return d.dd()\n", "pkg/d.py": "from pkg import c\n\ndef dd():\n    return c.cc()\n"})
    _git_stub(repo, "b" * 40)
    mid = _snapshot(repo)
    result = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    assert mid == _snapshot(repo) and before != mid
    plan = result["plan"]["repos"]["scan/repo"]
    assert plan["issues_to_file"] == [] and plan["writes_allowed"] is False and plan["breaker_open"] is True
    assert "none (read-only)" in result["digest"]


def test_rescan_proposes_issues_only_when_a_human_enabled_it_and_breaker_closed(tmp_path):
    repo = _cyclic(tmp_path / "repo")
    _git_stub(repo, "a" * 40)
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  repo:\n    target: repo\n    file_issues: true\n    max_open_prs: 2\n    visibility: private\n", encoding="utf-8")
    sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    _write(repo, {"pkg/c.py": "from pkg import d\n\ndef cc():\n    return d.dd()\n", "pkg/d.py": "from pkg import c\n\ndef dd():\n    return c.cc()\n"})
    _git_stub(repo, "b" * 40)
    result = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW, facts={"repo": {"open_prs": 0}})
    plan = result["plan"]["repos"]["scan/repo"]
    assert plan["writes_allowed"] and len(plan["issues_to_file"]) == 1 and "pkg/c.py" in plan["issues_to_file"][0]

    _git_stub(repo, "c" * 40)
    blocked = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW, facts={"repo": {"open_prs": 2}})
    plan = blocked["plan"]["repos"]["scan/repo"]
    assert plan["breaker_open"] and plan["issues_to_file"] == [] and "Writes to this repository: none" in blocked["digest"]


def test_rescan_circuit_breaker_pauses_a_repo_that_keeps_failing(tmp_path):
    ok = _cyclic(tmp_path / "ok")
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  ok:\n    target: ok\n  broken:\n    target: not-here\n", encoding="utf-8")
    for _ in range(sf.MAX_FAILURES):
        res = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
        assert {r["name"]: r["status"] for r in res["repos"]}["broken"] == "failed"
    res = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    statuses = {r["name"]: r["status"] for r in res["repos"]}
    assert statuses["broken"] == "paused" and statuses["ok"] in ("scanned", "unchanged")
    assert "paused after" in res["digest"] and ok.is_dir()


def test_public_repo_digest_has_counts_only(tmp_path):
    repo = _cyclic(tmp_path / "repo")
    _git_stub(repo, "a" * 40)
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  repo:\n    target: repo\n", encoding="utf-8")
    sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)
    _write(repo, {"pkg/c.py": "from pkg import d\n\ndef cc():\n    return d.dd()\n", "pkg/d.py": "from pkg import c\n\ndef dd():\n    return c.cc()\n"})
    _git_stub(repo, "b" * 40)
    digest = sf.run_rescan(manifest, out_dir=tmp_path / "fleet", now=NOW)["digest"]
    assert "1 new" in digest and "pkg/c.py" not in digest


def test_rescan_cli_and_damaged_state(tmp_path, capsys):
    _cyclic(tmp_path / "repo")
    manifest = tmp_path / "m.yml"
    manifest.write_text("repos:\n  repo:\n    target: repo\n", encoding="utf-8")
    out = tmp_path / "fleet"
    assert main(["scan", "rescan", str(manifest), "--out", str(out)]) == 0
    assert "Scan digest" in capsys.readouterr().out
    (out / sf.RESCAN_STATE).write_text("{not json", encoding="utf-8")
    assert main(["scan", "rescan", str(manifest), "--out", str(out)]) == 1
    assert "damaged" in capsys.readouterr().err


# ---- AC-4: shareable report -----------------------------------------------------------------------------------

def test_static_report_has_citations_and_no_secrets_or_markup(tmp_path, capsys):
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    repo = _cyclic(tmp_path / "repo")
    markup = "<img src=x onerror=alert(1)>.py" if os.name != "nt" else "&lt;img onerror=alert(1).py"  # no < in Windows names
    _write(repo, {markup: "def x():\n    return 1\n", f"{key}.py": "def y():\n    return 2\n",
                  ".env": f"TOKEN={key}\n"})
    result = sc.run_scan(str(repo))
    scan_id = result["meta"]["id"]
    for fmt in ("html", "md"):
        dest = tmp_path / f"share.{fmt}"
        assert main(["scan", "report", scan_id, "--format", fmt, "--out", str(dest)]) == 0
        text = dest.read_text(encoding="utf-8")
        assert key not in text and "<script" not in text
        assert "<img" not in text.replace("\\<img", "")
        assert "pkg/a.py" in text
    html = (tmp_path / "share.html").read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>") and "http://" not in html and "https://" not in html
    assert "Suggested spec backlog" in html
    with pytest.raises(ValueError, match="format"):
        sx.export_report(result["report"], "pdf")


def test_report_default_location_and_refusal_inside_target(tmp_path, capsys):
    repo = _cyclic(tmp_path / "repo")
    scan_id = sc.run_scan(str(repo))["meta"]["id"]
    assert main(["scan", "report", scan_id]) == 0
    assert (sc.scan_home() / scan_id / "share.md").is_file()
    assert main(["scan", "report", scan_id, "--out", str(repo / "share.md")]) == 1
    assert not (repo / "share.md").exists()
    assert main(["scan", "report"]) == 2


def test_report_includes_baseline_diff(tmp_path):
    repo = _cyclic(tmp_path / "repo")
    scan_id = sc.run_scan(str(repo))["meta"]["id"]
    _write(repo, {"pkg/b.py": "def two():\n    return 2\n"})
    sc.run_scan(str(repo), out_dir=tmp_path / "second")
    dest = tmp_path / "diff.html"
    assert main(["scan", "report", str(tmp_path / "second"), "--baseline", scan_id, "--format", "html", "--out", str(dest)]) == 0
    assert "Changes since the baseline" in dest.read_text(encoding="utf-8") and "1 resolved" in dest.read_text(encoding="utf-8")
