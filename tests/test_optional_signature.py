"""A signed spec approval is optional unless the policy asks for one (DEV-311)."""

import json
import shutil
import sys

import pytest

from agtoosa.security import approvals
from agtoosa.security import policy as pol
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import ship_phase as sp
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import verify as vf
from agtoosa.workflow import workflow_skills as ws
from agtoosa.workflow.studio_data import StudioActionError, StudioData

from interview_record import ANSWERS
from tests.test_orchestration import SPEC, DispatchCase, git, write_unit

REQUIRE = "version: 1\napprovals:\n  require_signature: true\n"
REFUSE_AGENT = "version: 1\napprovals:\n  refuse_agent: true\n"


def set_policy(root, text):
    path = root / pol.POLICY_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def story(tmp_path, monkeypatch):
    """A repository with a Build-ready story and no approval record."""
    monkeypatch.setattr(approvals, "_key_path", lambda: tmp_path / "key")
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.invalid")
    (root / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    name = sa.create(root, "Add export", goal="g", proof="p", criteria=["a"], tasks=["t"], interview=ANSWERS)["story"]
    path = sa.find_spec(root, name)
    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Planned", "**Status:** Build-ready"), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "start")
    return root, name, path


def build(root, name):
    (root / "new.py").write_text("VALUE = 1\n", encoding="utf-8")
    git(root, "add", "new.py")
    return bl.complete_task(root, name, f"{sys.executable} -c pass")


def approval_items(root, name):
    return [i for i in sp.readiness(root, name) if "approv" in i["message"]]


def drift_levels(root):
    return [f.level for f in vf.gate_drift(root)]


def forge(root, name, path):
    record = approvals.create(root, name, "spec", path, "Test")
    record["approver"] = "Someone else"
    approvals.record_path(root, name, "spec").write_text(json.dumps(record), encoding="utf-8")


@pytest.mark.parametrize("policy", ["", pol.default_text()])
def test_an_unsigned_spec_builds_and_ships_by_default(story, policy):
    # DEV-311 AC-1
    root, name, _ = story
    if policy:
        set_policy(root, policy)
    build(root, name)
    assert [i["severity"] for i in approval_items(root, name)] == ["warning"]
    assert "no signed approval" in approval_items(root, name)[0]["message"]
    assert drift_levels(root) == []


@pytest.mark.parametrize("policy", [REQUIRE, REFUSE_AGENT])
def test_the_policy_can_require_a_signature(story, policy):
    # DEV-311 AC-2
    root, name, path = story
    set_policy(root, policy)
    with pytest.raises(bl.BuildError, match="no_approval"):
        build(root, name)
    assert [i["severity"] for i in approval_items(root, name)] == ["critical"]
    assert drift_levels(root) == ["error"]
    approvals.create(root, name, "spec", path, "Test")
    assert approval_items(root, name) == [] and drift_levels(root) == []
    path.write_text(path.read_text(encoding="utf-8").replace("- **AC-1**: a", "- **AC-1**: a and b"), encoding="utf-8")
    with pytest.raises(bl.BuildError, match="content_changed"):
        build(root, name)
    assert drift_levels(root) == ["error"]


def test_a_spec_changed_after_approval_is_shown_but_does_not_stop_work(story):
    # DEV-311 AC-1
    root, name, path = story
    approvals.create(root, name, "spec", path, "Test")
    path.write_text(path.read_text(encoding="utf-8").replace("- **AC-1**: a", "- **AC-1**: a and b"), encoding="utf-8")
    assert drift_levels(root) == ["info"]
    assert "changed after it was approved" in approval_items(root, name)[0]["message"]
    build(root, name)


def test_a_forged_or_damaged_record_always_stops_work(story):
    # DEV-311 AC-3
    root, name, path = story
    forge(root, name, path)
    with pytest.raises(bl.BuildError, match="bad_signature"):
        build(root, name)
    assert [i["severity"] for i in approval_items(root, name)] == ["critical"]
    assert drift_levels(root) == ["error"]
    approvals.record_path(root, name, "spec").write_text("{", encoding="utf-8")
    assert approvals.spec_signature(root, name, path).check.reason == "bad_record"
    assert approvals.spec_signature(root, name, path).problem


def test_a_record_copied_from_another_story_stops_work(story):
    # DEV-311 AC-3
    root, name, path = story
    approvals.create(root, "DEV-777", "spec", path, "Test")
    shutil.copy(approvals.record_path(root, "DEV-777", "spec"), approvals.record_path(root, name, "spec"))
    signature = approvals.spec_signature(root, name, path)
    assert signature.check.reason == "wrong_binding" and signature.problem


def test_an_unreadable_policy_requires_a_signature(story):
    # DEV-311 AC-4
    root, name, path = story
    set_policy(root, "version: 99\n")
    assert pol.signature_required(root) and approvals.spec_signature(root, name, path).problem


def test_a_worktree_follows_its_main_checkout(story, tmp_path):
    # DEV-311 AC-4
    root, name, _ = story
    lane = tmp_path / "lane"
    git(root, "worktree", "add", "-q", "-b", "lane", str(lane))
    assert pol.signature_required(lane) is False
    set_policy(root, REQUIRE)
    assert not (lane / pol.POLICY_FILE).exists() and pol.signature_required(lane) is True


def test_only_a_checked_spec_is_ready_and_an_agent_says_it_approved_it(tmp_path, monkeypatch):
    # DEV-311 AC-6
    monkeypatch.setattr(approvals, "_key_path", lambda: tmp_path / "key")
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.AGENT)
    vague = sa.create(tmp_path, "Vague", goal="", proof="", criteria=[], tasks=[])["story"]
    with pytest.raises(sa.SpecError, match="approval refused"):
        sa.approve(tmp_path, vague, "Test")
    with pytest.raises(bl.BuildError, match="build-ready|no open tasks"):
        bl.complete_task(tmp_path, vague, "true")
    good = sa.create(tmp_path, "Good", goal="g", proof="p", criteria=["a"], tasks=["t"], interview=ANSWERS)["story"]
    with pytest.raises(bl.BuildError, match="not build-ready"):
        bl.complete_task(tmp_path, good, "true")
    sa.approve(tmp_path, good, "Test")
    text = sa.find_spec(tmp_path, good).read_text(encoding="utf-8")
    assert "**Status:** Build-ready" in text and "recorded by an agent" in text


def test_studio_starts_a_ready_unsigned_story_only(story):
    # DEV-311 AC-7
    root, name, path = story
    spawned = []

    class Running:
        def poll(self):
            return None

    def spawn(argv, **kwargs):
        spawned.append(argv)
        return Running()

    def studio():
        return StudioData(root, None, spawn=spawn)

    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Build-ready", "**Status:** Planned"), encoding="utf-8")
    with pytest.raises(StudioActionError, match="not build-ready"):
        studio().start_run(name)
    path.write_text(path.read_text(encoding="utf-8").replace("**Status:** Planned", "**Status:** Build-ready"), encoding="utf-8")
    entry = next(s for s in studio().specs(private=True)["stories"] if s["story"] == name)
    assert entry["approval"]["ready"] and not entry["approval"]["required"] and not entry["approval"]["approved"]
    assert [r["story"] for r in studio().agents()["runnable"]] == [name]
    set_policy(root, REQUIRE)
    with pytest.raises(StudioActionError, match="no_approval"):
        studio().start_run(name)
    assert spawned == []
    (root / pol.POLICY_FILE).unlink()
    assert studio().start_run(name)["started"] and len(spawned) == 1


def test_plan_commands_do_not_wait_for_the_person():
    # DEV-311 AC-8
    bodies = {w.name: w.body for w in ws.WORKFLOWS}
    for name in ("ag", "ag-plan"):
        assert "Do not wait for a signature" in bodies[name]
        assert "ask them to approve" not in bodies[name] and "After they agree" not in bodies[name]
    assert "the policy requires a signed approval" in bodies["ag-plan"]


class DispatchWithoutSignatureTests(DispatchCase):
    def setUp(self):
        super().setUp()
        approvals.revoke(self.root, "DEV-900", "spec")

    def test_dispatch_and_next_auto_run_and_say_so(self):
        # DEV-311 AC-1
        lines = []
        adapter = dp.aa.FakeAdapter(write_unit)
        settings = dp.Settings(test_command=f"{sys.executable} check.py")
        result = dp.auto(self.root, "DEV-900", adapter=adapter, settings=settings, emit=lines.append,
                         gate=lambda tree, timeout: (True, "ok"))
        self.assertEqual(len(adapter.requests), 2)
        self.assertIn("no signed approval", lines[0])
        self.assertFalse([i for i in result["readiness"] if i["severity"] == "critical" and "approv" in i["message"]])

    def test_a_forged_record_stops_dispatch(self):
        # DEV-311 AC-3
        forge(self.root, "DEV-900", self.root / SPEC)
        with self.assertRaisesRegex(dp.DispatchError, "bad_signature"):
            self.dispatch(write_unit)
        self.assertEqual(self.adapter.requests, [])

    def test_a_story_branch_with_another_spec_is_refused(self):
        # DEV-311 AC-5
        git(self.root, "checkout", "-q", "-b", "agtoosa/story/DEV-900")
        spec = self.root / SPEC
        spec.write_text(spec.read_text(encoding="utf-8").replace("files exist", "nothing exists"), encoding="utf-8")
        git(self.root, "commit", "-qam", "weaken")
        git(self.root, "checkout", "-q", "main")
        with self.assertRaisesRegex(dp.DispatchError, "differs from the one here"):
            self.dispatch(write_unit)
