"""Ask whether a process still runs without signalling it (DEV-325).

On Windows ``os.kill(pid, 0)`` does not test a pid: 0 is ``CTRL_C_EVENT``, so it interrupts the
whole console group, the caller included. Windows asks the kernel through ``OpenProcess`` instead.
"""

import os

_STILL_ACTIVE = 259
_QUERY_LIMITED_INFORMATION = 0x1000


def pid_alive(pid: int) -> bool:
    """True while ``pid`` names a running process (a process we may not signal counts as running)."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        return _windows_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _windows_alive(pid: int) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ctypes.get_last_error() == 5  # access denied: it exists
    try:
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True
        return code.value == _STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def split_command(command: str) -> list:
    """Split a command line into argv without a shell. On Windows backslashes stay path separators,
    so ``C:\\Python\\python.exe -c "..."`` keeps its path (DEV-325)."""
    import shlex

    if os.name != "nt":
        return shlex.split(command or "")
    lexer = shlex.shlex(command or "", posix=True, punctuation_chars=False)
    lexer.whitespace_split = True
    lexer.escape = ""  # no escape character: a backslash is part of the path
    return list(lexer)
