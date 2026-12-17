"""Sending hotkeys with the Win32 ``SendInput`` API."""

import contextlib
import sys
import time
from collections.abc import Callable
from typing import Protocol

from recslot.hotkey import Hotkey, Key
from recslot.i18n import t

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
INPUT_KEYBOARD = 1

# Some overlay recorders drop events that arrive with no gap in between.
DEFAULT_EVENT_DELAY = 0.03


class UnsupportedPlatformError(RuntimeError):
    pass


class HotkeyBlockedError(RuntimeError):
    """The hotkey could not be sent.

    ``program`` names the administrator program in front when that was the
    reason (nothing was sent then); ``error`` is the refusal from SendInput
    otherwise. ``key_reached`` says whether the hotkey's main key went out
    before the refusal, in which case the recorder may have toggled.
    """

    def __init__(
        self,
        hotkey: Hotkey,
        *,
        program: str | None = None,
        error: str | None = None,
        key_reached: bool = False,
    ) -> None:
        self.hotkey = hotkey
        self.program = program
        self.error = error
        self.key_reached = key_reached
        super().__init__(self.reason())

    def reason(self) -> str:
        """Why, in the display language."""
        if self.program is not None:
            return t("error.sender.elevated", program=self.program)
        return t("error.sender.refused", error=self.error or "?")

    def reason_en(self) -> str:
        """Why, in English (log lines stay in English)."""
        if self.program is not None:
            return (
                f"{self.program} is in front and runs with higher privileges "
                "(as administrator), so Windows does not deliver key input"
            )
        return f"Windows refused the key input ({self.error or '?'})"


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
    """Sends hotkeys with SendInput, and refuses rather than half-sends.

    Before anything is sent it checks whether Windows would refuse input to
    the foreground window; if it would, nothing is sent. If SendInput still
    refuses an event, the keys already pressed are released (best effort) and
    HotkeyBlockedError is raised: the caller decides what is safe next, and
    nothing is retried.
    """

    def __init__(
        self,
        delay: float = DEFAULT_EVENT_DELAY,
        sleep: Callable[[float], None] = time.sleep,
        *,
        send_one: Callable[[int, int], None] | None = None,
        foreground_blocker: Callable[[], str | None] | None = None,
    ) -> None:
        if send_one is None:
            if sys.platform != "win32":
                raise UnsupportedPlatformError(t("error.sender.windows_only"))
            send_one = _make_win32_sender()
        if foreground_blocker is None:
            from recslot.foreground import make_foreground_blocker

            foreground_blocker = make_foreground_blocker()
        self._delay = delay
        self._sleep = sleep
        self._send_one = send_one
        self._foreground_blocker = foreground_blocker

    def send(self, hotkey: Hotkey) -> None:
        program = self._foreground_blocker()
        if program is not None:
            raise HotkeyBlockedError(hotkey, program=program)
        main_down = len(hotkey.modifiers)  # index of the main key's down event
        held: list[Key] = []
        for index, (key, is_down) in enumerate(key_events(hotkey)):
            if index:
                self._sleep(self._delay)
            try:
                self._send_one(key.scan_code, event_flags(key, is_down))
            except OSError as exc:
                self._release(held)
                raise HotkeyBlockedError(
                    hotkey, error=str(exc), key_reached=index > main_down
                ) from exc
            if is_down:
                held.append(key)
            else:
                held.remove(key)

    def _release(self, held: list[Key]) -> None:
        # A modifier left down would change what the user types next.
        for key in reversed(held):
            with contextlib.suppress(OSError):
                self._send_one(key.scan_code, event_flags(key, False))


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
