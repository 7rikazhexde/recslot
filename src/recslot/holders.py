"""Which programs have a file open, through the Windows Restart Manager.

The recording check uses this to tell a recording that NVIDIA App writes from a
video that another program happens to write into the same folder.
"""

import ctypes
import sys
from pathlib import Path

CCH_RM_SESSION_KEY = 32
CCH_RM_MAX_APP_NAME = 255
CCH_RM_MAX_SVC_NAME = 63
ERROR_MORE_DATA = 234
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
# RmGetList can report more programs between its two calls; try a few times.
_ATTEMPTS = 3


def file_holders(path: Path) -> list[str] | None:
    """The executable names (such as ``nvcontainer.exe``) of the programs that have
    ``path`` open, or None when that cannot be found out (not Windows, or the
    Restart Manager failed)."""
    if sys.platform != "win32":
        return None
    try:
        return _holders(path)
    except OSError:
        return None


def _holders(path: Path) -> list[str]:
    from ctypes import wintypes

    class RmUniqueProcess(ctypes.Structure):
        _fields_ = [("dwProcessId", wintypes.DWORD), ("ProcessStartTime", wintypes.FILETIME)]

    class RmProcessInfo(ctypes.Structure):
        _fields_ = [
            ("Process", RmUniqueProcess),
            ("strAppName", wintypes.WCHAR * (CCH_RM_MAX_APP_NAME + 1)),
            ("strServiceShortName", wintypes.WCHAR * (CCH_RM_MAX_SVC_NAME + 1)),
            ("ApplicationType", ctypes.c_int),
            ("AppStatus", wintypes.ULONG),
            ("TSSessionId", wintypes.DWORD),
            ("bRestartable", wintypes.BOOL),
        ]

    rstrtmgr = ctypes.WinDLL("rstrtmgr")
    session = wintypes.DWORD()
    key = ctypes.create_unicode_buffer(CCH_RM_SESSION_KEY + 1)
    if rstrtmgr.RmStartSession(ctypes.byref(session), 0, key) != 0:
        raise OSError("RmStartSession failed")
    try:
        files = (wintypes.LPCWSTR * 1)(str(path))
        if rstrtmgr.RmRegisterResources(session, 1, files, 0, None, 0, None) != 0:
            raise OSError("RmRegisterResources failed")
        size = 0
        for _ in range(_ATTEMPTS):
            needed, count, reasons = wintypes.UINT(), wintypes.UINT(size), wintypes.DWORD()
            infos = (RmProcessInfo * size)() if size else None
            code = rstrtmgr.RmGetList(
                session, ctypes.byref(needed), ctypes.byref(count), infos, ctypes.byref(reasons)
            )
            if code == 0:
                found = (infos or [])[: count.value]
                return [_image_name(info.Process.dwProcessId) for info in found]
            if code != ERROR_MORE_DATA:
                raise OSError(f"RmGetList failed ({code})")
            size = needed.value
        raise OSError("RmGetList kept growing")
    finally:
        rstrtmgr.RmEndSession(session)


def _image_name(pid: int) -> str:
    """The executable name of process ``pid``, or "pid N" if it cannot be read."""
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32")
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return f"pid {pid}"
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return Path(buffer.value).name
        return f"pid {pid}"
    finally:
        kernel32.CloseHandle(handle)
