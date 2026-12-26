"""Opens the folder of a file in Explorer with the file selected.

The links in the output start this file by its path with a Python that knows no packages, so it
imports nothing but the standard library.

``explorer /select,`` is not used: in a folder that Explorer had never opened, it selected nothing.
"""

import contextlib
import ctypes
import os
import sys

_APARTMENT = 0x2
_ANY_PROCESS = 0xFFFFFFFF


def select_in_explorer(path: str) -> bool:
    """Whether Explorer was told to select ``path``. False if it does not exist."""
    if sys.platform != "win32":
        return False
    from ctypes import wintypes

    ole32, shell32 = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32")
    user32 = ctypes.WinDLL("user32")
    pointer, result = ctypes.c_void_p, ctypes.c_long
    ole32.CoInitializeEx.argtypes = (pointer, wintypes.DWORD)
    ole32.CoInitializeEx.restype = result
    ole32.CoTaskMemFree.argtypes = (pointer,)
    ole32.CoTaskMemFree.restype = None
    shell32.SHParseDisplayName.argtypes = (
        wintypes.LPCWSTR,
        pointer,
        ctypes.POINTER(pointer),
        wintypes.ULONG,
        pointer,
    )
    shell32.SHParseDisplayName.restype = result
    shell32.SHOpenFolderAndSelectItems.argtypes = (pointer, wintypes.UINT, pointer, wintypes.DWORD)
    shell32.SHOpenFolderAndSelectItems.restype = result
    user32.AllowSetForegroundWindow.argtypes = (wintypes.DWORD,)

    started = ole32.CoInitializeEx(None, _APARTMENT) >= 0
    try:
        # Explorer runs already and may not come to the front by itself. Windows does not always
        # let this process pass on the right to do so; then the folder can open behind.
        user32.AllowSetForegroundWindow(_ANY_PROCESS)
        item = pointer()
        if shell32.SHParseDisplayName(path, None, ctypes.byref(item), 0, None) < 0:
            return False
        try:
            return shell32.SHOpenFolderAndSelectItems(item, 0, None, 0) >= 0
        finally:
            ole32.CoTaskMemFree(item)
    finally:
        if started:
            ole32.CoUninitialize()


def main() -> None:
    path = sys.argv[1]
    if sys.platform == "win32" and not select_in_explorer(path):
        folder = os.path.dirname(path)  # the video is gone
        if os.path.isdir(folder):
            with contextlib.suppress(OSError):
                os.startfile(folder)


if __name__ == "__main__":
    main()
