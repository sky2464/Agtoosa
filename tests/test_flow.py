import datetime
import json
import subprocess

import pytest

from agtoosa.cli.main import main
from agtoosa.security import approvals
from agtoosa.workflow import checkpoints as cp
from agtoosa.workflow import lean_budget as lb
from agtoosa.workflow import roles as rl
from agtoosa.workflow import ship_phase as sp
from agtoosa.workflow import start as st
from agtoosa.workflow import workspace as ws

SPEC = """# DEV-901: Sample

> **Status:** 📝 Spec

## 2. Acceptance Criteria

- **AC-1**: The command prints 3 lines.

## 3. Tasks

### Phase 1: Core

- [ ] **Task 1.1**: Build `src/a.py`
- **Checkpoint**: Run `agtoosa x` and look at the output | expect: three lines

### Phase 2: Polish

- [ ] **Task 2.1**: Tidy `src/b.py`

## 4. Work packages

- **WP-1**: A | files: src/a.py
"""


def mk(tmp_path, spec=SPEC):
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-901-sample.md").write_text(spec, encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text("print(1)\n" * 5, encoding="utf-8")
    (tmp_path / "src/b.py").write_text("x = 1\n", encoding="utf-8")
    return tmp_path


def git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


# ---- DEV-261 checkpoints ----
def test_checkpoint_blocks_ship_until_confirmed_and_names_verifier_and_commit(tmp_path):
    root = mk(tmp_path)
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "T")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    st_ = cp.status(root, "DEV-901")
    assert [(p["phase"], p["state"]) for p in st_] == [("1", "unconfirmed")] and st_[0]["expect"] == "three lines"
    assert cp.blockers(root, "DEV-901") and any("checkpoint" in i["message"] for i in sp.readiness(root, "DEV-901"))
    rec = cp.confirm(root, "DEV-901", "1", "Navid", datetime.date(2026, 1, 2))
    assert rec["verifier"] == "Navid" and len(rec["commit"]) == 40 and rec["on"] == "2026-01-02"
    assert cp.blockers(root, "DEV-901") == []
    spec = root / "docs/specs/spec-DEV-901-sample.md"
    spec.write_text(spec.read_text(encoding="utf-8").replace("- [ ] **Task 1.1**", "- [x] **Task 1.1**"), encoding="utf-8")
    assert cp.blockers(root, "DEV-901") == [], "ticking a task must not invalidate"
    spec.write_text(spec.read_text(encoding="utf-8").replace("look at the output", "look at the logs"), encoding="utf-8")
    assert cp.status(root, "DEV-901")[0]["state"] == "invalidated" and cp.blockers(root, "DEV-901")
    with pytest.raises(cp.CheckpointError):
        cp.confirm(root, "DEV-901", "2")


def test_confirmation_needs_a_person_and_specs_without_checkpoints_are_unaffected(tmp_path, monkeypatch):
    root = mk(tmp_path)
    monkeypatch.setattr(approvals, "caller_identity", lambda **k: approvals.AGENT)
    with pytest.raises(approvals.ApprovalError):
        cp.confirm(root, "DEV-901", "1")
    plain = tmp_path / "plain"
    mk(plain, "# DEV-902: Plain\n\n> **Status:** x\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: a\n")
    (plain / "docs/specs/spec-DEV-902-sample.md").write_text((plain / "docs/specs/spec-DEV-901-sample.md").read_text(encoding="utf-8"), encoding="utf-8")
    (plain / "docs/specs/spec-DEV-902-sample.md").write_text("# DEV-902: Plain\n\n> **Status:** x\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: a\n", encoding="utf-8")
    assert cp.status(plain, "DEV-902") == [] and cp.blockers(plain, "DEV-902") == []
    from agtoosa.workflow import hook_guard as hg
    assert hg.PROTECTED_MENTION.search("rm .agtoosa/checkpoints/DEV-901.json")


# ---- DEV-180 calm start and the voice ----
def test_hello_is_light_calm_and_has_at_most_two_next_steps(tmp_path):
    home = tmp_path / "home"
    root = mk(tmp_path / "proj")
    other = tmp_path / "other"
    other.mkdir()
    st.remember(home, "proj", root)
    st.remember(home, "other", other)
    res = st.hello(root, home)
    assert res["greeting"].startswith("Hi") and len(res["next_steps"]) <= 2 and "question" in res
    assert not (root / ".agtoosa" / "graph.db").exists()
    assert sum(1 for x in [res["greeting"], *res["next_steps"]] if x.rstrip().endswith("?")) <= 1
    bad = st.hello(root, home, "nope")
    assert bad["next_steps"] == [] and bad["question"].endswith("?") and bad["projects"] == ["other", "proj"]
    assert st.hello(root, home, "1")["greeting"]
    assert st.hello(root, home, "other")["greeting"].endswith("other.") or "other" in st.hello(root, home, "other")["greeting"]


# ---- DEV-181 lean budget ----
def test_first_start_and_slice_stay_within_budget(tmp_path):
    root = mk(tmp_path)
    (root / "docs/Master-Plan.md").write_text("# Charter\n" + "word " * 5000 + "\n## Rest\nmore\n", encoding="utf-8")
    fs = lb.first_start(root)
    assert fs["tokens"] <= fs["budget"] + 10 and "cut to fit" in fs["text"] and "Rest" not in fs["text"]
    sl = lb.slice_context(root, "DEV-901")
    assert "AC-1" in sl["text"] and "src/a.py" in sl["text"] and "- 1.1:" in sl["text"] and "- 2.1:" in sl["text"]
    (root / ".agtoosa").mkdir()
    (root / lb.CONFIG).write_text(json.dumps({"slice": 150}), encoding="utf-8")
    (root / "src/a.py").write_text("line\n" * 5000, encoding="utf-8")
    tight = lb.slice_context(root, "DEV-901")
    assert tight["tokens"] <= 220 and "cut to fit" in tight["text"]
    assert lb.slice_context(root, "DEV-901", ["../etc/passwd"])["left_out"] == ["../etc/passwd"]


# ---- DEV-182 roles ----
def test_roles_route_jobs_to_tiers_and_models(tmp_path):
    assert rl.route(tmp_path, "review")["role"] == "reviewer" and rl.route(tmp_path, "review")["tier"] == "deep" and rl.route(tmp_path, "review")["model"] is None
    fb = rl.route(tmp_path, "unheard-of")
    assert fb["fallback"] and fb["role"] == "builder"
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / rl.CONFIG).write_text(json.dumps({"models": {"deep": "big-model", "bogus": "x"}, "roles": {"auditor": {"tier": "deep", "jobs": ["audit"]}}}), encoding="utf-8")
    assert rl.route(tmp_path, "audit")["role"] == "auditor" and rl.route(tmp_path, "review")["model"] == "big-model"
    assert {r["role"] for r in rl.table(tmp_path)} >= {"planner", "auditor"}
    (tmp_path / rl.CONFIG).write_text(json.dumps({"roles": {"Bad Name": {}}}), encoding="utf-8")
    with pytest.raises(rl.RoleError):
        rl.load(tmp_path)
    (tmp_path / rl.CONFIG).write_text(json.dumps({"roles": {"x": {"tier": "huge"}}}), encoding="utf-8")
    with pytest.raises(rl.RoleError):
        rl.load(tmp_path)


# ---- DEV-188 workspace ----
def test_workspace_adopts_reports_and_propagates_only_with_apply(tmp_path):
    home, a, b = tmp_path / "home", tmp_path / "a", tmp_path / "b"
    for p in (a, b):
        p.mkdir()
        git(p, "init", "-q")
    from agtoosa.workflow import adapters
    adapters.install(a, ["claude-code"], journal=False)
    (a / "CLAUDE.md").write_text((a / "CLAUDE.md").read_text(encoding="utf-8").replace("agtoosa query", "agtoosa old-query", 1), encoding="utf-8")
    assert ws.adopt(home, a) == "a" and ws.adopt(home, b, "second") == "second"
    with pytest.raises(ws.WorkspaceError):
        ws.adopt(home, tmp_path / "nowhere")
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(ws.WorkspaceError, match="git"):
        ws.adopt(home, plain)
    stat = {s["project"]: s for s in ws.statuses(home)}
    assert stat["a"]["adapter_files"] == ["CLAUDE.md"] and stat["second"]["adapter_files"] == []
    before = (a / "CLAUDE.md").read_text(encoding="utf-8")
    plan = ws.propagate(home)
    assert {p["project"]: p["action"] for p in plan} == {"a": "update", "second": "skip"} and (a / "CLAUDE.md").read_text(encoding="utf-8") == before
    ws.propagate(home, apply=True)
    assert (a / "CLAUDE.md").read_text(encoding="utf-8") != before and "old-query" not in (a / "CLAUDE.md").read_text(encoding="utf-8")
    assert not (b / "CLAUDE.md").exists()


# ---- CLI ----
def test_cli(tmp_path, monkeypatch, capsys):
    root = mk(tmp_path / "p")
    git(root, "init", "-q")
    monkeypatch.chdir(root)
    home = str(tmp_path / "h")
    assert main(["checkpoint", "status", "DEV-901"]) == 1 and main(["checkpoint", "confirm", "DEV-901"]) == 3
    assert main(["checkpoint", "confirm", "DEV-901", "1", "--verifier", "Navid"]) == 0 and main(["checkpoint", "status", "DEV-901"]) == 0
    assert main(["hello", "--home", home]) == 0 and main(["budget", "first-start"]) == 0 and main(["budget", "slice", "DEV-901", "--json"]) == 0
    assert main(["roles", "list"]) == 0 and main(["roles", "route", "ship"]) == 0 and main(["roles", "route"]) == 3
    assert main(["workspace", "adopt", ".", "--home", home]) == 0 and main(["workspace", "list", "--home", home]) == 0
    assert main(["workspace", "status", "--home", home]) == 0 and main(["workspace", "propagate", "--home", home]) == 0
    capsys.readouterr()
