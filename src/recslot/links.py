"""Paths in the output of the command line, as links that a terminal opens with a click.

A link always leads to a folder, never to the file in it, so that a click cannot start anything.
Terminals that do not know links (OSC 8) show the text alone. Terminal of macOS is one of them, but
it opens an address that is written out. It gets one that names the folder by a number, as the
usual one would show the name of the user.
"""

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TextIO
from urllib.parse import quote

from recslot.home import hide_home
from recslot.terminal import positions_work

# Terminals ignore longer ones.
MAX_LENGTH = 2083
# Not every terminal marks a link by itself.
UNDERLINE, NO_UNDERLINE = "\x1b[4m", "\x1b[24m"


def _folder_of(path: Path) -> Path:
    path = path.absolute()
    # Unlike Path.is_dir, this raises nothing: a link must not end a recording.
    return path if os.path.isdir(path) else path.parent


def folder_uri(path: Path, environ: Mapping[str, str] | None = None) -> str | None:
    """The address of the folder ``path`` is or is in; None where a click could not open it."""
    env = os.environ if environ is None else environ
    if env.get("SSH_CONNECTION"):
        return None  # the terminal would look for the folder on the computer it runs on
    folder = _folder_of(path)
    if sys.platform == "darwin" and folder.suffix.lower() == ".app":
        return None  # it would be started
    distro = env.get("WSL_DISTRO_NAME")
    if sys.platform.startswith("linux") and distro and env.get("WT_SESSION"):
        # Windows Terminal hands the address to Windows, which does not know Linux paths.
        uri = f"file://wsl.localhost/{quote(distro)}{quote(folder.as_posix())}"
    else:
        uri = folder.as_uri()
        if not uri.startswith("file:///"):
            return None  # a network folder: terminals refuse the name of another computer
    return uri if len(uri) <= MAX_LENGTH else None


def numbered_uri(folder: Path) -> str | None:
    """The file reference URL of a folder on a Mac, such as ``file:///.file/id=6571367.96720/``.

    It holds no names. None if the folder does not exist. It may end with a restart of the Mac.
    """
    try:
        from CoreFoundation import (
            CFURLCreateFileReferenceURL,
            CFURLCreateFromFileSystemRepresentation,
            CFURLGetString,
        )

        name = os.fsencode(folder)
        url = CFURLCreateFromFileSystemRepresentation(None, name, len(name), True)
        numbered, _ = CFURLCreateFileReferenceURL(None, url, None)
        uri = str(CFURLGetString(numbered)) if numbered is not None else ""
    except (ImportError, TypeError, ValueError):
        return None
    # Anything else could show the path.
    return uri if uri.startswith("file:///.file/id=") else None


def with_link(text: str, path: Path | None, stream: TextIO) -> str:
    """``text``, as ``hide_home`` made it, with ``path`` in it as a link to its folder.

    In Terminal of macOS, the address follows on a line of its own instead: one that is broken at
    the edge of the window may not open.

    Unchanged if ``stream`` is no terminal, so that no control sequence gets into a file.
    """
    if path is None:
        return text
    before, shown, after = text.rpartition(hide_home(str(path)))
    if not shown or not positions_work(stream):
        return text
    uri = folder_uri(path)
    if uri is None:
        return text
    if sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "Apple_Terminal":
        numbered = numbered_uri(_folder_of(path))
        return f"{text}\n  {UNDERLINE}{numbered}{NO_UNDERLINE}" if numbered else text
    return f"{before}\x1b]8;;{uri}\x1b\\{UNDERLINE}{shown}{NO_UNDERLINE}\x1b]8;;\x1b\\{after}"
