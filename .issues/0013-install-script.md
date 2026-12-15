---
id: 13
title: Install recslot with one PowerShell command
status: open
labels: [feature, docs]
created: 2026-12-16
---

## Summary

recslot is on PyPI since 0.1.0, but the README still installs it from a clone
(`uv tool install .`) and the Start menu shortcut needs a second script from
the repository. Offer one command that sets everything up:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1 | iex"
```

A script fetched this way gets no "downloaded from the internet" mark, so
SmartScreen does not stop it, and nothing needs signing. This is the short-term
way to install; a regular Setup.exe is #14.

## Tasks

- [ ] `scripts/install.ps1`:
  - [ ] Install uv when it is missing (the official uv installer), and make it
        usable in the same session
  - [ ] `uv tool install "recslot[gui]"` (`--upgrade` when already installed)
  - [ ] Create the Start menu shortcut (option `-Desktop` for the desktop too),
        reusing the logic of `scripts/create-shortcut.ps1` without needing a
        clone (the icon comes from the installed package)
  - [ ] Options to pin a version and to skip the GUI (CLI only)
  - [ ] Print what was done and how to start: `recslot-gui`, `recslot --help`
- [ ] `scripts/uninstall.ps1` or an `-Uninstall` switch: remove the shortcuts and
      `uv tool uninstall recslot`; leave `%APPDATA%\recslot` unless asked
- [ ] README (both languages): install from PyPI first (the one-liner, then
      `uv tool install "recslot[gui]"` by hand), keep "from a clone" for
      development; state what still has to be installed by the user
      (NVIDIA App, ffmpeg with NVENC)
- [ ] Test on a clean Windows user (no uv, no Python) and with Norton active

## Notes

- Advise reading the script before running it, and link to it in the README.
- The script runs from `main`; pin it to a tag (`.../v0.1.0/scripts/install.ps1`)
  in the README once there are several releases, so the README and the script
  match.
- The first `recslot-gui` start still downloads the Flet desktop client.
