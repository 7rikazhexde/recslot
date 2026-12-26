---
title: 動画の crop処理と resize処理
---

`recslot crop` は動画の一部を切り出し（crop処理）、`recslot resize` は縦横比を保って幅を縮めます（resize処理）。
recslot で録画した動画に限らず、どの動画にも使えます。
対象は動画 1 本、またはフォルダ直下の mp4/mov すべてです。

:::note[必要なもの]
どの OS でも、`ffmpeg` と `ffprobe` を使います（[設定方法](/recslot/ja/getting-started/installation/#ffmpeg)）。

- **Windows の場合**：NVIDIA GPU と、NVENC と CUDA に対応した ffmpeg 5.1 以降が必要です。
- **macOS の場合**：Mac の動画処理機能（VideoToolbox）を使うため、NVIDIA GPU は不要です。
- **Linux の場合**：NVIDIA GPU があれば使い、なければ CPU で処理します。

:::

## 使い方の例

### 範囲を指定して crop処理を実行する

`-c` に、残す範囲を `幅:高さ:左端:上端` の形で指定します。
次の例では、`video.mp4` の左から 44、上から 314 の位置にある 912×509 の範囲を残し、`video_crop.mp4` に書き出します。

```sh
recslot crop video.mp4 -c 912:509:44:314
```

### crop処理と resize処理を 1 回で実行する

`-c` には、設定ファイルに登録したプリセットの名前も書けます。
`-w` を付けると、crop処理のあとに、縦横比を保ってその幅に resize処理をします。
次の例では、プリセット `ip` の範囲を残してから幅 640 に縮め、`video_crop_resize.mp4` に書き出します。

```sh
recslot crop video.mp4 -c ip -w 640
```

プリセットの登録の仕方は、このページの[プリセットとリサイズの幅](#プリセットとリサイズの幅)を参照してください。

### 範囲を解析してから crop処理を実行する

`-c auto` を指定すると、動画の中で映像が変化している部分を探してから、その範囲で crop処理をします。
次の例では、`video.mp4` の範囲を解析し、`video_crop.mp4` に書き出します。

```sh
recslot crop video.mp4 -c auto
```

:::caution
解析は、画面に動画のウインドウが 1 つだけあり、ほかは止まっている録画を前提にしています。
希望どおりの範囲にならないことがあるので、[`recslot detect-crop`](/recslot/ja/cli/detect-crop/) の確認用の画像で結果を確かめてください。
:::

### フォルダの動画の resize処理をまとめて実行する

入力にフォルダを指定すると、その直下の mp4/mov をすべて処理します。
次の例では、`today` フォルダの動画をすべて幅 640 に縮め、その中の `resized` フォルダに書き出します。

- **Windows の場合**：

  ```powershell
  recslot resize "C:\Videos\today" -w 640
  ```

- **macOS、Linux の場合**：

  ```sh
  recslot resize "$HOME/recordings/today" -w 640
  ```

### 出力先を指定する

`-o` を付けると、出力するファイルを指定できます。
入力がフォルダのときは、出力するフォルダを指定します。
次の例では、`video.mp4` をプリセット `ip` の範囲で切り出し、`clips` フォルダの `video-ip.mp4` に書き出します。

- **Windows の場合**：

  ```powershell
  recslot crop video.mp4 -c ip -o D:\clips\video-ip.mp4
  ```

- **macOS、Linux の場合**：

  ```sh
  recslot crop video.mp4 -c ip -o "$HOME/clips/video-ip.mp4"
  ```

## オプション

| オプション | 内容 |
| --- | --- |
| `-c`、`--crop` | （`crop` のみ）`W:H:X:Y`（`crop=W:H:X:Y` でも可）、`[crop.presets]` のプリセット名、または `auto`（動画ごとに解析。[クロップ範囲の解析](/recslot/ja/cli/detect-crop/)を参照） |
| `-w`、`--resize-width` | リサイズ後の幅。縦横比は保ちます。`crop` では省略可（省略するとリサイズしない）。`resize` での既定は `[resize]` の `width` |
| `-o`、`--output` | 出力ファイル。フォルダを入力したときは出力フォルダ |
| `--crf` | 画質。小さいほど高画質（既定 23） |
| `--nvenc-preset` | NVENC のプリセット（既定 `p4`）。NVIDIA GPU で書き出すときだけ効く |
| `--method` | `auto`（既定）、`gpu`、`legacy`。下の説明を参照 |
| `-y`、`--overwrite` | 既存の出力を上書きする |

## 出力先

`-o` を省略したときの出力先は次のとおりです。

- **`crop`**：ファイルなら入力と同じ場所に `名前_crop.mp4`（`-w` も付けたときは `名前_crop_resize.mp4`）、フォルダなら `<フォルダ>/cropped/`
- **`resize`**：ファイルなら入力と同じ場所の `resized/名前_resize.mp4`、フォルダなら `<フォルダ>/resized/`

同じ名前のファイルがあれば上書きせず、`_2`、`_3` …を付けます。
元の動画は消さずに残します。

リンクに対応したターミナルでは、処理の開始時に表示される出力先のパスから、[格納先のフォルダを開けます](/recslot/ja/cli/run/#ログの出力先)。

## 処理の方式

`--method` で選べる方式は次のとおりです。
既定の `auto` は `gpu` で処理し、できないときは `legacy` でやり直します。

| | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- |
| `gpu` | すべて NVIDIA GPU で処理する | 読み込みと書き出しを VideoToolbox、クロップとリサイズを CPU で処理する | すべて NVIDIA GPU で処理する |
| `legacy` | クロップとリサイズだけを CPU で処理する | すべて CPU で処理する | すべて CPU で処理する |

どの OS でも、各フレームのタイムスタンプをそのまま保ちます（`-fps_mode passthrough`）。
録画は可変フレームレートなので、長い録画を固定フレームレートにすると、1 秒あたり最大 90000 フレームまで複製してしまうことがあるためです。

### Windows の場合

クロップとリサイズは NVDEC のデコーダ（`h264_cuvid`、`hevc_cuvid`、`av1_cuvid` など）で行い、NVENC でエンコードし、音声はそのままコピーします。
NVDEC はクロップ範囲の左端と上端を 4 の倍数に切り下げるため、recslot が先に左端と上端を 4 の倍数へ（最大 3px）、右端と下端を偶数へ（最大 1px）内側に寄せます。
選んだ範囲からはみ出すことはありません。
ffprobe で入力を読めない場合、GPU でデコードできないコーデックの場合、GPU での処理が失敗した場合は、`legacy`（GPU でデコード、CPU でクロップとリサイズ、NVENC でエンコード、音声は AAC 128k）でやり直します。

1080p 120fps の AV1 の録画 60 秒分では、`gpu` が 4.6 秒、`legacy` が 14.5 秒でした。

### macOS の場合

音声はそのままコピーします。
出力の幅が 4096 ピクセルを超える動画は、H.265 で保存します。

### Linux の場合

`gpu` は、NVIDIA GPU で Windows の場合と同じように処理します。
NVIDIA GPU がなければ、`gpu` はすぐに失敗し、`legacy` で処理し直します。
このとき、ログに `falling back to the legacy method` と出ます。
GPU を使えるかの確かめ方は、[GPU を使う](/recslot/ja/getting-started/installation/#gpu-を使う)を参照してください。

## プリセットとリサイズの幅

クロップのプリセットとリサイズの幅は `config.toml` に書いておけます。

```toml
[crop.presets]
ip = "826:462:0:665"
pd = "1255:708:2:670"

[resize]
width = 640
```

どちらも GUI の設定画面（「crop処理・resize処理」の欄）で設定できます。
以前の書き方である `[crop]` の `width` も読み込みます。
設定画面で保存すると、`[resize]` に移ります。

## 予約録画のあとに処理する

`recslot run` に `--crop`、`--resize-width`、またはその両方を付けると、予約が終わったあとに新しい録画を処理します。
次の例では、21:00 から 30 分録画し、終わったらプリセット `ip` の範囲で crop処理をして、幅 640 に resize処理をします。

```sh
recslot run --start 21:00 --duration 30m --crop ip --resize-width 640
```

- 出力は録画と同じフォルダに書き出します（`--output` を指定したときは移動先）。クロップだけなら `名前_crop.mp4`、クロップとリサイズの両方なら `名前_crop_resize.mp4`、リサイズだけなら `resized/名前_resize.mp4` です。元の録画は残します。
- 処理は裏で 1 本ずつ行います。Windows の場合は、優先度を「通常以下」にします。予約そのものは先に終わるので、処理中でも次の予約を始められます。
- CLI は処理が終わるのを待ってから終了します。Ctrl+C を押すと処理を取り消します。
  GUI は裏で続け、処理中にウインドウを閉じようとすると確認します。
  「今すぐ閉じる」は処理を取り消して閉じ、「終わってから閉じる」は処理が終わるのを待ちます。
- 処理中は 30 秒ごとに、進み具合をログに出します（例：`CROP [gpu] progress 6:52 / 1:04:01 (10 %, 7.99x, about 7:09 left)`）。
  1 分たっても実時間より遅い処理には、`slow:` の警告を 1 回だけ出します。
- 処理が終わるとログに出し、「クロップが完了しました」「リサイズが完了しました」「クロップとリサイズが完了しました」のいずれかを通知します（失敗したときは警告）。
- 取り消すと ffmpeg を止め、途中まで書いた出力ファイルを削除します。
  取り消した処理はログに出すだけで、通知はしません。
  Windows の場合は、タスクマネージャーなどで `ffmpeg.exe` を終了したときも取り消しとして扱い、legacy 方式で処理し直すことはしません。
- プリセットが 1 つも登録されていなければ、`--crop PRESET` はログに一行出して無視します。録画と、指定があればリサイズは行います。プリセットがあるのに名前が違う場合は、何も始めずにエラーにします。
- `--crop auto` は、録画ごとに範囲を解析してからクロップします。範囲が見つからなかった録画は処理せず、ログと通知で警告します。完了の通知には、使った範囲と、範囲を見つけた方式を「範囲：crop=917:516:42:311 (interval)」の形で入れます。「自動解析」を選んで「動画処理を開始」を押したときも同じです。
- `--output` と同じく、録画の保存先（`watch_dir`）が分かっている必要があります。
