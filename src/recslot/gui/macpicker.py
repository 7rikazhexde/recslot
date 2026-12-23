"""The dialogs of macOS to choose a folder or a video.

The window of recslot belongs to the Flet app, which knows only English, so its dialogs are
English on every Mac, and they offer no button for a new folder. macOS draws a dialog in the
languages that the app asking for it has, and only a real app has any: Python and osascript
count as English. So recslot makes a small app of its own, with tools that every Mac has, and
keeps it in the folder for caches. The methods are those of ``ft.FilePicker`` that recslot uses.
"""

import asyncio
import contextlib
import hashlib
import os
import plistlib
import shutil
import subprocess
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from recslot.i18n import LANGUAGES, current_language

# The app is told by a file what to ask, and answers with another one: the title, then one
# extension in each line (none for a folder). So no text can change what the script does.
FOLDER_VARIABLE = "RECSLOT_DIALOG"
REQUEST = "request"
ANSWER = "answer"
SCRIPT = f"""on run
	set exchange to system attribute "{FOLDER_VARIABLE}"
	if exchange is "" then return
	set request to paragraphs of (read POSIX file (exchange & "/{REQUEST}") as «class utf8»)
	activate
	try
		if (count request) is 1 then
			set chosen to choose folder with prompt (item 1 of request)
		else
			set chosen to choose file with prompt (item 1 of request) of type (rest of request)
		end if
	on error number -128
		return
	end try
	set answer to open for access POSIX file (exchange & "/{ANSWER}") with write permission
	write (POSIX path of chosen) to answer as «class utf8»
	close access answer
end run
"""
INFO = {
    "CFBundleIdentifier": "io.github.7rikazhexde.recslot.dialog",
    "CFBundleName": "recslot",
    "CFBundleDevelopmentRegion": "en",
    "CFBundleLocalizations": sorted(LANGUAGES),
    "LSUIElement": True,  # not in the Dock
}
TOOL_TIMEOUT = 30.0


class DialogError(RuntimeError):
    """The dialog cannot be shown."""


@dataclass(frozen=True)
class PickedFile:
    path: str


def cache_dir() -> Path:
    return Path.home() / "Library" / "Caches" / "recslot"


def dialog_app(cache: Path) -> Path:
    """The program of the app that shows the dialogs; it is made when it is not there yet."""
    # Another script or other settings give another name, so an old app is never used.
    key = hashlib.sha256((SCRIPT + repr(sorted(INFO.items()))).encode()).hexdigest()[:12]
    folder = cache / f"dialog-{key}"
    program = folder / "recslot.app" / "Contents" / "MacOS" / "applet"
    if program.is_file():
        return program
    cache.mkdir(parents=True, exist_ok=True)
    making = Path(tempfile.mkdtemp(prefix="making-", dir=cache))
    try:
        app = making / "recslot.app"
        source = making / "dialog.applescript"
        source.write_text(SCRIPT, encoding="utf-8")
        _tool("/usr/bin/osacompile", "-o", str(app), str(source))
        info = app / "Contents" / "Info.plist"
        info.write_bytes(plistlib.dumps({**plistlib.loads(info.read_bytes()), **INFO}))
        # The settings are part of what is signed.
        _tool("/usr/bin/codesign", "--force", "--sign", "-", str(app))
        with contextlib.suppress(OSError):  # another recslot was faster
            making.rename(folder)
    finally:
        shutil.rmtree(making, ignore_errors=True)
    if not program.is_file():
        raise DialogError("the app for the dialogs is missing")
    return program


def _tool(*command: str) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=TOOL_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DialogError(f"{Path(command[0]).name}: {type(exc).__name__}") from exc


async def _show(title: str, *extensions: str) -> str | None:
    """The chosen path, or None if the dialog was cancelled."""
    program = await asyncio.to_thread(dialog_app, cache_dir())
    with tempfile.TemporaryDirectory(prefix="recslot-dialog-") as exchange:
        lines = [title.replace("\n", " "), *extensions]
        (Path(exchange) / REQUEST).write_text("\n".join(lines), encoding="utf-8")
        process = await asyncio.create_subprocess_exec(
            *(str(program), "-AppleLanguages", f"({current_language()})"),
            env={**os.environ, FOLDER_VARIABLE: exchange},
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await process.wait()
        except asyncio.CancelledError:  # recslot is being closed
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            raise
        answer = Path(exchange) / ANSWER
        return answer.read_text(encoding="utf-8") if answer.is_file() else None


class MacPicker:
    """``fallback`` (the one of Flet) is used where the app for the dialogs cannot be made."""

    def __init__(self, fallback: Any, show: Callable[..., Awaitable[str | None]] = _show) -> None:
        self._fallback = fallback
        self._show = show

    async def get_directory_path(self, dialog_title: str) -> str | None:
        try:
            path = await self._show(dialog_title)
        except DialogError:
            return await self._fallback.get_directory_path(dialog_title=dialog_title)
        return (path.rstrip("/") or "/") if path else None

    async def pick_files(
        self, dialog_title: str, allowed_extensions: Sequence[str], **options: Any
    ) -> Sequence[Any]:
        try:
            path = await self._show(dialog_title, *allowed_extensions)
        except DialogError:
            return await self._fallback.pick_files(
                dialog_title=dialog_title, allowed_extensions=list(allowed_extensions), **options
            )
        return [PickedFile(path)] if path else []
