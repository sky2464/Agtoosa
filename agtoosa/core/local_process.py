"""Process helpers that behave the same on Windows, macOS and Linux (DEV-325)."""

import os
import shlex
import time
from pathlib import Path
from typing import List, Optional


def command_argv(command: Optional[str], windows: Optional[bool] = None) -> List[str]:
    """Split a command line into arguments. On Windows a backslash is part of a path, not an escape."""
    windows = os.name == "nt" if windows is None else windows
    lexer = shlex.shlex(command or "", posix=True, punctuation_chars=False)
    lexer.whitespace_split = True
    lexer.commenters = ""
    if windows:
        lexer.escape = ""
    return list(lexer)


def replace_when_free(source: Path, target: Path, windows: Optional[bool] = None, wait_seconds: float = 2.0) -> None:
    """``os.replace``, tried again for a moment on Windows, which refuses while another writer or reader has the target."""
    windows = os.name == "nt" if windows is None else windows
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if not windows or time.monotonic() >= deadline:
                raise
        time.sleep(0.01)


def pid_running(pid: int) -> bool:
    """Whether a process with this pid runs; a process we may not signal counts as running."""
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_pid_running(pid)
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return True


def windows_start_time(pid: int) -> Optional[int]:
    """When a Windows process started, as a system file time; None when it cannot be read."""
    import ctypes
    from ctypes import wintypes

    kernel32, handle = _open_process(pid)
    if not handle:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]  # created, exited, kernel, user
        if not kernel32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
            return None
        return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
    finally:
        kernel32.CloseHandle(handle)


def _open_process(pid: int):
    import ctypes
    from ctypes import wintypes

    query_limited_information = 0x1000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    filetime = ctypes.POINTER(wintypes.FILETIME)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.GetProcessTimes.argtypes = (wintypes.HANDLE, filetime, filetime, filetime, filetime)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    return kernel32, kernel32.OpenProcess(query_limited_information, False, pid)


def _windows_pid_running(pid: int) -> bool:
    """Ask for the exit code. On Windows ``os.kill(pid, 0)`` sends Ctrl+C instead of testing the pid."""
    import ctypes
    from ctypes import wintypes

    still_active, access_denied = 259, 5
    kernel32, handle = _open_process(pid)
    if not handle:
        return ctypes.get_last_error() == access_denied  # type: ignore[attr-defined]
    try:
        code = wintypes.DWORD()
        return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == still_active
    finally:
        kernel32.CloseHandle(handle)
