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
<a href="https://pypi.org/project/recslot/"><img src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" alt="Python 3.12+"/></a>
<img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0078D6" alt="Platform: Windows, macOS and Linux"/>
<a href="https://flet.dev"><img src="https://img.shields.io/badge/GUI-Flet-5c6bc0" alt="GUI: Flet"/></a>
<img src="https://img.shields.io/badge/i18n-ja%20%7C%20en-informational" alt="i18n: ja | en"/>
<a href="https://7rikazhexde.github.io/recslot/ja/"><img src="https://img.shields.io/badge/docs-Starlight-8B5CF6?logo=astro&logoColor=white" alt="Docs: Starlight"/></a>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/j178/prek"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/j178/prek/main/docs/assets/badge-v0.json" alt="prek"/></a>
</p>

[English README](https://github.com/7rikazhexde/recslot/blob/main/README.md)

画面の録画を予約し、録画した動画を ffmpeg でクロップ、リサイズする、Windows、macOS、Linux 用の Python ツールです。

<a href="https://7rikazhexde.github.io/recslot/ja/gui/overview/">
<img alt="recslot が予約した録画の開始までカウントダウンし、録画のあとに動画をクロップしてリサイズする様子" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-ja.webp" width="960">
</a>

- **機能**：予約録画、クロップ、リサイズ、Discord 通知（GUI / CLI）、Discord の `/status`（GUI）
- **処理の流れ**：NVIDIA App か ffmpeg（Windows）、ScreenCaptureKit（macOS）、ffmpeg（Linux）で録画 → ffmpeg でクロップ、リサイズ
- **動作環境（Windows）**：Windows 10 / 11、NVIDIA GPU、ffmpeg、NVIDIA App（8.1 以降の ffmpeg で録画するなら不要。[録画ソフトの選び方](https://7rikazhexde.github.io/recslot/ja/getting-started/recorders/)）
- **動作環境（macOS）**：Apple シリコン、macOS 15 以降、ffmpeg（クロップとリサイズ）。0.9.0 以降で使えます（[概要](https://7rikazhexde.github.io/recslot/ja/getting-started/overview/#macos-の場合)）
- **動作環境（Linux）**：Ubuntu 24.04 以降、ffmpeg、Wayland では GStreamer も。0.11.0 以降で使えます（[概要](https://7rikazhexde.github.io/recslot/ja/getting-started/overview/#linux-の場合)）

## 📦 インストール

### GUI

Windows では、[最新のリリース](https://github.com/7rikazhexde/recslot/releases/latest)の `recslot-Setup-X.Y.Z.exe` を実行します（推奨）。

macOS、Linux の場合や、インストーラーを使わない場合は、[uv](https://docs.astral.sh/uv/) でインストールします。
次のコマンドは、GUI と CLI の両方をインストールします。

```sh
uv tool install "recslot[gui]"
```

### CLI

uv で、CLI の [PyPI のパッケージ](https://pypi.org/project/recslot/)をインストールします（推奨）。

```sh
uv tool install recslot
```

pip を使う場合は、次のコマンドで同じパッケージをインストールします。

```sh
pip install recslot
```

### ffmpeg

クロップとリサイズ、ffmpeg での録画には、`PATH` の通った `ffmpeg` と `ffprobe` が必要です（[設定方法](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/#ffmpeg)）。

更新とアンインストールの方法は、[インストール](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/)を参照してください。

## 🚀 クイックスタート

> [!CAUTION]
> Windows の NVIDIA App は、録画の開始と停止に同じホットキーを使います。
> すでに録画中だと、開始のホットキーでその録画が止まります。
> 録画中でないことを確かめてから始めてください。

### GUI で録画する

1. recslot を開きます。
   - **Windows の場合**：スタートメニューから開きます（uv でインストールした場合は `recslot-gui`）。
   - **macOS の場合**：ターミナルで `recslot-gui` を実行します。最初に、[画面の録画を許可](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/#画面の録画の許可)してください。
   - **Linux の場合**：先に [ffmpeg と GStreamer](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/#ffmpeg) をインストールし、ターミナルで `recslot-gui` を実行します。
2. 開始時刻と、終了時刻または録画時間を設定します。
3. 「予約を開始」を押します。指定した時刻に録画が始まり、終わります。

録画せずに試すには、手順 3 の前に、`--dry-run` と書かれた項目にチェックを入れます。
詳細は [GUI の使い方](https://7rikazhexde.github.io/recslot/ja/gui/overview/)を参照してください。

### CLI で録画する

まず、録画せずに動作を試します。
いまから 10 秒間の予約を実行し、開始と停止の時刻をログに出します。

```sh
recslot run --now --duration 10s --dry-run
```

21:00 から 22:30 まで録画します。
録画が終わるまで、ターミナルは開いたままにしてください。

```sh
recslot run --start 21:00 --end 22:30
```

予約や録画を途中で止めるには、別のターミナルで次のコマンドを実行します。

```sh
recslot stop
```

題名に「VLC」を含むウインドウを 30 分録画します（Windows では ffmpeg を使います）。複数が一致したときや、`--window` だけを
指定したときは、一覧から選びます。

```sh
recslot run --now --duration 30m --window "VLC"
```

録画した `video.mp4` を幅 640 に縮めて、`resized/video_resize.mp4` に書き出します。
元の動画は残ります。

```sh
recslot resize video.mp4 -w 640
```

詳細は[予約録画](https://7rikazhexde.github.io/recslot/ja/cli/run/)と[動画の crop処理と resize処理](https://7rikazhexde.github.io/recslot/ja/cli/crop-and-resize/)を参照してください。

## 📖 ドキュメント

**<https://7rikazhexde.github.io/recslot/ja/>**（[English](https://7rikazhexde.github.io/recslot/)）

- [概要](https://7rikazhexde.github.io/recslot/ja/getting-started/overview/) / [インストール](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/)
- [GUI](https://7rikazhexde.github.io/recslot/ja/gui/overview/) / [CLI](https://7rikazhexde.github.io/recslot/ja/cli/run/)
- [注意事項](https://7rikazhexde.github.io/recslot/ja/reference/notes/)：最初の録画の前に読んでください
- [不具合の報告](https://7rikazhexde.github.io/recslot/ja/reference/bug-report/) / [開発](https://7rikazhexde.github.io/recslot/ja/reference/development/)
- [プライバシーポリシー](https://7rikazhexde.github.io/recslot/ja/reference/privacy-policy/)：recslotの接続先（外部）とPC内で閉じた処理（内部）について

## 💬 免責事項

recslot は非公式のツールです。
NVIDIA とは関係がなく、NVIDIA による承認やサポートも受けていません。
NVIDIA と NVIDIA App は NVIDIA Corporation の商標です。
そのほかの製品名と商標は、それぞれの所有者に帰属します。

## 📄 ライセンス

recslot は、[MIT ライセンス](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)に基づいて公開されています。
