"""Parsing of hotkey strings such as ``alt+f9`` into scan-code based key definitions."""

from dataclasses import dataclass

from recslot.i18n import t


class HotkeyError(ValueError):
    pass


@dataclass(frozen=True)
class Key:
    name: str
    scan_code: int
    # Keys whose scan code has the E0 prefix must be sent with KEYEVENTF_EXTENDEDKEY.
    extended: bool = False


@dataclass(frozen=True)
class Hotkey:
    modifiers: tuple[Key, ...]
    key: Key

    @property
    def text(self) -> str:
        return "+".join([*(m.name for m in self.modifiers), self.key.name])

    def __str__(self) -> str:
        return self.text


# Scan codes from scan code set 1 (the set Windows uses for SendInput).
MODIFIERS: dict[str, Key] = {
    "ctrl": Key("ctrl", 0x1D),
    "alt": Key("alt", 0x38),
    "shift": Key("shift", 0x2A),
    "win": Key("win", 0x5B, extended=True),
}
_MODIFIER_ALIASES = {"control": "ctrl", "windows": "win"}

_FUNCTION_SCAN_CODES = [
    0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44,  # F1-F10
    0x57, 0x58,  # F11-F12
    0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E,  # F13-F23
    0x76,  # F24
]  # fmt: skip

_LETTER_SCAN_CODES = {
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14,
    "y": 0x15, "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22,
    "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26,
    "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32,
}  # fmt: skip

_DIGIT_SCAN_CODES = {str(d): 0x02 + (d - 1) for d in range(1, 10)} | {"0": 0x0B}


def _build_keys() -> dict[str, Key]:
    keys: dict[str, Key] = {}
    for index, code in enumerate(_FUNCTION_SCAN_CODES, start=1):
        keys[f"f{index}"] = Key(f"f{index}", code)
    for name, code in {**_LETTER_SCAN_CODES, **_DIGIT_SCAN_CODES}.items():
        keys[name] = Key(name, code)
    return keys


KEYS: dict[str, Key] = _build_keys()


def supported_keys_description() -> str:
    return t("error.hotkey.supported")


def parse_hotkey(text: str) -> Hotkey:
    parts = [part.strip().lower() for part in text.split("+")]
    if not text.strip() or any(not part for part in parts):
        raise HotkeyError(
            t("error.hotkey.invalid", text=repr(text), supported=supported_keys_description())
        )

    *modifier_names, key_name = parts
    modifiers: list[Key] = []
    for name in modifier_names:
        name = _MODIFIER_ALIASES.get(name, name)
        modifier = MODIFIERS.get(name)
        if modifier is None:
            raise HotkeyError(
                t(
                    "error.hotkey.modifier",
                    name=repr(name),
                    text=repr(text),
                    supported=supported_keys_description(),
                )
            )
        if modifier in modifiers:
            raise HotkeyError(t("error.hotkey.duplicate", name=repr(name), text=repr(text)))
        modifiers.append(modifier)

    key = KEYS.get(key_name)
    if key is None:
        if _MODIFIER_ALIASES.get(key_name, key_name) in MODIFIERS:
            raise HotkeyError(t("error.hotkey.no_key", text=repr(text)))
        raise HotkeyError(
            t(
                "error.hotkey.key",
                name=repr(key_name),
                text=repr(text),
                supported=supported_keys_description(),
            )
        )
    return Hotkey(modifiers=tuple(modifiers), key=key)
