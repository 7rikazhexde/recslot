"""Which program started which."""

import ctypes
import os
import subprocess
import sys
from ctypes import wintypes

_TH32CS_SNAPPROCESS = 0x2
_GA_ROOTOWNER = 3
# Starts everything a user opens, but its own windows are folders, not a terminal.
_WINDOWS_SHELL = "explorer.exe"


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


def process_table() -> dict[int, tuple[int, str]]:
    """The parent and the name of each running process, by its id; empty if it is not known."""
    return _windows_table() if sys.platform == "win32" else _posix_table()


def _posix_table() -> dict[int, tuple[int, str]]:
    command = ["/bin/ps", "-axo", "pid=,ppid=,comm="]
    try:
        listed = subprocess.run(command, capture_output=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    found = {}
    for line in listed.decode("utf-8", "replace").splitlines():
        pid, parent, *name = line.split(None, 2)
        found[int(pid)] = (int(parent), name[0] if name else "")
    return found


def _windows_table() -> dict[int, tuple[int, str]]:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    for name in ("Process32FirstW", "Process32NextW"):
        getattr(kernel32, name).argtypes = (wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if snapshot in (None, wintypes.HANDLE(-1).value):
        return {}
    found: dict[int, tuple[int, str]] = {}
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            found[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile)
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return found


def launchers() -> frozenset[int]:
    """The programs that started recslot, and recslot: the shell, the terminal and so on."""
    found = ancestors(process_table(), os.getpid())
    if sys.platform == "win32":
        found.add(_terminal_pid())
    return frozenset(found - {0})


def ancestors(table: dict[int, tuple[int, str]], pid: int) -> set[int]:
    """``pid`` and what started it, up to the first process or the desktop of Windows."""
    found: set[int] = set()
    while pid > 1 and pid not in found:
        parent, name = table.get(pid, (0, ""))
        if name.lower() == _WINDOWS_SHELL:
            break
        found.add(pid)
        pid = parent
    return found


def _terminal_pid() -> int:
    """Whose window shows the console. Windows Terminal need not have started the shell."""
    if sys.platform != "win32":
        return 0
    kernel32, user32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    kernel32.GetConsoleWindow.restype = wintypes.HWND
    user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetAncestor.restype = wintypes.HWND
    console = kernel32.GetConsoleWindow()
    if not console:
        return 0
    pid = wintypes.DWORD()
    window = user32.GetAncestor(console, _GA_ROOTOWNER) or console
    user32.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
    return pid.value
