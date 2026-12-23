"""The versions dialog: finding the ffmpeg version and the text copied from it."""

import sys
from pathlib import Path

import pytest

from recslot import __version__
from recslot.gui import versions


@pytest.mark.parametrize(
    ("output", "version"),
    [
        (
            "ffmpeg version 7.0.2-full_build-www.gyan.dev Copyright (c) 2000-2024\nbuilt with gcc",
            "7.0.2-full_build-www.gyan.dev",
        ),
        ("ffmpeg version N-117000-gabc Copyright (c)", "N-117000-gabc"),
        ("", None),
        ("something else entirely here", None),
    ],
)
def test_parse_ffmpeg_version(output: str, version: str | None) -> None:
    """Checks: parse_ffmpeg_version with a release build, a nightly build, empty output and other
        text.
    Expected: the version word after "ffmpeg version", or None when there is none.
    """
    assert versions.parse_ffmpeg_version(output) == version


def test_no_ffmpeg() -> None:
    """Checks: ffmpeg_version when ffmpeg is not on PATH.
    Expected: None.
    """
    assert versions.ffmpeg_version(lambda name: None) is None


def test_ffmpeg_that_does_not_start(tmp_path: Path) -> None:
    """Checks: ffmpeg_version when the found ffmpeg file does not exist.
    Expected: None, without an exception.
    """
    assert versions.ffmpeg_version(lambda name: str(tmp_path / "missing.exe")) is None


def test_copied_text(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: the text copied from the dialog, with the Windows version replaced by fixed values.
    Expected: lines for recslot, Python, Flet, ffmpeg ("not found") and Windows, joined with CRLF.
    Notes: skipped when Flet is not installed.
    """
    pytest.importorskip("flet")
    monkeypatch.setattr(versions.sys, "platform", "win32")
    monkeypatch.setattr(versions.platform, "system", lambda: "Windows")
    monkeypatch.setattr(versions.platform, "release", lambda: "11")
    monkeypatch.setattr(versions.platform, "version", lambda: "10.0.1")
    lines = versions.as_text(versions.tool_versions(None), "not found").split("\r\n")
    python = ".".join(map(str, sys.version_info[:3]))
    assert lines[:2] == [f"recslot: {__version__}", f"Python: {python}"]
    assert lines[2].startswith("Flet: ")
    assert lines[3:] == ["ffmpeg: not found", "Windows: 11 (10.0.1)"]


def test_version_of_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: system_version on a Mac, with the versions of macOS and of its kernel fixed.
    Expected: "macOS" with its own version and the processor, and nothing of the kernel.
    """
    monkeypatch.setattr(versions.sys, "platform", "darwin")
    monkeypatch.setattr(versions.platform, "mac_ver", lambda: ("27.2.1", ("", "", ""), "arm64"))
    monkeypatch.setattr(versions.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(versions.platform, "release", lambda: "27.2.0")
    monkeypatch.setattr(versions.platform, "system", lambda: "Darwin")
    assert versions.system_version() == ("macOS", "27.2.1 (arm64)")
