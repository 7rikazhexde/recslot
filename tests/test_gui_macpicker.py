"""The dialogs of macOS to choose a folder or a video. No dialog opens: a fake stands in for it,
and on a Mac it is only made, not shown.
"""

import asyncio
import sys

import pytest

from recslot.gui.macpicker import MacPicker, PickedFile, run_as_app
from recslot.i18n import LANGUAGES

ON_A_MAC = pytest.mark.skipif(sys.platform != "darwin", reason="the dialogs are macOS only")


def picker(answer: str | None) -> tuple[MacPicker, list[tuple[str, ...]]]:
    asked: list[tuple[str, ...]] = []

    async def show(title: str, *extensions: str) -> str | None:
        asked.append((title, *extensions))
        return answer

    return MacPicker(show), asked


@pytest.mark.parametrize("answer", ["/Users/a/Movies", None])
def test_a_folder(answer: str | None) -> None:
    """Checks: a chosen folder, and cancel.
    Expected: the folder, and None; no extensions are asked for.
    """
    chosen, asked = picker(answer)
    assert asyncio.run(chosen.get_directory_path(dialog_title="Folder")) == answer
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


@ON_A_MAC
@pytest.mark.parametrize(
    "language", [pytest.param(code, marks=pytest.mark.lang(code)) for code in LANGUAGES]
)
def test_the_language(language: str) -> None:
    """Checks: which language macOS chooses for the dialog, for each language of recslot.
    Expected: the same one, both for the program and for the parts of macOS in the dialog.
    Notes: Python alone gets English, whatever the Mac is set to.
    """
    ask = (
        "import AppKit, Foundation as F; b = F.NSBundle; "
        "parts = b.mainBundle(), b.bundleForClass_(AppKit.NSOpenPanel); "
        "print(*(p.preferredLocalizations()[0] for p in parts))"
    )
    assert asyncio.run(run_as_app("-c", ask)) == f"{language} {language}"


@ON_A_MAC
@pytest.mark.parametrize("extensions", [[], ["mp4", "mov"]])
def test_what_can_be_chosen(extensions: list[str]) -> None:
    """Checks: the dialog made for a folder and for a video, without showing it.
    Expected: folders only, with a button for a new one; or files only.
    """
    make = (
        "import AppKit; from recslot.gui.macpanel import make_panel; "
        "AppKit.NSApplication.sharedApplication(); "
        f"p = make_panel('Title', 'Choose', {extensions}); "
        "print(p.canChooseDirectories(), p.canCreateDirectories(), p.canChooseFiles(), p.prompt())"
    )
    folder = not extensions
    expected = f"{folder} {folder} {not folder} Choose"
    assert asyncio.run(run_as_app("-c", make)) == expected
