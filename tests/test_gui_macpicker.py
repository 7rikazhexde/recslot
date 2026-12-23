"""The dialogs of macOS to choose a folder or a video. No dialog opens: a fake stands in for the
one of macOS, and on a Mac the scripts are only compiled.
"""

import asyncio
import subprocess
import sys
from pathlib import Path

import pytest

from recslot.gui import macpicker
from recslot.gui.macpicker import MacPicker, PickedFile


def picker(answer: str | None) -> tuple[MacPicker, list[tuple[str, ...]]]:
    asked: list[tuple[str, ...]] = []

    async def run(script: str, *arguments: str) -> str | None:
        asked.append(arguments)
        return answer

    return MacPicker(run), asked


@pytest.mark.parametrize(
    ("answer", "expected"), [("/Users/a/Movies/", "/Users/a/Movies"), ("/", "/"), (None, None)]
)
def test_a_folder(answer: str | None, expected: str | None) -> None:
    """Checks: a chosen folder, which macOS ends with a slash, the whole disk, and cancel.
    Expected: the folder without that slash, "/", and None.
    """
    chosen, asked = picker(answer)
    assert asyncio.run(chosen.get_directory_path(dialog_title="Folder")) == expected
    assert asked == [("Folder",)]


def test_a_video() -> None:
    """Checks: a chosen video, then cancel.
    Expected: one file with its path, with only these extensions offered; then none.
    """
    chosen, asked = picker("/Users/a/b.mp4")
    files = asyncio.run(chosen.pick_files(dialog_title="Video", allowed_extensions=["mp4", "mov"]))
    assert files == [PickedFile("/Users/a/b.mp4")]
    assert asked == [("Video", "mp4", "mov")]
    chosen, _ = picker(None)
    assert asyncio.run(chosen.pick_files(dialog_title="Video", allowed_extensions=["mp4"])) == []


@pytest.mark.skipif(sys.platform != "darwin", reason="osascript is macOS only")
def test_the_scripts(tmp_path: Path) -> None:
    """Checks: both scripts compiled, and small scripts run in place of the dialogs.
    Expected: macOS accepts them; the answer comes back whole, and an error counts as cancelled.
    Notes: opens no dialog.
    """
    for script in (macpicker._FOLDER, macpicker._FILE):
        command = ["/usr/bin/osacompile", "-o", str(tmp_path / "a.scpt"), "-e", script]
        assert subprocess.run(command, capture_output=True, timeout=30).returncode == 0
    echo = "on run argv\nreturn item 1 of argv\nend run"
    assert asyncio.run(macpicker._osascript(echo, '録画 "a" ')) == '録画 "a" '
    assert asyncio.run(macpicker._osascript("error number -128")) is None
