# 🎬 recslot

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
  <img alt="recslot" src="https://raw.githubusercontent.com/7rikazhexde/recslot/main/docs/assets/img/banner-light.png">
</picture>

<p align="center">
<a href="https://github.com/7rikazhexde/recslot/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"/></a>
<a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" alt="Python 3.12+"/></a>
<img src="https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white" alt="Platform: Windows"/>
<a href="https://flet.dev"><img src="https://img.shields.io/badge/GUI-Flet-5c6bc0" alt="GUI: Flet"/></a>
<img src="https://img.shields.io/badge/i18n-ja%20%7C%20en-informational" alt="i18n: ja | en"/>
<br/>
<a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv"/></a>
<a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"/></a>
<a href="https://docs.pytest.org"><img src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white" alt="Tests: pytest"/></a>
<a href="https://github.com/DavidAnson/markdownlint-cli2"><img src="https://img.shields.io/badge/docs-markdownlint-000000?logo=markdown&logoColor=white" alt="markdownlint"/></a>
<a href="https://github.com/pre-commit/pre-commit"><img src="https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white" alt="pre-commit"/></a>
</p>

[English README](https://github.com/7rikazhexde/recslot/blob/main/README.md)

`recslot` は、画面録画を予約するための Windows 向けコマンドラインツールです。
開始時刻に NVIDIA App の「録画開始」ホットキーを送り、停止時刻（または指定した録画時間の経過後）に「録画停止」ホットキーを送ります。

現在、recslot が対応している録画ソフトは [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/) だけです。
NVIDIA App の録画のホットキー（デフォルトは `Alt+F9`）を送り、NVIDIA App のギャラリーのフォルダで録画ファイルを見つけます。
NVIDIA App 側でホットキーを変えた場合は、recslot のホットキーも同じものに設定してください。

主な機能は次のとおりです。

- 開始時刻と、停止時刻または録画時間を指定した予約録画
- 録画開始の前に、すでに録画中でないかを確認する（録画中の可能性があれば続行するか尋ねる）
- 別のターミナルから、待機中の予約や録画中の処理を止める
- 現在の状態の表示

外部パッケージは使わず、標準ライブラリだけで動きます（Win32 API の呼び出しに `ctypes`、設定ファイルの読み込みに `tomllib` を使います）。

## 📋 動作環境

- Windows 10 / 11
- Python 3.12 以上
- [uv](https://docs.astral.sh/uv/)
- [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/)（録画のホットキーを有効にしておく。NVIDIA GPU が必要）
  recslot はこのホットキーを送り、NVIDIA App のギャラリーの場所から録画ファイルを見つけます（[録画の保存先](#-録画の保存先)を参照）。
- crop処理と resize処理を使う場合のみ：NVENC と CUDA に対応した `ffmpeg`（5.1 以降）と `ffprobe`（`PATH` に通しておく）

## 📦 インストール

インストールせずに、プロジェクトのフォルダから実行できます。

```powershell
uv run recslot --help
```

コマンドとしてインストールする場合は次のようにします。

```powershell
uv tool install .
recslot --help
```

## 🖥️ GUI

フォームでオプションを設定して予約できるウィンドウもあります。
GUI は任意の機能で、`gui` のオプション依存（[Flet](https://flet.dev)）が必要です。
コマンドラインは、これがなくても動きます。

```powershell
uv run --extra gui recslot gui
```

GUI 付きでインストールする場合は次のようにします。

```powershell
uv tool install ".[gui]"
recslot-gui
```

`recslot-gui` は、コンソールを出さずにウィンドウだけを開きます。
初回の起動時に、Flet のデスクトップ用クライアントを1回だけダウンロードします。

スタートメニューに「recslot」のショートカットを作るには、次のスクリプトを実行します（`-Desktop` を付けるとデスクトップにも作ります）。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\create-shortcut.ps1
```

ショートカットとウィンドウには、`src/recslot/gui/assets/` のアイコンを使います。
このアイコンは `scripts/make_icon.py` で描いています（`uv run --with pillow python scripts/make_icon.py`）。

recslot は、1つにまとめた `.exe`（PyInstaller や `flet pack` で作るもの）としては配布しません。
そのような exe は、Python を一時フォルダに展開してからキー入力を送るため、ウイルス対策ソフトのふるまい検知に止められやすいからです。
`uv tool install` なら、同じコードを通常の Python で動かせます。

- フォームの項目は `recslot run` のオプションと同じです。空欄の項目には `config.toml` の値か既定値を使います。NVIDIA App から読み取った録画の保存先は、どこから決めたかと合わせて表示します。
- 右側のパネルには、開始まで、続いて停止までの残り時間と、ログを表示します。
- 「停止」ボタンは、予約または録画を止めます（`recslot stop` と同じ動作）。GUI で始めた予約も、`recslot status` と `recslot stop` で確認したり止めたりできます。
- すでに録画中の可能性があるときは、続行するかをダイアログで尋ねます。
- 録画中にウィンドウを閉じると、停止キーを送ってから閉じます。
- 画面は日本語か英語で表示します（[表示言語](#表示言語)を参照）。
  `recslot --lang en gui` のように指定すると英語で開きます。

## 🚀 使い方

### `recslot run`：予約録画

```powershell
recslot run --start 21:00 --end 22:30
recslot run --start 21:00 --duration 90m
recslot run --now --duration 1h30m
recslot run --start 23:30 --end 01:00          # 停止時刻は翌日として扱う
recslot run --start 21:00 --duration 30m --hotkey ctrl+shift+f9
recslot run --start 21:00 --duration 30m --dry-run
```

| オプション | 説明 |
| --- | --- |
| `--start HH:MM[:SS]` | 録画開始時刻（ローカル時刻）。`--now` と同時には指定できない |
| `--now` | すぐに録画を開始する |
| `--end HH:MM[:SS]` | 録画停止時刻。`--duration` と同時には指定できない |
| `--duration` | 録画時間。`90m`、`1h30m`、`45s`、`2h` の形式で書く |
| `--hotkey` | 開始と停止に使うキー（デフォルトは `alt+f9`） |
| `--stop-hotkey` | 停止に別のキーを使う場合に指定する（省略時は `--hotkey` と同じ） |
| `--watch-dir PATH` | 録画ソフトの保存先フォルダ（後述の「録画の保存先」を参照） |
| `--output DIR` | 録画が終わったら、今回の録画ファイルを保存先から `DIR` に移動する |
| `--yes` | 録画中の可能性がある場合も、確認せずに続行する |
| `--dry-run` | キーを送らず、送るはずだったタイミングをログに出すだけにする |
| `--lead` | 開始の何秒前からカウントダウンを表示するか（デフォルトは 10） |
| `--margin DURATION` | 開始キーをこの時間だけ早く、停止キーをこの時間だけ遅く送る。秒数（`2`、`1.5`）か期間（`2s`）で指定する。デフォルトは `0` |
| `--log-file PATH` | ログをファイルにも追記する |
| `--no-notify` | この回は Discord に通知しない |
| `--crop PRESET` | 録画が終わったら、新しい録画を `[crop.presets]` のプリセットでクロップする（`recslot crop` を参照）。`auto` を指定すると、録画ごとに範囲を解析する（`recslot detect-crop` を参照）。プリセットが未登録なら、プリセット名の指定は無視する |
| `--resize-width PIXELS` | 録画が終わったら、新しい録画を縦横比を保ってこの幅に縮小する。単独でも、`--crop` と組み合わせても使える（組み合わせると 1 回で処理） |

時刻は次の規則で扱います。

- `--start` が現在時刻より過去ならエラーになります。ただし、過去 60 秒以内ならすぐに開始します。
- `--end` が開始時刻以前なら、翌日の時刻として扱います。
- 録画時間が 0 以下、または 24 時間を超える場合はエラーになります。
- `--duration` の録画時間は、開始キーを実際に送った時点から数えます。確認の応答を待って開始が遅れても、録画時間は短くなりません。`--end` の場合は停止時刻が固定です。
- `--margin` を指定すると、録画の前後に余裕を持たせます。
  録画ソフトはホットキーを受けてから反応するまでに少し時間がかかり、検証した環境では録画が指定より約 0.25 秒短くなりました。
  `1s` 程度の余裕を持たせると、指定した時間帯を欠けずに録画できます。
  `--now` の場合は開始を早められないので、停止側だけを延ばします。

ログは次の形式で出力します。

```text
[2026-12-11 21:00:00] START hotkey sent (alt+f9)
[2026-12-11 22:30:00] STOP hotkey sent (alt+f9)
```

待機中はカウントダウンを、録画中は残り時間を1行で上書き表示します。
`run` の実行中は、Windows のスリープと画面の消灯を抑止します。

終了コードの意味は次のとおりです。

- **0**：録画を終えた（録画中に `recslot stop` で止めた場合を含む）
- **1**：エラー
- **2**：引数の誤り
- **3**：録画開始前に取り消した（キーは送っていない）
- **130**：Ctrl+C で中断した

### `recslot stop`：途中停止

```powershell
recslot stop            # 実行中の recslot に停止を依頼する
recslot stop --force    # 実行中の recslot がなくても停止キーを1回送る
```

- `run` が**待機中**なら、キーを送らずに予約を取り消します。
- `run` が録画中なら、`run` 側が停止キーを送ってから終了します。
- `stop` は、`run` の終了を最大 5 秒待って結果を表示します。
- `--force` は、実行中の `run` がないときに、停止キー（設定ファイルの値、なければ `alt+f9`）を直接送ります。手動で始めた録画を止めたいときに使います。

`run` を実行しているターミナルで Ctrl+C を押した場合も同じ扱いです。
録画開始前なら何も送りません。
録画中なら、録画が開いたままにならないよう停止キーを1回送ってから終了します。

### `recslot status`：状態表示

```powershell
recslot status
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

実行中の `run` の有無、状態（`waiting`、`recording`、`stopping`）、開始と停止の予定時刻、残り時間、PID を表示します。
保存先フォルダが設定されていれば、録画ファイルの増加から推定した録画状態もあわせて表示します。

同時に実行できる `recslot run` は1つだけです。

### `recslot crop` と `recslot resize`：動画の処理

```powershell
recslot crop video.mp4 -c 912:509:44:314          # クロップだけ
recslot crop video.mp4 -c ip -w 640               # クロップとリサイズを 1 回で
recslot crop video.mp4 -c auto                    # 範囲を解析してからクロップ
recslot resize "C:\Videos\today" -w 640           # リサイズだけ
```

recslot で録画した動画に限らず、どの動画にも使えます。
対象は動画 1 本、またはフォルダ直下の mp4/mov すべてです。
処理には NVIDIA GPU と ffmpeg を使うので、NVENC と CUDA に対応した `ffmpeg`（5.1 以降）と `ffprobe` を `PATH` に通しておいてください。
出力では、各フレームのタイムスタンプをそのまま保ちます（`-fps_mode passthrough`）。
録画は可変フレームレートなので、長い録画を固定フレームレートにすると、1 秒あたり最大 90000 フレームまで複製してしまうことがあるためです。

| オプション | 内容 |
| --- | --- |
| `-c`、`--crop` | （`crop` のみ）`W:H:X:Y`（`crop=W:H:X:Y` でも可）、`[crop.presets]` のプリセット名、または `auto`（動画ごとに解析。`recslot detect-crop` を参照） |
| `-w`、`--resize-width` | リサイズ後の幅。縦横比は保ちます。`crop` では省略可（省略するとリサイズしない）。`resize` での既定は `[resize]` の `width` |
| `-o`、`--output` | 出力ファイル。フォルダを入力したときは出力フォルダ |
| `--crf` / `--nvenc-preset` | NVENC の品質（既定 23） / プリセット（既定 `p4`） |
| `--method` | `auto`（既定）、`gpu`、`legacy`。下の説明を参照 |
| `-y`、`--overwrite` | 既存の出力を上書きする |

`-o` を省略したときの出力先は次のとおりです。

- **`crop`**：ファイルなら入力と同じ場所に `名前_crop.mp4`（`-w` も付けたときは `名前_crop_resize.mp4`）、フォルダなら `<フォルダ>\cropped\`
- **`resize`**：ファイルなら入力と同じ場所の `resized\名前_resize.mp4`、フォルダなら `<フォルダ>\resized\`

同じ名前のファイルがあれば上書きせず、`_2`、`_3` …を付けます。

既定の `auto` では、デコード、クロップ、リサイズ、エンコードをすべて GPU 上で行います。
クロップとリサイズは NVDEC のデコーダ（`h264_cuvid`、`hevc_cuvid`、`av1_cuvid` など）で行い、NVENC でエンコードし、音声はそのままコピーします。
NVDEC はクロップ範囲の左端と上端を 4 の倍数に切り下げるため、recslot が先に左端と上端を 4 の倍数へ（最大 3px）、右端と下端を偶数へ（最大 1px）内側に寄せます。
選んだ範囲からはみ出すことはありません。
ffprobe で入力を読めない場合、GPU でデコードできないコーデックの場合、GPU での処理が失敗した場合は、従来の方式（GPU でデコード、CPU でクロップとリサイズ、NVENC でエンコード、音声は AAC 128k）でやり直します。

1080p 120fps の AV1 の録画 60 秒分では、GPU 方式が 4.6 秒、従来の方式が 14.5 秒でした。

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

### `recslot detect-crop`：クロップ範囲の解析

```powershell
recslot detect-crop video.mp4                     # 範囲を表示し、確認用の画像を書き出す
recslot detect-crop video.mp4 --save-preset game  # 結果をプリセットにも保存する
```

画面の中で映像が変化している部分を探します。
**画面に動画のウィンドウが 1 つだけあり、ほかは止まっている録画**が前提です。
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

| オプション | 意味 |
| --- | --- |
| `--method` | この方式だけを使う（複数指定可） |
| `--start` / `--end` | `interval` と `motion` で使う区間（秒） |
| `--preview PNG` / `--no-preview` | 範囲を赤枠で描いたフレームの書き出し先（既定は動画と同じフォルダの `名前_detect.png`）／書き出さない |
| `--save-masks` | 各方式が「変化あり」とした画素を白で描いた画像を `名前_mask_方式.png` に書き出す |
| `--save-preset NAME` | 結果を `config.toml` の `[crop.presets]` に保存する |

解析は ffmpeg が行い、優先度を「通常以下」にして裏で動きます。
`auto` はプリセット名には使えません。

#### 録画のあとに続けて処理する

`recslot run` に `--crop ip`、`--resize-width 640`、またはその両方を付けると、予約が終わったあとに新しい録画を処理します。

- 出力は録画と同じフォルダに書き出します（`--output` を指定したときは移動先）。クロップだけなら `名前_crop.mp4`、クロップとリサイズの両方なら `名前_crop_resize.mp4`、リサイズだけなら `resized\名前_resize.mp4` です。元の録画は残します。
- 処理は裏で、優先度を「通常以下」にして 1 本ずつ行います。予約そのものは先に終わるので、処理中でも次の予約を始められます。
- CLI は処理が終わるのを待ってから終了します。Ctrl+C を押すと処理を取り消します。
  GUI は裏で続け、処理中にウィンドウを閉じようとすると確認します。
  「今すぐ閉じる」は処理を取り消して閉じ、「終わってから閉じる」は処理が終わるのを待ちます。
- 処理中は 30 秒ごとに、進み具合をログに出します（例：`CROP [gpu] progress 6:52 / 1:04:01 (10 %, 7.99x, about 7:09 left)`）。
  1 分たっても実時間より遅い処理には、`slow:` の警告を 1 回だけ出します。
- 処理が終わるとログに出し、「クロップが完了しました」「リサイズが完了しました」「クロップとリサイズが完了しました」のいずれかを通知します（失敗したときは警告）。
- 取り消すと ffmpeg を止め、途中まで書いた出力ファイルを削除します。
  取り消した処理はログに出すだけで、通知はしません。
  タスクマネージャーなどで `ffmpeg.exe` を終了した場合も取り消しとして扱い、legacy 方式で処理し直すことはしません。
- プリセットが 1 つも登録されていなければ、`--crop PRESET` はログに一行出して無視します。録画と、指定があればリサイズは行います。プリセットがあるのに名前が違う場合は、何も始めずにエラーにします。
- `--crop auto` は、録画ごとに範囲を解析してからクロップします。範囲が見つからなかった録画は処理せず、ログと通知で警告します。完了の通知には、使った範囲と、範囲を見つけた方式を「範囲：crop=917:516:42:311 (interval)」の形で入れます。「自動解析」を選んで「動画処理を開始」を押したときも同じです。
- `--output` と同じく、録画の保存先（`watch_dir`）が分かっている必要があります。

#### GUI での指定

GUI では、「crop処理・resize処理」の欄で何をするかを指定します。

- 「crop処理」にチェックを入れてプリセットを選ぶか、「resize処理」にチェックを入れて幅を入れます。両方も選べます。幅の初期値は `[resize]` の `width` です。プリセットの一覧の最後には「自動解析」（`auto`）があり、プリセットを登録していなくても、動画ごとに範囲を解析してクロップできます。
- 「範囲を選ぶ」を押すと、動画のフレームを見ながら範囲を手で選べます。動画は「処理する動画」のファイルを使い、空ならファイルを選びます。
  - **最初の範囲**：プリセット欄で選んでいるプリセットの範囲を赤枠で表示します。範囲が動画からはみ出すときは、動画の内側に切り詰めます。「自動解析」を選んでいるときや、プリセットがないときは、赤枠なしで始まります。
  - **選び方**：フレームの上をドラッグするか、W、H、X、Y の数値を入力します。数値は元の動画の座標です。
  - **拡大表示**：カーソル付近を 4 倍で表示します。
  - **移動**：スライダーと、5 秒または 1 フレームずつ動くボタンで、表示するフレームを変えます。
  - **自動解析**：解析した範囲を選択に入れます。そこから手で調整できます。
  - **プリセットに保存**：`[crop.presets]` に保存し、プリセット欄で選んだ状態にします。同じ名前のプリセットがあるときは、もう一度押すと上書きします。
- この指定は、予約した録画が終わったあとの処理に使います。
- 「動画処理を開始」にも同じ指定を使います。チェックボックスの下で動画ファイルかフォルダを選んでボタンを押すと、予約とは別に、録画済みの動画をすぐに処理します。録画後の処理と同じ待ち行列に入るので、予約の待機中や録画中でも実行できます。
- 「Discord に通知」にチェックが入っていれば、「動画処理を開始」でも Discord に通知します。受け付けたとき（`start`）、1 本ずつ完了したとき（`complete`）、失敗したとき（`warn`）に送ります。
- 隣の「処理を取り消す」は、実行中と順番待ちの処理をすべて取り消します。「動画処理を開始」で受け付けた処理も、予約の録画の処理も対象です。

GUI のログは、マウスで複数行にまたがって選択できます。
「すべてコピー」で、表示しているログをまとめてコピーできます。

起動したときと設定を保存したときには、使われている設定をログに `CONFIG` の行として出します。
出す内容は、設定ファイルの場所、ホットキー、マージン、録画の保存先、crop処理のプリセット、resize処理の幅、伏せ字にした Discord の通知先です。
「ログ」の横のドロップダウンで、表示する内容を絞り込めます。

| 表示 | 表示する内容 |
| --- | --- |
| 警告とエラーだけ | 警告とエラーだけ |
| 通常（既定） | 予約、動画処理、設定（`CONFIG`）の行 |
| 詳細（GUI の操作も） | 通常の内容に加えて、GUI の操作を `UI` の行として表示する。チェックボックス、ドロップダウン、入力欄（変更して離れたとき）、ボタンの操作 |

隠した行も残っているので、表示を切り替えるとまた表示されます。

`CROP done`、`VIDEO done`、`MOVE` の行にある出力先のパスはリンクになっています。
クリックすると、エクスプローラーで格納先のフォルダを開き、そのファイルを選んだ状態にします（`explorer /select,`）。
動画そのものは開きません。
ファイルがなくなっている場合は、フォルダだけを開きます。

## 📁 録画の保存先

recslot は、録画ソフトの保存先フォルダを監視します。
監視の目的は、すでに録画中かどうかの推定、停止キーのあとに録画が止まったかの確認、`--output` で移動するファイルの特定の3つです。
保存先は次の順で決めます。

1. `--watch-dir` の指定
2. NVIDIA App のギャラリーの場所（設定 > ファイルと空きディスク領域 > ギャラリーの場所）。レジストリから自動で読み取る
3. 設定ファイルの `watch_dir`（NVIDIA App の設定を読めない場合）

どのフォルダを使ったか、どこから決めたかはログに表示します。

NVIDIA App は、録画中のファイルをギャラリーの場所のサブフォルダ（たとえば `Desktop`）に直接書き込みます。
そのため、そこを見れば録画中かどうかを推定できます。

`--output DIR` を指定すると、今回の録画ファイル（開始キーのあとに保存先に現れた動画ファイル）を、録画ソフトが書き終えるのを待ってから `DIR` に移動します。
recslot から録画ソフトの保存先は変えられないので、録画後に移動する形で保存先を変えます。
`DIR` に同じ名前のファイルがあっても上書きせず、`名前 (1).mp4` のような名前にします。
`DIR` は保存先の中のフォルダ（たとえば `Videos\kept`）でもかまいません。
そのフォルダの動画は新しい録画とみなさないので、移動と処理はどの録画も1回だけです。

停止キーを送ったあと、recslot は保存先をもう一度調べます。
動画ファイルがまだ大きくなり続けていれば、録画ソフトの状態と食い違っている可能性があると警告します。
たとえば、すでに動いていた録画を開始キーで止めてしまい、停止キーで新しい録画が始まった場合です。
その場合は `recslot stop --force` で停止キーを1回送ってください。

## ⚙️ 設定ファイル

設定ファイルは `%APPDATA%\recslot\config.toml` に置きます（なくても動きます）。
コマンドラインの指定が設定ファイルより優先されます。

```toml
hotkey = "alt+f9"
stop_hotkey = "alt+f9"
watch_dir = "%USERPROFILE%\\Videos"   # NVIDIA App の設定を読めない場合だけ使う
lead = 10
margin = "1s"         # 秒数（例：1.5）でも指定できる
language = "ja"       # 表示言語："ja" か "en"
```

`watch_dir` には `%USERPROFILE%` のような環境変数を書けます。

recslot が出力するもの（コンソール、`--log-file`、GUI のログ、Discord の通知）では、ホームフォルダを `%USERPROFILE%` と表示します。
Linux の `~` と同じ考え方です。
`C:\Users\<名前>\Videos` は `%USERPROFILE%\Videos` と表示されるので、ログを貼り付けても Windows のユーザー名は出ません。

ホットキーには、修飾キー（`ctrl`、`alt`、`shift`、`win`）と通常キー（`f1`〜`f24`、`a`〜`z`、`0`〜`9`）を `+` でつないで指定します（大文字と小文字は区別しません）。
たとえば `ctrl+shift+f9` のように書きます。

状態ファイルと停止の依頼ファイルは `%LOCALAPPDATA%\recslot\` に置かれます。

### 表示言語

GUI、Discord の通知、コマンドラインのメッセージは、日本語（`ja`）か英語（`en`）で表示します。
両方の言語がインストールされ、recslot を起動するたびに次の順で言語を決めます。

1. **コマンドライン**：`--lang ja` か `--lang en`（例：`recslot --lang en gui`）
2. **環境変数**：`RECSLOT_LANG`
3. **設定ファイル**：`config.toml` の `language`（GUI の設定画面でも変えられます）
4. **Windows の表示言語**：日本語なら `ja`、それ以外なら `en`

GUI の設定画面で変えた言語は、GUI を開き直すと反映されます。
値の確認で出るエラーメッセージ（config.toml、時刻、ホットキー、crop の値など）も、表示言語に合わせます。
ログの行（`CONFIG`、`VIDEO`、`CROP` など）は、どちらの言語でも英語のままです。
どこで出したログでも同じように読めるようにするためです。

### GUI で設定を編集する

GUI の上部にある歯車のボタン（設定）を押すと、設定の画面が開きます。
`config.toml` があればその値を表示し、変更した値を `config.toml` に保存します。
空欄の項目は既定値を使います。
保存する前にすべての値を確かめ、それまでのファイルは `config.toml.bak` として残します。
ファイルを書き直すので、ファイル内のコメントは残りません。

同じ画面で、ユーザー環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` を設定・削除することもできます。
URL の入力欄は入力した文字を伏せて表示し、URL そのものは表示しません。
表示するのは `https://discord.com/api/webhooks/****/****` のような伏せ字だけです。
`config.toml` にすでに `webhook_url` がある場合は、そのまま残します。

## 🔔 Discord への通知

録画を開始したときと、録画が終わったとき（録画時間と移動したファイルを含む）に、Webhook を使って Discord のチャンネルに通知できます。

**Webhook URL は秘密の情報です。**
URL を知っている人は誰でも、そのチャンネルに投稿できます。
プロジェクトのフォルダに置いたり、コミットしたりしないでください。
recslot は、次の場所から URL を読み取ります（先に見つかった方を使います）。

1. 環境変数 `RECSLOT_DISCORD_WEBHOOK_URL`
2. `%APPDATA%\recslot\config.toml` の `[notify.discord]` にある `webhook_url`

recslot が URL を表示する場所（ログ、`recslot status`、GUI、エラーメッセージ）では、`https://discord.com/api/webhooks/****/****` のように伏せて表示します。
`https://discord.com/api/webhooks/...` 以外の URL は受け付けません。

```toml
[notify.discord]
webhook_url = "https://discord.com/api/webhooks/<id>/<token>"  # 環境変数で指定してもよい
username = "recslot notify bot"       # Discord に表示する名前
events = ["start", "complete"]        # "warn"、"error" も指定できる
mention = ""                          # 任意。たとえば "<@自分のユーザー ID>"
```

| イベント | 通知するとき |
| --- | --- |
| `start` | 開始キーを送った直後。開始時刻、停止予定時刻、録画時間、マージン |
| `complete` | 停止して、ファイルを移動したあと。停止時刻、実際の録画時間、結果、移動したファイル |
| `warn` | 録画中の可能性があって予約を取り消したとき、録画ソフトとの食い違い、ファイルを移動できなかったとき |
| `error` | 予期しないエラー |

```powershell
recslot notify test   # テストメッセージを送る
recslot status        # 伏せ字の通知先を表示する（"Notifications: ..."）
```

通知は裏で送り、タイムアウトは 5 秒です。
送れなかった場合はログに警告を出すだけで、録画は止めません。
`--dry-run` のときは送りません。
フルパスは送らず、ファイル名だけを送ります。
GUI では「Discord に通知」のチェックボックスを使います。
チェックボックスを右クリックして「テスト送信」を選ぶと、確認のあとにテストメッセージを送ります。

## ⚠️ 注意事項

- **ホットキーはトグル動作です。**
  recslot は録画ソフトの実際の状態を読み取れません。
  開始キーを送った時点ですでに録画中だった場合、その録画は開始されるのではなく停止します。
- 手動で始めた録画を検出するには、録画の保存先が分かっている必要があります（前述）。
  recslot は、そのフォルダ（サブフォルダを含む）にある動画ファイル（`.mp4`、`.mkv`、`.mov`、`.flv`）のうち更新日時が新しいものについて、約 3 秒の間にサイズが増えたかを調べます。
  この判定は推定です。
  録画ソフトが別のフォルダに書き込んでいる場合や、書き込みの間隔が長い場合は検出できません。
  逆に、ほかのソフトがそのフォルダに動画ファイルを書き込んでいると、録画中と誤って判定することがあります。
  recslot 自身の crop処理と resize処理の出力（名前が `_crop`、`_resize`、`_crop_resize` で終わるファイルと、`cropped`、`resized` フォルダ）は対象外です。
  前の録画を処理している最中でも、録画中とは判定しません。
  判定は開始時刻の直前に行い、録画中の可能性があれば続行するかを尋ねます（`--yes` を付けると尋ねません。コンソールから実行していない場合は予約を取り消します）。
- 録画ソフト側で、ホットキーと録画機能を有効にしておく必要があります。
  recslot はキーを押すだけです。
- ホットキーは前面のウィンドウにも届きます。
  前面のアプリが同じキーの組み合わせ（たとえば `Alt+F9`）に反応すると、意図しない動作をする可能性があります。
  また、管理者権限で動いているアプリには、recslot 自身も管理者権限で動いていない限り、Windows が擬似的なキー入力を届けません。
- キーは `SendInput` でスキャンコードを指定して送ります。オーバーレイ系のアプリには、仮想キーコードだけのイベントを無視するものがあるためです。
- PC と、`recslot run` を実行しているターミナルは起動したままにしてください。録画中にターミナルのウィンドウを閉じると、停止キーは送られません。

## 💬 免責事項

recslot は非公式のツールです。
NVIDIA とは関係がなく、NVIDIA による承認やサポートも受けていません。
NVIDIA と NVIDIA App は NVIDIA Corporation の商標です。
そのほかの製品名と商標は、それぞれの所有者に帰属します。

クロップ範囲の自動解析（`detect-crop`、`auto`）は、画面に動画のウィンドウが 1 つだけあり、ほかは止まっている録画を前提にしています。
希望どおりの範囲にならないことや、別の範囲を選ぶことがあります。
確認用の画像で結果を確かめ、合わないときはプリセットを使ってください。

## 🔨 開発

```powershell
uv sync --extra gui   # GUI のテストはこれがなくても動く
uv run pytest
uv run ruff check
uv run ruff format --check
```

編集中は `uv run pytest --testmon` を使うと、前回の `--testmon` 以降の変更に関係するテストだけを実行します（[pytest-testmon](https://testmon.org/)。初回はすべて実行します）。
追跡するのは Python のコードだけです。
コミットの前と、メッセージファイル（`src/recslot/locales/*.toml`）やサブプロセスで動く end-to-end テストだけが通るコードを変えたあとは、`uv run pytest` ですべて実行してください。

コミットの前には [pre-commit](https://pre-commit.com/) が ruff と markdownlint を実行します。

```powershell
uv run pre-commit install           # クローンごとに 1 回
uv run pre-commit run --all-files   # 手動ですべてを確認する
```

`scripts\check.ps1` を実行すると、テスト、ruff、pre-commit のフックをまとめて実行します。

## 📄 ライセンス

[MIT](https://github.com/7rikazhexde/recslot/blob/main/LICENSE)
