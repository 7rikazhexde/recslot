"""The dialogs of macOS to choose a folder or a video.

The window of recslot belongs to the Flet app, which knows only English, so its dialogs are
English on every Mac, and they offer no button for a new folder. These are opened by
``osascript``, a part of macOS, instead. The methods are those of ``ft.FilePicker`` that
recslot uses.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

OSASCRIPT = "/usr/bin/osascript"
# The title is an argument, not a part of the script, so it cannot change what the script does.
_FOLDER = """on run argv
tell me to activate
return POSIX path of (choose folder with prompt (item 1 of argv))
end run"""
_FILE = """on run argv
tell me to activate
return POSIX path of (choose file with prompt (item 1 of argv) of type (rest of argv))
end run"""


@dataclass(frozen=True)
class PickedFile:
    path: str


async def _osascript(script: str, *arguments: str) -> str | None:
    """What the script returns, or None if the dialog was cancelled."""
    process = await asyncio.create_subprocess_exec(
        *(OSASCRIPT, "-e", script, *arguments),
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
    # Only the line end that osascript adds: a name may end with a space.
    return output.decode("utf-8").removesuffix("\n") if process.returncode == 0 else None


class MacPicker:
    def __init__(self, run: Callable[..., Awaitable[str | None]] = _osascript) -> None:
        self._run = run

    async def get_directory_path(self, dialog_title: str) -> str | None:
        path = await self._run(_FOLDER, dialog_title)
        return (path.rstrip("/") or "/") if path else None

    async def pick_files(
        self, dialog_title: str, allowed_extensions: Sequence[str], **_options: object
    ) -> list[PickedFile]:
        path = await self._run(_FILE, dialog_title, *allowed_extensions)
        return [PickedFile(path)] if path else []
