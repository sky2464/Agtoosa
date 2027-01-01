"""DEV-325: pinned installs, the bootstrap shims, and what the package needs to run on Windows."""

import ast
import functools
import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from agtoosa.core import local_process

REPO_ROOT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
WHEEL = "agtoosa-{0}-py3-none-any.whl"
posix_only = pytest.mark.skipif(WINDOWS, reason="install.sh is for macOS and Linux")
needs_powershell = pytest.mark.skipif(PWSH is None, reason="PowerShell is not installed")


@pytest.fixture
def releases(tmp_path):
    """v9.0.1 is good, v9.0.2 has no checksum, v9.0.3 has another file's checksum."""
    base = tmp_path / "releases"
    for version, digest in (("9.0.1", None), ("9.0.2", ""), ("9.0.3", "0" * 64)):
        folder = base / f"v{version}"
        folder.mkdir(parents=True)
        data = f"wheel {version}".encode()
        (folder / WHEEL.format(version)).write_bytes(data)
        if digest != "":
            line = f"{digest or hashlib.sha256(data).hexdigest()}  {WHEEL.format(version)}\n"
            (folder / (WHEEL.format(version) + ".sha256")).write_text(line, encoding="utf-8")
    return base


def _script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + text, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def shell(tmp_path, releases):
    """Run a shell script with a stand-in curl (serves the fixture releases) and uv (logs its arguments)."""
    home, tools, calls = tmp_path / "home", tmp_path / "tools", tmp_path / "calls.txt"
    installed = _script(home / ".local" / "bin" / "agtoosa", 'echo "old copy"\n')
    _script(tools / "curl", f'''
while [ $# -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; https://*) url="$1" ;; --proto|--max-time|--max-filesize) shift ;; esac
  shift
done
case "$url" in
  */releases/latest) printf 'https://github.com/sky2464/Agtoosa/releases/tag/v9.0.1'; exit 0 ;;
  */main/install.sh) cat "{REPO_ROOT}/install.sh"; exit 0 ;;
esac
file="{releases}/${{url#https://github.com/sky2464/Agtoosa/releases/download/}}"
[ -f "$file" ] || exit 22
cp "$file" "$out"
''')
    _script(tools / "uv", f'''echo "$@" >> "{calls}"
for spec in "$@"; do :; done
printf '#!/bin/sh\\necho "installed $1 from %s"\\n' "$(cat "$spec" 2>/dev/null || echo main)" > "$HOME/.local/bin/agtoosa"
chmod +x "$HOME/.local/bin/agtoosa"
''')
    env = {"HOME": str(home), "PATH": os.pathsep.join([str(tools), str(Path(sys.executable).parent), "/usr/bin", "/bin"])}

    def run(script, *args):
        done = subprocess.run([shutil.which("bash"), str(REPO_ROOT / script), *args], cwd=tmp_path, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        done.calls = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
        done.kept = "old copy" in installed.read_text(encoding="utf-8")
        return done
    run.home = home
    return run


@posix_only
@pytest.mark.parametrize("args", [("--ref", "v9.0.1"), ("--ref=9.0.1",)])
def test_install_sh_installs_the_named_release(shell, args):  # DEV-325 AC-2
    done = shell("install.sh", *args)
    wheel = shell.home / ".agtoosa" / "releases" / WHEEL.format("9.0.1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.calls == [f"tool install --force --reinstall {wheel}"]
    assert "from wheel 9.0.1" in done.stdout


REFUSED = [("v9.9.9", "There is no release v9.9.9"), ("v9.0.2", "has no checksum"),
           ("v9.0.3", "does not match"), ("main", "is not a release"), ("v1/../../x", "is not a release"),
           ("", "is not a release")]


@posix_only
@pytest.mark.parametrize("ref,reason", REFUSED)
@pytest.mark.parametrize("script", ["install.sh", "bootstrap.sh"])
def test_shell_installers_refuse_and_change_nothing(shell, script, ref, reason):  # DEV-325 AC-2 AC-3
    done = shell(script, "--ref", ref)
    assert done.returncode != 0 and reason in done.stderr
    assert done.kept and not done.calls and not (shell.home / ".agtoosa").exists()


@posix_only
def test_install_sh_dry_run_checks_the_release_and_installs_nothing(shell):  # DEV-325 AC-2
    done = shell("install.sh", "--ref", "v9.0.1", "--dry-run")
    assert done.returncode == 0 and "Checksum matches" in done.stdout and "would install" in done.stdout
    assert done.kept and not done.calls and not (shell.home / ".agtoosa").exists()
    assert shell("install.sh", "--ref", "v9.0.3", "--dry-run").returncode != 0


@posix_only
def test_bootstrap_sh_passes_the_ref_on_and_ignores_legacy_flags(shell):  # DEV-325 AC-3
    pinned = shell("bootstrap.sh", "--ref", "v9.0.1", "--", "--ref", "v9.0.3")
    assert pinned.returncode == 0 and "from wheel 9.0.1" in pinned.stdout
    newest = shell("bootstrap.sh", "--", "--claude")
    assert newest.returncode == 0
    assert newest.calls[-1].endswith(WHEEL.format("9.0.1"))


@posix_only
def test_install_sh_installs_the_newest_release_unless_main_is_asked_for(shell):  # DEV-379 AC-6
    newest = shell("install.sh")
    assert newest.returncode == 0 and "Checksum matches" in newest.stdout
    assert newest.calls == [f"tool install --force --reinstall {shell.home / '.agtoosa' / 'releases' / WHEEL.format('9.0.1')}"]
    main = shell("install.sh", "--main")
    assert main.calls[-1] == "tool install --force git+https://github.com/sky2464/Agtoosa.git"
    both = shell("install.sh", "--main", "--ref", "v9.0.1")
    assert both.returncode != 0 and "not both" in both.stderr


@posix_only
def test_install_sh_changes_nothing_when_the_newest_release_is_unknown(shell, tmp_path):  # DEV-379 AC-6
    _script(tmp_path / "tools" / "curl", "exit 6\n")
    done = shell("install.sh")
    assert done.returncode != 0 and "Could not find the newest release" in done.stderr
    assert done.kept and not done.calls


@pytest.fixture
def powershell(tmp_path, releases):
    """Run a PowerShell script; its real downloads go to a local server and 'uv' only logs its arguments."""
    home, calls = tmp_path / "home", tmp_path / "calls.txt"
    installed = home / ".local" / "bin" / "agtoosa.cmd"
    installed.parent.mkdir(parents=True)
    installed.write_text("@echo old copy\n", encoding="utf-8")
    wrapper = "@echo installed %1 for test"
    if not WINDOWS:
        # Runnable here, so a script that wrongly starts the .cmd prints this instead of opening the user's editor.
        installed.chmod(0o755)
        wrapper = "#!/bin/sh`necho started agtoosa.cmd"
        _script(installed.with_suffix(""), 'echo "unix copy $1"\n')

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(releases)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "HOMEDRIVE": home.drive,
           "HOMEPATH": str(home)[len(home.drive):], "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}

    def run(script, args):
        command = f'''
$ErrorActionPreference = "Stop"
function Invoke-WebRequest($Uri, $OutFile, [switch]$UseBasicParsing, $TimeoutSec) {{
    $local = $Uri -replace "^https://github.com/sky2464/Agtoosa/releases/download", "http://127.0.0.1:{server.server_port}"
    Microsoft.PowerShell.Utility\\Invoke-WebRequest -Uri $local -OutFile $OutFile -UseBasicParsing
}}
function Invoke-RestMethod($Uri) {{ if ($Uri -like "*/releases/latest") {{ return @{{ tag_name = "v9.0.1" }} }}; Get-Content -Raw -Encoding UTF8 "{REPO_ROOT / 'install.ps1'}" }}
function uv {{
    Add-Content -Path "{calls}" -Value ($args -join " ")
    Set-Content -Path "{installed}" -Value "{wrapper}"
    $global:LASTEXITCODE = 0
}}
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "{REPO_ROOT / script}"))) {args}
'''
        done = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-Command", command], cwd=tmp_path, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        done.calls = calls.read_text(encoding="utf-8-sig").splitlines() if calls.exists() else []
        done.kept = "old copy" in installed.read_text(encoding="utf-8")
        done.text = re.sub(r"\x1b\[[0-9;]*m|\s*\|\s|\s+", " ", done.stdout + done.stderr)
        return done
    run.home = home
    yield run
    server.shutdown()
    server.server_close()


@needs_powershell
@pytest.mark.parametrize("script", ["install.ps1", "bootstrap.ps1"])
def test_powershell_installers_install_the_named_release(powershell, script):  # DEV-325 AC-1 AC-3
    done = powershell(script, "-Ref v9.0.1")
    wheel = powershell.home / ".agtoosa" / "releases" / WHEEL.format("9.0.1")
    assert done.returncode == 0, done.text
    assert done.calls == [f"tool install --force --reinstall {wheel}"]
    assert wheel.read_bytes() == b"wheel 9.0.1"
    if WINDOWS:
        assert "installed version for test" in done.text
    else:
        assert "unix copy version" in done.text and "started agtoosa.cmd" not in done.text


@posix_only
@needs_powershell
def test_install_ps1_onboard_never_starts_the_cmd_file(powershell):
    done = powershell("install.ps1", "-Ref v9.0.1 -Onboard")
    assert done.returncode == 0, done.text
    assert "unix copy onboard" in done.text and "started agtoosa.cmd" not in done.text


@needs_powershell
@pytest.mark.parametrize("ref,reason", REFUSED)
@pytest.mark.parametrize("script", ["install.ps1", "bootstrap.ps1"])
def test_powershell_installers_refuse_and_change_nothing(powershell, script, ref, reason):  # DEV-325 AC-1 AC-3
    done = powershell(script, f"-Ref '{ref}'")
    assert done.returncode != 0 and reason in done.text, done.text
    assert done.kept and not done.calls and not (powershell.home / ".agtoosa").exists()


@needs_powershell
def test_install_ps1_dry_run_checks_the_release_and_installs_nothing(powershell):  # DEV-325 AC-1
    done = powershell("install.ps1", "-Ref v9.0.1 -DryRun")
    assert done.returncode == 0 and "Checksum matches" in done.text and "would install" in done.text
    assert done.kept and not done.calls and not (powershell.home / ".agtoosa").exists()


@needs_powershell
def test_bootstrap_ps1_without_a_ref_ignores_legacy_parameters(powershell):  # DEV-325 AC-3
    done = powershell("bootstrap.ps1", "legacy arguments")
    assert done.returncode == 0, done.text
    assert len(done.calls) == 1 and done.calls[0].endswith(WHEEL.format("9.0.1"))


@needs_powershell
def test_install_ps1_installs_main_only_when_asked(powershell):  # DEV-379 AC-6
    done = powershell("install.ps1", "-Main")
    assert done.returncode == 0, done.text
    assert done.calls == ["tool install --force git+https://github.com/sky2464/Agtoosa.git"]
    both = powershell("install.ps1", "-Main -Ref v9.0.1")
    assert both.returncode != 0 and "not both" in both.text


def test_the_windows_job_runs_the_whole_suite():  # DEV-325 AC-4
    # DEV-351 AC-5
    text = (REPO_ROOT / ".github" / "workflows" / "pytest.yml").read_text(encoding="utf-8")
    job = text.split("\n  windows:\n", 1)[1].split("\n  grammars:\n", 1)[0]
    lines = [line.strip() for line in job.splitlines() if not line.lstrip().startswith("#")]
    assert "runs-on: windows-latest" in lines
    # DEV-400 AC-3: in shards that together hold every file (tests/test_ci_scope.py), and only a change that Windows cannot break skips them (DEV-401)
    assert 'run: python -m pytest -q -n auto --dist loadfile -rs "@tests.txt"' in lines and "shard: ${{ fromJSON(needs.scope.outputs.shards) }}" in lines
    assert [line for line in lines if line.startswith("if:")] == ["if: needs.scope.outputs.windows == 'true'"]
    assert any(re.fullmatch(r"run: \./install\.ps1 -Ref v\d+\.\d+\.\d+ -DryRun", line) for line in lines)
    assert not any(line.startswith(("- if:", "continue-on-error:", "PYTEST_ADDOPTS:")) for line in lines)
    assert "--ignore" not in job


def test_package_text_io_names_its_encoding_and_paths_use_slashes():  # DEV-325 AC-4
    """Windows defaults to cp1252 and backslashes; graph ids and records must not depend on that."""
    problems = []
    for path in sorted((REPO_ROOT / "agtoosa").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        normalised = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "replace"}
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
            name = getattr(call.func, "attr", getattr(call.func, "id", ""))
            keywords = {k.arg for k in call.keywords}
            where = f"{path.relative_to(REPO_ROOT).as_posix()}:{call.lineno} {name}"
            if name in ("run", "Popen", "check_output") and "text" in keywords and "encoding" not in keywords:
                problems.append(where)
            if name in ("read_text", "write_text") and "encoding" not in keywords and len(call.args) < 2:
                if name == "write_text" or not call.args:
                    problems.append(where)
            if name == "str" and call.args and id(call) not in normalised:
                inner = call.args[0]
                if isinstance(inner, ast.Call) and getattr(inner.func, "attr", "") == "relative_to":
                    problems.append(where + "(relative_to), use as_posix()")
    assert not problems


def test_command_lines_keep_windows_paths():  # DEV-325 AC-4
    line = r'C:\Python\python.exe -c "raise SystemExit(0)" --name=\'a b\''.replace(r"\'", "'")
    assert local_process.command_argv(line, windows=True) == [
        r"C:\Python\python.exe", "-c", "raise SystemExit(0)", "--name=a b"]
    assert local_process.command_argv(r"echo a\ b '#c' #d", windows=False) == ["echo", "a b", "#c", "#d"]
    assert local_process.command_argv(None) == []


def test_pid_check_does_not_disturb_the_process():  # DEV-325 AC-4
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert local_process.pid_running(child.pid) and local_process.pid_running(os.getpid())
        assert child.poll() is None
    finally:
        child.communicate(b"\n", timeout=30)
    assert child.returncode == 0
    assert not local_process.pid_running(child.pid) and not local_process.pid_running(0)


def test_the_installed_command_prints_emoji_to_a_cp1252_pipe(tmp_path):  # DEV-325 AC-4
    env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252", "PYTHONPATH": str(REPO_ROOT)}
    code = "import sys; sys.argv = ['agtoosa', 'version']; from agtoosa.cli.main import main; sys.exit(main())"
    done = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert "AgToosa v" in done.stdout.decode("utf-8")
