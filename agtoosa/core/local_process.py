"""Process helpers that behave the same on Windows, macOS and Linux (DEV-325)."""

import os
import shlex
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


def _windows_pid_running(pid: int) -> bool:
    """Ask for the exit code. On Windows ``os.kill(pid, 0)`` sends Ctrl+C instead of testing the pid."""
    import ctypes
    from ctypes import wintypes

    query_limited_information, still_active, access_denied = 0x1000, 259, 5
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel32.OpenProcess(query_limited_information, False, pid)
    if not handle:
        return ctypes.get_last_error() == access_denied  # type: ignore[attr-defined]
    try:
        code = wintypes.DWORD()
        return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == still_active
    finally:
        kernel32.CloseHandle(handle)
