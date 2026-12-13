"""Sending hotkeys with the Win32 ``SendInput`` API."""

import sys
import time
from collections.abc import Callable
from typing import Protocol

from recslot.hotkey import Hotkey, Key

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
INPUT_KEYBOARD = 1

# Some overlay recorders drop events that arrive with no gap in between.
DEFAULT_EVENT_DELAY = 0.03


class UnsupportedPlatformError(RuntimeError):
    pass


class KeySender(Protocol):
    def send(self, hotkey: Hotkey) -> None: ...


def key_events(hotkey: Hotkey) -> list[tuple[Key, bool]]:
    """Return ``(key, is_down)`` pairs: modifiers down, key down, key up, modifiers up."""
    events = [(modifier, True) for modifier in hotkey.modifiers]
    events.append((hotkey.key, True))
    events.append((hotkey.key, False))
    events.extend((modifier, False) for modifier in reversed(hotkey.modifiers))
    return events


def event_flags(key: Key, is_down: bool) -> int:
    flags = KEYEVENTF_SCANCODE
    if key.extended:
        flags |= KEYEVENTF_EXTENDEDKEY
    if not is_down:
        flags |= KEYEVENTF_KEYUP
    return flags


class DryRunSender:
    """Records hotkeys instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[Hotkey] = []

    def send(self, hotkey: Hotkey) -> None:
        self.sent.append(hotkey)


class SendInputSender:
    def __init__(
        self,
        delay: float = DEFAULT_EVENT_DELAY,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if sys.platform != "win32":
            raise UnsupportedPlatformError(
                "sending hotkeys is only supported on Windows (use --dry-run elsewhere)"
            )
        self._delay = delay
        self._sleep = sleep
        self._send_one = _make_win32_sender()

    def send(self, hotkey: Hotkey) -> None:
        events = key_events(hotkey)
        for index, (key, is_down) in enumerate(events):
            if index:
                self._sleep(self._delay)
            self._send_one(key.scan_code, event_flags(key, is_down))


def create_sender(dry_run: bool) -> KeySender:
    return DryRunSender() if dry_run else SendInputSender()


def _make_win32_sender() -> Callable[[int, int], None]:
    import ctypes
    from ctypes import wintypes

    ulong_ptr = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = (
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        )

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = (
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ulong_ptr),
        )

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = (
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        )

    # The union must include every member so that sizeof(INPUT) matches what
    # SendInput expects; otherwise the call fails with ERROR_INVALID_PARAMETER.
    class _INPUTUNION(ctypes.Union):
        _fields_ = (("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT))

    class INPUT(ctypes.Structure):
        _fields_ = (("type", wintypes.DWORD), ("union", _INPUTUNION))

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT

    def send_one(scan_code: int, flags: int) -> None:
        event = INPUT(type=INPUT_KEYBOARD)
        event.union.ki = KEYBDINPUT(wVk=0, wScan=scan_code, dwFlags=flags, time=0, dwExtraInfo=0)
        if user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    return send_one
