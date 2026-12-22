"""The windows and displays that can be recorded with ffmpeg."""

import ctypes
import sys
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import PureWindowsPath

_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x80
_DWMWA_CLOAKED = 14
_PROCESS_QUERY = 0x1000
_MONITOR_PRIMARY = 1
_PER_MONITOR_AWARE = -4
# Store apps are shown in a window of this program; the app itself is a child window.
_STORE_APP_FRAME = "applicationframehost.exe"


@dataclass(frozen=True)
class Window:
    handle: int
    title: str
    program: str  # the name of the exe, such as "vlc.exe"
    pid: int  # whose sound it is
    width: int = 0
    height: int = 0
    minimized: bool = False


@dataclass(frozen=True)
class Display:
    number: int  # from 1
    width: int
    height: int
    primary: bool = False
    handle: int = 0


Windows = Callable[[], list[Window]]
Displays = Callable[[], list[Display]]


@dataclass(frozen=True)
class WindowTarget:
    """The window to record, as chosen when the reservation was made.

    The handle finds it again while it stays open. A window that was closed and opened again
    has a new handle: then the program and the title tell.
    """

    title: str
    program: str = ""
    handle: int = 0

    def find(self, windows: Sequence[Window]) -> Window | None:
        """The window now, or None. ``windows`` is in front-to-back order."""
        for window in windows:
            if self.handle and window.handle == self.handle and self._same_program(window):
                return window
        named = [window for window in windows if self._same_program(window)]
        wanted = self.title.lower()
        for window in named:
            if window.title.lower() == wanted:
                return window
        if self.handle:
            return None  # chosen from the list: part of a title is not enough
        return next((window for window in named if wanted in window.title.lower()), None)

    def _same_program(self, window: Window) -> bool:
        return not self.program or window.program.lower() == self.program.lower()


def list_windows() -> list[Window]:
    """The windows a user sees in the taskbar, front to back, minimized ones included."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi")
    for name in ("IsWindowVisible", "IsIconic", "GetWindowTextLengthW"):
        getattr(user32, name).argtypes = (wintypes.HWND,)
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    dwmapi.DwmGetWindowAttribute.argtypes = (
        wintypes.HWND,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    found: list[Window] = []

    def look(handle: int, _: int) -> bool:
        if not user32.IsWindowVisible(handle):
            return True
        length = user32.GetWindowTextLengthW(handle)
        if not length or user32.GetWindowLongW(handle, _GWL_EXSTYLE) & _WS_EX_TOOLWINDOW:
            return True
        cloaked = wintypes.DWORD()  # hidden by Windows, such as a suspended Store app
        dwmapi.DwmGetWindowAttribute(handle, _DWMWA_CLOAKED, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        text = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, text, length + 1)
        pid = _pid_of(user32, handle)
        program = _program(pid)
        if program.lower() == "explorer.exe" and text.value == "Program Manager":
            return True  # the desktop itself
        if program.lower() == _STORE_APP_FRAME:
            pid = _store_app_pid(user32, handle, pid)
            program = _program(pid)
        rect = wintypes.RECT()
        user32.GetClientRect(handle, ctypes.byref(rect))  # what ffmpeg records
        found.append(
            Window(
                handle,
                text.value,
                program,
                pid,
                rect.right - rect.left,
                rect.bottom - rect.top,
                bool(user32.IsIconic(handle)),
            )
        )
        return True

    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(look)
    with _real_sizes(user32):
        user32.EnumWindows(callback, 0)
    return found


def list_displays() -> list[Display]:
    """The displays in the order Windows lists them."""
    if sys.platform != "win32":
        return []

    class MonitorInfo(ctypes.Structure):
        _fields_ = (
            ("size", wintypes.DWORD),
            ("monitor", wintypes.RECT),
            ("work", wintypes.RECT),
            ("flags", wintypes.DWORD),
        )

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MonitorInfo))
    found: list[Display] = []

    def look(handle: int, _dc: int, _rect: object, _data: int) -> bool:
        info = MonitorInfo(size=ctypes.sizeof(MonitorInfo))
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            area = info.monitor
            found.append(
                Display(
                    len(found) + 1,
                    area.right - area.left,
                    area.bottom - area.top,
                    bool(info.flags & _MONITOR_PRIMARY),
                    handle,
                )
            )
        return True

    callback = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )(look)
    with _real_sizes(user32):
        user32.EnumDisplayMonitors(None, None, callback, 0)
    return found


@contextmanager
def _real_sizes(user32: ctypes.CDLL) -> Generator[None, None, None]:
    """Sizes in real dots, not scaled by the display setting, on this thread for a while."""
    switch = user32.SetThreadDpiAwarenessContext
    switch.argtypes = (ctypes.c_void_p,)
    switch.restype = ctypes.c_void_p
    before = switch(_PER_MONITOR_AWARE)
    try:
        yield
    finally:
        if before:
            switch(before)


def _pid_of(user32: ctypes.CDLL, handle: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(handle), ctypes.byref(pid))
    return pid.value


def _store_app_pid(user32: ctypes.CDLL, handle: int, frame_pid: int) -> int:
    pids: list[int] = []

    def look(child: int, _: int) -> bool:
        pid = _pid_of(user32, child)
        if pid != frame_pid:
            pids.append(pid)
        return not pids

    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(look)
    user32.EnumChildWindows(wintypes.HWND(handle), callback, 0)
    return pids[0] if pids else frame_pid


def _program(pid: int) -> str:
    """The exe name of a process, or "" if Windows does not tell."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    process = kernel32.OpenProcess(_PROCESS_QUERY, False, pid)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(1024)
        name = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)):
            return ""
        return PureWindowsPath(name.value).name
    finally:
        kernel32.CloseHandle(process)


def window_exists(handle: int) -> bool:
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.IsWindow(wintypes.HWND(handle)))


def window_minimized(handle: int) -> bool:
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.IsIconic(wintypes.HWND(handle)))
