import pytest

from recslot.hotkey import HotkeyError, parse_hotkey
from recslot.sender import (
    KEYEVENTF_EXTENDEDKEY,
    KEYEVENTF_KEYUP,
    KEYEVENTF_SCANCODE,
    event_flags,
    key_events,
)


class TestParseHotkey:
    def test_default(self) -> None:
        hotkey = parse_hotkey("alt+f9")
        assert [m.name for m in hotkey.modifiers] == ["alt"]
        assert hotkey.key.name == "f9"
        assert hotkey.key.scan_code == 0x43
        assert hotkey.text == "alt+f9"

    def test_case_and_spaces_are_ignored(self) -> None:
        assert parse_hotkey(" Ctrl + SHIFT + F9 ").text == "ctrl+shift+f9"

    def test_aliases(self) -> None:
        assert parse_hotkey("control+windows+a").text == "ctrl+win+a"

    def test_key_without_modifier(self) -> None:
        hotkey = parse_hotkey("f24")
        assert hotkey.modifiers == ()
        assert hotkey.key.scan_code == 0x76

    @pytest.mark.parametrize(
        ("text", "code"),
        [("f1", 0x3B), ("f10", 0x44), ("f11", 0x57), ("f12", 0x58), ("f13", 0x64),
         ("a", 0x1E), ("z", 0x2C), ("1", 0x02), ("0", 0x0B)],
    )  # fmt: skip
    def test_scan_codes(self, text: str, code: int) -> None:
        assert parse_hotkey(text).key.scan_code == code

    def test_win_is_extended(self) -> None:
        assert parse_hotkey("win+f9").modifiers[0].extended

    @pytest.mark.parametrize(
        "text", ["alt+pause", "hyper+f9", "f25", "alt+", "", "+f9", "alt+alt+f9", "alt+ctrl"]
    )
    def test_invalid(self, text: str) -> None:
        with pytest.raises(HotkeyError):
            parse_hotkey(text)

    def test_unsupported_key_lists_supported_keys(self) -> None:
        with pytest.raises(HotkeyError, match=r"f1-f24.*a-z.*0-9"):
            parse_hotkey("alt+pause")


class TestKeyEvents:
    def test_order(self) -> None:
        events = key_events(parse_hotkey("ctrl+shift+f9"))
        assert [(key.name, down) for key, down in events] == [
            ("ctrl", True),
            ("shift", True),
            ("f9", True),
            ("f9", False),
            ("shift", False),
            ("ctrl", False),
        ]

    def test_flags(self) -> None:
        hotkey = parse_hotkey("win+f9")
        win, f9 = hotkey.modifiers[0], hotkey.key
        assert event_flags(f9, True) == KEYEVENTF_SCANCODE
        assert event_flags(f9, False) == KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP
        assert event_flags(win, True) == KEYEVENTF_SCANCODE | KEYEVENTF_EXTENDEDKEY
