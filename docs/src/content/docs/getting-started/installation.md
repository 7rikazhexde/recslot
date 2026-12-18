---
title: Installation
---

Run this command in PowerShell to install recslot with its GUI. It needs no administrator rights:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1 | iex"
```

The script installs [uv](https://docs.astral.sh/uv/) if it is missing, installs recslot from
[PyPI](https://pypi.org/project/recslot/) with it, and adds "recslot" to the Start menu.

:::caution[Read the script first]
The command runs a script from the internet, taken from the latest release.
Read it before you run it. This command only shows it:

```powershell
irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1
```

:::

Check the installation by showing the version. If the command is not found, open a new terminal:

```powershell
recslot --version
```

Open the GUI from the Start menu or with this command, which opens the window without a console:

```powershell
recslot-gui
```

The first start downloads the Flet desktop client once.

The script does not install [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/), which
recslot needs for recording, or `ffmpeg` and `ffprobe`, which crop and resize need.

## Script options

Options are passed by running the script as a script block in PowerShell. This one also creates a
desktop shortcut:

```powershell
& ([scriptblock]::Create((irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1))) -Desktop
```

- **`-Desktop`**: also create a desktop shortcut.
- **`-CliOnly`**: install the `recslot` command only, without the GUI and the shortcuts.
- **`-Version 0.1.1`**: install that version instead of the latest one.
- **`-Uninstall`**: remove the shortcuts and recslot.
- **`-RemoveSettings`**: with `-Uninstall`, delete the settings too.

## Windows installer

Releases after 0.1.1 also have a regular installer for the GUI, `recslot-Setup-X.Y.Z.exe`, on the
[releases page](https://github.com/7rikazhexde/recslot/releases).
It needs no administrator rights, and uv and Python are not needed either: Python and the Flet
client are included. The `recslot` command is not part of it; use the script above for that.

:::caution[SmartScreen warning]
The installer is not signed, so Windows may show "Windows protected your PC".
Check its SHA-256 first. If it matches the `.sha256` file on the releases page, choose **More info**
and then **Run anyway**.
:::

Show the SHA-256 of the downloaded file like this (replace `X.Y.Z` with the version):

```powershell
Get-FileHash recslot-Setup-X.Y.Z.exe
```

To update, close recslot and run the installer of the new version. Uninstall it in Windows
**Settings** > **Apps** > **Installed apps**; the uninstaller asks whether to delete the settings too.

## Install by hand

If you have uv, you can install recslot without the script:

```powershell
uv tool install "recslot[gui]"
```

For the command line only, leave out `[gui]`:

```powershell
uv tool install recslot
```

`pip install "recslot[gui]"` works too. Neither creates a shortcut.

## Update and uninstall

This section is about recslot installed with the script or by hand.

To update to a new version, close recslot and run the install command again, or run this:

```powershell
uv tool upgrade recslot
```

To uninstall recslot and remove its shortcuts, run the script with `-Uninstall`:

```powershell
& ([scriptblock]::Create((irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1))) -Uninstall
```

If you installed it by hand, this is enough:

```powershell
uv tool uninstall recslot
```

Uninstalling keeps the settings in `%APPDATA%\recslot`. Delete the folder if you no longer need
them (see [Files recslot makes](/recslot/settings/config-file/#files-recslot-makes)).

## Run from a clone

To run the code in a clone without installing it, run the command line like this:

```powershell
uv run recslot --help
```

Open the GUI with the `gui` extra:

```powershell
uv run --extra gui recslot gui
```

`uv tool install ".[gui]"` in the clone installs that code as the tool.
To add a Start menu shortcut for it, run the shortcut script in the clone:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\create-shortcut.ps1
```

## Antivirus software

recslot is not distributed as a single packed `.exe` (PyInstaller / `flet pack`). Such an
executable unpacks Python into a temporary folder and then sends keystrokes, which antivirus
behavior detection tends to block. `uv tool install` runs the same code with a normal Python. The
Windows installer does too: it copies ordinary files into a folder, with the signed Python from
python.org among them.

If `uv tool install` fails with "Access is denied" while copying `python.exe` into
`%APPDATA%\uv\tools\recslot\Scripts`, check the history of your antivirus software: it may have
blocked that file. Restore it or allow it there, then install again.
