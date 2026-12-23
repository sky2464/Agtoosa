"""Agentic project manager (DEV-280): reconcile from events, digest, gated actions, limits."""

import datetime
import json

import pytest

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.security import approvals
from agtoosa.workflow import maintainer as mt
from agtoosa.workflow import planning as pl
from agtoosa.workflow import project_manager as pm

TODAY = datetime.date(2026, 12, 23)  # a Wednesday


def mk(**stories):
    plan = pl.empty()
    plan["stories"] = {k: dict({"title": "t " + k, "status": "ready", "depends_on": []}, **v) for k, v in stories.items()}
    return plan


def pr(number, title, state="open", created="2026-12-21", merged=None, draft=False):
    return {"number": number, "title": title, "branch": "", "state": state, "draft": draft, "created": created, "merged": merged, "updated": merged or created}


def by(changes, sid, field):
    return [c for c in changes if c["story"] == sid and c["field"] == field]


# DEV-280 AC-1
def test_open_pr_starts_story_and_merged_pr_finishes_it_with_actual_and_source():
    plan = mk(**{"DEV-001": {}, "DEV-002": {}})
    events = {"prs": [pr(7, "feat(DEV-001): thing"), pr(8, "feat(DEV-002): other", "merged", "2026-12-21", "2026-12-23T10:00:00Z")]}
    res = pm.reconcile(plan, events)
    assert by(res["changes"], "DEV-001", "status")[0]["new"] == "in_progress"
    assert by(res["changes"], "DEV-001", "start")[0]["new"] == "2026-12-21"
    done = by(res["changes"], "DEV-002", "status")[0]
    assert done["new"] == "done" and "PR #8 merged" in done["source"]
    assert by(res["changes"], "DEV-002", "actual")[0]["new"] == 3.0
    assert all(c["source"] for c in res["changes"])


# DEV-280 AC-1
def test_reconcile_is_idempotent_and_never_reopens_done_work():
    plan = mk(**{"DEV-001": {}, "DEV-002": {"status": "done"}})
    events = {"prs": [pr(7, "DEV-001 x"), pr(9, "DEV-002 follow-up")], "commits": [{"sha": "abc12345", "date": "2026-12-22", "message": "fix: DEV-002 typo"}]}
    first = pm.reconcile(plan, events)
    assert not by(first["changes"], "DEV-002", "status")
    assert pm.reconcile(first["plan"], events)["changes"] == []


# DEV-280 AC-1
def test_commit_subject_only_counts_and_unknown_stories_are_reported_not_added():
    plan = mk(**{"DEV-001": {}})
    events = {"commits": [{"sha": "aaa", "date": "2026-12-22", "message": "docs: note\n\nDepends on DEV-001"},
                          {"sha": "bbb", "date": "2026-12-22", "message": "feat(DEV-999): ghost"}]}
    res = pm.reconcile(plan, events)
    assert res["changes"] == [] and res["unknown_stories"] == ["DEV-999"] and "DEV-999" not in res["plan"]["stories"]


# DEV-280 AC-1
def test_ci_failure_blocks_and_success_unblocks_only_its_own_block():
    plan = mk(**{"DEV-001": {"status": "in_progress"}, "DEV-002": {"status": "blocked"}})
    red = {"prs": [pr(7, "DEV-001 x")], "ci": [{"name": "pytest", "state": "failure", "prs": [7], "date": "2026-12-22"}]}
    res = pm.reconcile(plan, red)
    assert by(res["changes"], "DEV-001", "status")[0]["new"] == "blocked"
    green = {"prs": [pr(7, "DEV-001 x")], "ci": [{"name": "pytest", "state": "success", "prs": [7], "date": "2026-12-23"}]}
    back = pm.reconcile(res["plan"], green)
    assert by(back["changes"], "DEV-001", "status")[0]["new"] == "in_progress"
    manual = pm.reconcile(plan, {"prs": [pr(8, "DEV-002 y")], "ci": [{"name": "pytest", "state": "success", "prs": [8], "date": "2026-12-23"}]})
    assert not by(manual["changes"], "DEV-002", "status") or by(manual["changes"], "DEV-002", "status")[0]["new"] != "in_progress"


# DEV-280 AC-1
def test_estimate_suggested_from_similar_finished_stories_when_work_starts():
    plan = mk(**{"DEV-001": {"status": "done", "title": "parser fast", "actual": 2.0}, "DEV-002": {"status": "done", "title": "parser slow", "actual": 4.0},
                 "DEV-003": {"title": "parser rewrite"}})
    res = pm.reconcile(plan, {"prs": [pr(3, "DEV-003 go")]})
    est = by(res["changes"], "DEV-003", "estimate")[0]
    assert est["new"] == 3.0 and "DEV-001" in est["source"]


# DEV-280 AC-1
def test_normalize_github_maps_pulls_and_runs():
    ev_ = pm.normalize_github([{"number": 5, "title": "DEV-001", "state": "closed", "merged_at": "2026-12-22T00:00:00Z", "head": {"ref": "b"}}],
                              [{"name": "pytest", "conclusion": "failure", "pull_requests": [{"number": 5}], "updated_at": "2026-12-22T00:00:00Z"}])
    assert ev_["prs"][0]["state"] == "merged" and ev_["ci"][0]["state"] == "failure" and ev_["ci"][0]["prs"] == [5]


# DEV-280 AC-2
def test_digest_finds_blocked_stale_over_estimate_and_slip():
    plan = mk(**{"DEV-001": {"status": "blocked"},
                 "DEV-002": {"status": "in_progress", "start": "2026-12-01"},
                 "DEV-003": {"status": "in_progress", "start": "2026-12-14", "estimate": 2},
                 "DEV-004": {"status": "in_progress", "depends_on": ["DEV-005"], "start": "2026-12-22"},
                 "DEV-005": {"status": "ready", "estimate": 1},
                 "DEV-006": {"status": "ready", "estimate": 5, "due": "2026-12-24"}})
    rep = pm.digest(plan, TODAY, {"DEV-003": datetime.date(2026, 12, 22)})
    assert [b["story"] for b in rep["blocked"]] == ["DEV-001"]
    assert [s["story"] for s in rep["stale"]] == ["DEV-002"]
    assert [o["story"] for o in rep["over_estimate"]] == ["DEV-003"]
    assert {d["story"] for d in rep["dependency_slip"]} == {"DEV-004", "DEV-006"}
    text = pm.digest_markdown(rep)
    assert "## Blocked (1)" in text and "DEV-006" in text
    assert pm.propose_next(plan)["story"] == "DEV-005"


# DEV-280 AC-3
def test_gated_actions_become_decision_cards_and_are_never_run(tmp_path):
    plan = mk(**{"DEV-001": {}})
    for action in pm.GATED_ACTIONS:
        res = pm.run_action(tmp_path, plan, action, "DEV-001")
        assert res["status"] == "needs_decision" and res["options"] == ["Approve", "Decline"]
    assert len(pm.pending_cards(tmp_path)) == len(pm.GATED_ACTIONS)
    done = pm.run_action(tmp_path, plan, "merge", "DEV-001", approved_by_human=True)
    assert done["status"] == "approved" and "scheduler" in done["note"]
    assert len(pm.pending_cards(tmp_path)) == len(pm.GATED_ACTIONS) - 1


# DEV-280 AC-3
def test_drafts_are_written_to_files_and_unknown_actions_are_refused(tmp_path):
    plan = mk(**{"DEV-001": {"title": "Parser"}})
    for action in ("draft_spec", "draft_issue", "draft_pr_description", "propose_next"):
        res = pm.run_action(tmp_path, plan, action, "DEV-001")
        assert res["status"] == "drafted" and (tmp_path / res["file"]).is_file()
    assert "DEV-001: Parser" in (tmp_path / pm.PM_DIR / "drafts" / "DEV-001-draft_issue.md").read_text(encoding="utf-8")
    with pytest.raises(pm.ProjectManagerError):
        pm.run_action(tmp_path, plan, "deploy", "DEV-001")
    with pytest.raises(pm.ProjectManagerError):
        pm.run_action(tmp_path, plan, "draft_issue", "DEV-404")


# DEV-280 AC-4
def test_reconcile_logs_to_evidence_ledger_and_undo_restores_the_plan(tmp_path):
    plan = mk(**{"DEV-001": {}})
    pl.save(tmp_path, plan)
    res = pm.run_reconcile(tmp_path, plan, {"prs": [pr(7, "DEV-001 x")]}, write=True)
    assert res["written"] and pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "in_progress"
    lines = [json.loads(x) for x in ev.ledger_path(tmp_path, "DEV-001").read_text(encoding="utf-8").splitlines()]
    assert {e["field"] for e in lines} >= {"status", "start"} and all(e["kind"] == "project_manager" and e["source"] for e in lines)
    pl.save(tmp_path, dict(pl.load(tmp_path), stories=dict(pl.load(tmp_path)["stories"], **{"DEV-001": dict(pl.load(tmp_path)["stories"]["DEV-001"], start="2026-12-22")})))
    out = pm.undo_run(tmp_path)
    after = pl.load(tmp_path)["stories"]["DEV-001"]
    assert after["status"] == "ready" and after["start"] == "2026-12-22" and out["skipped"]
    with pytest.raises(pm.ProjectManagerError):
        pm.undo_run(tmp_path)


# DEV-280 AC-4
def test_usage_limit_breaker_and_change_cap_stop_all_writes(tmp_path):
    plan = mk(**{"DEV-001": {}})
    pl.save(tmp_path, plan)
    events = {"prs": [pr(7, "DEV-001 x")]}
    for kw in ({"paused": True}, {"breaker_open": True}, {"max_changes": 1}):
        res = pm.run_reconcile(tmp_path, plan, events, write=True, **kw)
        assert res["refused"] and not res["written"]
        assert pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "ready"
    stopped = pm.run_action(tmp_path, plan, "draft_issue", "DEV-001", paused=True)
    assert stopped["status"] == "refused" and not (tmp_path / pm.PM_DIR / "drafts").exists()


# DEV-280 AC-2, AC-4
def test_cli_reconcile_dry_run_apply_digest_and_agent_cannot_approve(tmp_path, capsys, monkeypatch):
    pl.save(tmp_path, mk(**{"DEV-001": {}}))
    events = tmp_path / "events.json"
    events.write_text(json.dumps({"prs": [pr(7, "DEV-001 x")]}), encoding="utf-8")
    assert main(["-C", str(tmp_path), "plan", "reconcile", "--events", str(events)]) == 0
    assert "Dry run" in capsys.readouterr().out and pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "ready"
    assert main(["-C", str(tmp_path), "plan", "reconcile", "--events", str(events), "--apply"]) == 0
    assert pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "in_progress"
    assert main(["-C", str(tmp_path), "plan", "report", "--digest", "--events", str(events)]) == 0
    assert "Project digest (daily)" in capsys.readouterr().out
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.AGENT)
    assert main(["-C", str(tmp_path), "plan", "act", "tag", "DEV-001", "--approve"]) == 0
    out = capsys.readouterr().out
    assert "needs_decision" in out and "not approved" in out
    assert main(["-C", str(tmp_path), "plan", "reconcile", "--undo"]) == 0
    assert pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "ready"


# DEV-280 AC-2
def test_maintainer_routine_reports_the_digest_and_respects_an_open_breaker(tmp_path, capsys):
    (tmp_path / "docs" / "maintainer").mkdir(parents=True)
    (tmp_path / "docs" / "maintainer" / "manifest.yml").write_text(
        "repos:\n  acme/app:\n    profile: app\n    visibility: private\n    max_open_prs: 1\n", encoding="utf-8")
    pl.save(tmp_path, mk(**{"DEV-001": {}}))
    facts, events = tmp_path / "facts.json", tmp_path / "events.json"
    facts.write_text(json.dumps({"acme/app": {"head_sha": "abcdef12", "open_prs": 5}}), encoding="utf-8")
    events.write_text(json.dumps({"prs": [pr(7, "DEV-001 x")]}), encoding="utf-8")
    argv = ["-C", str(tmp_path), "maintainer", "plan", "--facts", str(facts), "--events", str(events), "--apply-plan"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "Project digest" in out and pl.load(tmp_path)["stories"]["DEV-001"]["status"] == "ready"
    assert mt.load_manifest(tmp_path)
