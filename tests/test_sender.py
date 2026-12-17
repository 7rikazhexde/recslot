import sys

import pytest

from recslot.hotkey import parse_hotkey
from recslot.sender import (
    KEYEVENTF_KEYUP,
    HotkeyBlockedError,
    SendInputSender,
)

ALT = 0x38
F9 = 0x43


class FakeSendInput:
    """Records (scan code, is key-up) and refuses the event numbered ``fail_at``."""

    def __init__(self, fail_at: int | None = None, fail_releases: bool = False) -> None:
        self.events: list[tuple[int, bool]] = []
        self.fail_at = fail_at
        self.fail_releases = fail_releases
        self.calls = 0

    def __call__(self, scan_code: int, flags: int) -> None:
        index = self.calls
        self.calls += 1
        refused = self.fail_at is not None and (
            index == self.fail_at or (self.fail_releases and index > self.fail_at)
        )
        if refused:
            raise PermissionError(13, "Access is denied")
        self.events.append((scan_code, bool(flags & KEYEVENTF_KEYUP)))


def make_sender(send_one: FakeSendInput, blocker: str | None = None) -> SendInputSender:
    return SendInputSender(
        delay=0, sleep=lambda seconds: None, send_one=send_one, foreground_blocker=lambda: blocker
    )


class TestSendInputSender:
    def test_sends_modifiers_key_and_releases(self) -> None:
        send_one = FakeSendInput()
        make_sender(send_one).send(parse_hotkey("alt+f9"))
        assert send_one.events == [(ALT, False), (F9, False), (F9, True), (ALT, True)]

    def test_administrator_window_in_front_sends_nothing(self) -> None:
        send_one = FakeSendInput()
        with pytest.raises(HotkeyBlockedError) as caught:
            make_sender(send_one, blocker="Taskmgr.exe").send(parse_hotkey("alt+f9"))
        assert send_one.calls == 0
        assert caught.value.program == "Taskmgr.exe"
        assert caught.value.key_reached is False
        assert "Taskmgr.exe" in caught.value.reason_en()

    def test_refused_before_the_main_key_releases_the_modifier(self) -> None:
        send_one = FakeSendInput(fail_at=1)  # the F9 key-down
        with pytest.raises(HotkeyBlockedError) as caught:
            make_sender(send_one).send(parse_hotkey("alt+f9"))
        assert caught.value.key_reached is False
        assert caught.value.program is None
        assert "Access is denied" in caught.value.reason_en()
        # Alt went down, so it is released; F9 never went out.
        assert send_one.events == [(ALT, False), (ALT, True)]

    def test_refused_after_the_main_key_says_it_may_have_reached(self) -> None:
        send_one = FakeSendInput(fail_at=2)  # the F9 key-up
        with pytest.raises(HotkeyBlockedError) as caught:
            make_sender(send_one).send(parse_hotkey("alt+f9"))
        assert caught.value.key_reached is True
        assert send_one.events == [(ALT, False), (F9, False), (F9, True), (ALT, True)]

    def test_failed_releases_do_not_hide_the_error(self) -> None:
        send_one = FakeSendInput(fail_at=1, fail_releases=True)
        with pytest.raises(HotkeyBlockedError):
            make_sender(send_one).send(parse_hotkey("alt+f9"))
        assert send_one.events == [(ALT, False)]

    def test_nothing_is_retried(self) -> None:
        send_one = FakeSendInput(fail_at=0)
        with pytest.raises(HotkeyBlockedError):
            make_sender(send_one).send(parse_hotkey("f9"))
        assert send_one.calls == 1

    def test_reason_is_in_japanese_by_default(self) -> None:
        error = HotkeyBlockedError(parse_hotkey("alt+f9"), program="app.exe")
        assert "管理者権限" in str(error)

    @pytest.mark.lang("en")
    def test_reason_in_english(self) -> None:
        error = HotkeyBlockedError(parse_hotkey("alt+f9"), error="[WinError 5] Access is denied")
        assert error.reason() == "Windows refused the key input ([WinError 5] Access is denied)"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows integrity levels")
class TestForegroundBlocker:
    def test_reads_this_process_level(self) -> None:
        import ctypes

        from recslot.foreground import _integrity_level

        level = _integrity_level(ctypes.windll.kernel32.GetCurrentProcess())
        assert level is not None and level >= 0x1000

    def test_check_runs_without_error(self) -> None:
        from recslot.foreground import make_foreground_blocker

        result = make_foreground_blocker()()
        assert result is None or result.endswith(".exe")
