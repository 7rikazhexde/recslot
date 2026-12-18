---
id: 14
title: Build a Windows installer (Setup.exe) on each release
status: done
labels: [feature, ci]
created: 2026-12-16
---

## Summary

Offer a regular Windows installer next to the PyPI package, as
7rikazhexde/clip-fuse does: pushing a `vX.Y.Z` tag runs a release workflow
that builds the app on a Windows runner and attaches `recslot-Setup-X.Y.Z.exe`
to the GitHub release. clip-fuse builds an Electron app with electron-builder
(NSIS) and is not signed; recslot would build the Flet GUI with
`flet build windows` and wrap the output folder with Inno Setup (or NSIS).

## Tasks

- [x] Bundle the app: `packaging/windows/build.py` puts python.org's embeddable
      Python, the locked packages, recslot and the Flet client into a folder
      (see "Why not `flet build`"). Checked from the built folder, in an empty
      profile: the window, icon, Japanese text, taskbar identity, no download
      at the first start, and crop/resize on the GPU
- [x] Installer script (Inno Setup, `packaging/windows/recslot.iss`): per-user
      install without admin rights, Start menu and optional desktop shortcut,
      uninstaller that keeps `%APPDATA%\recslot` unless asked, version from
      `pyproject.toml`. Setup refuses to run while recslot is running
- [x] `.github/workflows/installer.yml`: test, build, install and uninstall on
      the runner, attach to the release with the SHA-256; actions pinned by
      hash. Called by semantic-release.yml, because tags pushed with
      GITHUB_TOKEN start no workflow
- [x] First run of that workflow (2026-12-18): Setup.exe is 48 MB, and the
      install, start, update and uninstall test passed on the runner
- [x] ffmpeg: stays a requirement on PATH, as in the PyPI package. Bundling it
      would add a GPL build and its update duty for an optional feature
- [x] Antivirus check on a PC with Norton active (2026-12-18): installed from
      Setup.exe, a 10 s recording scheduled in the GUI started and stopped on
      time (the file is 9.7 s long), and no problem was reported. Crop and
      resize of a test clip ran with the installed Python. Defender was off on
      that PC, so it is not checked
- [x] First release with the installer (0.2.0, 2026-12-19): semantic-release
      attached Setup.exe and its SHA-256, and the hash matches the download
- [x] README and docs (both languages): the installer, the SmartScreen warning
      while it is unsigned, and how to verify the hash

## Why not `flet build`

`flet build windows` needs the Flutter SDK and Visual Studio, and runs Python
inside a new unsigned executable, which would then send the keystrokes. The
bundle keeps the process that sends them python.org's signed `pythonw.exe`, runs
the same code in the same way as the PyPI package, and can be built and tried on
any Windows PC.

The Flet client cannot be trimmed: `flet.exe` needs `libmpv-2.dll` to start. Its
build options say LGPL v3 without GPL parts, so it is shipped unmodified as a
separate DLL with the license texts and links to the sources
(`packaging/windows/licenses/`).

## Notes

- The README says recslot is not shipped as a single packed `.exe`
  (PyInstaller / `flet pack`), because such a file unpacks Python into a
  temporary folder and then sends keystrokes, which behavior detection blocks.
  `flet build` makes an installed folder instead; confirm it does not trip the
  same detection before releasing, and update that README paragraph.
- Unsigned, the downloaded Setup.exe shows the SmartScreen warning. Signing
  (SignPath Foundation for open-source projects, or Azure Trusted Signing,
  whose availability for individuals in Japan must be checked) is a later
  step; even signed, the warning lasts until the file gains reputation.
- The CLI (`recslot` command) stays a PyPI/uv install (#13); the installer is
  for the GUI.
