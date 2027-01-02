"""Other AgToosa copies are named, with a removal command, and left in place (DEV-300)."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import agtoosa
from agtoosa.workflow import other_copies
from agtoosa.cli.main import main

REPO_ROOT = Path(__file__).resolve().parent.parent
posix_only = pytest.mark.skipif(os.name == "nt", reason="uses shell scripts as fake commands")


def _fake_command(folder: Path, version: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    command = folder / "agtoosa"
    command.write_text(f"#!/bin/sh\necho 'agtoosa {version}'\n", encoding="utf-8")
    command.chmod(0o755)
    return command


def _find(home: Path, *folders: Path, **kwargs):
    env = {"PATH": os.pathsep.join(str(f) for f in folders)}
    kwargs.setdefault("argv0", "")
    return other_copies.find_other_copies(env=env, home=home, prefix="/usr", base_prefix="/usr",
                                          windows=False, **kwargs)


@posix_only
def test_names_each_other_copy_with_version_and_removal(tmp_path):  # DEV-300 AC-1
    brew = _fake_command(tmp_path / "Cellar" / "agtoosa" / "1.0.0" / "bin", "1.0.0")
    linked = tmp_path / "brewbin"
    linked.mkdir()
    (linked / "agtoosa").symlink_to(brew)
    uv = _fake_command(tmp_path / "uv" / "tools" / "agtoosa" / "bin", "0.0.2")
    mine = _fake_command(tmp_path / "current", "0.0.4")

    copies = _find(tmp_path, linked, uv.parent, mine.parent, argv0=str(mine))

    assert [(c["path"], c["version"], c["remove"], c["first_on_path"]) for c in copies] == [
        (str(linked / "agtoosa"), "1.0.0", "brew uninstall agtoosa", True),
        (str(uv), "0.0.2", "uv tool uninstall agtoosa", False),
    ]
    assert brew.exists() and uv.exists()


@posix_only
def test_running_copy_and_relative_path_entries_are_left_out(tmp_path, monkeypatch):
    mine = _fake_command(tmp_path / "current", "0.0.4")
    alias = tmp_path / "bin"
    alias.mkdir()
    (alias / "agtoosa").symlink_to(mine)
    _fake_command(tmp_path / "relative", "9.9.9")
    monkeypatch.chdir(tmp_path)

    assert _find(tmp_path, alias, mine.parent, Path("relative"), argv0=str(mine)) == []


@posix_only
def test_copy_that_cannot_report_a_version_is_still_named(tmp_path):
    command = _fake_command(tmp_path / "old", "x")
    command.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")

    [copy] = _find(tmp_path, command.parent)

    assert copy["version"] == "unknown"
    assert copy["remove"] == f'rm "{command}"'


@posix_only
def test_broken_pipx_install_is_reported_once_and_kept(tmp_path):  # DEV-300 AC-1
    venv = tmp_path / ".local" / "pipx" / "venvs" / "agtoosa"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").symlink_to(tmp_path / "gone" / "python3")
    (venv / "lib" / "python3.11" / "site-packages" / "agtoosa-0.0.1.dist-info").mkdir(parents=True)
    script = venv / "bin" / "agtoosa"
    script.write_text(f"#!{venv}/bin/python\n", encoding="utf-8")
    script.chmod(0o755)
    shims = tmp_path / "shims"
    shims.mkdir()
    (shims / "agtoosa").symlink_to(script)

    [copy] = _find(tmp_path, shims)

    assert (copy["path"], copy["version"], copy["broken"]) == (str(venv), "0.0.1", True)
    assert copy["remove"] == f'rm -rf "{venv}"'
    assert "broken" in "\n".join(other_copies.format_copy_warnings([copy]))
    assert script.exists()


def test_windows_wrapper_of_the_running_venv_is_not_another_copy(tmp_path):  # DEV-300 AC-2
    env_dir = tmp_path / "venv"
    env_dir.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "agtoosa.cmd").write_text(f'@"{env_dir.resolve()}\\Scripts\\agtoosa.exe" %*', encoding="utf-8")
    old = tmp_path / "old"
    old.mkdir()
    (old / "agtoosa.exe").write_bytes(b"MZ")

    copies = other_copies.find_other_copies(
        env={"PATH": os.pathsep.join([str(bin_dir), str(old)])}, home=tmp_path, argv0="",
        prefix=str(env_dir), base_prefix=sys.base_prefix, windows=True)

    assert [c["path"] for c in copies] == [str(old / "agtoosa.exe")]
    assert copies[0]["remove"].startswith("Remove-Item ")


@posix_only
def test_version_output_names_other_copies(tmp_path, monkeypatch, capsys):  # DEV-300 AC-1
    other = _fake_command(tmp_path / "old", "1.0.0")
    monkeypatch.setenv("PATH", str(other.parent))
    monkeypatch.setenv("HOME", str(tmp_path))

    main(["-C", str(tmp_path), "version"])
    text = capsys.readouterr().out
    main(["-C", str(tmp_path), "version", "--json"])
    data = json.loads(capsys.readouterr().out)

    assert str(other) in text and "1.0.0" in text and "Remove it with:" in text
    assert data["other_copies"][0]["path"] == str(other)


@posix_only
def test_install_sh_warns_about_an_older_copy_and_keeps_it(tmp_path):  # DEV-300 AC-1
    home = tmp_path / "home"
    tools = tmp_path / "tools"
    tools.mkdir()
    # A stand-in "uv" that installs a console script running this checkout; nothing is downloaded.
    shim = tmp_path / "shim.py"
    shim.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(REPO_ROOT)!r})\n"
                    "from agtoosa.cli.main import main\nsys.exit(main())\n", encoding="utf-8")
    fake_uv = tools / "uv"
    fake_uv.write_text(f'#!/bin/sh\ncp "{shim}" "$HOME/.local/bin/agtoosa"\n'
                       'chmod +x "$HOME/.local/bin/agtoosa"\n', encoding="utf-8")
    fake_uv.chmod(0o755)
    old = _fake_command(tmp_path / "oldbin", "1.0.0")
    env = {"HOME": str(home), "PATH": os.pathsep.join([str(old.parent), str(tools), "/usr/bin", "/bin",
                                                       str(Path(sys.executable).parent)])}
    home.mkdir()

    done = subprocess.run([shutil.which("bash"), str(REPO_ROOT / "install.sh")], cwd=tmp_path, env=env,
                          capture_output=True, text=True, timeout=120)

    assert done.returncode == 0, done.stdout + done.stderr
    assert str(old) in done.stdout and "version 1.0.0" in done.stdout
    assert str(home / ".local" / "bin" / "agtoosa") + "  version" not in done.stdout
    assert old.exists()


def test_install_ps1_runs_the_installed_version_command():  # DEV-300 AC-2
    script = (REPO_ROOT / "install.ps1").read_text(encoding="utf-8")
    assert "& $installed version" in script


def test_formula_names_a_released_version_with_real_checksums():  # DEV-300 AC-3
    formula = (REPO_ROOT / "Formula" / "agtoosa.rb").read_text(encoding="utf-8")
    version = re.search(r'version "([\d.]+)"', formula).group(1)
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    def parts(value):
        return tuple(int(piece) for piece in value.split("."))

    assert f"## [{version}]" in changelog or f"## {version}" in changelog
    assert parts(version) <= parts(agtoosa.__version__)
    assert "version_scheme 1" in formula
    checksums = re.findall(r'sha256 "([^"]*)"', formula)
    assert len(checksums) == 2 and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in checksums)
    assert len(set(checksums)) == 2


def test_only_the_release_script_publishes_to_the_public_tap():  # DEV-300 AC-4, DEV-406 AC-3
    files = [*(REPO_ROOT / ".github" / "workflows").glob("*.yml"), *(REPO_ROOT / "scripts").glob("*.py"),
             REPO_ROOT / "install.sh", REPO_ROOT / "install.ps1"]
    assert files
    # The owner approved the release step that runs this script; nothing automatic may do it.
    script = "update_homebrew_tap"
    assert not [f.name for f in files if f.stem != script
                and any(name in f.read_text(encoding="utf-8") for name in ("homebrew-agtoosa", script))]
