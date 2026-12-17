"""Whether Windows would refuse key input to the foreground window.

Windows (User Interface Privilege Isolation) does not deliver simulated input
to a window of a process with a higher integrity level, such as a program
running as administrator while recslot does not. ``SendInput`` then fails, and
a hotkey cut off in the middle may leave a modifier held down, so the sender
asks first.
"""

import ctypes
import sys
from collections.abc import Callable

from recslot.holders import PROCESS_QUERY_LIMITED_INFORMATION, image_name

TOKEN_QUERY = 0x0008
TOKEN_INTEGRITY_LEVEL = 25  # TOKEN_INFORMATION_CLASS.TokenIntegrityLevel


def make_foreground_blocker() -> Callable[[], str | None]:
    """A check that returns the executable name of the foreground window's
    program when it runs at a higher integrity level than recslot, else None.

    It also returns None when that cannot be found out (not Windows, no
    foreground window, or a process recslot may not inspect): the send is then
    tried, and a refusal still surfaces as an error from ``SendInput``.
    """
    if sys.platform != "win32":
        return lambda: None
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    own = _integrity_level(kernel32.GetCurrentProcess())

    def blocker() -> str | None:
        if own is None:
            return None
        window = user32.GetForegroundWindow()
        if not window:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        if not pid.value:
            return None
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not handle:
            return None
        try:
            level = _integrity_level(handle)
        finally:
            kernel32.CloseHandle(handle)
        if level is None or level <= own:
            return None
        return image_name(pid.value)

    return blocker


def _integrity_level(process: int) -> int | None:
    """The mandatory integrity level RID of ``process`` (0x2000 medium,
    0x3000 high), or None if it cannot be read."""
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32.OpenProcessToken.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    )
    advapi32.GetTokenInformation.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    )
    advapi32.GetSidSubAuthorityCount.argtypes = (ctypes.c_void_p,)
    advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    advapi32.GetSidSubAuthority.argtypes = (ctypes.c_void_p, wintypes.DWORD)
    advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(process, TOKEN_QUERY, ctypes.byref(token)):
        return None
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(token, TOKEN_INTEGRITY_LEVEL, None, 0, ctypes.byref(size))
        if not size.value:
            return None
        buffer = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(
            token, TOKEN_INTEGRITY_LEVEL, buffer, size, ctypes.byref(size)
        ):
            return None
        # TOKEN_MANDATORY_LABEL starts with SID_AND_ATTRIBUTES, whose first member is the SID.
        sid = ctypes.c_void_p.from_buffer(buffer).value
        count = advapi32.GetSidSubAuthorityCount(sid)[0]
        if not count:
            return None
        return int(advapi32.GetSidSubAuthority(sid, count - 1)[0])
    finally:
        kernel32.CloseHandle(token)
