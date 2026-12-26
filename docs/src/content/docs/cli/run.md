---
title: Schedule a recording (recslot run)
---

`recslot run` starts recording at the time you give, and stops at the end time or after the duration. The
recorder depends on the system.

- **On Windows**: it sends the recording hotkey (`Alt+F9` by default) to NVIDIA App to start, and sends it
  again to stop. With `--recorder ffmpeg`, or when you choose what to record with `--window` or `--display`,
  it records with ffmpeg.
- **On macOS**: it records with ScreenCaptureKit. No hotkey is used.
- **On Linux**: it records with ffmpeg. No hotkey is used.

See [Choose the recorder](/recslot/getting-started/recorders/#choose-what-to-record-in-the-cli) for what to
record and the sound.

:::caution[NVIDIA App's hotkey is a toggle]
recslot cannot read NVIDIA App's state. If a recording is already running when the start
hotkey is sent, that recording stops instead of starting. So right before the start, recslot
estimates whether a recording is in progress and, if one seems to be, asks whether to continue.
See [Important notes](/recslot/reference/notes/) for how the estimate works.
:::

## Examples

Unless noted, the examples work the same on Windows, macOS and Linux.

### Give a start and an end time

Start recording at 21:00 and stop at 22:30.

```sh
recslot run --start 21:00 --end 22:30
```

### Give a start time and a duration

Record for 90 minutes from 21:00. Write the duration as `90m`, `1h30m`, `45s` or `2h`.

```sh
recslot run --start 21:00 --duration 90m
```

### Start now

`--now` starts recording without waiting. This records for 1 hour 30 minutes from now.

```sh
recslot run --now --duration 1h30m
```

### Record past midnight

An end time before the start time is taken as the next day. This records from 23:30 to 1:00 the
next day.

```sh
recslot run --start 23:30 --end 01:00
```

### Match NVIDIA App's hotkey (Windows)

If you changed NVIDIA App's hotkey, give the same key with `--hotkey`. This records for 30 minutes
from 21:00, and starts and stops with `Ctrl+Shift+F9`.

```powershell
recslot run --start 21:00 --duration 30m --hotkey ctrl+shift+f9
```

Add `--stop-hotkey` if the recorder stops with a different key. To use the same key every time,
put it in `hotkey` in the configuration file (see [Configuration file](/recslot/settings/config-file/)).

### Try it without recording

`--dry-run` records nothing and logs when the recording would start and stop. With NVIDIA App, no keys are
sent. This tries a 30-minute reservation from 21:00.

```sh
recslot run --start 21:00 --duration 30m --dry-run
```

### Leave a margin around the recording

`--margin` starts recording that much earlier and stops that much later.
NVIDIA App takes a moment to react to a hotkey; in testing, a recording came out about 0.25 seconds
shorter than asked. A margin of about `1s` records the whole period. This starts 1 second before 21:00
and stops 1 second after 22:30.

```sh
recslot run --start 21:00 --end 22:30 --margin 1s
```

With `--now` the start cannot move earlier, so only the stop is delayed.

### Move the recording and process it

`--output` moves this run's recording to a folder once it has finished. `--crop` and
`--resize-width` then crop and resize the moved recording. This moves the recording to
a `recordings` folder, crops it to the preset `ip`, then resizes it to a width of 640.

- **On Windows**:

  ```powershell
  recslot run --start 21:00 --duration 30m --output D:\recordings --crop ip --resize-width 640
  ```

- **On macOS and Linux**:

  ```sh
  recslot run --start 21:00 --duration 30m --output "$HOME/recordings" --crop ip --resize-width 640
  ```

See [Crop and resize videos](/recslot/cli/crop-and-resize/) for how to register presets and how
the outputs are named.

### Keep the log in a file

`--log-file` appends the console log to a file as well. This records for 30 minutes from 21:00 and keeps the log
in `recslot.log` in your home folder.

- **On Windows**:

  ```powershell
  recslot run --start 21:00 --duration 30m --log-file "$env:USERPROFILE\recslot.log"
  ```

- **On macOS and Linux**:

  ```sh
  recslot run --start 21:00 --duration 30m --log-file "$HOME/recslot.log"
  ```

## Options

### Common options

| Option | Description |
| --- | --- |
| `--start HH:MM[:SS]` | Start time (local time). Mutually exclusive with `--now` |
| `--now` | Start recording immediately |
| `--end HH:MM[:SS]` | Stop time. Mutually exclusive with `--duration` |
| `--duration` | Recording length: `90m`, `1h30m`, `45s`, `2h` |
| `--window [TITLE]` | Title of the window to record; a part is enough. Without a title, choose it from a list. Mutually exclusive with `--display` |
| `--display NUMBER` | Number of the display to record (default: the main one) |
| `--sound`, `--no-sound` | Whether the sound is recorded (default: the configuration file, else yes). Not used with NVIDIA App |
| `--watch-dir PATH` | Folder to save recordings in. With NVIDIA App, it tells recslot where NVIDIA App saves (see [Recording folder](/recslot/settings/recording-folder/)) |
| `--output DIR` | After the run, move this run's recordings from the recording folder to `DIR` |
| `--dry-run` | Record nothing; only log when the recording would start and stop |
| `--lead` | Seconds of countdown shown before the start (default 10) |
| `--margin DURATION` | Start this much earlier and stop this much later: seconds (`2`, `1.5`) or a duration (`2s`). Default `0` |
| `--log-file PATH` | Also append the log to a file |
| `--no-notify` | Do not send Discord notifications for this run |
| `--crop PRESET` | After the run, crop each new recording to a preset from `[crop.presets]` (see [Crop and resize videos](/recslot/cli/crop-and-resize/)), or `auto` to detect the rectangle in each recording (see [Find the crop area](/recslot/cli/detect-crop/)). Ignored when no presets are registered |
| `--resize-width PIXELS` | After the run, resize each new recording to this width, keeping the aspect ratio. Works alone or together with `--crop` (one pass) |

### Windows only

| Option | Description |
| --- | --- |
| `--recorder` | The recorder: `nvidia` or `ffmpeg` (default: the configuration file, else `nvidia`) |
| `--hotkey` | Hotkey that starts and stops NVIDIA App (default `alt+f9`) |
| `--stop-hotkey` | Use a different hotkey for stopping (defaults to `--hotkey`) |
| `--yes` | Continue without asking even if a recording seems to be in progress |

### macOS only

| Option | Description |
| --- | --- |
| `--mute`, `--no-mute` | Whether the speakers of the Mac are silent while recording. The recording has the sound (default: the configuration file, else no) |

### Linux only

| Option | Description |
| --- | --- |
| `--choose-screen` | Ask again which screen to record, instead of taking the one chosen last. For Wayland |

On Wayland, `--window` takes no title and `--display` cannot be used (see [Choose what to record in the CLI](/recslot/getting-started/recorders/#choose-what-to-record-in-the-cli)).

## How times are handled

- A `--start` in the past is an error, unless it is at most 60 seconds ago, in which case
  recording starts immediately.
- An `--end` at or before the start is taken as the next day.
- A recording length of zero or less, or over 24 hours, is an error.
- With `--duration`, the length counts from when the recording actually starts, so a late start
  does not shorten the recording. With `--end`, the stop time is fixed.

:::caution[Keep the PC and the terminal running]
Do not close the terminal running `recslot run` during a recording. With NVIDIA App the stop hotkey is not
sent, so the recording goes on. With ffmpeg on Windows, and on macOS and Linux, the recording may not be saved
properly. To end a run early, use [`recslot stop`](/recslot/cli/stop-and-status/).
:::

## Where the log goes

`recslot run` writes its log to the console. This is one with NVIDIA App:

```text
[2026-12-11 21:00:00] START hotkey sent (alt+f9)
[2026-12-11 22:30:00] STOP hotkey sent (alt+f9)
```

While waiting it shows a countdown, and while recording the remaining time, on one updating line.
While `run` is active, the computer and its display are kept awake. Closing the lid still puts a laptop to
sleep.

In terminals that support links, such as Windows Terminal, the paths of the recording folder and of
finished videos are underlined links. A link never plays the video. What it does depends on the terminal:

- **Windows Terminal**: Ctrl+click opens Explorer with the video selected. Explorer can open in front of
  the terminal or behind it. If you do not see it, choose Explorer on the taskbar.
- **Terminal of macOS**: a URL such as `file:///.file/id=6571367.96720/` is on the line below the path.
  ⌘-double-click it, or choose "Open URL" from its right-click menu, to open the Finder with the video
  selected. The URL may stop working when the Mac restarts.
- **Other terminals**: only the folder is opened.

The links that select a video work for the newest 50. There are no links when connected over SSH. Where links
do not work, [`recslot show`](/recslot/cli/show/) shows the last video.

Pointing at a link can show the full path, with your user name. The log text and the `--log-file`
file show the home folder as a variable.

The log is kept in a file only with `--log-file`; without it, the log is gone when the terminal
closes. Each run appends to the `--log-file` file.

:::note[You can delete the log file at any time]
recslot never reads the `--log-file` file back, and never deletes or trims it. Delete it by hand
whenever no `recslot run` is running. For the other files recslot makes, and whether they can be
deleted, see [Files recslot makes](/recslot/settings/config-file/#files-recslot-makes).
:::

## Exit codes

- **0**: the recording finished (including when stopped with `recslot stop` while recording)
- **1**: error, including when a hotkey could not be sent to NVIDIA App (see [When the hotkey cannot be sent](/recslot/reference/notes/#when-the-hotkey-cannot-be-sent)) or when recslot itself could not record (see [When it cannot record](/recslot/getting-started/recorders/#when-it-cannot-record))
- **2**: invalid arguments
- **3**: cancelled before the recording started, including when the end time passed first
- **4**: the recording had stopped before recslot stopped it (see [When a recording stops early](/recslot/reference/notes/#when-a-recording-stops-early))
- **130**: interrupted with Ctrl+C
