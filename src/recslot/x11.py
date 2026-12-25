"""The windows and displays of an X11 desktop, asked with ctypes from the libraries it has anyway.

Each question opens a connection of its own, as recslot asks from several threads.
"""

import ctypes
import functools
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from recslot.screens import Display, Window

_ANY = 0
_LONG_MAX = 1 << 20  # in units of 4 bytes, more than any property here
_VIEWABLE = 2
_REDIRECT_AUTOMATIC = 0
_ICONIC = 3
# Panels, docks and the desktop itself are windows too.
_NOT_FOR_USERS = ("DESKTOP", "DOCK", "TOOLBAR", "MENU", "SPLASH", "NOTIFICATION", "TOOLTIP")

_ID = ctypes.c_ulong


class _Attributes(ctypes.Structure):
    _fields_ = (
        *((name, ctypes.c_int) for name in ("x", "y", "width", "height", "border", "depth")),
        ("visual", ctypes.c_void_p),
        ("root", _ID),
        *((name, ctypes.c_int) for name in ("kind", "bit_gravity", "win_gravity", "backing")),
        ("planes", ctypes.c_ulong),
        ("pixel", ctypes.c_ulong),
        ("save_under", ctypes.c_int),
        ("colormap", _ID),
        ("map_installed", ctypes.c_int),
        ("map_state", ctypes.c_int),
        *((name, ctypes.c_long) for name in ("all_events", "your_events", "no_propagate")),
        ("override_redirect", ctypes.c_int),
        ("screen", ctypes.c_void_p),
    )


class _Monitor(ctypes.Structure):
    _fields_ = (
        ("name", ctypes.c_ulong),
        *((name, ctypes.c_int) for name in ("primary", "automatic", "outputs")),
        *((name, ctypes.c_int) for name in ("x", "y", "width", "height", "mm_width", "mm_height")),
        ("output_ids", ctypes.c_void_p),
    )


_ErrorHandler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


@_ErrorHandler
def _ignore(display: int, event: int) -> int:
    """A window may close between two questions. Xlib would end recslot because of that."""
    return 0


@functools.cache
def _x11() -> ctypes.CDLL:
    """Raises OSError where there is no X11."""
    lib = ctypes.CDLL("libX11.so.6")
    pointer, integer = ctypes.c_void_p, ctypes.c_int
    lib.XOpenDisplay.argtypes, lib.XOpenDisplay.restype = (ctypes.c_char_p,), pointer
    lib.XCloseDisplay.argtypes = (pointer,)
    lib.XDefaultRootWindow.argtypes, lib.XDefaultRootWindow.restype = (pointer,), _ID
    lib.XInternAtom.argtypes = (pointer, ctypes.c_char_p, integer)
    lib.XInternAtom.restype = _ID
    lib.XGetAtomName.argtypes, lib.XGetAtomName.restype = (pointer, _ID), pointer
    lib.XFree.argtypes = (pointer,)
    lib.XSync.argtypes = (pointer, integer)
    lib.XGetWindowAttributes.argtypes = (pointer, _ID, ctypes.POINTER(_Attributes))
    lib.XGetWindowProperty.argtypes = (
        *(pointer, _ID, _ID, ctypes.c_long, ctypes.c_long, integer, _ID),
        *(ctypes.POINTER(_ID), ctypes.POINTER(integer), ctypes.POINTER(_ID)),
        *(ctypes.POINTER(_ID), ctypes.POINTER(pointer)),
    )
    lib.XSetErrorHandler.argtypes = (_ErrorHandler,)
    lib.XInitThreads()
    lib.XSetErrorHandler(_ignore)
    return lib


class _Connection:
    def __init__(self, display: int) -> None:
        self.display = display
        self.root: int = _x11().XDefaultRootWindow(display)

    def attributes(self, window: int) -> _Attributes | None:
        found = _Attributes()
        if not _x11().XGetWindowAttributes(self.display, window, ctypes.byref(found)):
            return None
        return found

    def property(self, window: int, name: str) -> tuple[bytes, list[int]]:
        """The bytes of a property if it is text, or its numbers. Empty if it is not there."""
        lib = _x11()
        atom = lib.XInternAtom(self.display, name.encode(), False)
        kind, size, count, rest = _ID(), ctypes.c_int(), _ID(), _ID()
        data = ctypes.c_void_p()
        result = lib.XGetWindowProperty(
            *(self.display, window, atom, 0, _LONG_MAX, False, _ANY),
            *(ctypes.byref(kind), ctypes.byref(size), ctypes.byref(count)),
            *(ctypes.byref(rest), ctypes.byref(data)),
        )
        if result != 0 or not data.value:
            return b"", []
        try:
            if size.value == 8:
                return ctypes.string_at(data, count.value), []
            if size.value == 32:  # Xlib hands these out as long, whatever its size is
                return b"", list((ctypes.c_ulong * count.value).from_address(data.value))
            return b"", []
        finally:
            lib.XFree(data)

    def atoms(self, window: int, name: str) -> list[str]:
        lib = _x11()
        names = []
        for atom in self.property(window, name)[1]:
            text = lib.XGetAtomName(self.display, atom)
            if text:
                names.append(ctypes.string_at(text).decode("ascii", "replace"))
                lib.XFree(text)
        return names


@contextmanager
def _connected() -> Generator[_Connection | None, None, None]:
    """A connection, or None if there is no X11 desktop."""
    try:
        lib = _x11()
    except OSError:
        yield None
        return
    display = lib.XOpenDisplay(None)
    if not display:
        yield None
        return
    try:
        yield _Connection(display)
    finally:
        lib.XCloseDisplay(display)


def list_windows() -> list[Window]:
    """The windows a user sees in the taskbar, front to back, minimized ones included."""
    with _connected() as x:
        if x is None:
            return []
        handles = x.property(x.root, "_NET_CLIENT_LIST_STACKING")[1]
        handles = handles or x.property(x.root, "_NET_CLIENT_LIST")[1]
        found = (_describe(x, handle) for handle in reversed(handles))
        return [window for window in found if window is not None]


def _describe(x: _Connection, handle: int) -> Window | None:
    kinds = x.atoms(handle, "_NET_WM_WINDOW_TYPE")
    if any(kind.removeprefix("_NET_WM_WINDOW_TYPE_") in _NOT_FOR_USERS for kind in kinds):
        return None
    if "_NET_WM_STATE_SKIP_TASKBAR" in x.atoms(handle, "_NET_WM_STATE"):
        return None
    title = x.property(handle, "_NET_WM_NAME")[0].decode("utf-8", "replace")
    title = title or x.property(handle, "WM_NAME")[0].decode("latin-1")
    attributes = x.attributes(handle)
    if not title or attributes is None:
        return None
    pid = (x.property(handle, "_NET_WM_PID")[1] or [0])[0]
    return Window(
        handle,
        title,
        _program(pid) or _class(x, handle),
        pid,
        attributes.width,
        attributes.height,
        _minimized(x, handle, attributes),
    )


def _class(x: _Connection, handle: int) -> str:
    names = x.property(handle, "WM_CLASS")[0].split(b"\0")
    return names[0].decode("latin-1")


def _program(pid: int) -> str:
    """The name of the program. In a sandbox the number may be one of another program."""
    if not pid:
        return ""
    try:
        return Path(f"/proc/{pid}/comm").read_text("utf-8", "replace").strip()
    except OSError:
        return ""


def _minimized(x: _Connection, handle: int, attributes: _Attributes) -> bool:
    if "_NET_WM_STATE_HIDDEN" in x.atoms(handle, "_NET_WM_STATE"):
        return True
    state = x.property(handle, "WM_STATE")[1]
    return state[:1] == [_ICONIC] or attributes.map_state != _VIEWABLE


def list_displays() -> list[Display]:
    """The displays in the order of X11. ``handle`` is not used: they are parts of one picture."""
    with _connected() as x:
        return [] if x is None else [display for display, _, _ in _monitors(x)]


def display_place(number: int) -> tuple[int, int] | None:
    """Where the display begins in the picture of the whole desktop."""
    with _connected() as x:
        for display, left, top in [] if x is None else _monitors(x):
            if display.number == number:
                return left, top
    return None


def _monitors(x: _Connection) -> list[tuple[Display, int, int]]:
    try:
        lib = ctypes.CDLL("libXrandr.so.2")
    except OSError:
        monitors = []
    else:
        lib.XRRGetMonitors.argtypes = (
            *(ctypes.c_void_p, _ID, ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
        )
        lib.XRRGetMonitors.restype = ctypes.POINTER(_Monitor)
        lib.XRRFreeMonitors.argtypes = (ctypes.c_void_p,)
        count = ctypes.c_int()
        listed = lib.XRRGetMonitors(x.display, x.root, True, ctypes.byref(count))
        monitors = [
            (m.x, m.y, m.width, m.height, bool(m.primary))
            for m in (listed[i] for i in range(max(0, count.value)))
        ]
        if listed:
            lib.XRRFreeMonitors(listed)
    if not monitors:
        root = x.attributes(x.root)
        if root is None:
            return []
        monitors = [(0, 0, root.width, root.height, True)]
    # X11 need not name a main display; then it is the first one.
    main = next((i for i, monitor in enumerate(monitors) if monitor[4]), 0)
    return [
        (Display(i + 1, width, height, i == main), left, top)
        for i, (left, top, width, height, _) in enumerate(monitors)
    ]


def window_exists(handle: int) -> bool:
    with _connected() as x:
        return x is not None and x.attributes(handle) is not None


def window_minimized(handle: int) -> bool:
    with _connected() as x:
        attributes = x.attributes(handle) if x is not None else None
        return x is not None and attributes is not None and _minimized(x, handle, attributes)


class WholeWindow:
    """Has X11 keep the picture of a window complete, also where another window covers it.

    A desktop with effects, such as GNOME, does so anyway. On others the covered parts would be
    recorded as black. It ends with ``close``.
    """

    def __init__(self, handle: int) -> None:
        self._display: int | None = None
        try:
            lib, composite = _x11(), ctypes.CDLL("libXcomposite.so.1")
        except OSError:
            return
        self._display = lib.XOpenDisplay(None)
        if not self._display:
            return
        composite.XCompositeRedirectWindow.argtypes = (ctypes.c_void_p, _ID, ctypes.c_int)
        composite.XCompositeRedirectWindow(self._display, handle, _REDIRECT_AUTOMATIC)
        lib.XSync(self._display, False)

    def close(self) -> None:
        display, self._display = self._display, None
        if display:
            _x11().XCloseDisplay(display)
