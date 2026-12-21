"""Reading NVIDIA App's recording folder from the registry, and choosing the folder to watch."""

import sys
from pathlib import Path

import pytest

from recslot.capture import decode_path
from recslot.capture import read_gallery_dir as real_read_gallery_dir
from recslot.cli import resolve_watch_dir
from recslot.config import Config


class TestDecodePath:
    def test_reg_binary_utf16(self) -> None:
        """Checks: decode_path with a REG_BINARY value: a UTF-16-LE path ending in a NUL.
        Expected: the path without the NUL.
        """
        raw = "C:\\Users\\me\\Videos".encode("utf-16-le") + b"\0\0"
        assert decode_path(raw) == Path("C:\\Users\\me\\Videos")

    def test_reg_sz(self) -> None:
        """Checks: decode_path with a REG_SZ string.
        Expected: the same path.
        """
        assert decode_path("D:\\Captures") == Path("D:\\Captures")

    @pytest.mark.parametrize("raw", [b"", b"\0\0", "", 42, None, b"\xff"])
    def test_empty_or_invalid(self, raw: object) -> None:
        """Checks: decode_path with empty bytes, only a NUL, an empty string, a number, None and
            bytes that are not UTF-16.
        Expected: None for each.
        """
        assert decode_path(raw) is None


@pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows registry")
def test_read_gallery_dir_does_not_fail() -> None:
    """Checks: read_gallery_dir on this machine's real registry.
    Expected: a Path or None, never an exception.
    Notes: Windows only; the value depends on the machine.
    """
    # The value depends on the machine; it must be a path or None, never an error.
    result = real_read_gallery_dir()
    assert result is None or isinstance(result, Path)


class TestResolveWatchDir:
    GALLERY = Path("C:/Users/me/Videos")
    CONFIGURED = Path("D:/Captures")

    def test_cli_wins(self) -> None:
        """Checks: resolve_watch_dir with --watch-dir, a configured folder and NVIDIA App's folder
            all given.
        Expected: the --watch-dir folder, with "--watch-dir" as its source.
        """
        path, source = resolve_watch_dir(
            Path("E:/x"), Config(watch_dir=self.CONFIGURED), lambda: self.GALLERY
        )
        assert (path, source) == (Path("E:/x"), "--watch-dir")

    def test_nvidia_setting_is_preferred_over_config(self) -> None:
        """Checks: resolve_watch_dir without --watch-dir, with both NVIDIA App's folder and
            config.toml's.
        Expected: NVIDIA App's folder.
        """
        path, source = resolve_watch_dir(
            None, Config(watch_dir=self.CONFIGURED), lambda: self.GALLERY
        )
        assert (path, source) == (self.GALLERY, "NVIDIA App gallery location")

    def test_config_is_the_fallback(self) -> None:
        """Checks: resolve_watch_dir when NVIDIA App's folder cannot be read.
        Expected: the config.toml folder.
        """
        path, source = resolve_watch_dir(None, Config(watch_dir=self.CONFIGURED), lambda: None)
        assert (path, source) == (self.CONFIGURED, "config.toml")

    def test_unknown(self) -> None:
        """Checks: resolve_watch_dir with no folder from any source.
        Expected: (None, "").
        """
        assert resolve_watch_dir(None, Config(), lambda: None) == (None, "")
