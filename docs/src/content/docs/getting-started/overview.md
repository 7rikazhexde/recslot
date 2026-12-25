---
title: Overview
---

recslot is a Python tool that schedules screen recordings, then crops and resizes them with ffmpeg.
It runs on Windows, macOS (from version 0.9.0) and Linux (Ubuntu, from version 0.11.0).

## Features

- **Scheduled recording**: records the screen at the times you set
- **Crop and resize**: cuts the part you need out of a video and makes it smaller
- **Discord notifications**: tells you when a recording starts and ends (optional)
- **`/status` on Discord**: shows the state of a recording while you are away (optional, GUI only)

These are the main differences between the systems.

| | On Windows | On macOS | On Linux |
| --- | --- | --- | --- |
| Recorder ([how to choose](/recslot/getting-started/recorders/)) | NVIDIA App or ffmpeg | ScreenCaptureKit, a part of macOS | ffmpeg |
| [Silent speakers while recording](/recslot/getting-started/recorders/#silence-the-speakers-while-recording) | No | Yes | No |
| Crop and resize use | An NVIDIA GPU | The media engine of the Mac (VideoToolbox) | An NVIDIA GPU if there is one, else the CPU |

## Requirements

### On Windows

| What you need | What for |
| --- | --- |
| Windows 10 or 11 | Running recslot |
| An NVIDIA GPU | Recording, crop and resize |
| [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) | Recording with NVIDIA App |
| `ffmpeg` and `ffprobe` ([how to set up](/recslot/getting-started/installation/#ffmpeg)) | Crop and resize (5.1 or later), recording with ffmpeg (8.1 or later with `gfxcapture`) |
| Python 3.12 or later | Installing with uv or pip (the installer includes it) |

### On macOS

| What you need | What for |
| --- | --- |
| A Mac with Apple silicon and macOS 15 or later | Running recslot, recording |
| `ffmpeg` and `ffprobe` ([how to set up](/recslot/getting-started/installation/#ffmpeg)) | Crop and resize |
| Python 3.12 or later | Running recslot |

### On Linux

| What you need | What for |
| --- | --- |
| Ubuntu 24.04 or later (64-bit PC), with its standard desktop | Running recslot, recording |
| `ffmpeg` and `ffprobe`, and GStreamer on Wayland ([how to set up](/recslot/getting-started/installation/#ffmpeg)) | Recording, crop and resize |
| Python 3.12 or later | Running recslot |

An NVIDIA GPU is not needed. With one, recslot records 60 pictures a second; without one, the CPU does
the work, at 30 pictures a second.

:::note[Linux support is experimental]

- **Supported**: the standard desktop of Ubuntu (GNOME), with Wayland or X11. Other distributions and desktops
  are not supported.
- **Possible problems**: recslot has not been verified on a physical Ubuntu PC yet. Make a short recording before
  an important one.
- **WSL**: Windows Subsystem for Linux cannot be used for recording, as it has no Ubuntu desktop.

:::

## Distribution

| | On Windows | On macOS and Linux |
| --- | --- | --- |
| GUI package | [Installer](https://github.com/7rikazhexde/recslot/releases/latest) (exe), or [PyPI](https://pypi.org/project/recslot/) package | [PyPI](https://pypi.org/project/recslot/) package |
| Open the GUI | Start menu, or the `recslot-gui` command | `recslot-gui` command |
| CLI package | [PyPI](https://pypi.org/project/recslot/) package | [PyPI](https://pypi.org/project/recslot/) package |
| Run the CLI | `recslot` command | `recslot` command |

The GUI and the CLI share their settings.

## Examples

### GUI

Set the times and the processing in the form, then press **Start reservation**.
See [Using the GUI](/recslot/gui/overview/) for details.

**On Windows**:

![The recslot window during a recording: the form on the left, the countdown and the list of videos on the right.](../../../assets/screenshots/gui-en.png)

**On macOS**:

![The recslot window on macOS during a recording. The form has fields for the recorder, what to record and the sound.](../../../assets/screenshots/mac-gui-en.png)

### CLI

`recslot run` schedules a recording. This example uses `--dry-run` to go through it without recording.
See [Schedule a recording](/recslot/cli/run/) for details.

![A terminal running recslot run, with the log of the start and the stop.](../../../assets/screenshots/cli-run.png)

## Workflow

| | NVIDIA App on Windows | ffmpeg on Windows, macOS and Linux |
| --- | --- | --- |
| 1. Check | Checks whether [a recording is already running](/recslot/reference/notes/#estimating-whether-a-recording-is-in-progress) | Checks whether [the screen can be recorded](/recslot/getting-started/recorders/#when-it-cannot-record) |
| 2. Start | Sends the recording hotkey at the start time | recslot starts recording at the start time |
| 3. Stop | Sends the hotkey again at the stop time | recslot stops recording at the stop time |
| 4. Find the video | Finds the new file in NVIDIA App's gallery folder | Uses the file it saved |
| 5. Crop and resize | Runs ffmpeg and saves a new file. The recording is kept | The same |

NVIDIA App's hotkey is a toggle: the same key starts and stops a recording. That is why step 1 comes first.
