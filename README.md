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
<a href="https://pypi.org/project/recslot/"><img src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" alt="Python 3.12+"/></a>
<img src="https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white" alt="Platform: Windows"/>
<a href="https://flet.dev"><img src="https://img.shields.io/badge/GUI-Flet-5c6bc0" alt="GUI: Flet"/></a>
<img src="https://img.shields.io/badge/i18n-ja%20%7C%20en-informational" alt="i18n: ja | en"/>
<a href="https://7rikazhexde.github.io/recslot/"><img src="https://img.shields.io/badge/docs-Starlight-8B5CF6?logo=astro&logoColor=white" alt="Docs: Starlight"/></a>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/j178/prek"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/j178/prek/main/docs/assets/badge-v0.json" alt="prek"/></a>
</p>

[日本語版 README](https://github.com/7rikazhexde/recslot/blob/main/README.ja.md)

A Python tool for Windows that schedules recordings with NVIDIA App or ffmpeg, then crops and resizes them with ffmpeg.

<a href="https://7rikazhexde.github.io/recslot/gui/overview/">
<img alt="recslot counts down to a reserved recording, records, then crops and resizes the video" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-en.webp" width="960">
</a>

- **Features**: scheduled recording, crop, resize, Discord notifications (GUI / CLI), `/status` on Discord (GUI)
- **Workflow**: record with NVIDIA App or ffmpeg → crop and resize with ffmpeg (GPU)
- **Requirements**: Windows 10 / 11, an NVIDIA GPU, ffmpeg, NVIDIA App (not needed to record with ffmpeg 8.1 or later; see [Choose the recorder](https://7rikazhexde.github.io/recslot/getting-started/recorders/))
- **Mac**: Apple silicon and macOS 15 or later, from the version after 0.8.0; see [Using a Mac](https://7rikazhexde.github.io/recslot/getting-started/macos/)

## 📦 Installation

### GUI

Run `recslot-Setup-X.Y.Z.exe` from the
[latest release](https://github.com/7rikazhexde/recslot/releases/latest) (recommended).

Or use [uv](https://docs.astral.sh/uv/). This installs both the GUI and the CLI.

```powershell
uv tool install "recslot[gui]"
```

### CLI

This installs the CLI from its [PyPI package](https://pypi.org/project/recslot/) with uv (recommended).

```powershell
uv tool install recslot
```

This installs the same package with pip instead.

```powershell
pip install recslot
```

### ffmpeg

To crop and resize, or to record with ffmpeg, `ffmpeg` and `ffprobe` must be on `PATH`
([how to set up](https://7rikazhexde.github.io/recslot/getting-started/installation/#ffmpeg)).

See [Installation](https://7rikazhexde.github.io/recslot/getting-started/installation/) for updating and uninstalling.

## 🚀 Quick start

> [!CAUTION]
> NVIDIA App uses the same hotkey to start and stop. If it is already recording, the start hotkey
> stops that recording. Check that nothing is being recorded first.

### With the GUI

1. Open recslot from the Start menu (`recslot-gui` if you installed it with uv).
2. Set the start, and the end time or the duration.
3. Press **Start reservation**. The recording starts and stops at the times you set.

To try it without recording, check **Try without sending keys** before step 3.
See [Using the GUI](https://7rikazhexde.github.io/recslot/gui/overview/) for details.

### With the CLI

Try it first. This starts a 10-second reservation now, but only logs when the keys would be sent and records
nothing.

```powershell
recslot run --now --duration 10s --dry-run
```

This records from 21:00 to 22:30. Keep the terminal open until the recording ends.

```powershell
recslot run --start 21:00 --end 22:30
```

This stops a reservation or a recording early. Run it in another terminal.

```powershell
recslot stop
```

This records a window with "VLC" in its title for 30 minutes with ffmpeg. If several windows have
it, or with `--window` alone, choose the window from a list.

```powershell
recslot run --now --duration 30m --window "VLC"
```

This makes a copy of `video.mp4` with a width of 640 pixels, `resized\video_resize.mp4`.

```powershell
recslot resize video.mp4 -w 640
```

See [Schedule a recording](https://7rikazhexde.github.io/recslot/cli/run/) and [Crop and resize videos](https://7rikazhexde.github.io/recslot/cli/crop-and-resize/) for details.

## 📖 Documentation

**<https://7rikazhexde.github.io/recslot/>** ([日本語](https://7rikazhexde.github.io/recslot/ja/))

- [Overview](https://7rikazhexde.github.io/recslot/getting-started/overview/) / [Installation](https://7rikazhexde.github.io/recslot/getting-started/installation/)
- [GUI](https://7rikazhexde.github.io/recslot/gui/overview/) / [CLI](https://7rikazhexde.github.io/recslot/cli/run/)
- [Important notes](https://7rikazhexde.github.io/recslot/reference/notes/): read them before the first recording
- [Reporting a bug](https://7rikazhexde.github.io/recslot/reference/bug-report/) / [Development](https://7rikazhexde.github.io/recslot/reference/development/)

## 💬 Disclaimer

recslot is an unofficial tool. It is not affiliated with, endorsed by, or supported by NVIDIA.
NVIDIA and NVIDIA App are trademarks of NVIDIA Corporation; other product names and trademarks
belong to their owners.

## 📄 License

recslot is released under the [MIT License](https://github.com/7rikazhexde/recslot/blob/main/LICENSE).
