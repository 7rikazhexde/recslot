---
id: 14
title: Build a Windows installer (Setup.exe) on each release
status: open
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

- [ ] `flet build windows` for the GUI: check that it bundles Python and the
      Flet client (no first-start download), the icon, the locales, and that
      hotkeys, crop and notifications work from the built app
- [ ] Installer script (Inno Setup): per-user install without admin rights,
      Start menu and optional desktop shortcut, uninstaller that keeps
      `%APPDATA%\recslot` unless asked, version from the tag
- [ ] `.github/workflows/release.yml` on tag push: test, build, make the
      installer, attach it to the release (with its SHA-256); actions pinned
      by hash as in the other workflows
- [ ] Decide about ffmpeg: require it on PATH as now, or bundle a build. A
      bundled build must support NVENC/CUDA, and most Windows ffmpeg builds
      are GPL, so bundling needs the license text and where to get the source
- [ ] Antivirus check: run the installed app with Norton and Defender active,
      including a scheduled recording (recslot sends keystrokes)
- [ ] README (both languages): the installer, the SmartScreen warning ("More
      info" → "Run anyway") while it is unsigned, and how to verify the hash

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
