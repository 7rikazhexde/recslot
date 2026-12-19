---
id: 13
title: Install recslot with one PowerShell command
status: done
labels: [feature, docs]
created: 2026-12-16
---

## Summary

recslot is on PyPI since 0.1.0, but the README still installs it from a clone
(`uv tool install .`) and the Start menu shortcut needs a second script from
the repository. Offer one command that sets everything up:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1 | iex"
```

A script fetched this way gets no "downloaded from the internet" mark, so
SmartScreen does not stop it, and nothing needs signing. This is the short-term
way to install; a regular Setup.exe is #14.

## Outcome: withdrawn after 0.3.0

The script mixed two groups of users. It installed uv, and changed `PATH`, on the
PCs of people who only want to use recslot. Developers may have a uv and tools
that they do not want changed. `scripts/install.ps1` is removed and no longer
attached to releases:

- GUI: the Windows installer (#14), which has no uv
- `recslot` command: PyPI, with uv (recommended) or pip
- Development: a clone and an existing uv, because the version and the development
  packages are managed with uv. This is not a requirement for using recslot

## Tasks

- [x] `scripts/install.ps1`:
  - [x] Install uv when it is missing (the official uv installer), and make it
        usable in the same session
  - [x] `uv tool install "recslot[gui]"` (`--upgrade` when already installed)
  - [x] Create the Start menu shortcut (option `-Desktop` for the desktop too),
        reusing the logic of `scripts/create-shortcut.ps1` without needing a
        clone (the icon comes from the installed package)
  - [x] Options to pin a version and to skip the GUI (CLI only)
  - [x] Print what was done and how to start: `recslot-gui`, `recslot --help`
- [x] An `-Uninstall` switch: remove the shortcuts and
      `uv tool uninstall recslot`; leave `%APPDATA%\recslot` unless asked
- [x] README (both languages): install from PyPI first (the one-liner, then
      `uv tool install "recslot[gui]"` by hand), keep "from a clone" for
      development; state what still has to be installed by the user
      (NVIDIA App, ffmpeg with NVENC)
- [x] Test without uv and Python, and with Norton active: install, pin a version,
      update, CLI only, uninstall, uninstall with the settings (Windows
      PowerShell 5.1, all folders redirected to a test folder)
- [x] Remove the script, and split the README and the documentation by reader

## Notes

- Advise reading the script before running it, and link to it in the README.
- The script comes from the latest release, not from `main`: semantic-release
  attaches `scripts/install.ps1` to each release, and the `releases/latest`
  address always gives that of the newest tag. Unreleased changes on `main` do
  not reach users. A fixed version is at `releases/download/vX.Y.Z/install.ps1`.
- The first `recslot-gui` start still downloads the Flet desktop client.
