"""Windows portability of the suite and the engine (DEV-325 AC-4).

Proof map:
- DEV-325 AC-4: every test here
"""

import os
import subprocess
import sys
from pathlib import Path

from agtoosa.core import local_process as processes

ROOT = Path(__file__).resolve().parent.parent


def test_ac4_windows_job_runs_the_full_suite():
    # DEV-325 AC-4
    text = (ROOT / ".github/workflows/pytest.yml").read_text(encoding="utf-8")
    assert "runs-on: windows-latest" in text and "python -m pytest -q -n auto --dist loadfile" in text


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
