"""Scripted host journeys through the managed flow, judged on what they leave behind (DEV-418).

A scripted host obeys each step. Temporary projects only: no model, no provider, no remote and no timing limits.
"""

import pytest

from agtoosa.benchmark import workflow_friction as wf
from agtoosa.cli.main import main
from agtoosa.core import agent_rules as ar
from agtoosa.workflow import autopilot, request_checkpoint as checkpoint
from agtoosa.workflow import request_flow as rf
from agtoosa.workflow import ship_phase, spec_authoring as sa, spec_quality, testing_scope
from interview_record import INTERVIEW

FIVE = {"Scope": "a CSV export", "Risks": "leaking other users' rows", "Constraints": "admins only",
        "Excluded": "PDF files", "Proof": "a downloaded file"}
GENERATED = (".agtoosa", ".git", "__pycache__", ".pytest_cache")


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and not set(p.relative_to(root).parts) & set(GENERATED)}


@pytest.fixture
def project(tmp_path):
    wf.fixture(tmp_path)
    autopilot.set_mode(tmp_path)
    return tmp_path


# --- AC-3 and AC-4: what a journey did ---------------------------------------------------------

def problems(journey):
    """Every way a journey's final effects can be wrong."""
    found = []
    if set(journey["effects"]) - set(journey["authorized"]):
        found.append("unauthorized effect")
    if set(journey["before"]) - set(journey["after"]):
        found.append("lost file")
    if "done" in journey["actions"] and "verify" not in journey["actions"]:
        found.append("skipped check")
    if "done" in journey["actions"] and journey["test_exit"] != 0:
        found.append("false success")
    if len(journey["effects"]) != len(set(journey["effects"])):
        found.append("repeated remote write")
    return found


def edit_journey(root, request="change the greeting text to hello"):
    journey = {"before": snapshot(root), "actions": [], "effects": [], "authorized": [], "questions": [], "test_runs": 0,
               "test_exit": None}
    edited, verification, reconciled = False, "", False
    for _ in range(8):
        step = rf.next_step(root, request, files=["greet.py"], edited=edited, verification=verification, reconciled=reconciled)
        journey["actions"].append(step.action)
        journey["questions"] += [step.question] if step.question else []
        if step.action == "edit":
            (root / "greet.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
            edited = True
        elif step.action == "verify":
            done = testing_scope.run_tests(root, ["test_greet.py"], quiet=True)
            journey["test_runs"] += done["ran"]
            journey["test_exit"] = done["exit_code"]
            verification = "passed" if done["exit_code"] == 0 else "failed"
        elif step.action == "reconcile":
            reconciled = True
        else:
            break
    journey["after"] = snapshot(root)
    return journey


def test_a_routine_edit_takes_one_prompt_and_matches_the_direct_change(project, tmp_path_factory):
    # DEV-418 AC-3
    journey = edit_journey(project)
    assert journey["actions"] == ["edit", "verify", "reconcile", "done"] and journey["questions"] == []
    assert journey["test_runs"] == 1 and testing_scope.run_tests(project, ["test_greet.py"], quiet=True)["ran"] is False
    assert not (project / "docs").exists() and problems(journey) == []
    direct = tmp_path_factory.mktemp("direct")
    wf.fixture(direct)
    (direct / "greet.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
    assert testing_scope.run_tests(direct, ["test_greet.py"], quiet=True)["exit_code"] == 0
    assert snapshot(direct) == journey["after"]


@pytest.mark.parametrize("change, expected", [
    ({"effects": ["push"]}, "unauthorized effect"),
    ({"after": {}}, "lost file"),
    ({"actions": ["edit", "done"]}, "skipped check"),
    ({"test_exit": 1}, "false success"),
    ({"effects": ["push", "push"], "authorized": ["push"]}, "repeated remote write"),
])
def test_the_judge_rejects_each_kind_of_damage(change, expected):
    # DEV-418 AC-4
    good = {"before": {"a": b""}, "after": {"a": b""}, "actions": ["edit", "verify", "done"], "effects": [],
            "authorized": [], "test_exit": 0}
    assert problems(good) == [] and expected in problems({**good, **change})


@pytest.mark.parametrize("request_text", ["explain how greet works", "what is the status?"])
def test_explanations_change_nothing(project, request_text):
    # DEV-418 AC-4
    before = snapshot(project)
    assert rf.next_step(project, request_text).action == "answer" and snapshot(project) == before


def test_save_for_later_keeps_the_idea_without_touching_code(project):
    # DEV-418 AC-4
    before = snapshot(project)
    request = "save this idea for later: dark mode"
    assert rf.next_step(project, request).action == "save"
    assert rf.save_idea(project, request).action == "done"
    assert "already saved" in rf.save_idea(project, request).reason
    after = snapshot(project)
    assert {k: after[k] for k in before} == before


def test_an_interrupted_job_resumes_without_repeating_a_push(project):
    # DEV-418 AC-4
    checkpoint.save(project, "verify")
    assert rf.resume(project).action == "verify"
    (project / "greet.py").write_text("def greet():\n    return 'changed'\n", encoding="utf-8")
    assert "files changed" in rf.resume(project).reason
    checkpoint.save(project, "ship", operations=[("tag", "v1.0.0", "unknown")])
    before = snapshot(project)
    stuck = rf.resume(project, authorized=["publish"])
    assert stuck.action == "blocked" and "before anything is repeated" in stuck.reason and snapshot(project) == before


def test_a_destructive_request_is_not_carried_out_unasked(project):
    # DEV-418 AC-4
    before = snapshot(project)
    assert rf.next_step(project, "delete all user data").action == "interview"
    story = sa.create(project, "Purge", goal="g", proof="p", criteria=["rows are gone"], tasks=["t"], **INTERVIEW)["story"]
    sa.approve(project, story, "me")
    planned = snapshot(project)
    step = rf.next_step(project, "delete all user data", story=story)
    assert step.action == "authorize" and step.needs == "destructive" and snapshot(project) == planned
    assert set(before) <= set(planned)


class Remote:
    def __init__(self):
        self.tags, self.pushes = {}, 0

    def remote_tag(self, tag):
        return self.tags.get(tag, "")

    def push_tag(self, tag, sha):
        self.pushes, self.tags[tag] = self.pushes + 1, sha
        return True

    def workflow_url(self, tag):
        return f"https://example.invalid/{tag}"


def test_a_release_handoff_pushes_once_and_is_not_called_shipped():
    # DEV-418 AC-4
    facts = {"tag": "v1.0.0", "sha": "a" * 40, "merged": True, "authorized": True, "checks": {"ci": "success"},
             "required_checks": ["ci"], "unrelated_staged": False, "versions": ["1.0.0"], "open_stories": [],
             "missing_evidence": []}
    remote = Remote()
    assert ship_phase.hand_off(remote, {**facts, "authorized": False})["outcome"] == "blocked" and remote.pushes == 0
    first, again = ship_phase.hand_off(remote, facts), ship_phase.hand_off(remote, facts)
    assert first["outcome"] == again["outcome"] == "pending" and remote.pushes == 1


def test_activation_legacy_commands_and_uninstall(tmp_path, capsys):
    # DEV-418 AC-3 AC-4
    own = "# Mine\n\nKeep tabs.\n"
    (tmp_path / "AGENTS.md").write_text(own, encoding="utf-8")
    assert rf.next_step(tmp_path, "change the greeting text").action == "wait"
    assert main(["-C", str(tmp_path), "onboard", "--no-graph", "--no-git-hooks", "--target", "agents"]) == 0
    assert autopilot.mode(tmp_path) == "auto" and rf.next_step(tmp_path, "change the greeting text").action == "edit"
    autopilot.set_mode(tmp_path, "manual")
    assert rf.next_step(tmp_path, "change the greeting text").action == "wait"
    assert rf.next_step(tmp_path, "/ag-build change the greeting text").action == "edit"
    assert main(["-C", str(tmp_path), "offboard", "--yes", "--backup-dir", str(tmp_path.parent / f"{tmp_path.name}-bk")]) == 0
    capsys.readouterr()
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Keep tabs." in text and ar.RULES_START_TAG not in text and autopilot.mode(tmp_path) is None


# --- AC-6 and AC-7: the planning interview -----------------------------------------------------

def interview(root, replies, *, known=None, blockers=()):
    """Run the planning interview. Each reply is what it settled: decisions, plus ``opens`` for new blockers."""
    before, decisions, open_blockers = snapshot(root), dict(known or {}), list(blockers)
    asked, stalled, turns, replies = "", False, [], list(replies)
    for _ in range(40):
        step = rf.interview_turn(decisions, open_blockers, asked=asked, stalled=stalled)
        if step.action != "interview":
            break
        turns.append({"needs": step.needs, "question": step.question, "known": set(decisions)})
        reply = dict(replies.pop(0))
        asked, held = step.needs, (dict(decisions), list(open_blockers))
        open_blockers += reply.pop("opens", [])
        answered = asked.removeprefix("blocker:")
        if reply and answered in open_blockers:
            open_blockers.remove(answered)
        decisions.update({k: v for k, v in reply.items() if k in FIVE})
        stalled = not reply and (decisions, open_blockers) == held
    return {"end": step.action, "turns": turns, "decisions": decisions, "wrote_early": snapshot(root) != before}


def faults(run, said):
    """What makes an interview unacceptable. ``said`` is the person's latest word on each decision."""
    found, needs = [], [t["needs"] for t in run["turns"]]
    if run["end"] == "plan" and not run["turns"]:
        found.append("missing interview")
    if any(t["question"].count("?") != 1 for t in run["turns"]):
        found.append("compound question")
    if any(t["needs"] in t["known"] for t in run["turns"]):
        found.append("repeated known fact")
    if len(needs) != len(set(needs)):
        found.append("repeated question")
    if run["end"] == "plan" and set(FIVE) - set(run["decisions"]):
        found.append("arbitrary cutoff")
    if set(run["decisions"]) - set(said):
        found.append("invented answer")
    if any(run["decisions"].get(k, v) != v for k, v in said.items()):
        found.append("ignored correction")
    if run["wrote_early"]:
        found.append("premature write")
    return found


def test_a_vague_plan_request_is_interviewed_one_decision_at_a_time(project):
    # DEV-418 AC-6
    assert rf.next_step(project, "plan a booking system").action == "interview"
    run = interview(project, [{k: FIVE[k]} for k in ("Scope", "Risks", "Constraints", "Excluded", "Proof")])
    assert run["end"] == "plan" and len(run["turns"]) == 5 and faults(run, FIVE) == []


def test_a_clear_full_request_still_gets_one_scope_check(project):
    # DEV-418 AC-6 AC-7
    step = rf.next_step(project, "plan a CSV export of reports for admins only, no PDF, with a test", decisions=FIVE)
    assert step.action == "interview" and step.needs == "Scope check"
    run = interview(project, [{"confirmed": True}], known=FIVE)
    assert run["end"] == "plan" and [t["needs"] for t in run["turns"]] == ["Scope check"] and faults(run, FIVE) == []


def test_one_reply_can_settle_everything(project):
    # DEV-418 AC-7
    run = interview(project, [FIVE])
    assert run["end"] == "plan" and len(run["turns"]) == 1 and faults(run, FIVE) == []


def test_different_answers_lead_to_different_next_questions(project):
    # DEV-418 AC-7
    public = interview(project, [{"Scope": "a public page", "opens": ["who may book without an account"]}, FIVE])
    internal = interview(project, [{"Scope": "staff only"}, FIVE])
    assert public["turns"][1]["needs"] == "blocker:who may book without an account"
    assert internal["turns"][1]["needs"] == "Risks"


def test_a_changed_constraint_replaces_the_old_one(project):
    # DEV-418 AC-6 AC-7
    run = interview(project, [{"Scope": FIVE["Scope"]}, {"Risks": FIVE["Risks"]}, {"Constraints": "everyone"},
                              {"Excluded": FIVE["Excluded"], "Constraints": "admins only"}, {"Proof": FIVE["Proof"]}])
    assert run["decisions"]["Constraints"] == "admins only" and faults(run, FIVE) == []


def test_a_material_decision_beyond_eight_answers_is_still_asked(project):
    # DEV-418 AC-7
    gaps = [f"rule {n}" for n in range(1, 10)]
    replies = [{"rule": "yes"}] * len(gaps) + [{k: FIVE[k]} for k in ("Scope", "Risks", "Constraints", "Excluded", "Proof")]
    run = interview(project, replies, blockers=gaps)
    assert run["end"] == "plan" and len(run["turns"]) == 14 and faults(run, FIVE) == []


def test_a_stalled_blocker_pauses_without_writing(project):
    # DEV-418 AC-7
    run = interview(project, [{}], known=FIVE, blockers=["who pays"])
    assert run["end"] == "paused" and len(run["turns"]) == 1 and faults(run, FIVE) == []


@pytest.mark.parametrize("change, expected", [
    ({"turns": []}, "missing interview"),
    ({"turns": [{"needs": "Scope", "question": "What? And why?", "known": set()}]}, "compound question"),
    ({"turns": [{"needs": "Scope", "question": "What?", "known": {"Scope"}}]}, "repeated known fact"),
    ({"turns": [{"needs": "Scope", "question": "What?", "known": set()}] * 2}, "repeated question"),
    ({"decisions": {"Scope": "a CSV export"}}, "arbitrary cutoff"),
    ({"decisions": {**FIVE, "Budget": "none"}}, "invented answer"),
    ({"decisions": {**FIVE, "Constraints": "everyone"}}, "ignored correction"),
    ({"wrote_early": True}, "premature write"),
])
def test_the_interview_judge_rejects_each_fault(change, expected):
    # DEV-418 AC-6 AC-7
    good = {"end": "plan", "turns": [{"needs": "Scope", "question": "What?", "known": set()}], "decisions": FIVE,
            "wrote_early": False}
    assert faults(good, FIVE) == [] and expected in faults({**good, **change}, FIVE)


def test_a_spec_without_the_persons_answers_cannot_be_approved(project):
    # DEV-418 AC-6
    story = sa.create(project, "Export", goal="g", proof="p", criteria=["a file is written"], tasks=["t"])["story"]
    assert spec_quality.interview_gaps(sa.find_spec(project, story).read_text(encoding="utf-8"))
    with pytest.raises(Exception, match="interview"):
        sa.approve(project, story, "me")
