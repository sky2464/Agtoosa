"""Install hints and updates use a command that works for this copy (DEV-346)."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import pytest

from agtoosa.cli import main as main_cli
from agtoosa.core import install_source
from agtoosa.parser import swift_parser
from agtoosa.parser.multimodal import optional_adapters
from agtoosa.workflow import self_update

GIT = "git+https://github.com/sky2464/Agtoosa.git"
REQUIRES = ['pypdf>=4.0; extra == "pdf"', 'tree-sitter>=0.22; extra == "grammars"',
            'tree-sitter-c-sharp>=0.21; extra == "grammars"', 'pytest>=7.0; extra == "dev"']
UV = "/Users/me/.local/share/uv/tools/agtoosa"
PIPX = "/Users/me/.local/pipx/venvs/agtoosa"


@pytest.fixture
def copy_of(monkeypatch):
    """Pretend this is a copy installed at ``prefix`` with ``packages`` beside it."""
    def pretend(prefix, packages=(), checkout=None):
        record = {"url": f"file://{checkout}", "dir_info": {"editable": True}} if checkout else {"url": GIT}

        class Dist:
            def read_text(self, name):
                return json.dumps(record)

        monkeypatch.setattr(sys, "prefix", prefix)
        monkeypatch.setattr(sys, "executable", prefix + "/bin/python")
        monkeypatch.setattr(install_source, "_requirements", lambda: REQUIRES)
        monkeypatch.setattr(install_source, "_has_package", lambda name: name in packages)
        monkeypatch.setattr(install_source, "_own_package", Dist)
    return pretend


@pytest.mark.parametrize("prefix,start", [
    (UV, "uv tool install --force "),
    ("C:\\Users\\me\\AppData\\Roaming\\uv\\tools\\agtoosa", "uv tool install --force "),
    (PIPX, "pipx install --force "),
    ("/opt/homebrew/Cellar/agtoosa/0.0.6/libexec", "uv tool install --force "),
    ("/home/me/.agtoosa/venv", "/home/me/.agtoosa/venv/bin/python -m pip install --upgrade "),
    ("/home/me/my venv", '"/home/me/my venv/bin/python" -m pip install --upgrade '),
])
def test_the_hint_matches_how_this_copy_was_installed(copy_of, prefix, start):
    # DEV-346 AC-1
    copy_of(prefix)
    assert install_source.install_hint("pdf") == f'{start}"agtoosa[pdf] @ {GIT}"'


def test_the_hint_keeps_the_extras_already_installed(copy_of):
    # DEV-346 AC-1
    copy_of(UV, ("pypdf",))
    assert "agtoosa[grammars,pdf] @" in install_source.install_hint("grammars")


def test_an_editable_checkout_is_not_replaced(copy_of):
    # DEV-346 AC-1
    copy_of("/work/.venv", checkout="/work/Agtoosa")
    assert install_source.install_hint("pdf") == f'/work/.venv/bin/python -m pip install -e "{Path("/work/Agtoosa")}[pdf]"'


def test_a_leftover_egg_info_does_not_hide_the_install_record(monkeypatch, tmp_path):
    # DEV-346 AC-1: running inside the checkout finds agtoosa.egg-info before the installed package
    leftover, installed = tmp_path / "agtoosa.egg-info", tmp_path / "site" / "agtoosa-9.dist-info"
    for folder in (leftover, installed):
        folder.mkdir(parents=True)
    (leftover / "PKG-INFO").write_text("Name: agtoosa\nVersion: 1\n", encoding="utf-8")
    (installed / "METADATA").write_text("Name: agtoosa\nVersion: 9\n", encoding="utf-8")
    (installed / "direct_url.json").write_text(
        json.dumps({"url": tmp_path.as_uri(), "dir_info": {"editable": True}}), encoding="utf-8")
    monkeypatch.setattr(sys, "path", [str(tmp_path), str(tmp_path / "site")])
    monkeypatch.setattr(sys, "prefix", "/work/.venv")
    assert install_source._own_package().version == "9"
    assert install_source.install_hint("pdf").endswith(f'-m pip install -e "{tmp_path}[pdf]"')


def test_a_downloaded_binary_is_told_to_use_an_installer(copy_of):
    # DEV-346 AC-1
    copy_of("/tmp/_MEI1")
    assert install_source.install_method(frozen=True) == "standalone"


def test_no_message_names_a_package_index(copy_of, monkeypatch, tmp_path):
    # DEV-346 AC-2
    copy_of(UV)
    monkeypatch.setattr(optional_adapters, "_importable", lambda module: False)
    monkeypatch.setattr(swift_parser.grammar_adapters, "available", lambda name: False)
    (tmp_path / "a.swift").write_text("class A {}\n", encoding="utf-8")
    messages = [optional_adapters.missing_message(spec) for spec in optional_adapters.ADAPTERS]
    messages += [row["install_hint"] for row in optional_adapters.adapter_status()]
    messages.append(swift_parser.missing_grammar_note(tmp_path))
    assert len(messages) == 9
    for message in messages:
        assert f"] @ {GIT}" in message and "pip install 'agtoosa" not in message


def test_only_complete_user_extras_count_as_installed(copy_of):
    # DEV-346 AC-3
    copy_of(UV, ("pypdf", "tree-sitter", "pytest"))
    assert install_source.installed_extras() == ("pdf",)  # one grammar is missing, and dev is not for users
    copy_of(UV, ("tree-sitter", "tree-sitter-c-sharp"))
    assert install_source.installed_extras() == ("grammars",)


def test_a_copy_without_package_details_has_no_extras(monkeypatch):
    # DEV-346 AC-3
    monkeypatch.setattr(install_source.metadata, "distributions", lambda name: [])
    assert install_source.installed_extras() == ()
    assert "agtoosa[pdf] @" in install_source.install_hint("pdf")


@pytest.mark.parametrize("prefix,tool,command", [
    (UV, "uv", ["uv", "tool", "install", "--force"]),
    (PIPX, "pipx", ["pipx", "install", "--force"]),
    ("/venv", None, ["/venv/bin/python", "-m", "pip", "install", "--upgrade"]),
])
@pytest.mark.parametrize("packages,start", [((), ""), (("pypdf",), "agtoosa[pdf] @ ")])
def test_update_keeps_the_extras(copy_of, monkeypatch, tmp_path, capsys, prefix, tool, command, packages, start):
    # DEV-346 AC-3, with the checked release wheel of DEV-337 as the source
    wheel = tmp_path / "agtoosa-9.0.0-py3-none-any.whl"
    monkeypatch.setattr(self_update, "newest_release", lambda opener: self_update.Release("9.0.0", wheel.name, "", ""))
    monkeypatch.setattr(self_update, "download", lambda *args: wheel)
    copy_of(prefix, packages)
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: calls.append(argv) or subprocess.CompletedProcess(argv, 0))
    monkeypatch.setattr("shutil.which", lambda name: name if name == tool else None)
    assert main_cli.cmd_update(argparse.Namespace(accept_breaking=True), tmp_path) == 0
    assert calls == [command + [start + wheel.resolve().as_uri()]]
    assert ("Keeping optional extras: pdf" in capsys.readouterr().out) is bool(packages)
