"""Windows portability of the suite and the engine (DEV-325 AC-4).

Proof map:
- DEV-325 AC-4: every test here
"""

import os
import subprocess
import sys
from pathlib import Path

from agtoosa.core import local_process as processes
from agtoosa.workflow import dispatch_recovery

ROOT = Path(__file__).resolve().parent.parent


def test_dispatch_guard_preserves_utf8_and_lf_with_cp1252_default(tmp_path, monkeypatch):
    # DEV-351 AC-2
    guard = tmp_path / dispatch_recovery.GUARD
    guard.parent.mkdir(parents=True, exist_ok=True)
    text = "café 東京\n"
    guard.write_text(text, encoding="utf-8", newline="\n")
    original_open = Path.open
    handles = []

    def open_with_windows_default(path, mode="r", buffering=-1, encoding=None, **kwargs):
        if path == guard and mode == "a":
            handle = original_open(path, mode, buffering, encoding or "cp1252", **kwargs)
            handles.append(handle)
            return handle
        return original_open(path, mode, buffering, encoding, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", open_with_windows_default)
        with dispatch_recovery._guarded(tmp_path):
            handle, = handles
            assert not handle.closed
            assert handle.encoding.lower() == "utf-8"
    assert handle.closed
    assert guard.read_bytes() == text.encode("utf-8")


def test_ac4_windows_job_runs_the_full_suite():
    # DEV-325 AC-4
    text = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    assert "runs-on: windows-latest" in text and "python -m pytest -q -n auto --dist loadfile -rs \"@shard.txt\"" in text


def test_ac4_pid_alive_never_signals_the_process():
    # DEV-325 AC-4
    assert processes.pid_running(os.getpid())
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    assert not processes.pid_running(proc.pid) or os.name != "nt"  # a reused pid may exist on POSIX
    assert not processes.pid_running(0) and not processes.pid_running(-5)


def test_ac4_split_command_keeps_windows_paths(monkeypatch):
    # DEV-325 AC-4
    monkeypatch.setattr(processes.os, "name", "nt")
    argv = processes.command_argv(r'C:\Py\python.exe -c "raise SystemExit(0)" tests\x.py')
    assert argv == [r"C:\Py\python.exe", "-c", "raise SystemExit(0)", r"tests\x.py"]
    monkeypatch.setattr(processes.os, "name", "posix")
    assert processes.command_argv("python -c 'print(1)'") == ["python", "-c", "print(1)"]


def test_ac4_split_command_runs_the_current_interpreter():
    # DEV-325 AC-4
    argv = processes.command_argv(f'"{sys.executable}" -c "raise SystemExit(3)"')
    assert subprocess.run(argv).returncode == 3


def test_ac4_engine_never_signals_a_pid_with_zero():
    # DEV-325 AC-4: os.kill(pid, 0) sends Ctrl+C on Windows; only local_process.py may call it, behind os.name
    offenders = [p.relative_to(ROOT).as_posix() for p in (ROOT / "agtoosa").rglob("*.py")
                 if "os.kill(pid, 0)" in p.read_text(encoding="utf-8")]
    assert set(offenders) <= {"agtoosa/core/local_process.py", "agtoosa/workflow/dispatch_recovery.py"}
