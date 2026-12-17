"""Reading the NVIDIA App capture settings from the registry.

The gallery location (Settings > Files and disk space > Gallery location) is
stored as ``DefaultPathW``, a UTF-16LE string in a REG_BINARY value. Recordings
are written there directly while they are in progress (in a subfolder named
after the captured application, e.g. ``Desktop``).
"""

import sys
from pathlib import Path

CAPTURE_KEY = r"Software\NVIDIA Corporation\Global\ShadowPlay\NVSPCAPS"
GALLERY_VALUE = "DefaultPathW"


def decode_path(raw: object) -> Path | None:
    """Decode a registry value holding a path (REG_BINARY UTF-16LE or REG_SZ)."""
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-16-le")
        except UnicodeDecodeError:
            return None
    elif isinstance(raw, str):
        text = raw
    else:
        return None
    text = text.split("\0", 1)[0].strip()
    return Path(text) if text else None


def read_gallery_dir() -> Path | None:
    """Return the NVIDIA App gallery location, or None if it cannot be read."""
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CAPTURE_KEY) as key:
            raw, _ = winreg.QueryValueEx(key, GALLERY_VALUE)
    except OSError:
        return None
    return decode_path(raw)
