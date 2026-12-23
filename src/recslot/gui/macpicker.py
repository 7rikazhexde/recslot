"""The dialogs of macOS to choose a folder or a video.

The window of recslot belongs to the Flet app, which knows only English, so its dialogs are
English on every Mac, and they offer no button for a new folder. recslot shows its own instead,
in a program of its own (``macpanel``). The methods are those of ``ft.FilePicker`` that recslot
uses.
"""

import asyncio
import contextlib
import json
import os
import plistlib
import sys
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from recslot.i18n import LANGUAGES, current_language, t


@dataclass(frozen=True)
class PickedFile:
    path: str


def make_identity(folder: Path) -> Path:
    """An app that is only a name and its languages; returns the path of its program.

    macOS shows a dialog in a language that the app knows, and Python is no app and knows
    English only. With CFProcessPath set to this path, macOS takes Python for this app.
    """
    contents = folder / "recslot.app" / "Contents"
    program = contents / "MacOS" / "recslot"
    program.parent.mkdir(parents=True)
    program.touch()
    info = {
        "CFBundleIdentifier": "io.github.7rikazhexde.recslot.dialog",
        "CFBundleName": "recslot",
        "CFBundleExecutable": "recslot",
        "CFBundlePackageType": "APPL",
        "CFBundleDevelopmentRegion": "en",
        "CFBundleLocalizations": list(LANGUAGES),
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    return program


async def run_as_app(*command: str) -> str:
    """What a Python command prints when macOS takes it for the app, in recslot's language."""
    with tempfile.TemporaryDirectory(prefix="recslot-dialog-") as folder:
        program = make_identity(Path(folder))
        process = await asyncio.create_subprocess_exec(
            *(sys.executable, *command, "--", "-AppleLanguages", f"({current_language()})"),
            env={**os.environ, "CFProcessPath": str(program)},
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            output, _ = await process.communicate()
        except asyncio.CancelledError:  # recslot is being closed
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            raise
    return output.decode("utf-8").strip()


async def _show(title: str, *extensions: str) -> str | None:
    """The chosen path, or None if the dialog was cancelled."""
    button = t("gui.dialog.choose")
    answer = await run_as_app("-m", "recslot.gui.macpanel", title, button, *extensions)
    return json.loads(answer) if answer else None


class MacPicker:
    def __init__(self, show: Callable[..., Awaitable[str | None]] = _show) -> None:
        self._show = show

    async def get_directory_path(self, dialog_title: str) -> str | None:
        return await self._show(dialog_title)

    async def pick_files(
        self, dialog_title: str, allowed_extensions: Sequence[str], **_options: object
    ) -> list[PickedFile]:
        path = await self._show(dialog_title, *allowed_extensions)
        return [PickedFile(path)] if path else []
