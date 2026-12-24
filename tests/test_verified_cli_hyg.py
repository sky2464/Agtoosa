"""Direct proofs for the hygiene command handlers (DEV-272)."""

import subprocess

import pytest

from agtoosa.cli import hygiene_cmds
from cli_capture import capture_args, make_workspace


@pytest.fixture()
def ws(tmp_path):
    return make_workspace(tmp_path)



def test_cmd_sbom_0(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_sbom', ['sbom'], ws)
    assert hygiene_cmds.cmd_sbom(args, root) == 0
    capsys.readouterr()


def test_cmd_redact_1(monkeypatch, ws, capsys):
    monkeypatch.chdir(ws)
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_redact', ['redact', 'a.py'], ws)
    assert hygiene_cmds.cmd_redact(args, root) == 0
    capsys.readouterr()


def test_cmd_test_scope_2(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_test_scope', ['test', 'scope'], ws)
    assert hygiene_cmds.cmd_test_scope(args, root) == 0
    capsys.readouterr()


def test_cmd_maintenance_3(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_maintenance', ['maintenance', 'off'], ws)
    assert hygiene_cmds.cmd_maintenance(args, root) == 0
    capsys.readouterr()


def test_cmd_undo_4(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_undo', ['undo'], ws)
    assert hygiene_cmds.cmd_undo(args, root) == 1
    capsys.readouterr()


def test_cmd_deps_5(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_deps', ['deps', '--offline'], ws)
    assert hygiene_cmds.cmd_deps(args, root) == 0
    capsys.readouterr()


def test_cmd_structure_6(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_structure', ['structure', 'check'], ws)
    assert hygiene_cmds.cmd_structure(args, root) == 3
    capsys.readouterr()


def test_cmd_structure_init(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_structure', ['structure', 'init'], ws)
    assert hygiene_cmds.cmd_structure(args, root) == 0
    capsys.readouterr()


def test_cmd_compliance_8(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_compliance', ['compliance'], ws)
    (root / '.agtoosa').mkdir(exist_ok=True)
    (root / '.agtoosa' / 'policy.yml').write_text("version: 1\napprovals:\n  require_signature: true\n", encoding='utf-8')
    assert hygiene_cmds.cmd_compliance(args, root) == 1
    capsys.readouterr()


def test_cmd_constitution_9(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_constitution', ['constitution', 'check'], ws)
    assert hygiene_cmds.cmd_constitution(args, root) == 3
    capsys.readouterr()


def test_cmd_constitution_init(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_constitution', ['constitution', 'init'], ws)
    assert hygiene_cmds.cmd_constitution(args, root) == 0
    capsys.readouterr()


def test_cmd_skill_route_11(monkeypatch, ws, capsys):
    args, root = capture_args(monkeypatch, hygiene_cmds, 'cmd_skill_route', ['skill', 'route', 'find where alpha lives'], ws)
    assert hygiene_cmds.cmd_skill_route(args, root) == 0
    capsys.readouterr()
