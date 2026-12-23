---
id: 30
title: Support macOS
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

recslot runs on Windows only. On a Mac the recorder, the encoder and several parts of the
window differ. The target is a MacBook Air with an M5 chip.

## Decided (2026-12-23)

- **Recorder**: ScreenCaptureKit, called from Python with pyobjc. Not QuickTime Player:
  its New Screen Recording can open the toolbar of the Screenshot app, which would have to
  be clicked by a script, and it records the sound of the Mac only from macOS 27.
- **Supported Macs**: Apple silicon with macOS 15 or later. `SCRecordingOutput`, which
  writes the file itself, starts there.
- **ffmpeg**: only for crop and resize, with VideoToolbox instead of NVENC. For recording
  it has no `gfxcapture` on a Mac: `avfoundation` takes whole displays, and the sound of
  the Mac needs a virtual device.
- **Mouse pointer**: not recorded. The trial leaves it out unless `--cursor` is given.
- **Pictures a second**: 60 unless chosen otherwise. 30 looked fine too, and recordings on
  the Mac will be shorter than 8 hours.
- **Limitation**: do not resize the window while recording. It is not prevented, only
  documented.
- **Installation**: uv or pip first. An app needs a paid Apple developer account to be
  signed and notarized.
- **Windows stays as it is**: parts for one system are kept apart, and the Windows tests
  must pass after every step.

## Branches

- Work on macOS stays on `feature-issue-30-macos-trial` (a draft pull request). `main`
  holds the Windows version, which is released from there.
- Nothing is merged into `main` before it was checked on the Mac and the user agreed.
- Changes of `main` are merged into this branch from time to time, not the other way.

## Trial

`scripts/macos/sck_trial.py` is not part of recslot. It needs [uv](https://docs.astral.sh/uv/)
and a clone of this repository on the Mac.

Show whether recording is allowed, and ask for the permission:

```sh
uv run scripts/macos/sck_trial.py permission
```

List the displays and windows:

```sh
uv run scripts/macos/sck_trial.py list
```

Record the display for 10 seconds to `~/Movies/recslot-trial`:

```sh
uv run scripts/macos/sck_trial.py record --display 1 --seconds 10
```

Record one window, with the number from the list:

```sh
uv run scripts/macos/sck_trial.py record --window NUMBER --seconds 10
```

Run once on GitHub's macOS 26 runner (Apple silicon, 2026-12-23), where recording is
allowed already: a display with sound (12 s, MP4), a display without sound (4 s, MOV) and
a window with sound (5 s, MP4) were saved with the right length. Nobody looked at the
pictures or listened to the sound.

Checked on the MacBook Air (M5) by the user, 2026-12-23:

- A display with sound: 10.00 s saved, 2940 x 1912, 3.2 MB, started within 0.2 s.
- **Sound while the Mac is muted**: recorded, with Apple Music playing and the speakers
  as the output. A virtual device such as BlackHole is not needed.
- **The permission** belongs to the program that starts the script (Terminal), not to
  Python.
- **A window with sound** (Safari with YouTube, 20 s, muted): only the picture and the sound
  of Safari. Music, playing at the same time, was not recorded, and neither was its window
  when it covered Safari. The mouse pointer was, over the covered window too.
- **A window closed while recording**: macOS stops the stream with
  `SCStreamErrorNoCaptureSource` (-3815) and the file is saved up to there (46.00 s).
  recslot should report this as an early end, not as a failure.
- **A window minimized while recording**: the recording goes on, and the file hardly grows
  meanwhile (6 MB in 10 s instead of 35 MB). The user saw a short flash.
- **Size**: about 28 Mbit/s for a playing video at 1470 x 1716 and up to 60 pictures a
  second, so about 100 GB for 8 hours.
- **A window resized while recording**: a grey area shows for a moment, until the page fills
  the new size.
- **Picture and sound**: nothing else stood out to the user, with 30 and with 60 pictures a
  second.

To check on the Mac:

- [x] The permission: which app macOS asks for
- [x] A display with sound: picture and sound
- [x] A window with sound: only the sound of that app
- [ ] Two windows of the same app: whose sound is recorded
- [x] A window that is covered while recording
- [ ] The mouse pointer is not in the picture
- [x] A window that is closed while recording
- [x] A window that is resized or minimized while recording
- [x] The picture with 30 pictures a second
- [ ] A protected video: black, or refused
- [ ] Ctrl+C: the file can be played
- [ ] An hour or more: size, sound in step at the end, sleep prevented
- [ ] The monthly question about the permission: does it stop a recording that is planned

## Steps

- [x] Find out what can be automated, and with which permissions
- [x] Write the trial
- [ ] Check the trial on the Mac
- [ ] Let recslot start on a Mac: keep the parts that need Windows apart (key sending,
      window list, sound, sleep, files in use, taskbar, folders for settings and state)
- [ ] CLI: record a display or a window
- [ ] Choice: mute the Mac while recording, and put the sound back afterwards (also after
      an error)
- [ ] Crop and resize with VideoToolbox
- [ ] GUI
- [ ] CI on a macOS runner
- [ ] Documentation (en/ja)

## For a session on the Mac

Settings, notes and the memory of the Windows PC are not in this repository. This file is
the handover: start with "To check on the Mac" and write the results here. Never commit
recordings, window titles, tokens or the settings file.
