"""The program that shows the dialog of macOS to choose a folder or a video.

``macpicker`` starts it as ``python -m recslot.gui.macpanel TITLE BUTTON [EXTENSION ...]``. It is
a program of its own because a dialog needs the main thread, which the GUI does not have free.
Without extensions a folder is chosen. The path is printed as JSON; nothing means cancelled.
"""

import json
import sys
from typing import Any


def make_panel(title: str, button: str, extensions: list[str]) -> Any:
    import AppKit  # pyright: ignore[reportMissingImports]

    panel = AppKit.NSOpenPanel.openPanel()
    panel.setMessage_(title)
    panel.setPrompt_(button)
    panel.setAllowsMultipleSelection_(False)
    panel.setCanChooseDirectories_(not extensions)
    panel.setCanCreateDirectories_(not extensions)
    panel.setCanChooseFiles_(bool(extensions))
    if extensions:
        panel.setAllowedFileTypes_(extensions)
    # In front of the window of recslot, which belongs to another program.
    panel.setLevel_(AppKit.NSFloatingWindowLevel)
    return panel


def main(title: str, button: str, *extensions: str) -> int:
    import AppKit  # pyright: ignore[reportMissingImports]

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)  # not in the Dock
    panel = make_panel(title, button, list(extensions))
    app.activateIgnoringOtherApps_(True)
    if panel.runModal() == AppKit.NSModalResponseOK:
        print(json.dumps(str(panel.URL().path())))
    return 0


if __name__ == "__main__":
    # What follows "--" is for macOS (the language), not for this program.
    own = sys.argv[1 : sys.argv.index("--")] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(*own))
