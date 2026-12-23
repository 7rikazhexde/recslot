"""Make room in the window for a dialog of a fixed size, and give the old size back."""

import asyncio
import ctypes
import sys
from ctypes import wintypes
from typing import Any

import flet as ft

_MONITOR_DEFAULTTONEAREST = 2
SETTLE_SECONDS = 0.2


class _MonitorInfo(ctypes.Structure):
    _fields_ = (
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    )


def _mac_work_area(x: float, y: float) -> tuple[float, float, float, float] | None:
    """The screen at (x, y) without the menu bar and the Dock.

    macOS counts upwards from the lower left corner of the main screen, Flet downwards from
    its upper left corner.
    """
    import AppKit

    screens = AppKit.NSScreen.screens()
    if not screens:
        return None
    main_height = screens[0].frame().size.height

    def area(rect: Any) -> tuple[float, float, float, float]:
        top = main_height - rect.origin.y - rect.size.height
        return rect.origin.x, top, rect.origin.x + rect.size.width, top + rect.size.height

    chosen = screens[0]
    for screen in screens:
        left, top, right, bottom = area(screen.frame())
        if left <= x < right and top <= y < bottom:
            chosen = screen
    return area(chosen.visibleFrame())


def work_area(x: float, y: float) -> tuple[float, float, float, float] | None:
    """(left, top, right, bottom) of the screen at (x, y) without taskbar or Dock, or None."""
    if sys.platform == "darwin":
        return _mac_work_area(x, y)
    if sys.platform != "win32":
        return None
    user32 = ctypes.WinDLL("user32")
    user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
    user32.MonitorFromPoint.restype = wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo))
    # Flet counts in scaled pixels. 96 (no scaling) when Windows already scales for us.
    scale = user32.GetDpiForSystem() / 96
    point = wintypes.POINT(int(x * scale), int(y * scale))
    info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
    monitor = user32.MonitorFromPoint(point, _MONITOR_DEFAULTTONEAREST)
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    area = info.rcWork
    return area.left / scale, area.top / scale, area.right / scale, area.bottom / scale


class WindowRoom:
    def __init__(self, page: ft.Page) -> None:
        self._window = page.window
        self._before: dict[str, float | None] = {}

    def enlarge(self, width: float, height: float) -> tuple[float, float]:
        """Make the window at least this large, as far as the screen allows; return its size.

        It cannot be made smaller again until ``restore``.
        """
        window = self._window
        old_width, old_height = window.width or width, window.height or height
        if window.maximized or window.full_screen:
            return old_width, old_height
        left, top = window.left or 0, window.top or 0
        area = work_area(left + old_width / 2, top + old_height / 2)
        if area is not None:
            width = min(width, area[2] - area[0])
            height = min(height, area[3] - area[1])
        names = ("min_width", "min_height", "width", "height", "left", "top")
        self._before = {name: getattr(window, name) for name in names}
        window.min_width, window.min_height = width, height
        width, height = max(width, old_width), max(height, old_height)
        if (width, height) != (old_width, old_height):
            window.width, window.height = width, height
            if area is not None:  # growing to the right or down may leave the screen
                window.left = max(area[0], min(left, area[2] - width))
                window.top = max(area[1], min(top, area[3] - height))
        return width, height

    async def restore(self) -> None:
        """Give the window its old size back.

        The old minimum goes first, on its own: sent together with the smaller size, the
        client drew the window half resized.
        """
        before, self._before = self._before, {}
        if not before:
            return
        window = self._window
        window.min_width, window.min_height = before["min_width"], before["min_height"]
        window.page.update()
        await asyncio.sleep(SETTLE_SECONDS)
        if window.maximized:  # by the user, meanwhile
            return
        for name in ("width", "height", "left", "top"):
            setattr(window, name, before[name])
        window.page.update()
