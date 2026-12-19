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

A Python tool for Windows that schedules NVIDIA App recordings, then crops and resizes them with ffmpeg.

<a href="https://7rikazhexde.github.io/recslot/gui/overview/">
<img alt="recslot counts down to a reserved recording, records, then crops and resizes the video" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-en.webp" width="960">
</a>

- **Features**: scheduled recording, crop, resize, Discord notifications (GUI / CLI)
- **Workflow**: record by operating NVIDIA App with its hotkey → crop and resize with ffmpeg (GPU)
- **Requirements**: Windows 10 / 11, NVIDIA App, ffmpeg

## 📦 Installation

| | |
| --- | --- |
| GUI | Run `recslot-Setup-X.Y.Z.exe` from the [latest release](https://github.com/7rikazhexde/recslot/releases/latest) (recommended) or `uv tool install "recslot[gui]"` |
| CLI | `uv tool install recslot` (recommended) or `pip install recslot` |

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
