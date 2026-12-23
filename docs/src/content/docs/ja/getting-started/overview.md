---
title: 概要
---

recslot は、NVIDIA App か ffmpeg での録画を予約し、録画した動画を ffmpeg でクロップ、リサイズする Windows 用の Python ツールです。

## 機能

- **予約録画**：指定した時刻に、NVIDIA App か ffmpeg で画面を録画する（[録画ソフトの選び方](/recslot/ja/getting-started/recorders/)）
- **crop処理、resize処理**：指定した動画から必要な範囲を切り出し、サイズを小さくする
- **Discord への通知**：録画の開始と終了を知らせる（任意）
- **Discord の `/status`**：離れた場所から録画の状態を確かめる（任意、GUI のみ）

## 提供形態

| | GUI | CLI |
| --- | --- | --- |
| 配布 | [Windows のインストーラー](https://github.com/7rikazhexde/recslot/releases/latest)（exe） | [PyPI](https://pypi.org/project/recslot/) のパッケージ |
| 起動 | スタートメニュー | `recslot` コマンド |

機能は同じで、設定も共通です。

## 使用例

### GUI

フォームで時刻と処理を設定し、「予約を開始」を押します。
詳細は [GUI の使い方](/recslot/ja/gui/overview/)を参照してください。

![録画中の recslot のウィンドウ。左にフォーム、右に残り時間と、録画と動画処理の一覧がある。](../../../../assets/screenshots/gui-ja.png)

### CLI

`recslot run` で予約します。
次の例は、`--dry-run` を付けて、キーを送らずに流れを確かめています。
詳細は [CLI の予約録画](/recslot/ja/cli/run/)を参照してください。

![ターミナルで recslot run を実行した画面。開始と停止のログが表示されている。](../../../../assets/screenshots/cli-run.png)

## 処理の流れ

次の表は、NVIDIA App で録画する場合の流れです。
ffmpeg で録画する場合は、ホットキーを使わず、recslot が ffmpeg を直接動かします。

| | recslot の動き | 詳細 |
| --- | --- | --- |
| 1. 確認 | すでに録画中でないかを調べる | [注意事項](/recslot/ja/reference/notes/) |
| 2. 開始 | 開始時刻に、NVIDIA App の録画のホットキーを送る | [予約録画](/recslot/ja/cli/run/) |
| 3. 停止 | 停止時刻に、もう一度ホットキーを送る | [予約録画](/recslot/ja/cli/run/) |
| 4. 動画の特定 | NVIDIA App のギャラリーのフォルダから、新しいファイルを見つける | [録画の保存先](/recslot/ja/settings/recording-folder/) |
| 5. crop処理、resize処理 | GPU で ffmpeg を実行し、別のファイルに保存する。元の録画は残る | [GUI](/recslot/ja/gui/crop-and-resize/)、[CLI](/recslot/ja/cli/crop-and-resize/) |

ホットキーはトグル動作で、開始と停止に同じキーを使います。
そのため、最初に録画中でないかを確かめます。

## 動作環境

Windows の場合です。
Mac については、[Mac で使う](/recslot/ja/getting-started/macos/)を参照してください。

| | 用途 |
| --- | --- |
| Windows 10 または 11 | recslot の実行 |
| [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/) と NVIDIA GPU | NVIDIA App での録画 |
| `ffmpeg` と `ffprobe`（`PATH` の設定が必要。[設定方法](/recslot/ja/getting-started/installation/#ffmpeg)）と NVIDIA GPU | crop処理、resize処理（ffmpeg 5.1 以降）、ffmpeg での録画（`gfxcapture` を含む ffmpeg 8.1 以降） |
| Python 3.12 以上 | CLI のみ（exe には同梱） |
