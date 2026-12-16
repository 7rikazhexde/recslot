---
title: Installation
---

recslot is published on [PyPI](https://pypi.org/project/recslot/).
Install it with [uv](https://docs.astral.sh/uv/) as a tool, with the GUI:

```powershell
uv tool install "recslot[gui]"
```

For the command line only, leave out `[gui]`:

```powershell
uv tool install recslot
```

`pip install "recslot[gui]"` works too.
Check the installation:

```powershell
recslot --version
recslot-gui
```

`recslot-gui` opens the window without a console.
The first start downloads the Flet desktop client once.

## Start menu shortcut

To add a Start menu shortcut named "recslot", download
[`scripts/create-shortcut.ps1`](https://github.com/7rikazhexde/recslot/blob/main/scripts/create-shortcut.ps1)
and run it (add `-Desktop` for a desktop shortcut too):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File create-shortcut.ps1
```

## Update and uninstall

```powershell
uv tool upgrade recslot
uv tool uninstall recslot
```

Uninstalling keeps the settings in `%APPDATA%\recslot`.

## Run from a clone

To run the code in a clone without installing it:

```powershell
uv run recslot --help
uv run --extra gui recslot gui
```

`uv tool install ".[gui]"` in the clone installs that code as the tool.

## Antivirus software

recslot is not distributed as a single packed `.exe` (PyInstaller / `flet pack`). Such an
executable unpacks Python into a temporary folder and then sends keystrokes, which antivirus
behavior detection tends to block. `uv tool install` runs the same code with a normal Python.

If `uv tool install` fails with "Access is denied" while copying `python.exe` into
`%APPDATA%\uv\tools\recslot\Scripts`, check the history of your antivirus software: it may have
blocked that file. Restore it or allow it there, then install again.
