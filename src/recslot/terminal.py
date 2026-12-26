"""What the terminal that recslot writes to understands."""

import os
import sys
from typing import TextIO


def positions_work(stream: TextIO | None = None) -> bool:
    """Whether ``stream`` (stdout) is a terminal that knows control sequences, so that text can be
    put at a place on the screen, not only one after the other.
    """
    out = stream or sys.stdout
    try:
        if not out.isatty() or os.environ.get("TERM") == "dumb":
            return False
        return sys.platform != "win32" or _allow_sequences(out.fileno())
    except (AttributeError, ValueError, OSError):
        return False


def _allow_sequences(fd: int) -> bool:
    """The older console of Windows understands them only when asked to."""
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    handle, mode = msvcrt.get_osfhandle(fd), wintypes.DWORD()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(kernel32.SetConsoleMode(handle, mode.value | 0x4))
