---
id: 29
title: Choose the recorder (NVIDIA App, ffmpeg, ...) on Windows
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

recslot works with NVIDIA App only. The GUI field for the recording folder was
removed in 0.7.0: typing a folder there did not change where NVIDIA App saves,
so the run waited for a recording that never came. Other recorders (ffmpeg,
others with a hotkey) would need that folder again, and each recorder differs in
how it starts, stops and where it saves.

## Proposal

- A drop-down chooses the recorder. NVIDIA App stays the default.
- The recording folder field comes back only for a recorder other than NVIDIA
  App. The order of choice stays: the field (or `--watch-dir`), NVIDIA App's
  setting, then `watch_dir` in `config.toml`.
- The GPU and the encoder are detected on their own, apart from the recorder,
  so the choices do not multiply.
- Scope: Windows, with and without an NVIDIA GPU. macOS (QuickTime) is a
  separate issue.

## What depends on the recorder

| Item | Now | To decide |
| --- | --- | --- |
| Start and stop | NVIDIA App's hotkey (Alt+F9) sent with SendInput | ffmpeg: recslot starts and stops the process itself |
| Recording folder | Read from NVIDIA App's setting | Read or typed, per recorder |
| Recording in progress | A file that keeps growing in the folder | ffmpeg: the process recslot started |
| Crop and resize | ffmpeg, with NVENC when there is an NVIDIA GPU | Encoders and defaults without a GPU, and with AMD or Intel GPUs |
| Installer | Setup.exe for Windows | Unchanged on Windows |

## Decided (2026-12-22)

- Two recorders: NVIDIA App (the default) and ffmpeg.
- The GUI offers the recorder in a drop-down, not in buttons side by side: more
  recorders (such as QuickTime, issue 30) may follow.
- ffmpeg records the whole screen or one window.
- The windows are offered in a list that follows windows being opened and closed.
- The first version records the sound too: for a window, the sound of that program
  only; for the whole screen, the sound of the whole PC.
- Some windows can only be captured as black. recslot tells this before the
  recording: it warns, does not record and saves no file.
- The layout of the form (recorder, screen or window, list, sound, folder) is agreed.
- Crop and resize stay as they are: they work on the recorded file.
- Recording with ffmpeg needs a build with the `gfxcapture` filter (ffmpeg 8.1 or
  later). It becomes part of the requirements and the installation steps when this
  is released. Crop and resize alone keep their requirement (5.1 or later).

## Found out

- `gfxcapture` (Windows.Graphics.Capture) captures a window by its handle, and a
  monitor. When the window closes, the capture ends.
- The size of the video is fixed when the recording starts. A window resized later
  is cropped or padded unless `resize_mode` says otherwise.
- Tried with ffmpeg 9.1: a window of its own (ffplay) was recorded with `gfxcapture`
  and `h264_nvenc` at 640x360, 30 fps. Crop, resize and detect-crop work with 9.1.
- ffmpeg has no input for the sound the PC plays (no WASAPI). DirectShow devices
  such as a stereo mix work where the PC has one.

### Trials with ffmpeg 9.1 (2026-12-22, a test window, 640x360, 30 fps)

| The window is | Result |
| --- | --- |
| Covered by another window | Recorded as usual |
| Resized | The size of the video stays. `resize_mode=scale_aspect` fits the window in |
| Minimized | No frames come. ffmpeg does not react to `q` until the window is restored; then it goes on, and the length is right |
| Closed | ffmpeg ends, often with an access violation (0xC0000005) |
| Protected from capture | Every pixel is black (`SetWindowDisplayAffinity`) |

- A window whose picture does not change gives no frames either, just like a minimized
  one: a constant frame rate wrote nothing at all, and `q` did not work.
- So the pictures are written as they come to MPEG-TS, which stays readable when ffmpeg
  is ended by force, and the sound to a file of its own. Both become one MP4 at the end
  without encoding again. This replaces the fragmented MP4 tried first.
- WASAPI process loopback (`ActivateAudioInterfaceAsync`, called with ctypes, no new
  package) took one program's sound only, without the other program's. Excluding a
  process instead gives the whole PC. A silent program still delivers samples, which
  helps to keep the sound in step. Excluding recslot also excludes its child processes.
- Picture and sound were 13 to 32 ms apart in an 8 s recording of a flash and a beep.

### The oldest Windows version (2026-12-24)

From the documentation of Microsoft and the source of ffmpeg; nothing was tried on an old version.

- **Picture**: Windows 10 version 1903 (build 18362). `gfxcapture` takes a window with
  [`CreateForWindow`](https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createforwindow),
  which starts there. Without the newer parts, such as hiding the border, ffmpeg only warns.
- **Sound**: Microsoft names build 20348 for
  [process loopback](https://learn.microsoft.com/en-us/windows/win32/api/audioclientactivationparams/ns-audioclientactivationparams-audioclient_process_loopback_params).
  Windows 10 ends at build 19045, so there the sound is not promised. If Windows does not give it,
  recslot records without sound and notifies.

## How it works now

| Case | What recslot does |
| --- | --- |
| Window missing or minimized at the start | Does not record, and notifies |
| Black for 3 s before the start | Does not record, and notifies. With a crop preset only its area is looked at. A round corner (8 px at the edge) does not count |
| Minimized during the recording | Warns and goes on: the picture stands still, the sound is recorded |
| Closed during the recording | Saves what was recorded, and notifies |
| No sound from Windows | Records without sound, and notifies |
| recslot is ended by force | ffmpeg ends too. The parts stay in the folder |

- CLI: `--recorder`, `--window`, `--display`, `--sound` / `--no-sound` and `recslot windows`.
- `--window` alone, or a title that several windows have, asks for a number from a list since
  2026-12-23 (on the branch of issue 30, not released). Before, the window in front was taken.
- `config.toml`: `[recorder]` with `name`, `folder` and `sound`.
- The first version needs an NVIDIA GPU.

## Open

- A protected video inside a browser window is black only in its own area, so the look
  before the start does not notice it unless a crop preset names that area (issue 33).
- A picture that turns black later is not noticed (issue 33).
- Not tried: a recording of an hour or more.

## Tasks

- [x] Try `gfxcapture` with ffmpeg 8.1 or later: covered, minimized, resized and closed windows
- [x] Record the sound in step with the picture
- [x] Look for a black picture before the start: warn, do not record, save nothing
- [x] Check at the start that ffmpeg has `gfxcapture`, and say what to install if not
- [x] Start and stop ffmpeg from recslot, also when it does not react
- [x] GUI: recorder drop-down, screen or window, the live list of windows, and the folder field
- [x] CLI options and `config.toml` keys for the recorder
- [x] Tests
- [ ] Try what is listed under Open
- [x] Documentation (en/ja), with the requirements and the ffmpeg installation steps
- [ ] Pictures of the GUI in the docs, with the recorder drop-down (at the release)
- [ ] Checks by the user in the real window
  - [x] A browser video: picture, sound and sync
  - [x] Sound of another program (VLC) is left out of a browser recording
  - [x] Another window of the same browser is heard too: sound is taken per program, so this is a limit, written in the docs
  - [x] Whole screen with the sound of the PC
  - [x] Two different browsers (Brave and Chrome): only the chosen one is heard
  - [x] The list of windows follows windows and page titles
  - [x] NVIDIA App as before
  - [x] A protected video: refused in full screen; recorded with a black area inside a page (issue 33)
  - [ ] An hour or more
- [x] The recorder in `recslot status` and in `/status` on Discord (no window title)
- [ ] Encoder detection without an NVIDIA GPU (a later version)
