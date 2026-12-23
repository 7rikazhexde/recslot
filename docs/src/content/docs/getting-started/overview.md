---
title: Overview
---

recslot is a Python tool for Windows that schedules recordings with NVIDIA App or ffmpeg, then crops and
resizes them with ffmpeg.

## Features

- **Scheduled recording**: records the screen with NVIDIA App or ffmpeg at the times you set ([Choose the recorder](/recslot/getting-started/recorders/))
- **Crop and resize**: cuts the part you need out of a video and makes it smaller
- **Discord notifications**: tells you when a recording starts and ends (optional)
- **`/status` on Discord**: shows the state of a recording while you are away (optional, GUI only)

## Distribution

| | GUI | CLI |
| --- | --- | --- |
| Package | [Windows installer](https://github.com/7rikazhexde/recslot/releases/latest) (exe) | [PyPI](https://pypi.org/project/recslot/) package |
| Launch | Start menu | `recslot` command |

Both have the same features and share their settings.

## Examples

### GUI

Set the times and the processing in the form, then press **Start reservation**.
See [Using the GUI](/recslot/gui/overview/) for details.

![The recslot window during a recording: the form on the left, the countdown and the list of videos on the right.](../../../assets/screenshots/gui-en.png)

### CLI

`recslot run` schedules a recording. This example uses `--dry-run` to go through it without sending keys.
See [Schedule a recording](/recslot/cli/run/) for details.

![A terminal running recslot run, with the log of the start and the stop.](../../../assets/screenshots/cli-run.png)

## Workflow

This is how a recording with NVIDIA App goes. With ffmpeg there is no hotkey: recslot runs ffmpeg itself.

| | What recslot does | Details |
| --- | --- | --- |
| 1. Check | Checks whether a recording is already running | [Important notes](/recslot/reference/notes/) |
| 2. Start | Sends NVIDIA App's recording hotkey at the start time | [Schedule a recording](/recslot/cli/run/) |
| 3. Stop | Sends the hotkey again at the stop time | [Schedule a recording](/recslot/cli/run/) |
| 4. Find the video | Finds the new file in NVIDIA App's gallery folder | [Recording folder](/recslot/settings/recording-folder/) |
| 5. Crop and resize | Runs ffmpeg on the GPU and saves a new file. The recording is kept | [GUI](/recslot/gui/crop-and-resize/), [CLI](/recslot/cli/crop-and-resize/) |

The hotkey is a toggle: the same key starts and stops a recording. That is why step 1 comes first.

## Requirements

This is for Windows. For a Mac, see [Using a Mac](/recslot/getting-started/macos/).

| | What for |
| --- | --- |
| Windows 10 or 11 | Running recslot |
| [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) and an NVIDIA GPU | Recording with NVIDIA App |
| `ffmpeg` and `ffprobe` on `PATH` ([how to set up](/recslot/getting-started/installation/#ffmpeg)) and an NVIDIA GPU | Crop and resize (ffmpeg 5.1 or later), recording with ffmpeg (8.1 or later with `gfxcapture`) |
| Python 3.12 or later | CLI only (the exe includes it) |
