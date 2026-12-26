---
title: 概要
---

recslot は、画面の録画を予約し、録画した動画を ffmpeg でクロップ、リサイズする Python ツールです。
Windows、macOS（0.9.0 以降）、Linux（Ubuntu、0.11.0 以降）で使えます。

## 機能

- **予約録画**：指定した時刻に画面を録画する
- **crop処理、resize処理**：指定した動画から必要な範囲を切り出し、サイズを小さくする
- **Discord への通知**：録画の開始と終了を知らせる（任意）
- **Discord の `/status`**：離れた場所から録画の状態を確かめる（任意、GUI のみ）

OS によって違うのは、主に次の点です。

| | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- |
| 録画ソフト（[選び方](/recslot/ja/getting-started/recorders/)） | NVIDIA App か ffmpeg | ScreenCaptureKit（macOS の機能） | ffmpeg |
| [録画中の消音](/recslot/ja/getting-started/recorders/#録画中にスピーカーの音を消す) | なし | あり | なし |
| crop処理と resize処理に使うもの | NVIDIA GPU | Mac の動画処理機能（VideoToolbox） | NVIDIA GPU、なければ CPU |

## 動作環境

### Windows の場合

| 必要なもの | 用途 |
| --- | --- |
| Windows 10 または 11 | recslot の実行 |
| NVIDIA GPU | 録画、crop処理、resize処理 |
| [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/) | NVIDIA App での録画 |
| `ffmpeg` と `ffprobe`（[設定方法](/recslot/ja/getting-started/installation/#ffmpeg)） | crop処理、resize処理（5.1 以降）、ffmpeg での録画（`gfxcapture` を含む 8.1 以降） |
| Python 3.12 以上 | uv か pip でインストールする場合（インストーラーには同梱） |

### macOS の場合

| 必要なもの | 用途 |
| --- | --- |
| Apple シリコンの Mac と macOS 15 以降 | recslot の実行、録画 |
| `ffmpeg` と `ffprobe`（[設定方法](/recslot/ja/getting-started/installation/#ffmpeg)） | crop処理、resize処理 |
| Python 3.12 以上 | recslot の実行 |

### Linux の場合

| 必要なもの | 用途 |
| --- | --- |
| Ubuntu 24.04 LTS 以降（64 ビットの Intel または AMD の PC）と、標準のデスクトップ（GNOME） | recslot の実行、録画 |
| `ffmpeg` と `ffprobe`（[設定方法](/recslot/ja/getting-started/installation/#ffmpeg)） | 録画、crop処理、resize処理（5.1 以降） |
| GStreamer（[設定方法](/recslot/ja/getting-started/installation/#gstreamer)） | Wayland での録画 |
| Python 3.12 以上（Ubuntu 24.04 以降には入っている） | recslot の実行 |
| NVIDIA GPU とそのドライバー（任意） | GPU での録画、crop処理、resize処理 |

録画のコマ数は、NVIDIA GPU を使う場合は 1 秒に最大 60 コマ、CPU の場合は最大 30 コマです。

Ubuntu がウインドウを画面に表示する仕組みには、Wayland と X11 の 2 種類があります。
recslot は両方に対応しています。録画する画面の選び方が違います（[録画ソフトの選び方](/recslot/ja/getting-started/recorders/#gui-で録画する範囲を選ぶ)を参照）。

| Ubuntu | デスクトップ |
| --- | --- |
| 26.04 LTS | Wayland のみ |
| 24.04 LTS | 標準は Wayland。ログイン画面で「Ubuntu on Xorg」を選ぶと、X11 に切り替わる |

- **ほかの Linux**：Ubuntu 以外のディストリビューションと、GNOME 以外のデスクトップには対応していません。
- **WSL2（Windows の中の Ubuntu）**：crop処理と resize処理に使えます。録画するデスクトップがないため、録画はできません。

## 提供形態

| | Windows の場合 | macOS、Linux の場合 |
| --- | --- | --- |
| GUI の配布 | [インストーラー](https://github.com/7rikazhexde/recslot/releases/latest)（exe）、[PyPI](https://pypi.org/project/recslot/) のパッケージ | [PyPI](https://pypi.org/project/recslot/) のパッケージ |
| GUI の起動 | スタートメニュー、または `recslot-gui` コマンド | `recslot-gui` コマンド |
| CLI の配布 | [PyPI](https://pypi.org/project/recslot/) のパッケージ | [PyPI](https://pypi.org/project/recslot/) のパッケージ |
| CLI の起動 | `recslot` コマンド | `recslot` コマンド |

GUI と CLI の設定は共通です。

## 使用例

### GUI

フォームで時刻と処理を設定し、「予約を開始」を押します。
詳細は [GUI の使い方](/recslot/ja/gui/overview/)を参照してください。

**Windows の場合**：

![録画中の recslot のウインドウ。左にフォーム、右に残り時間と、録画と動画処理の一覧がある。](../../../../assets/screenshots/gui-ja.png)

**macOS の場合**：

![macOS で録画中の recslot のウインドウ。左のフォームに録画ソフト、録画する範囲、音声の欄がある。](../../../../assets/screenshots/mac-gui-ja.png)

**Linux の場合**：

![Ubuntu で録画中の recslot のウインドウ。左のフォームに録画ソフト、録画する範囲、音声の欄がある。](../../../../assets/screenshots/linux-gui-ja.png)

### CLI

`recslot run` で予約します。
次の例は、`--dry-run` を付けて、録画せずに流れを確かめています。
詳細は [CLI の予約録画](/recslot/ja/cli/run/)を参照してください。

![ターミナルで recslot run を実行した画面。開始と停止のログが表示されている。](../../../../assets/screenshots/cli-run.png)

## 処理の流れ

| | Windows の NVIDIA App の場合 | Windows の ffmpeg、macOS、Linux の場合 |
| --- | --- | --- |
| 1. 確認 | [すでに録画中でないか](/recslot/ja/reference/notes/#録画中かどうかの推定)を調べる | [画面を録画できるか](/recslot/ja/getting-started/recorders/#録画できないとき)を調べる |
| 2. 開始 | 開始時刻に、録画のホットキーを送る | 開始時刻に、recslot が録画を始める |
| 3. 停止 | 停止時刻に、もう一度ホットキーを送る | 停止時刻に、recslot が録画を止める |
| 4. 動画の特定 | NVIDIA App のギャラリーのフォルダから、新しいファイルを見つける | recslot が保存したファイルを使う |
| 5. crop処理、resize処理 | ffmpeg で処理し、別のファイルに保存する。元の録画は残る | 同じ |

NVIDIA App のホットキーはトグル動作で、開始と停止に同じキーを使います。
そのため、最初に録画中でないかを確かめます。
