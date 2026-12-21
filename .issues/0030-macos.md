---
id: 30
title: Support macOS (QuickTime)
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

recslot runs on Windows only. On macOS the recorder would be QuickTime Player
(or ffmpeg with AVFoundation), and almost every part differs.

## To decide

- Starting and stopping QuickTime's screen recording (no hotkey like Alt+F9;
  AppleScript or another way), and the permissions macOS asks for.
- Where recordings are saved, and how to tell one is in progress.
- Crop and resize with VideoToolbox instead of NVENC.
- Paths, the state and settings folders, and how the app is installed (no
  Setup.exe).

## Tasks

- [ ] Find out what can be automated, and with which permissions
- [ ] Decide the scope after issue 29
