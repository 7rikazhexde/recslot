---
title: Using a Mac
---

On a Mac, recslot records with ScreenCaptureKit, a part of macOS. NVIDIA App, a hotkey and an NVIDIA GPU
are not needed. This works from the version after 0.8.0.

## What you need

| | What for |
| --- | --- |
| A Mac with Apple silicon and macOS 15 or later | Recording |
| Python 3.12 or later | Running recslot. [uv](https://docs.astral.sh/uv/) installs it if it is missing |
| `ffmpeg` and `ffprobe` | Crop and resize only |

## Install

There is no installer for a Mac. This installs the GUI and the CLI with uv.

```bash
uv tool install "recslot[gui]"
```

This installs ffmpeg with [Homebrew](https://brew.sh/).

```bash
brew install ffmpeg
```

This opens the GUI.

```bash
recslot-gui
```

## Allow the recording

The first time, macOS asks whether the screen may be recorded. The permission belongs to the app that
starts recslot, such as Terminal.

1. Open **System Settings** > **Privacy & Security** > **Screen & System Audio Recording**.
2. Allow the app that starts recslot.
3. Quit that app, and open it again.

## Record

In the GUI, choose **Screen** or **Window**, set the times and press **Start reservation**.

In the CLI, this records the whole main display from 21:00 to 22:30.

```bash
recslot run --start 21:00 --end 22:30
```

This records one window for 30 minutes. You choose it from a list.

```bash
recslot run --now --duration 30m --window
```

- **Sound**: all sources that are playing for a display, and that app only for a window. With several
  windows or tabs of the same app, all of them are heard.
- **Recording folder**: `$HOME/Movies/recslot` at first.
- **Sleep**: the Mac and its display stay awake while recslot waits and records. Closing the lid still
  puts a laptop to sleep. Do not lock the screen: a locked Mac may not be recorded.
- **Black picture**: if the picture is all black for 3 seconds before the start, nothing is recorded.
  Videos that forbid recording show up as black.
- **Closed window**: if the window is closed while it is recorded, the recording ends and is saved up to
  there.

## Mute the Mac while recording

Tick **Mute the Mac while recording** in the GUI, or add `--mute`. The speakers are silent, but the
recording has the sound. It comes back when the recording ends, also if recslot is ended by force.

```bash
recslot run --now --duration 30m --mute
```

To do so every time, set it in the [configuration file](/recslot/settings/config-file/#recorder).

```toml
[recorder]
mute = true
```

## Crop and resize

They work as on Windows, but with the media engine of the Mac (VideoToolbox) instead of an NVIDIA GPU. If
that is not possible, the CPU does everything. `--crf` works, and `--nvenc-preset` has no effect. A
result wider than 4096 pixels is saved as H.265.

## Where things are

| | Where |
| --- | --- |
| Settings | `$HOME/.config/recslot/config.toml` |
| Discord webhook URL and bot token | The keychain, under the name `recslot` |
| State of a reservation | `$HOME/.local/state/recslot` |
| The window's app, made again when needed | `$HOME/Library/Caches/recslot` |

`/status` on Discord is answered by one computer only. To use it on two computers at the same time, make a
bot for each.
