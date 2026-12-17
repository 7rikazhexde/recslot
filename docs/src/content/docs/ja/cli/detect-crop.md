---
title: クロップ範囲の解析（recslot detect-crop）
---

`recslot detect-crop` は、録画の画面の中で映像が変化している部分を探し、crop処理の範囲（`crop=W:H:X:Y`）を表示します。

:::caution[解析の前提]
画面に動画のウィンドウが 1 つだけあり、ほかは止まっている録画を前提にしています。
希望どおりの範囲にならないことや、別の範囲を選ぶことがあります。
確認用の画像で結果を確かめ、合わないときはプリセットを手で登録してください（[GUI での crop処理と resize処理](/recslot/ja/gui/crop-and-resize/)を参照）。
:::

## 使い方の例

### 範囲を調べる

次の例では、`video.mp4` の範囲を調べて表示します。
あわせて、範囲を赤枠で描いた確認用の画像を、動画と同じフォルダの `video_detect.png` に書き出します。

```powershell
recslot detect-crop video.mp4
```

### 結果をプリセットに保存する

`--save-preset` を付けると、見つけた範囲を設定ファイルの `[crop.presets]` に保存します。
次の例では、`game` という名前で保存します。

```powershell
recslot detect-crop video.mp4 --save-preset game
```

保存したプリセットは、`recslot crop video.mp4 -c game` や `recslot run --crop game` で使えます。

### 区間と方式を指定して調べる

動画の一部だけで映像が動いている場合は、`--start` と `--end`（秒）で区間を指定します。
次の例では、60 秒目から 120 秒目までを、`interval` の方式だけで調べます。

```powershell
recslot detect-crop video.mp4 --method interval --start 60 --end 120
```

## 解析の方式

次の方式を順に試し、動画のウィンドウらしい結果が出た最初の方式を採用します。

| 方式 | 見るもの |
| --- | --- |
| `frames` | 動画の 25%、50%、75% の位置の 3 フレーム。3 組のどの組み合わせでも差がある画素を使う。速い |
| `interval` | 動画全体（または `--start`、`--end` の区間）の 8 か所で、0.5 秒間隔のフレームの差分。どれかで変化した画素を使う |
| `motion` | ffmpeg の `cropdetect=mode=mvedges`（動きベクトル。デコーダーが動きベクトルを出すコーデックのみ） |

次の場合は、その方式の結果を採用しません。

- **変化が少ない**：ほとんど何も変化していない。
- **範囲が広すぎる**：画面のほぼ全体が変化している（動画以外も動いている）。
- **範囲が狭すぎる**：範囲がごく小さい。
- **埋まり方が薄い**：範囲の半分未満しか変化していない（動画の一部だけが動いた）。

出力には、方式ごとの結果と理由、採用した範囲（`crop=W:H:X:Y`）が出ます。

## オプション

| オプション | 意味 |
| --- | --- |
| `--method` | この方式だけを使う（複数指定可） |
| `--start` / `--end` | `interval` と `motion` で使う区間（秒） |
| `--preview PNG` / `--no-preview` | 範囲を赤枠で描いたフレームの書き出し先（既定は動画と同じフォルダの `名前_detect.png`）／書き出さない |
| `--save-masks` | 各方式が「変化あり」とした画素を白で描いた画像を `名前_mask_方式.png` に書き出す |
| `--save-preset NAME` | 結果を `config.toml` の `[crop.presets]` に保存する |

解析は ffmpeg が行い、優先度を「通常以下」にして裏で動きます。
`auto` はプリセット名には使えません。
確認用の画像（`名前_detect.png`、`名前_mask_方式.png`）は、確かめ終わったら消してかまいません。
