"""Optional GUI (``pip install recslot[gui]``). Flet is imported only when the GUI starts."""

import sys
from pathlib import Path

from recslot.i18n import peek_language

INSTALL_HINT = "the GUI needs the optional 'gui' dependencies: pip install \"recslot[gui]\""


def main(config_path: Path | None = None, language: str | None = None) -> int:
    """Open the GUI. ``recslot-gui`` calls it without arguments, but takes ``--lang``."""
    if language is None:
        language = peek_language(sys.argv[1:])
    try:
        from recslot.gui.app import main as run_app
    except ImportError as exc:
        if exc.name is not None and exc.name.split(".")[0] == "flet":
            print(f"error: {INSTALL_HINT}", file=sys.stderr)
            return 1
        raise
    run_app(config_path, language)
    return 0
