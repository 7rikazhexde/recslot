"""Give the GUI window its own taskbar identity.

The window is drawn by the Flet client (flet.exe), a child process. Without an explicit
AppUserModelID, Windows treats it as flet.exe: the taskbar groups it under Flet, and
"Pin to taskbar" pins flet.exe with the Flet icon. Setting the AppUserModelID together with
the relaunch command, name and icon on the window makes a pinned button show the recslot
icon and start ``recslot-gui``.

See "Application User Model IDs" and "System.AppUserModel.RelaunchCommand" in the Windows
documentation. Everything here is best effort: on failure the window keeps working as before.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import sys
import time
import uuid
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any

APP_ID = "recslot.gui"
DISPLAY_NAME = "recslot"
WINDOW_TITLE = "recslot"

_FMTID_APP_USER_MODEL = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"
PID_RELAUNCH_COMMAND = 2
PID_RELAUNCH_ICON = 3
PID_RELAUNCH_NAME = 4
PID_APP_ID = 5
_IID_PROPERTY_STORE = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"
_VT_LPWSTR = 31
_TH32CS_SNAPPROCESS = 0x2


@dataclass(frozen=True)
class TaskbarIdentity:
    app_id: str
    relaunch_command: str | None
    icon: str | None
    display_name: str = DISPLAY_NAME

    def properties(self) -> list[tuple[int, str]]:
        """Property ids and values, in the order they should be written."""
        values: list[tuple[int, str]] = []
        # The relaunch properties are only honoured together, so set all three or none.
        if self.relaunch_command and self.icon:
            values += [
                (PID_RELAUNCH_COMMAND, self.relaunch_command),
                (PID_RELAUNCH_NAME, self.display_name),
                (PID_RELAUNCH_ICON, self.icon),
            ]
        values.append((PID_APP_ID, self.app_id))
        return values


def relaunch_command(
    which: Callable[[str], str | None] = shutil.which, argv0: str | None = None
) -> str | None:
    """The command a pinned taskbar button should run, or None if it cannot be found."""
    argv0 = sys.argv[0] if argv0 is None else argv0
    # The app from the Windows installer is a script run by its own pythonw.exe. It comes
    # first: a recslot-gui on PATH would be another installation.
    if argv0.lower().endswith(".pyw") and Path(argv0).is_file():
        return f'"{sys.executable}" "{Path(argv0).resolve()}"'
    found = which("recslot-gui")
    if found:
        return f'"{found}"'
    if argv0.lower().endswith(".exe") and Path(argv0).is_file():
        return f'"{Path(argv0).resolve()}"'
    return None


def default_identity(icon: Path) -> TaskbarIdentity:
    return TaskbarIdentity(
        app_id=APP_ID,
        relaunch_command=relaunch_command(),
        icon=f"{icon},0" if icon.is_file() else None,
    )


# ------------------------------------------------------------------ Windows


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def parse(cls, text: str) -> _GUID:
        raw = uuid.UUID(text).bytes_le
        guid = cls()
        ctypes.memmove(ctypes.byref(guid), raw, 16)
        return guid


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("reserved1", ctypes.c_ushort),
        ("reserved2", ctypes.c_ushort),
        ("reserved3", ctypes.c_ushort),
        ("pwszVal", ctypes.c_wchar_p),
        ("padding", ctypes.c_void_p),
    ]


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


def descendant_pids(root: int) -> set[int]:
    """The ids of all processes started (directly or not) by ``root``."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if snapshot in (None, wintypes.HANDLE(-1).value):
        return set()
    parents: dict[int, int] = {}
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            parents[entry.th32ProcessID] = entry.th32ParentProcessID
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    found: set[int] = set()
    frontier = {root}
    while frontier:
        children = {pid for pid, parent in parents.items() if parent in frontier} - found
        found |= children
        frontier = children
    return found


def find_window(pids: set[int], title: str = WINDOW_TITLE) -> int | None:
    """A visible top-level window with ``title`` owned by one of ``pids``."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids:
            return True
        buffer = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buffer, 256)
        if buffer.value == title:
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def _property_store(hwnd: int) -> ctypes.c_void_p:
    shell32 = ctypes.WinDLL("shell32")
    store = ctypes.c_void_p()
    iid = _GUID.parse(_IID_PROPERTY_STORE)
    result = shell32.SHGetPropertyStoreForWindow(
        wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(store)
    )
    if result != 0 or not store:
        raise OSError(f"SHGetPropertyStoreForWindow failed (0x{result & 0xFFFFFFFF:08X})")
    return store


def _method(store: ctypes.c_void_p, index: int, *argtypes: Any) -> Callable[..., int]:
    vtable = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)
    return prototype(vtable[index])


def _key(pid: int) -> _PROPERTYKEY:
    return _PROPERTYKEY(_GUID.parse(_FMTID_APP_USER_MODEL), pid)


def apply_identity(hwnd: int, identity: TaskbarIdentity) -> None:
    """Write the identity to the window. Raises OSError on failure."""
    store = _property_store(hwnd)
    try:
        set_value = _method(store, 6, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT))
        for pid, text in identity.properties():
            value = _PROPVARIANT(vt=_VT_LPWSTR, pwszVal=text)
            key = _key(pid)
            set_value(store, ctypes.byref(key), ctypes.byref(value))
        _method(store, 7)(store)  # Commit
    finally:
        _method(store, 2)(store)  # Release


def read_app_id(hwnd: int) -> str | None:
    """Read the AppUserModelID back from a window (for checking)."""
    store = _property_store(hwnd)
    try:
        get_value = _method(store, 5, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT))
        value = _PROPVARIANT()
        key = _key(PID_APP_ID)
        get_value(store, ctypes.byref(key), ctypes.byref(value))
        text = value.pwszVal if value.vt == _VT_LPWSTR else None
        ctypes.WinDLL("ole32").PropVariantClear(ctypes.byref(value))
        return text
    finally:
        _method(store, 2)(store)


def tag_window(
    identity: TaskbarIdentity,
    *,
    root_pid: int | None = None,
    wait: float = 15.0,
    log: Callable[[str], None] = lambda message: None,
) -> bool:
    """Find the GUI window (it may take a moment to appear) and apply ``identity``."""
    if sys.platform != "win32":
        return False
    root = os.getpid() if root_pid is None else root_pid
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        hwnd = find_window(descendant_pids(root) | {root})
        if hwnd is not None:
            try:
                apply_identity(hwnd, identity)
            except OSError as exc:
                log(f"taskbar identity not set: {exc}")
                return False
            return True
        time.sleep(0.25)
    log("taskbar identity not set: the window was not found")
    return False
