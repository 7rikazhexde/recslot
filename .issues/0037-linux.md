---
id: 37
title: Support Linux (Ubuntu)
status: open
labels: [enhancement]
created: 2026-12-25
---

## Summary

recslot runs on Windows and macOS. On Ubuntu the window opens already, but nothing can be recorded:
the ffmpeg recorder needs `gfxcapture` and NVENC, and the default recorder is NVIDIA App.

## Decided (2026-12-25)

- **Wayland and X11**: the standard desktop of Ubuntu 26.04 runs on Wayland only, so X11 alone would
  leave it out.
- **ffmpeg writes the file** on both. On Wayland, PipeWire and GStreamer hand it the picture, as ffmpeg
  has no input for that.
- **No NVIDIA App** on Linux.

## Found out

ffmpeg's source was read on 2026-12-25 (after 9.1). The trials ran on Ubuntu 24.04 in a container, with a
made-up display and no GPU, and with small test windows.

| | X11 | Wayland (Mutter, GNOME's compositor) |
| --- | --- | --- |
| ffmpeg's `x11grab` | Picture is good | Black: the windows are missing |
| PipeWire and GStreamer | Not tried | Picture is good (one picture, not a video) |
| One window | The parts under another window are black; an error when minimized | Not tried |
| Choosing | recslot's own list can work | A dialog of the system, which recslot cannot skip the first time |

- The sound of the whole PC was recorded with ffmpeg's `pulse` input, from the monitor of the output.
  PulseAudio was used; Ubuntu now has PipeWire in its place, which was not tried.
- **The dialog** (`org.freedesktop.portal.ScreenCast`) offers a window or an entire screen. After "Remember
  this selection", a second program started the same screen with the `restore_token` and no dialog. The
  token works once: each start returns the next one, which has to be saved.
- The windows on X11 were tried without a compositor. With one, a covered window may be complete.
- **Window on Wayland**: GNOME sends a window in a picture as large as the screen; the rest is transparent
  and is cut off.
- **Still screen on Wayland**: GStreamer must end by itself, and only one may read at a time. Otherwise GNOME
  gives the next one no picture until something moves.
- Tests on Linux: 1770 passed, 21 skipped, 1 failed. `find_recording_file` reads `st_birthtime`, which
  Python does not have there.

## Decided while building

- **The token** is kept in the state folder, with file mode 0600 from the start. It gives access to the
  screen without asking, so it must be readable by the user only, and must never be in a log or a bug report.
- **The portal** is used through `jeepney`, which is pure Python: `python3-gi` of Ubuntu is not visible to a
  Python installed by uv.
- **The dialog** comes when reserving, not at the start of the recording, when nobody may be there.
- **The sound** is that of the whole PC at first, also for a window.
- **The encoder** without an NVIDIA GPU is libx264, at 30 pictures a second (see also issue 29).

## Limits

- On X11, a recording ends when its window is made smaller or minimized, as `x11grab` then fails.
- On Wayland, a minimized window is not noticed.
- The webhook URL and the bot token cannot be saved from the window; they come from environment variables.

## Tasks

Start from `main` after pull requests 36 and 37, which change the same files.

- [x] Try the picture on X11 and Wayland, and the sound
- [x] Try the dialog and starting again without it (an entire screen)
- [x] Fix `st_birthtime`, and run the tests on Ubuntu in CI
- [x] Offer only ffmpeg on Linux, with a default recording folder
- [x] Record on X11: a display and a window, with sound
- [x] Record on Wayland: the dialog, the saved choice, a display and a window, with sound
- [x] Encode without NVENC
- [x] Keep the PC awake while recording
- [x] The window: the recorder form
- [ ] The window: the taskbar icon, choosing files
- [x] CLI options and messages (en/ja)
- [x] Documentation (en/ja): requirements, packages to install, limits

## To check

- [x] In a container: a recording on X11 and on Wayland, with sound
- [ ] On WSL2: the window, crop and resize. Recording is not checked there, as it has no Ubuntu desktop
- [ ] On Ubuntu 26.04 in a virtual machine or from a USB drive, before a release: a reservation from start to
  end, picture and sound in step, the dialog after a restart, a locked screen
