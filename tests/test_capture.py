import sys
from pathlib import Path

import pytest

from recslot.capture import decode_path
from recslot.capture import read_gallery_dir as real_read_gallery_dir
from recslot.cli import resolve_watch_dir
from recslot.config import Config


class TestDecodePath:
    def test_reg_binary_utf16(self) -> None:
        raw = "C:\\Users\\me\\Videos".encode("utf-16-le") + b"\0\0"
        assert decode_path(raw) == Path("C:\\Users\\me\\Videos")

    def test_reg_sz(self) -> None:
        assert decode_path("D:\\Captures") == Path("D:\\Captures")

    @pytest.mark.parametrize("raw", [b"", b"\0\0", "", 42, None, b"\xff"])
    def test_empty_or_invalid(self, raw: object) -> None:
        assert decode_path(raw) is None


@pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows registry")
def test_read_gallery_dir_does_not_fail() -> None:
    # The value depends on the machine; it must be a path or None, never an error.
    result = real_read_gallery_dir()
    assert result is None or isinstance(result, Path)


class TestResolveWatchDir:
    GALLERY = Path("C:/Users/me/Videos")
    CONFIGURED = Path("D:/Captures")

    def test_cli_wins(self) -> None:
        path, source = resolve_watch_dir(
            Path("E:/x"), Config(watch_dir=self.CONFIGURED), lambda: self.GALLERY
        )
        assert (path, source) == (Path("E:/x"), "--watch-dir")

    def test_nvidia_setting_is_preferred_over_config(self) -> None:
        path, source = resolve_watch_dir(
            None, Config(watch_dir=self.CONFIGURED), lambda: self.GALLERY
        )
        assert (path, source) == (self.GALLERY, "NVIDIA App gallery location")

    def test_config_is_the_fallback(self) -> None:
        path, source = resolve_watch_dir(None, Config(watch_dir=self.CONFIGURED), lambda: None)
        assert (path, source) == (self.CONFIGURED, "config.toml")

    def test_unknown(self) -> None:
        assert resolve_watch_dir(None, Config(), lambda: None) == (None, "")
