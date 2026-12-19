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

`recslot` は、Windows で画面録画を予約するツールです。
開始時刻に NVIDIA App の「録画開始」ホットキーを送り、停止時刻（または指定した録画時間の経過後）に「録画停止」ホットキーを送ります。
録画が終わったら、GPU でクロップとリサイズもできます。

<a href="https://7rikazhexde.github.io/recslot/ja/gui/overview/">
<img alt="recslot が予約した録画の開始までカウントダウンし、録画のあとに動画をクロップしてリサイズする様子" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/demo-ja.webp" width="960">
</a>

現在、recslot が対応している録画ソフトは [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/) だけです。
NVIDIA App の録画のホットキー（デフォルトは `Alt+F9`）を送り、NVIDIA App のギャラリーのフォルダで録画ファイルを見つけます。

**📖 ドキュメント：<https://7rikazhexde.github.io/recslot/ja/>**（[English](https://7rikazhexde.github.io/recslot/)）

## ✨ 主な機能

- 開始時刻と、停止時刻または録画時間を指定した予約録画（開始の前に、すでに録画中でないかを確認する）
- 録画のあとのクロップとリサイズ（デコードとエンコードは GPU で行う。範囲はプリセット、フレームを見ながら選んだ範囲、自動解析のどれか）
- フォームで操作する GUI と `recslot` コマンド（設定の `config.toml` は共通）
- Discord への通知（任意）
- 日本語と英語の表示

## 📋 動作環境

- Windows 10 / 11、Python 3.12 以上
- [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/)（録画のホットキーを有効にしておく。NVIDIA GPU が必要）
- crop処理と resize処理を使う場合のみ：NVENC と CUDA に対応した `ffmpeg`（5.1 以降）と `ffprobe`（`PATH` に通しておく）

## 📦 インストール

PowerShell で次のコマンドを実行します。
[uv](https://docs.astral.sh/uv/) がなければインストールし、GUI 付きの recslot をインストールして、スタートメニューにショートカットを作ります。

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1 | iex"
```

> [!IMPORTANT]
> このコマンドは、最新のリリースに添付したスクリプトを取得して実行します。
> 実行する前に、`irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1` でスクリプトの内容を表示して確かめてください。

uv がある環境では、手動でもインストールできます。
コマンドラインだけを使う場合は、`[gui]` を外します。

```powershell
uv tool install "recslot[gui]"
```

0.1.1 より後のリリースでは、GUI 用の Windows のインストーラー `recslot-Setup-X.Y.Z.exe` も[リリースのページ](https://github.com/7rikazhexde/recslot/releases)で配布します。

スクリプトのオプション、インストーラーの SmartScreen の警告、更新、アンインストール、ウイルス対策ソフトの注意は、[インストール](https://7rikazhexde.github.io/recslot/ja/getting-started/installation/)を参照してください。

## 🚀 クイックスタート

GUI のウィンドウを開くには、次のコマンドを実行します。

```powershell
recslot-gui
```

コマンドラインで予約するには、`recslot run` を使います。
次の例では、21:00 から 90 分録画します。

```powershell
recslot run --start 21:00 --duration 90m
```

予約や録画を途中で止めるには、別のターミナルで次のコマンドを実行します。

```powershell
recslot stop
```

録画の中の動画の範囲を解析して crop処理をし、幅 640 に resize処理をするには、次のようにします。

```powershell
recslot crop video.mp4 -c auto -w 640
```

[GUI](https://7rikazhexde.github.io/recslot/ja/gui/overview/)、各[コマンド](https://7rikazhexde.github.io/recslot/ja/cli/run/)、[録画の保存先](https://7rikazhexde.github.io/recslot/ja/settings/recording-folder/)、[設定ファイル](https://7rikazhexde.github.io/recslot/ja/settings/config-file/)、[Discord への通知](https://7rikazhexde.github.io/recslot/ja/settings/notifications/)は、[ドキュメント](https://7rikazhexde.github.io/recslot/ja/)で説明しています。
ホットキーは録画の開始と停止を切り替えるものなので、最初の録画の前に[注意事項](https://7rikazhexde.github.io/recslot/ja/reference/notes/)を読んでください。

## 🐛 不具合の報告

書く内容と、公開前に消す情報は、[不具合の報告](https://7rikazhexde.github.io/recslot/ja/reference/bug-report/)で説明しています。

## 🔨 開発

[開発](https://7rikazhexde.github.io/recslot/ja/reference/development/)を参照してください。
ドキュメントのサイトは `docs/` にあります（[Starlight](https://starlight.astro.build)）。
そのフォルダで `npm ci` と `npm run dev` を実行すると、手元で表示できます。

## 💬 免責事項

recslot は非公式のツールです。
NVIDIA とは関係がなく、NVIDIA による承認やサポートも受けていません。
NVIDIA と NVIDIA App は NVIDIA Corporation の商標です。
そのほかの製品名と商標は、それぞれの所有者に帰属します。

## 📄 ライセンス

[MIT](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)
