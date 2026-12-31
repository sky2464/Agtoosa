"""Direct proofs for CLI command handlers: delivery, flow, insight, intake, knowledge, ops and platform commands (DEV-272)."""

import pytest

from agtoosa.cli import (
    build_cmd, delivery_cmds, evidence_cmd, flow_cmds, graph_cmd, insight_cmds, intake_cmd, knowledge_cmds, lifecycle_cmd,
    ops_cmds, phase_cmds, plan_cmds, platform_cmds, policy_cmd, setup_cmds, spec_cmd, tooling_cmds, verify_cmd,
)
from cli_capture import capture_args, make_workspace


@pytest.fixture()
def ws(tmp_path):
    (tmp_path / "ws").mkdir()
    return make_workspace(tmp_path / "ws")



def test_cmd_build_story_0(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, build_cmd, 'cmd_build_story', ['build', 'DEV-001'], ws)
    assert build_cmd.cmd_build_story(args, root) == 0
    assert 'DEV-001 Task 1.1' in capsys.readouterr().out


def test_cmd_task_1(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, build_cmd, 'cmd_task', ['task', 'add', 'Fix flaky thing'], ws)
    assert build_cmd.cmd_task(args, root) == 0
    assert 'TASK-001' in capsys.readouterr().out


def test_cmd_handoff_story(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_handoff', ['handoff', 'DEV-001'], ws)
    assert delivery_cmds.cmd_handoff(args, root) == 3
    capsys.readouterr()


def test_cmd_handoff_session(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_handoff', ['handoff', '--session'], ws)
    assert delivery_cmds.cmd_handoff(args, root) == 0
    assert 'Session handoff written' in capsys.readouterr().out


def test_cmd_lane_4(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_lane', ['lane', 'plan', 'DEV-001'], ws)
    assert delivery_cmds.cmd_lane(args, root) == 3
    capsys.readouterr()


def test_cmd_registry_5(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_registry', ['registry', 'list'], ws)
    assert delivery_cmds.cmd_registry(args, root) == 0
    capsys.readouterr()


def test_cmd_catalog_6(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_catalog', ['catalog'], ws)
    assert delivery_cmds.cmd_catalog(args, root) == 0
    capsys.readouterr()


def test_cmd_tracker_7(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_tracker', ['tracker', 'export'], ws)
    assert delivery_cmds.cmd_tracker(args, root) == 0
    capsys.readouterr()


def test_cmd_baseline_8(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_baseline', ['baseline', 'freeze'], ws)
    assert delivery_cmds.cmd_baseline(args, root) == 0
    assert 'Baseline frozen' in capsys.readouterr().out


def test_cmd_drift_9(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_drift', ['drift', 'assess'], ws)
    assert delivery_cmds.cmd_drift(args, root) == 3
    capsys.readouterr()


def test_cmd_interchange_10(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, delivery_cmds, 'cmd_interchange', ['interchange', 'export', 'speckit', str(ws.parent / "out")], ws)
    assert delivery_cmds.cmd_interchange(args, root) == 3
    capsys.readouterr()


def test_cmd_evidence_11(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, evidence_cmd, 'cmd_evidence', ['evidence', 'status', 'DEV-001'], ws)
    assert evidence_cmd.cmd_evidence(args, root) == 0
    assert 'AC-1' in capsys.readouterr().out


def test_cmd_budget_12(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_budget', ['budget', 'first-start'], ws)
    assert flow_cmds.cmd_budget(args, root) == 0
    assert 'budget' in capsys.readouterr().out


def test_cmd_checkpoint_13(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_checkpoint', ['checkpoint', 'status', 'DEV-001'], ws)
    assert flow_cmds.cmd_checkpoint(args, root) == 0
    capsys.readouterr()


def test_cmd_hello_14(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_hello', ['hello', '--home', str(ws.parent / "home")], ws)
    assert flow_cmds.cmd_hello(args, root) == 0
    capsys.readouterr()


def test_cmd_roles_15(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_roles', ['roles', 'list'], ws)
    assert flow_cmds.cmd_roles(args, root) == 0
    assert 'builder' in capsys.readouterr().out


def test_cmd_track_16(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_track', ['track'], ws)
    assert flow_cmds.cmd_track(args, root) == 0
    capsys.readouterr()


def test_cmd_workspace_17(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, flow_cmds, 'cmd_workspace', ['workspace', 'list', '--home', str(ws.parent / "home")], ws)
    assert flow_cmds.cmd_workspace(args, root) == 0
    capsys.readouterr()


def test_cmd_evidence_freshness(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, insight_cmds, 'cmd_evidence', ['freshness', 'stale'], ws)
    assert insight_cmds.cmd_evidence(args, root) == 0
    assert 'Nothing is stale' in capsys.readouterr().out


def test_cmd_decide_19(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, insight_cmds, 'cmd_decide', ['decide'], ws)
    assert insight_cmds.cmd_decide(args, root) == 0
    capsys.readouterr()


def test_cmd_level_20(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, insight_cmds, 'cmd_level', ['level', 'show'], ws)
    assert insight_cmds.cmd_level(args, root) == 0
    assert 'Level:' in capsys.readouterr().out


def test_cmd_override_21(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, insight_cmds, 'cmd_override', ['override', 'list'], ws)
    assert insight_cmds.cmd_override(args, root) == 0
    capsys.readouterr()


def test_cmd_scaffold_22(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, insight_cmds, 'cmd_scaffold', ['scaffold', 'patterns'], ws)
    assert insight_cmds.cmd_scaffold(args, root) == 0
    capsys.readouterr()


def test_cmd_init_23(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, intake_cmd, 'cmd_init', ['init', '--no-input', '--name', 'demo'], ws)
    assert intake_cmd.cmd_init(args, root) == 0
    capsys.readouterr()


def test_cmd_goal_24(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, intake_cmd, 'cmd_goal', ['goal', 'project', '--outcome', 'ship it', '--proof', 'tests pass'], ws)
    assert intake_cmd.cmd_goal(args, root) == 0
    assert 'Goal Contract written' in capsys.readouterr().out


def test_cmd_readiness_25(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, intake_cmd, 'cmd_readiness', ['status', 'readiness'], ws)
    assert intake_cmd.cmd_readiness(args, root) == 1
    assert 'Readiness' in capsys.readouterr().out


def test_cmd_content_26(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, knowledge_cmds, 'cmd_content', ['content', '--adapters'], ws)
    assert knowledge_cmds.cmd_content(args, root) == 0
    capsys.readouterr()


def test_cmd_ledger_27(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, knowledge_cmds, 'cmd_ledger', ['ledger'], ws)
    assert knowledge_cmds.cmd_ledger(args, root) == 0
    capsys.readouterr()


def test_cmd_queue_28(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, ops_cmds, 'cmd_queue', ['queue', 'status'], ws)
    assert ops_cmds.cmd_queue(args, root) == 0
    assert 'concurrency 1' in capsys.readouterr().out


def test_cmd_live_status_29(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, ops_cmds, 'cmd_live_status', ['live-status', 'show'], ws)
    assert ops_cmds.cmd_live_status(args, root) == 0
    capsys.readouterr()


def test_cmd_maintainer_30(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, ops_cmds, 'cmd_maintainer', ['maintainer', 'validate'], ws)
    assert ops_cmds.cmd_maintainer(args, root) == 3
    capsys.readouterr()


def test_cmd_agent_memory_31(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, ops_cmds, 'cmd_agent_memory', ['agent-memory', 'lint', 'dev'], ws)
    assert ops_cmds.cmd_agent_memory(args, root) == 3
    capsys.readouterr()


def test_cmd_debug_32(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, phase_cmds, 'cmd_debug', ['debug', 'start', 'bug-1'], ws)
    assert phase_cmds.cmd_debug(args, root) == 0
    assert 'bug-1' in capsys.readouterr().out


def test_cmd_qa_33(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, phase_cmds, 'cmd_qa', ['qa', 'plan', 'DEV-001'], ws)
    assert phase_cmds.cmd_qa(args, root) == 0
    assert 'AC-1' in capsys.readouterr().out


def test_cmd_revert_34(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, phase_cmds, 'cmd_revert', ['revert', 'DEV-001'], ws)
    assert phase_cmds.cmd_revert(args, root) == 1
    assert 'nothing to revert' in capsys.readouterr().out


def test_cmd_plan_35(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, plan_cmds, 'cmd_plan', ['plan', 'check'], ws)
    assert plan_cmds.cmd_plan(args, root) == 0
    assert 'Nothing was checked' in capsys.readouterr().out  # an empty plan, DEV-379 AC-3


def test_cmd_adapters_36(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, platform_cmds, 'cmd_adapters', ['adapters', 'list'], ws)
    assert platform_cmds.cmd_adapters(args, root) == 0
    capsys.readouterr()


def test_cmd_doctor_37(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, platform_cmds, 'cmd_doctor', ['doctor'], ws)
    assert platform_cmds.cmd_doctor(args, root) == 0
    capsys.readouterr()


def test_cmd_migrate_38(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, platform_cmds, 'cmd_migrate', ['migrate', 'list'], ws)
    assert platform_cmds.cmd_migrate(args, root) == 0
    assert 'No migrations' in capsys.readouterr().out


def test_cmd_status_plan_39(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, platform_cmds, 'cmd_status_plan', ['status', 'plan'], ws)
    assert platform_cmds.cmd_status_plan(args, root) == 0
    capsys.readouterr()


def test_cmd_policy_40(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, policy_cmd, 'cmd_policy', ['policy', 'show'], ws)
    assert policy_cmd.cmd_policy(args, root) == 0
    assert 'Enforced' in capsys.readouterr().out


def test_cmd_global_41(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, setup_cmds, 'cmd_global', ['global', 'status', '--home', str(ws.parent / "home")], ws)
    assert setup_cmds.cmd_global(args, root) == 0
    capsys.readouterr()


def test_cmd_skills_42(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, setup_cmds, 'cmd_skills', ['skills', 'list'], ws)
    assert setup_cmds.cmd_skills(args, root) == 0
    capsys.readouterr()


def test_cmd_state_43(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, setup_cmds, 'cmd_state', ['state', 'status'], ws)
    assert setup_cmds.cmd_state(args, root) == 0
    assert 'State:' in capsys.readouterr().out


def test_cmd_addons_44(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_addons', ['addons', 'build'], ws)
    assert tooling_cmds.cmd_addons(args, root) == 0
    capsys.readouterr()


def test_cmd_arch_map_45(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_arch_map', ['arch-map', 'check'], ws)
    assert tooling_cmds.cmd_arch_map(args, root) == 1
    capsys.readouterr()


def test_cmd_integrity_46(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_integrity', ['integrity'], ws)
    assert tooling_cmds.cmd_integrity(args, root) == 3
    capsys.readouterr()


def test_cmd_keep_awake_47(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_keep_awake', ['keep-awake', 'true'], ws)
    assert tooling_cmds.cmd_keep_awake(args, root) == 0
    capsys.readouterr()


def test_cmd_parity_48(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_parity', ['parity'], ws)
    assert tooling_cmds.cmd_parity(args, root) == 0
    assert 'No adapter files' in capsys.readouterr().out


def test_cmd_sandbox_49(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_sandbox', ['sandbox', 'true'], ws)
    assert tooling_cmds.cmd_sandbox(args, root) == 0
    capsys.readouterr()


def test_cmd_stack_50(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_stack', ['stack'], ws)
    assert tooling_cmds.cmd_stack(args, root) == 0
    capsys.readouterr()


def test_cmd_typecheck_51(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, tooling_cmds, 'cmd_typecheck', ['typecheck'], ws)
    assert tooling_cmds.cmd_typecheck(args, root) == 0
    capsys.readouterr()


def test_cmd_verify_52(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, verify_cmd, 'cmd_verify', ['verify'], ws)
    (root / '.agtoosa').mkdir(exist_ok=True)
    (root / '.agtoosa' / 'policy.yml').write_text("version: 1\napprovals:\n  require_signature: true\n", encoding='utf-8')
    assert verify_cmd.cmd_verify(args, root) == 1
    capsys.readouterr()


def test_cmd_agent_init_53(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_agent_init', ['agent-init'], ws)
    assert lifecycle_cmd.cmd_agent_init(args, root) == 0
    capsys.readouterr()


def test_cmd_review_reflect_54(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_review_reflect', ['review', 'reflect'], ws)
    assert lifecycle_cmd.cmd_review_reflect(args, root) == 0
    capsys.readouterr()


def test_cmd_review_remember_55(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_review_remember', ['review', 'remember', 'Keep helpers small'], ws)
    assert lifecycle_cmd.cmd_review_remember(args, root) == 0
    assert 'Memory Stored' in capsys.readouterr().out
