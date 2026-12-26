"""Paths in the output of the command line, as links that a terminal opens with a click.

A link always leads to a folder, never to the file in it, so that a click cannot start anything.
Terminals that do not know links (OSC 8) show the text alone.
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


def folder_uri(path: Path, environ: Mapping[str, str] | None = None) -> str | None:
    """The address of the folder ``path`` is or is in; None where a click could not open it."""
    env = os.environ if environ is None else environ
    if env.get("SSH_CONNECTION"):
        return None  # the terminal would look for the folder on the computer it runs on
    path = path.absolute()
    # Unlike Path.is_dir, this raises nothing: a link must not end a recording.
    folder = path if os.path.isdir(path) else path.parent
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


def with_link(text: str, path: Path | None, stream: TextIO) -> str:
    """``text``, as ``hide_home`` made it, with ``path`` in it as a link to its folder.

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
    return f"{before}\x1b]8;;{uri}\x1b\\{shown}\x1b]8;;\x1b\\{after}"
