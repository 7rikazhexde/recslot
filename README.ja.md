# 🎬 recslot

<a href="https://7rikazhexde.github.io/recslot/ja/">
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
<a href="https://7rikazhexde.github.io/recslot/ja/"><img src="https://img.shields.io/badge/docs-Starlight-8B5CF6?logo=astro&logoColor=white" alt="Docs: Starlight"/></a>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/pre-commit/pre-commit"><img src="https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white" alt="pre-commit"/></a>
</p>

[English README](https://github.com/7rikazhexde/recslot/blob/main/README.md)

NVIDIA App の録画を予約し、録画した動画を ffmpeg でクロップ、リサイズする Windows 用の Python ツールです。

<a href="https://7rikazhexde.github.io/recslot/ja/gui/overview/">
<img alt="recslot が予約した録画の開始までカウントダウンし、録画のあとに動画をクロップしてリサイズする様子" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-ja.webp" width="960">
</a>

- **機能**：予約録画、クロップ、リサイズ、Discord 通知（GUI / CLI）
- **処理の流れ**：NVIDIA App をホットキーで操作して録画 → ffmpeg でクロップ、リサイズ（GPU）
- **動作環境**：Windows 10 / 11、NVIDIA App、ffmpeg

## 📦 インストール

| | |
| --- | --- |
| GUI | [最新のリリース](https://github.com/7rikazhexde/recslot/releases/latest)の `recslot-Setup-X.Y.Z.exe` を実行（推奨）または `uv tool install "recslot[gui]"` |
| CLI | `uv tool install recslot`（推奨）または `pip install recslot` |

## 📖 ドキュメント

**<https://7rikazhexde.github.io/recslot/ja/>**（[English](https://7rikazhexde.github.io/recslot/)）

- [概要](https://7rikazhexde.github.io/recslot/ja/getting-started/overview/) / [インストール](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/)
- [GUI](https://7rikazhexde.github.io/recslot/ja/gui/overview/) / [CLI](https://7rikazhexde.github.io/recslot/ja/cli/run/)
- [注意事項](https://7rikazhexde.github.io/recslot/ja/reference/notes/)：最初の録画の前に読んでください
- [不具合の報告](https://7rikazhexde.github.io/recslot/ja/reference/bug-report/) / [開発](https://7rikazhexde.github.io/recslot/ja/reference/development/)

## 💬 免責事項

recslot は非公式のツールです。
NVIDIA とは関係がなく、NVIDIA による承認やサポートも受けていません。
NVIDIA と NVIDIA App は NVIDIA Corporation の商標です。
そのほかの製品名と商標は、それぞれの所有者に帰属します。

## 📄 ライセンス

recslot は、[MIT ライセンス](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)に基づいて公開されています。
