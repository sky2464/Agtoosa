"""Direct proofs for the graph, context, CI and synthesis command handlers (DEV-272)."""

import pytest

from agtoosa.cli import graph_cmd, guard_cmd, knowledge_cmds, lifecycle_cmd, phase_cmds, refactor_cmd, spec_cmd, synthesize_cmd
from cli_capture import capture_args, make_workspace


@pytest.fixture()
def ws(tmp_path):
    (tmp_path / "ws").mkdir()
    return make_workspace(tmp_path / "ws", build_graph=True)



def test_cmd_graph_build_0(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_build', ['graph', 'build'], ws)
    assert graph_cmd.cmd_graph_build(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_status_1(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_status', ['graph', 'status'], ws)
    assert graph_cmd.cmd_graph_status(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_query_2(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_query', ['graph', 'query', 'alpha'], ws)
    assert graph_cmd.cmd_graph_query(args, root) == 0
    assert 'alpha' in capsys.readouterr().out


def test_cmd_graph_explain_3(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_explain', ['graph', 'explain', 'alpha'], ws)
    assert graph_cmd.cmd_graph_explain(args, root) == 0
    assert 'FUNCTION: alpha' in capsys.readouterr().out


def test_cmd_graph_path_4(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_path', ['graph', 'path', 'alpha', 'beta'], ws)
    assert graph_cmd.cmd_graph_path(args, root) == 0
    assert 'Directed Path' in capsys.readouterr().out


def test_cmd_graph_symbols_5(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_symbols', ['graph', 'symbols', 'a.py'], ws)
    assert graph_cmd.cmd_graph_symbols(args, root) == 0
    assert 'Symbols in' in capsys.readouterr().out


def test_cmd_graph_export_6(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_export', ['graph', 'export', '-o', str(ws.parent / "export.json"), '-f', 'json'], ws)
    assert graph_cmd.cmd_graph_export(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_view_7(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_view', ['graph', 'view', '-o', str(ws.parent / "view.html")], ws)
    assert graph_cmd.cmd_graph_view(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_report_8(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_report', ['graph', 'report', '-f', 'json'], ws)
    assert graph_cmd.cmd_graph_report(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_hooks_9(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_hooks', ['graph', 'hooks', 'status'], ws)
    assert graph_cmd.cmd_graph_hooks(args, root) == 0
    assert 'Git Hooks Status' in capsys.readouterr().out


def test_cmd_graph_embeddings_build_10(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_embeddings_build', ['graph', 'embeddings', 'build'], ws)
    assert graph_cmd.cmd_graph_embeddings_build(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_embeddings_status_11(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_embeddings_status', ['graph', 'embeddings', 'status'], ws)
    assert graph_cmd.cmd_graph_embeddings_status(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_federate_12(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_federate', ['graph', 'federate', 'list'], ws)
    assert graph_cmd.cmd_graph_federate(args, root) == 0
    assert 'No federated repositories' in capsys.readouterr().out


def test_cmd_graph_routes_13(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_routes', ['graph', 'routes'], ws)
    assert graph_cmd.cmd_graph_routes(args, root) == 0
    assert 'HTTP API Routes' in capsys.readouterr().out


def test_cmd_graph_di_14(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_di', ['graph', 'di', 'alpha'], ws)
    assert graph_cmd.cmd_graph_di(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_events_15(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_events', ['graph', 'events'], ws)
    assert graph_cmd.cmd_graph_events(args, root) == 0
    assert 'Event' in capsys.readouterr().out


def test_cmd_graph_spectral_16(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_spectral', ['graph', 'spectral'], ws)
    assert graph_cmd.cmd_graph_spectral(args, root) == 0
    capsys.readouterr()


def test_cmd_graph_curvature_17(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_graph_curvature', ['graph', 'curvature'], ws)
    assert graph_cmd.cmd_graph_curvature(args, root) == 0
    capsys.readouterr()


def test_cmd_wiki_build_18(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_wiki_build', ['wiki', 'build', '-d', str(ws.parent / "wiki")], ws)
    assert graph_cmd.cmd_wiki_build(args, root) == 0
    capsys.readouterr()


def test_cmd_wiki_metrics_19(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_wiki_metrics', ['wiki', 'metrics'], ws)
    assert graph_cmd.cmd_wiki_metrics(args, root) == 0
    assert 'Martin' in capsys.readouterr().out


def test_cmd_audit_20(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_audit', ['audit', '-o', str(ws.parent / "audit.md")], ws)
    assert graph_cmd.cmd_audit(args, root) == 0
    capsys.readouterr()


def test_cmd_budgeted_query_21(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_budgeted_query', ['query', 'alpha', '-b', '500'], ws)
    assert graph_cmd.cmd_budgeted_query(args, root) == 0
    assert 'Token-Budgeted' in capsys.readouterr().out


def test_cmd_skill_install_22(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_skill_install', ['skill', 'install', '-t', 'agents', '-p', str(ws.parent / "skills")], ws)
    assert graph_cmd.cmd_skill_install(args, root) == 0
    capsys.readouterr()


def test_cmd_skill_list_23(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_skill_list', ['skill', 'list'], ws)
    assert graph_cmd.cmd_skill_list(args, root) == 0
    assert 'workflow skills' in capsys.readouterr().out


def test_cmd_extract_semantic_24(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, graph_cmd, 'cmd_extract_semantic', ['extract', 'semantic', '-d', str(ws.parent / "docs_none")], ws)
    assert graph_cmd.cmd_extract_semantic(args, root) == 1
    assert 'not found' in capsys.readouterr().out


def test_cmd_investigate_25(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, knowledge_cmds, 'cmd_investigate', ['investigate', 'what', 'is', 'alpha'], ws)
    assert knowledge_cmds.cmd_investigate(args, root) == 1
    capsys.readouterr()


def test_cmd_context_compile_26(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_context_compile', ['context', 'compile', 'alpha'], ws)
    assert lifecycle_cmd.cmd_context_compile(args, root) == 0
    assert 'Symbol Context Pack' in capsys.readouterr().out


def test_cmd_context_explain_27(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_context_explain', ['context', 'explain', 'alpha'], ws)
    assert lifecycle_cmd.cmd_context_explain(args, root) == 0
    assert 'Context explain' in capsys.readouterr().out


def test_cmd_context_eval_28(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_context_eval', ['context', 'eval'], ws)
    assert lifecycle_cmd.cmd_context_eval(args, root) == 1
    capsys.readouterr()


def test_cmd_ci_check_29(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_ci_check', ['ci', 'check'], ws)
    assert lifecycle_cmd.cmd_ci_check(args, root) == 0
    capsys.readouterr()


def test_cmd_ci_pr_bot_30(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_ci_pr_bot', ['ci', 'pr-bot', '--base', 'HEAD'], ws)
    assert lifecycle_cmd.cmd_ci_pr_bot(args, root) == 0
    capsys.readouterr()


def test_cmd_ci_review_31(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, lifecycle_cmd, 'cmd_ci_review', ['ci', 'review', '--base-ref', 'HEAD'], ws)
    assert lifecycle_cmd.cmd_ci_review(args, root) == 0
    assert 'Quality Gate' in capsys.readouterr().out


def test_cmd_guard_32(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, guard_cmd, 'cmd_guard', ['guard', '--status'], ws)
    assert guard_cmd.cmd_guard(args, root) == 0
    capsys.readouterr()


def test_cmd_synthesize_33(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, synthesize_cmd, 'cmd_synthesize', ['synthesize', 'microservice', '-s', 'orders', '-t', 'python', '-f', 'openapi', '-o', str(ws.parent / "synth")], ws)
    assert synthesize_cmd.cmd_synthesize(args, root) == 0
    capsys.readouterr()


def test_cmd_refactor_backups_34(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, refactor_cmd, 'cmd_refactor_backups', ['refactor', 'backups'], ws)
    assert refactor_cmd.cmd_refactor_backups(args, root) == 0
    assert 'No refactoring backup' in capsys.readouterr().out


def test_cmd_ship_readiness_35(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, phase_cmds, 'cmd_ship_readiness', ['ship', '--readiness', 'DEV-001'], ws)
    assert phase_cmds.cmd_ship_readiness(args, root) == 1
    assert 'not ready' in capsys.readouterr().out


def test_cmd_spec_authoring_36(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, spec_cmd, 'cmd_spec_authoring', ['spec', 'new', 'Add a feature'], ws)
    assert spec_cmd.cmd_spec_authoring(args, root) == 0
    assert 'DEV-002' in capsys.readouterr().out
