# 🎬 recslot

<a href="https://7rikazhexde.github.io/recslot/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
  <img alt="recslot" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
</picture>
</a>

<p align="center">
<a href="https://github.com/7rikazhexde/recslot/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"/></a>
<a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" alt="Python 3.12+"/></a>
<img src="https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white" alt="Platform: Windows"/>
<a href="https://flet.dev"><img src="https://img.shields.io/badge/GUI-Flet-5c6bc0" alt="GUI: Flet"/></a>
<img src="https://img.shields.io/badge/i18n-ja%20%7C%20en-informational" alt="i18n: ja | en"/>
<a href="https://7rikazhexde.github.io/recslot/"><img src="https://img.shields.io/badge/docs-Starlight-8B5CF6?logo=astro&logoColor=white" alt="Docs: Starlight"/></a>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/pre-commit/pre-commit"><img src="https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white" alt="pre-commit"/></a>
</p>

[日本語版 README](https://github.com/7rikazhexde/recslot/blob/main/README.ja.md)

`recslot` schedules screen recordings on Windows.
At the start time it sends NVIDIA App's "start recording" hotkey, and at the stop time (or after a
given duration) it sends the "stop recording" hotkey. Each recording can then be cropped and
resized on the GPU.

<a href="https://7rikazhexde.github.io/recslot/gui/overview/">
<img alt="recslot counts down to a reserved recording, records, then crops and resizes the video" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-en.webp" width="960">
</a>

recslot currently works with [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/)
only: it sends NVIDIA App's record hotkey (`Alt+F9` by default) and watches NVIDIA App's gallery
folder for the recordings.

**📖 Documentation: <https://7rikazhexde.github.io/recslot/>** ([日本語](https://7rikazhexde.github.io/recslot/ja/))

## ✨ Features

- Scheduled recording with a start time and either a stop time or a duration, with a check for a
  recording that is already running
- Crop and resize after each recording, decoded and encoded on the GPU: a preset, a rectangle
  picked on a frame, or one detected automatically
- A GUI with a form, or the `recslot` command; both share `config.toml`
- Optional Discord notifications
- Japanese and English

## 📋 Requirements

- Windows 10 / 11, Python 3.12 or later
- [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) with its recording hotkey
  enabled (so an NVIDIA GPU)
- For crop and resize only: `ffmpeg` (5.1 or later) and `ffprobe` with NVENC/CUDA support on
  `PATH`

## 📦 Installation

Run this command in PowerShell. It installs [uv](https://docs.astral.sh/uv/) if it is missing,
installs recslot with its GUI, and adds a Start menu shortcut:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1 | iex"
```

> [!IMPORTANT]
> The command runs the script attached to the latest release. Read it first: `irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1`
> shows it without running it.

If you have uv, you can install it by hand instead. Leave out `[gui]` for the command line only:

```powershell
uv tool install "recslot[gui]"
```

Releases after 0.1.1 also have a Windows installer for the GUI, `recslot-Setup-X.Y.Z.exe`, on the
[releases page](https://github.com/7rikazhexde/recslot/releases).

See [Installation](https://7rikazhexde.github.io/recslot/getting-started/installation/) for the script's options, the installer's SmartScreen
warning, updates, uninstalling and antivirus notes.

## 🚀 Quick start

Open the GUI window:

```powershell
recslot-gui
```

Or schedule from the command line with `recslot run`. This records for 90 minutes from 21:00:

```powershell
recslot run --start 21:00 --duration 90m
```

To stop a reservation or a recording early, run this in another terminal:

```powershell
recslot stop
```

To find the video area in a recording, crop to it and resize to a width of 640:

```powershell
recslot crop video.mp4 -c auto -w 640
```

The [documentation](https://7rikazhexde.github.io/recslot/) covers the [GUI](https://7rikazhexde.github.io/recslot/gui/overview/), every
[command](https://7rikazhexde.github.io/recslot/cli/run/), the [recording folder](https://7rikazhexde.github.io/recslot/settings/recording-folder/), the
[configuration file](https://7rikazhexde.github.io/recslot/settings/config-file/) and
[Discord notifications](https://7rikazhexde.github.io/recslot/settings/notifications/). Read the
[important notes](https://7rikazhexde.github.io/recslot/reference/notes/) before the first recording: the hotkey is a toggle.

## 🐛 Reporting a bug

[Reporting a bug](https://7rikazhexde.github.io/recslot/reference/bug-report/) explains what to write and what to
remove before you post it.

## 🔨 Development

See [Development](https://7rikazhexde.github.io/recslot/reference/development/). The documentation site is in `docs/`
([Starlight](https://starlight.astro.build)): `npm ci` and `npm run dev` there.

## 💬 Disclaimer

recslot is an unofficial tool. It is not affiliated with, endorsed by, or supported by NVIDIA.
NVIDIA and NVIDIA App are trademarks of NVIDIA Corporation; other product names and trademarks
belong to their owners.

## 📄 License

[MIT](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)
