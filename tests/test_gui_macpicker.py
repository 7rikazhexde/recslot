"""The dialogs of macOS to choose a folder or a video. No dialog opens: a fake stands in for it,
and on a Mac the app that shows it is only made.
"""

import asyncio
import plistlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from recslot.gui import macpicker
from recslot.gui.macpicker import DialogError, MacPicker, PickedFile, dialog_app
from recslot.i18n import LANGUAGES


def picker(answer: str | None) -> tuple[MacPicker, list[tuple[str, ...]]]:
    asked: list[tuple[str, ...]] = []

    async def show(title: str, *extensions: str) -> str | None:
        asked.append((title, *extensions))
        return answer

    return MacPicker(None, show), asked


@pytest.mark.parametrize(
    ("answer", "expected"), [("/Users/a/Movies/", "/Users/a/Movies"), ("/", "/"), (None, None)]
)
def test_a_folder(answer: str | None, expected: str | None) -> None:
    """Checks: a chosen folder, which macOS ends with a slash, the whole disk, and cancel.
    Expected: the folder without that slash, "/", and None; no extensions are asked for.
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


def test_without_the_app() -> None:
    """Checks: a Mac on which the app for the dialogs cannot be made.
    Expected: the dialogs of Flet are used, with the same title and extensions.
    """

    async def fail(*_: str) -> str | None:
        raise DialogError("osacompile")

    async def folder(dialog_title: str) -> str:
        return f"folder {dialog_title}"

    async def files(dialog_title: str, allowed_extensions: list[str], file_type: str) -> list[str]:
        return [dialog_title, *allowed_extensions, file_type]

    chosen = MacPicker(SimpleNamespace(get_directory_path=folder, pick_files=files), fail)
    assert asyncio.run(chosen.get_directory_path(dialog_title="A")) == "folder A"
    picked = chosen.pick_files(dialog_title="B", allowed_extensions=["mp4"], file_type="custom")
    assert asyncio.run(picked) == ["B", "mp4", "custom"]


@pytest.mark.skipif(sys.platform != "darwin", reason="the dialogs are macOS only")
class TestApp:
    def test_it_is_made_once(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the app made twice.
        Expected: it knows the languages of recslot and its signature is good; the second time
            no tool runs, and nothing else is left in the folder.
        """
        program = dialog_app(tmp_path / "caches")
        app = program.parents[2]
        info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
        assert set(info["CFBundleLocalizations"]) == set(LANGUAGES)
        verify = ["/usr/bin/codesign", "--verify", "--strict", str(app)]
        assert subprocess.run(verify, capture_output=True, timeout=30).returncode == 0

        def refuse(*command: str) -> None:
            raise AssertionError(f"{command[0]} ran again")

        monkeypatch.setattr(macpicker, "_tool", refuse)
        assert dialog_app(tmp_path / "caches") == program
        assert [path.name for path in (tmp_path / "caches").iterdir()] == [app.parent.name]

    def test_a_tool_that_fails(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: a script that macOS cannot compile.
        Expected: DialogError, and nothing half made is left.
        """
        monkeypatch.setattr(macpicker, "SCRIPT", "on run")
        with pytest.raises(DialogError):
            dialog_app(tmp_path)
        assert list(tmp_path.iterdir()) == []
