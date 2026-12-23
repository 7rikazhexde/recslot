"""Show the user's home folder as %USERPROFILE% ($HOME on a Mac) in everything recslot prints.

Paths such as ``C:\\Users\\<name>\\Videos`` would put the Windows user name into
logs, copied GUI output and Discord notifications. The variable
keeps the path readable without the name.
"""

import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

WINDOWS_VARIABLE = "%USERPROFILE%"
HOME_VARIABLE = WINDOWS_VARIABLE if sys.platform == "win32" else "$HOME"


def home_dir(environ: Mapping[str, str] | None = None) -> str | None:
    """The home folder without a trailing separator, or None if unknown."""
    env = os.environ if environ is None else environ
    home = env.get("USERPROFILE") or env.get("HOME")
    if not home and environ is None:
        try:
            home = str(Path.home())
        except RuntimeError:
            return None
    home = (home or "").rstrip("\\/")
    # A drive root or "/" would replace far too much.
    if len(home.replace("\\", "/").strip("/").split("/")) < 2:
        return None
    return home


def hide_home(text: str, home: str | None = None) -> str:
    """Replace the home folder in ``text`` with its variable (case-insensitive).

    The backslash, forward-slash and doubled-backslash (repr of a path, as in
    OSError messages) spellings are all replaced, but only as a whole folder
    name: the home of user "ab" does not touch a folder named "abc".
    """
    home = home_dir() if home is None else home.rstrip("\\/")
    if not home:
        return text
    forward = home.replace("\\", "/")
    variants = {forward.replace("/", "\\"), forward, forward.replace("/", "\\\\")}
    alternatives = "|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True))
    return re.sub(f"(?:{alternatives})(?![^\\\\/\\s'\",;)\\]])", HOME_VARIABLE, text, flags=re.I)


def expand(path: str) -> str:
    """The real path for one that a person typed or that ``hide_home`` made.

    Only Windows knows %USERPROFILE%. Elsewhere it would become a folder of that name, so it
    is replaced here, and ``~`` is understood too.
    """
    path = os.path.expandvars(path)
    if sys.platform == "win32":
        return path
    home = home_dir()
    if home and path.startswith(WINDOWS_VARIABLE):
        return home + path[len(WINDOWS_VARIABLE) :]
    return os.path.expanduser(path)


def show(text: str) -> None:
    """``print`` for messages that may contain paths."""
    print(hide_home(text))
