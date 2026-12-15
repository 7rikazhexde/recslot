# 🎬 recslot

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
  <img alt="recslot" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
</picture>

<p align="center">
<a href="https://github.com/7rikazhexde/recslot/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"/></a>
<a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" alt="Python 3.12+"/></a>
<img src="https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white" alt="Platform: Windows"/>
<a href="https://flet.dev"><img src="https://img.shields.io/badge/GUI-Flet-5c6bc0" alt="GUI: Flet"/></a>
<img src="https://img.shields.io/badge/i18n-ja%20%7C%20en-informational" alt="i18n: ja | en"/>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/pre-commit/pre-commit"><img src="https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white" alt="pre-commit"/></a>
</p>

[日本語版 README](https://github.com/7rikazhexde/recslot/blob/main/README.ja.md)

`recslot` is a small Windows command-line tool for scheduled screen recording.
At the start time it sends NVIDIA App's "start recording" hotkey, and at the stop time
(or after a given duration) it sends the "stop recording" hotkey.

recslot currently works with [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/)
only: it sends NVIDIA App's record hotkey (`Alt+F9` by default, the hotkey can be changed to
match NVIDIA App's setting) and watches NVIDIA App's gallery folder for the recordings.

Features:

- Scheduled recording with a start time and either a stop time or a duration
- Before starting, a check for a recording that is already running (with a confirmation prompt)
- Stopping a waiting reservation or a running recording from another terminal
- Showing the current state

Only the Python standard library is used (`ctypes` for the Win32 API, `tomllib` for the config file).

## 📋 Requirements

- Windows 10 / 11
- Python 3.12 or later
- [uv](https://docs.astral.sh/uv/)
- [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) with its recording hotkey
  enabled (so an NVIDIA GPU). recslot sends that hotkey and reads NVIDIA App's gallery location
  to find the recordings (see [Recording folder](#-recording-folder)).
- For crop and resize only: `ffmpeg` (5.1 or later) and `ffprobe` with NVENC/CUDA support on
  `PATH`

## 📦 Installation

Run from the project folder without installing:

```powershell
uv run recslot --help
```

Or install it as a command-line tool:

```powershell
uv tool install .
recslot --help
```

## 🖥️ GUI

recslot also has a window where the same options are set in a form. The GUI is optional: it needs
the `gui` extra ([Flet](https://flet.dev)), and the command line works without it.

```powershell
uv run --extra gui recslot gui
```

Or install it with the GUI:

```powershell
uv tool install ".[gui]"
recslot-gui
```

`recslot-gui` opens the window without a console. The first start downloads the Flet desktop
client once.

To add a Start menu shortcut named "recslot" (add `-Desktop` for a desktop shortcut too):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\create-shortcut.ps1
```

The shortcut and the window use the icon in `src/recslot/gui/assets/`. It is drawn by
`scripts/make_icon.py` (`uv run --with pillow python scripts/make_icon.py`).

recslot is not distributed as a single packed `.exe` (PyInstaller / `flet pack`). Such an
executable unpacks Python into a temporary folder and then sends keystrokes, which antivirus
behavior detection tends to block. `uv tool install` runs the same code with a normal Python.

- The form has the same options as `recslot run`; empty fields fall back to `config.toml` and the
  defaults. The recording folder read from NVIDIA App is shown with where it came from.
- The panel on the right counts down to the start, then to the stop, and shows the log.
- **Stop** stops the reservation or the recording (the same as `recslot stop`). A run started
  from the GUI can also be checked and stopped with `recslot status` and `recslot stop`.
- If a recording seems to be in progress already, a dialog asks whether to continue.
- Closing the window during a recording sends the stop hotkey before the window closes.
- The window is in Japanese or English (see [Display language](#display-language));
  `recslot --lang en gui`, or `recslot-gui` with `RECSLOT_LANG=en`, opens it in English.

## 🚀 Usage

### `recslot run`: schedule a recording

```powershell
recslot run --start 21:00 --end 22:30
recslot run --start 21:00 --duration 90m
recslot run --now --duration 1h30m
recslot run --start 23:30 --end 01:00          # the end is taken as the next day
recslot run --start 21:00 --duration 30m --hotkey ctrl+shift+f9
recslot run --start 21:00 --duration 30m --dry-run
```

| Option | Description |
| --- | --- |
| `--start HH:MM[:SS]` | Start time (local time). Mutually exclusive with `--now` |
| `--now` | Start recording immediately |
| `--end HH:MM[:SS]` | Stop time. Mutually exclusive with `--duration` |
| `--duration` | Recording length: `90m`, `1h30m`, `45s`, `2h` |
| `--hotkey` | Hotkey used for start and stop (default `alt+f9`) |
| `--stop-hotkey` | A different hotkey for stopping (default: same as `--hotkey`) |
| `--watch-dir PATH` | The folder the recorder saves to (see "Recording folder" below) |
| `--output DIR` | After recording, move the new recording file from the recorder's folder to `DIR` |
| `--yes` | Continue without asking even if a recording seems to be in progress |
| `--dry-run` | Do not send keys; only log when they would be sent |
| `--lead` | Seconds before the start at which the countdown appears (default 10) |
| `--margin DURATION` | Send the start hotkey this much earlier and the stop hotkey this much later: seconds (`2`, `1.5`) or a duration (`2s`); default `0` |
| `--log-file PATH` | Also append the log to a file |
| `--no-notify` | Do not send Discord notifications for this run |
| `--crop PRESET` | After recording, crop the new recordings with a preset from `[crop.presets]` (see `recslot crop`), or `auto` to detect the rectangle in each recording (see `recslot detect-crop`). With no presets registered, a preset name is ignored |
| `--resize-width PIXELS` | After recording, resize the new recordings to this width, keeping the aspect ratio. Works alone or together with `--crop` (one pass) |

Time rules:

- A `--start` time in the past is an error. A start time up to 60 seconds in the past starts immediately.
- An `--end` time at or before the start time is taken as the next day.
- The recording length must be greater than zero and at most 24 hours.
- With `--duration`, the length is measured from the moment the start hotkey is actually sent,
  so waiting for a confirmation does not shorten the recording. With `--end`, the stop time is fixed.
- `--margin` widens the recording on both sides. Recorders need a moment to react to the hotkey
  (a recording measured on a test machine was about 0.25 s shorter than requested), so a margin
  such as `1s` makes sure the requested time range is fully covered. With `--now` the start cannot
  be moved earlier, so only the end is extended.

The log looks like this:

```text
[2026-12-11 21:00:00] START hotkey sent (alt+f9)
[2026-12-11 22:30:00] STOP hotkey sent (alt+f9)
```

While waiting, a countdown is shown, and while recording, the remaining time is shown on one line.
Windows is kept from sleeping (and the display from turning off) for the whole run.

Exit codes: `0` finished (or stopped by `recslot stop` while recording), `1` error,
`2` invalid arguments, `3` cancelled before recording (no hotkey sent), `130` Ctrl+C.

### `recslot stop`: stop early

```powershell
recslot stop            # ask the running recslot to stop
recslot stop --force    # send the stop hotkey once even if no recslot run is active
```

- If the run is still **waiting**, the reservation is cancelled and no key is sent.
- If it is **recording**, the run sends the stop hotkey and exits.
- `stop` waits up to 5 seconds for the run to finish and prints the result.
- `--force` sends the stop hotkey (from the config file, or `alt+f9`) directly
  when no run is active. Use it to stop a recording you started by hand.

Pressing Ctrl+C in the `run` terminal behaves the same way: before recording nothing is sent;
during recording the stop hotkey is sent once so the recording is not left running.

### `recslot status`: show the state

```powershell
recslot status
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

Shows whether a run is active, its status (`waiting` / `recording` / `stopping`), the start and
stop times, the remaining time and the PID. If a watch folder is configured, the estimated
recording state is shown as well.

Only one `recslot run` can be active at a time.

### `recslot crop` and `recslot resize`: process videos

```powershell
recslot crop video.mp4 -c 912:509:44:314          # crop only
recslot crop video.mp4 -c ip -w 640               # crop and resize in one pass
recslot crop video.mp4 -c auto                    # detect the rectangle, then crop
recslot resize "C:\Videos\today" -w 640           # resize only
```

These work on any video, recorded by recslot or not: a single file, or every mp4/mov directly
inside a folder. They use ffmpeg on an NVIDIA GPU; `ffmpeg` (5.1 or later) and `ffprobe` with
NVENC/CUDA support must be on `PATH`.
The output keeps each frame's timestamp (`-fps_mode passthrough`): recordings have a variable frame
rate, and turning a long one into a constant rate could repeat frames up to 90000 times a second.

| Option | Meaning |
| --- | --- |
| `-c`, `--crop` | (`crop` only) `W:H:X:Y` (or `crop=W:H:X:Y`), a preset name from `[crop.presets]`, or `auto` (detected in each video; see `recslot detect-crop`) |
| `-w`, `--resize-width` | resize to this width, keeping the aspect ratio. With `crop`, optional (no resize without it); with `resize`, the default is `width` in `[resize]` |
| `-o`, `--output` | output file, or output folder for a folder input |
| `--crf` / `--nvenc-preset` | NVENC quality (default 23) / preset (default `p4`) |
| `--method` | `auto` (default), `gpu` or `legacy`; see below |
| `-y`, `--overwrite` | overwrite existing outputs |

Without `-o`, `crop` writes a file next to the input as `name_crop.mp4` (`name_crop_resize.mp4`
with `-w`) and a folder's videos to
`<folder>\cropped\`; `resize` writes to `resized\name_resize.mp4` in the input's folder (for a
folder input, `<folder>\resized\`). Existing files are not overwritten: `_2`, `_3`, ... is
appended instead.

By default (`auto`) decoding, cropping, resizing and encoding all run on the GPU: the NVDEC
decoder (`h264_cuvid`, `hevc_cuvid`, `av1_cuvid`, ...) crops and resizes, NVENC encodes, and the
audio is copied. NVDEC rounds the crop's left and top edges down to a multiple of 4, so recslot
moves them inward to a multiple of 4 itself (at most 3 px) and the right and bottom edges to an
even position (at most 1 px); the result never leaves the rectangle you chose.
If ffprobe cannot read the input, the codec has no GPU decoder, or the GPU run fails, the legacy
method is used: GPU decode, CPU crop/scale, NVENC, AAC 128k audio.

On a 60-second 1080p 120 fps AV1 recording the GPU method took 4.6 s against 14.5 s for the
legacy method.

Crop presets and the resize width can be kept in `config.toml`:

```toml
[crop.presets]
ip = "826:462:0:665"
pd = "1255:708:2:670"

[resize]
width = 640
```

Both can also be set in the GUI's settings screen (the "Crop and resize" section).
`width` under `[crop]` (where it used to be) is still read; saving the settings screen moves it to
`[resize]`.

### `recslot detect-crop`: find the crop rectangle

```powershell
recslot detect-crop video.mp4                     # show the rectangle and write a preview
recslot detect-crop video.mp4 --save-preset game  # also save it as a crop preset
```

It finds the part of the screen that changes, assuming **one video window on an otherwise still
screen**. The methods are tried in order, and the first result that looks like one video window
is used:

| Method | What it looks at |
| --- | --- |
| `frames` | Three frames at 25 %, 50 % and 75 % of the video: the pixels that differ in all three pairs. Fast |
| `interval` | Frames 0.5 s apart at eight points across the video (or `--start`/`--end`): the pixels that changed in any of them |
| `motion` | ffmpeg's `cropdetect=mode=mvedges` (motion vectors; codecs whose decoder exports them) |

A result is rejected when almost nothing changed, when it covers nearly the whole frame (something
else moves too), when it is very small, or when less than half of it changed (only part of the
video moved). The output lists each method with the reason, and the result as `crop=W:H:X:Y`.

| Option | Meaning |
| --- | --- |
| `--method` | use only this method (repeat for several) |
| `--start` / `--end` | the interval, in seconds, for `interval` and `motion` |
| `--preview PNG` / `--no-preview` | where to write a frame with the rectangle drawn in red (default `name_detect.png` next to the video) / do not write it |
| `--save-masks` | also write what each method saw as changed (white) as `name_mask_METHOD.png` |
| `--save-preset NAME` | save the result in `[crop.presets]` of `config.toml` |

The analysis runs in ffmpeg, in the background at below-normal priority. `auto` cannot be used as
a preset name.

#### Processing right after a recording

`recslot run --crop ip`, `--resize-width 640`, or both, process each new recording once the run
has finished:

- The output is written next to the recording as `name_crop.mp4` (crop), `name_crop_resize.mp4`
  (crop and resize) or to `resized\name_resize.mp4` beside it (resize only), after the move if
  `--output` is given.
  The original is kept.
- Processing runs in the background at below-normal priority, one file at a time. The run itself
  ends first, so the next reservation can start while a video is still being processed.
- The CLI waits for the processing before it exits; Ctrl+C cancels it. The GUI keeps processing in
  the background and asks before closing the window while a job is running: "Close now" cancels
  the jobs, "Close when done" waits for them.
- Every 30 seconds the log shows how far a job is, for example
  `CROP [gpu] progress 6:52 / 1:04:01 (10 %, 7.99x, about 7:09 left)`. A job still slower than
  real time after a minute gets one `slow:` warning line.
- When a job finishes, the log shows it and a "Crop completed" / "Resize completed" /
  "Crop and resize completed" notification is sent (a warning if it fails).
- Cancelling ends ffmpeg and removes the unfinished output; cancelled jobs are logged, not notified.
  Ending `ffmpeg.exe` yourself (Task Manager) counts as a cancel too: the job is not retried with
  the legacy method.
- With no presets registered, `--crop PRESET` is ignored with a log line; the recording (and a
  resize, if asked for) still runs. An unknown preset name, when presets exist, is an error before
  anything starts.
- `--crop auto` detects the rectangle in each recording first. If none is found, that recording is
  not processed and a warning is logged and notified. The completion notification names the
  rectangle it used and the method that found it, as "Area: crop=917:516:42:311 (interval)" (also
  for "Process videos" with "Auto detect").
- It needs the recording folder (`watch_dir`), like `--output`.

#### In the GUI

The "Crop and resize" group sets what is done:

- "Crop" with a preset, and/or "Resize" with a width (it starts from `width` in
  `[resize]`). The preset list ends with "Auto detect" (`auto`), which detects the rectangle in each
  video and needs no registered preset.
- "Select area" opens a frame of the video (the file in "Videos to process", or one you choose) to pick
  the rectangle by hand. It starts from the preset selected in the drop-down (cut to the video if
  it goes outside); with "Auto detect" or no preset selected, it starts with no rectangle. Drag on the
  frame, or type W/H/X/Y in the video's own pixels. A 4x
  magnifier follows the cursor, the slider and buttons move through the video (5 s or one frame),
  and "Auto detect" fills in the detected rectangle to start from. "Save as preset" saves it under
  `[crop.presets]` and selects it; saving over an existing name asks for a second press.
- These apply to the recordings of a reservation, after it ends.
- They also apply to "Process videos": choose a video file or a folder below the checkboxes and
  press it to process existing videos right away, independent of the reservation. Jobs go to the
  same background queue, so this can run while a reservation waits or records.
- With "Notify Discord" checked, "Process videos" also notifies Discord: when the videos are
  accepted (`start`), when each one is done (`complete`) and when one fails (`warn`).
- "Cancel processing", next to it, cancels the running job and every queued one, whether they
  came from "Process videos" or from a reservation.

The GUI log can be selected across lines with the mouse, and "Copy all" copies what is shown.

At startup (and after saving the settings) the log lists the settings in effect as `CONFIG` lines:
the config file, hotkeys, margin, recording folder, crop presets, resize width and the masked
Discord target. The drop-down next to "Log" filters what is shown:

| Filter | Shows |
| --- | --- |
| Warnings and errors | Warnings and errors only |
| Normal (default) | The run, processing and settings (`CONFIG`) lines |
| Detailed (with GUI actions) | Also GUI operations as `UI` lines: checkboxes, drop-downs, fields (when left after a change), buttons |

Hidden lines are kept, so switching the filter shows them again.

The output paths in `CROP done`, `VIDEO done` and `MOVE` lines are links: a click opens the folder
in Explorer with the file selected (`explorer /select,`). The video itself is never opened. If the
file is gone, its folder is opened instead.

## 📁 Recording folder

recslot watches the folder the recorder saves to. It uses it to detect a recording that is
already in progress, to check that recording really stopped, and as the source for `--output`.
The folder is chosen in this order:

1. `--watch-dir`
2. The NVIDIA App gallery location (Settings > Files and disk space > Gallery location),
   read automatically from the registry
3. `watch_dir` in the configuration file (when the NVIDIA App setting cannot be read)

The log shows which folder is used and where it came from.

The NVIDIA App writes a recording into a subfolder of the gallery location (for example
`Desktop`) while it is being recorded, so a running recording can be detected there.

`--output DIR` moves the recording made by this run (a video file that appeared after the start
hotkey) to `DIR` once the recorder has finished writing it. recslot cannot change where the
recorder saves files; moving afterwards is how a different destination is achieved. Existing files
in `DIR` are not overwritten (`name (1).mp4` and so on is used instead). `DIR` may be a folder
inside the recording folder (for example `Videos\kept`): videos there are not taken for new
recordings, and each recording is moved and processed once.

After the stop hotkey, recslot checks the folder again. If a video file is still growing, it warns
that the recorder may be out of sync (for example, a recording that was already running was
toggled off by the start hotkey and the stop hotkey started a new one). Run `recslot stop --force`
to send the stop hotkey once in that case.

## ⚙️ Configuration file

`%APPDATA%\recslot\config.toml` (optional). Command-line options take precedence.

```toml
hotkey = "alt+f9"
stop_hotkey = "alt+f9"
watch_dir = "%USERPROFILE%\\Videos"   # used only if the NVIDIA App setting cannot be read
lead = 10
margin = "1s"         # or a number of seconds, e.g. 1.5
language = "ja"       # display language: "ja" or "en"
```

`watch_dir` may contain environment variables such as `%USERPROFILE%`.

In everything recslot prints (the console, `--log-file`, the GUI log and Discord notifications),
the home folder is shown as `%USERPROFILE%` (like `~` on Linux), so a pasted log does not reveal
the Windows user name: `C:\Users\<name>\Videos` appears as `%USERPROFILE%\Videos`.

Supported hotkeys: modifiers `ctrl`, `alt`, `shift`, `win` combined with `f1`-`f24`, `a`-`z` or
`0`-`9`, joined with `+` (case-insensitive), e.g. `ctrl+shift+f9`.

The state file and stop request are kept in `%LOCALAPPDATA%\recslot\`.

### Display language

The GUI, the Discord notifications and the command-line messages are shown in Japanese (`ja`)
or English (`en`). Both languages are installed; the language is chosen each time recslot
starts, in this order:

1. `--lang ja` or `--lang en` on the command line (`recslot --lang en gui`)
2. The `RECSLOT_LANG` environment variable
3. `language` in `config.toml` (also in the GUI settings screen)
4. The Windows display language: `ja` if it is Japanese, otherwise `en`

A language changed in the GUI settings applies when the GUI is opened again.
Error messages from checking values (config.toml, times, hotkeys, crop values) follow the
language too. Log lines (`CONFIG`, `VIDEO`, `CROP`, ...) stay in English in both languages, so
that logs read the same everywhere.

### Editing the settings in the GUI

The gear button (Settings) at the top of the GUI opens a settings screen. It shows the values in
`config.toml` (if the file exists) and saves your changes to it. Empty fields mean "use the
default". Before saving, every value is checked; the previous file is kept as `config.toml.bak`.
The file is rewritten, so comments in it are not kept.

The same screen can set or remove the `RECSLOT_DISCORD_WEBHOOK_URL` user environment variable.
The URL field hides what you type, and the URL is never shown: only a masked form such as
`https://discord.com/api/webhooks/****/****`. A `webhook_url` already in `config.toml` is kept
as it is.

## 🔔 Discord notifications

recslot can post to a Discord channel through an incoming webhook when a recording starts and
when it is finished (with the recorded length and the moved file).

**The webhook URL is a secret**: anyone who has it can post to the channel. Never put it in the
project folder or commit it. recslot reads it from one of these places (the first one found wins):

1. The environment variable `RECSLOT_DISCORD_WEBHOOK_URL`
2. `webhook_url` under `[notify.discord]` in `%APPDATA%\recslot\config.toml`

Wherever recslot shows the URL (log, `recslot status`, GUI, error messages), it is masked like
`https://discord.com/api/webhooks/****/****`. Only `https://discord.com/api/webhooks/...` URLs
are accepted.

```toml
[notify.discord]
webhook_url = "https://discord.com/api/webhooks/<id>/<token>"  # or use the environment variable
username = "recslot notify bot"       # name shown in Discord
events = ["start", "complete"]        # also "warn" and "error"
mention = ""                          # optional, e.g. "<@your user id>"
```

| Event | When |
| --- | --- |
| `start` | Right after the start hotkey: start time, planned stop, length, margin |
| `complete` | After stopping (and moving the file): stop time, recorded length, result, moved file |
| `warn` | Reservation cancelled because a recording seemed to be running, recorder out of sync, file not moved |
| `error` | An unexpected error |

```powershell
recslot notify test   # send a test message
recslot status        # shows the masked target ("Notifications: ...")
```

Notifications are sent in the background with a 5-second timeout; a failed notification is
logged as a warning and never stops the recording. With `--dry-run` nothing is sent. Full paths are
not sent, only file names. In the GUI, use the "Notify Discord" checkbox; right-click it and choose
"Send a test" to send a test message after a confirmation.

## ⚠️ Important notes

- **The hotkey is a toggle.** recslot cannot read the recorder's actual state. If a recording is
  already running when the start hotkey is sent, that recording is *stopped* instead.
- **Detecting a manually started recording needs the recording folder** (see above). recslot
  looks at the newest video files (`.mp4`, `.mkv`, `.mov`, `.flv`, including subfolders) in that folder and checks whether
  their size grows over about 3 seconds. This is only an estimate: a recorder that writes to a
  different folder, or that buffers and writes rarely, is not detected, and other software writing
  video files there can cause a false positive. recslot's own crop/resize outputs (names ending in
  `_crop`, `_resize` or `_crop_resize`, and the `cropped` / `resized` folders) are ignored, so
  processing a previous recording does not look like a recording. The check runs right before the start time; if a
  recording seems to be in progress you are asked whether to continue (`--yes` skips the question;
  without a console the reservation is cancelled).
- **Enable the hotkey and the recording feature in your recorder.** recslot only presses keys.
- **The hotkey also reaches the foreground window.** If the active application reacts to the same
  key combination (for example `Alt+F9`), it may do something unintended. Also, Windows does not
  deliver simulated keys to applications running as administrator unless recslot itself is
  elevated.
- Keys are sent with `SendInput` using scan codes, because some overlay applications ignore events
  that carry only a virtual-key code.
- Keep the PC (and the terminal running `recslot run`) on. Closing the terminal window during a
  recording does not send the stop hotkey.

## 💬 Disclaimer

recslot is an unofficial tool. It is not affiliated with, endorsed by, or supported by NVIDIA.
NVIDIA and NVIDIA App are trademarks of NVIDIA Corporation; other product names and trademarks
belong to their owners.

Automatic crop detection (`detect-crop`, `auto`) assumes one video window on an otherwise still
screen. It may not find the area you want, or may find a different one; check the preview, and use
a crop preset when it does not fit.

## 🔨 Development

```powershell
uv sync --extra gui   # the GUI tests also run without it
uv run pytest
uv run ruff check
uv run ruff format --check
```

While editing, `uv run pytest --testmon` runs only the tests affected by the changes since the
last `--testmon` run ([pytest-testmon](https://testmon.org/); the first run runs everything).
It follows Python code only: run the whole `uv run pytest` before committing, and after changing
the message catalogs (`src/recslot/locales/*.toml`) or code that only the end-to-end tests run in
a subprocess.

[pre-commit](https://pre-commit.com/) runs ruff and markdownlint before each commit:

```powershell
uv run pre-commit install           # once per clone
uv run pre-commit run --all-files   # check everything by hand
```

`scripts\check.ps1` runs all of the above (tests, ruff and the pre-commit hooks) in one go.

## 📄 License

[MIT](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)
