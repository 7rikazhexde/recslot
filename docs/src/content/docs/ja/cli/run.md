---
title: 予約録画（recslot run）
---

`recslot run` は、指定した時刻に録画を始め、指定した時刻か時間のあとに止めます。
使う録画ソフトは OS によって違います。

- **Windows の場合**：NVIDIA App に録画のホットキー（既定は `Alt+F9`）を送って始め、もう一度送って止めます。
  `--recorder ffmpeg` を付けるか、`--window` か `--display` で範囲を指定すると、ffmpeg で録画します。
- **macOS の場合**：ScreenCaptureKit で録画します。ホットキーは使いません。
- **Linux の場合**：ffmpeg で録画します。ホットキーは使いません。

録画する範囲と音の指定は、[録画ソフトの選び方](/recslot/ja/getting-started/recorders/#cli-で録画する範囲を選ぶ)を参照してください。

:::caution[NVIDIA App のホットキーはトグル動作です]
recslot は NVIDIA App の状態を読み取れません。
開始キーを送った時点ですでに録画中だと、その録画は始まるのではなく止まります。
そのため recslot は、開始の直前に録画中かどうかを推定し、録画中の可能性があれば続けるかを尋ねます。
推定の仕組みは[注意事項](/recslot/ja/reference/notes/)を参照してください。
:::

## 使い方の例

特に書いていない例は、Windows、macOS、Linux で同じように使えます。

### 開始時刻と停止時刻を指定する

21:00 に録画を始め、22:30 に止めます。

```sh
recslot run --start 21:00 --end 22:30
```

### 開始時刻と録画時間を指定する

21:00 から 90 分録画します。
録画時間は `90m`、`1h30m`、`45s`、`2h` のように書きます。

```sh
recslot run --start 21:00 --duration 90m
```

### すぐに録画を始める

`--now` を付けると、待たずに録画を始めます。
次の例では、いまから 1 時間 30 分録画します。

```sh
recslot run --now --duration 1h30m
```

### 日付をまたいで録画する

停止時刻が開始時刻より前なら、翌日の時刻として扱います。
次の例では、23:30 から翌日の 1:00 まで録画します。

```sh
recslot run --start 23:30 --end 01:00
```

### NVIDIA App のホットキーに合わせる（Windows の場合）

NVIDIA App のホットキーを変えている場合は、`--hotkey` で同じキーを指定します。
次の例では、21:00 から 30 分の録画を、`Ctrl+Shift+F9` で開始して停止します。

```powershell
recslot run --start 21:00 --duration 30m --hotkey ctrl+shift+f9
```

停止に別のキーを使う場合は、`--stop-hotkey` も指定します。
毎回同じキーを使うなら、設定ファイルの `hotkey` に書いておけます（[設定ファイル](/recslot/ja/settings/config-file/)を参照）。

### 録画せずに試す

`--dry-run` を付けると、録画せずに、開始と停止の時刻をログに出します。
NVIDIA App の場合も、キーは送りません。
次の例では、21:00 から 30 分の予約を試します。

```sh
recslot run --start 21:00 --duration 30m --dry-run
```

### 録画の前後に余裕を持たせる

`--margin` を付けると、録画をその時間だけ早く始め、その時間だけ遅く止めます。
NVIDIA App はホットキーを受けてから反応するまでに少し時間がかかり、検証した環境では録画が指定より約 0.25 秒短くなりました。
`1s` 程度の余裕を持たせると、指定した時間帯を欠けずに録画できます。
次の例では、21:00 の 1 秒前に録画を始め、22:30 の 1 秒後に止めます。

```sh
recslot run --start 21:00 --end 22:30 --margin 1s
```

`--now` の場合は開始を早められないので、停止側だけを延ばします。

### 録画を別のフォルダに移して処理する

`--output` を付けると、録画が終わったあとに、今回の録画ファイルを指定したフォルダに移します。
`--crop` と `--resize-width` を付けると、移した録画に crop処理と resize処理をします。
次の例では、録画を `recordings` フォルダに移し、プリセット `ip` の範囲で crop処理をしてから、幅 640 に resize処理をします。

- **Windows の場合**：

  ```powershell
  recslot run --start 21:00 --duration 30m --output D:\recordings --crop ip --resize-width 640
  ```

- **macOS、Linux の場合**：

  ```sh
  recslot run --start 21:00 --duration 30m --output "$HOME/recordings" --crop ip --resize-width 640
  ```

プリセットの登録の仕方と出力のファイル名は、[動画の crop処理と resize処理](/recslot/ja/cli/crop-and-resize/)を参照してください。

### ログをファイルにも残す

`--log-file` を付けると、コンソールに出すログを、指定したファイルにも追記します。
次の例では、21:00 から 30 分録画し、ログをホームフォルダの `recslot.log` にも残します。

- **Windows の場合**：

  ```powershell
  recslot run --start 21:00 --duration 30m --log-file "$env:USERPROFILE\recslot.log"
  ```

- **macOS、Linux の場合**：

  ```sh
  recslot run --start 21:00 --duration 30m --log-file "$HOME/recslot.log"
  ```

## オプション

### 共通のオプション

| オプション | 説明 |
| --- | --- |
| `--start HH:MM[:SS]` | 録画開始時刻（ローカル時刻）。`--now` と同時には指定できない |
| `--now` | すぐに録画を開始する |
| `--end HH:MM[:SS]` | 録画停止時刻。`--duration` と同時には指定できない |
| `--duration` | 録画時間。`90m`、`1h30m`、`45s`、`2h` の形式で書く |
| `--window [TITLE]` | 録画するウインドウの題名（一部でもよい）。題名を省略すると一覧から選ぶ。`--display` と同時には指定できない |
| `--display NUMBER` | 録画するディスプレイの番号（省略時はメイン） |
| `--sound`、`--no-sound` | 音を録るかどうか（省略時は設定ファイルの値、なければ録る）。NVIDIA App では使わない |
| `--watch-dir PATH` | 録画の保存先フォルダ。NVIDIA App では、NVIDIA App の保存先を recslot に教える（[録画の保存先](/recslot/ja/settings/recording-folder/)を参照） |
| `--output DIR` | 録画が終わったら、今回の録画ファイルを保存先から `DIR` に移動する |
| `--dry-run` | 録画せず、開始と停止のタイミングをログに出すだけにする |
| `--lead` | 開始の何秒前からカウントダウンを表示するか（既定は 10） |
| `--margin DURATION` | この時間だけ早く始め、この時間だけ遅く止める。秒数（`2`、`1.5`）か期間（`2s`）で指定する。既定は `0` |
| `--log-file PATH` | ログをファイルにも追記する |
| `--no-notify` | この回は Discord に通知しない |
| `--crop PRESET` | 録画が終わったら、新しい録画を `[crop.presets]` のプリセットでクロップする（[動画の crop処理と resize処理](/recslot/ja/cli/crop-and-resize/)を参照）。`auto` を指定すると、録画ごとに範囲を解析する（[クロップ範囲の解析](/recslot/ja/cli/detect-crop/)を参照）。プリセットが未登録なら、プリセット名の指定は無視する |
| `--resize-width PIXELS` | 録画が終わったら、新しい録画を縦横比を保ってこの幅に縮小する。単独でも、`--crop` と組み合わせても使える（組み合わせると 1 回で処理） |

### Windows 専用のオプション

| オプション | 説明 |
| --- | --- |
| `--recorder` | 録画ソフト。`nvidia` か `ffmpeg`（省略時は設定ファイルの値、なければ `nvidia`） |
| `--hotkey` | NVIDIA App の開始と停止に使うキー（既定は `alt+f9`） |
| `--stop-hotkey` | 停止に別のキーを使う場合に指定する（省略時は `--hotkey` と同じ） |
| `--yes` | 録画中の可能性がある場合も、確認せずに続行する |

### macOS 専用のオプション

| オプション | 説明 |
| --- | --- |
| `--mute`、`--no-mute` | 録画中に Mac のスピーカーの音を消すかどうか。録画には音が入る（省略時は設定ファイルの値、なければ消さない） |

### Linux 専用のオプション

| オプション | 説明 |
| --- | --- |
| `--choose-screen` | 前回選んだ画面を使わず、録画する画面を選び直す。Wayland 用 |

Wayland では、`--window` に題名を付けることと `--display` はできません（[CLI で録画する範囲を選ぶ](/recslot/ja/getting-started/recorders/#cli-で録画する範囲を選ぶ)を参照）。

## 時刻の扱い

- `--start` が現在時刻より過去ならエラーになります。
  ただし、過去 60 秒以内ならすぐに開始します。
- `--end` が開始時刻以前なら、翌日の時刻として扱います。
- 録画時間が 0 以下、または 24 時間を超える場合はエラーになります。
- `--duration` の録画時間は、録画を実際に始めた時点から数えます。
  開始が遅れても、録画時間は短くなりません。
  `--end` の場合は停止時刻が固定です。

:::caution[PC とターミナルは起動したままにしてください]
録画中に `recslot run` のターミナルを閉じないでください。
NVIDIA App の場合は、停止キーが送られず、録画が続きます。
Windows の ffmpeg、macOS、Linux の場合は、録画が正しく保存されないことがあります。
予約の途中で止めたいときは、[`recslot stop`](/recslot/ja/cli/stop-and-status/) を使います。
:::

## ログの出力先

`recslot run` は、ログをコンソールに出します。
次の例は、NVIDIA App の場合です。

```text
[2026-12-11 21:00:00] START hotkey sent (alt+f9)
[2026-12-11 22:30:00] STOP hotkey sent (alt+f9)
```

待機中はカウントダウンを、録画中は残り時間を 1 行で上書き表示します。
`run` の実行中は、PC のスリープと画面の消灯を抑止します。
ただし、ノート型は、ふたを閉じるとスリープします。

Windows Terminal など、リンクに対応したターミナルでは、録画の保存先フォルダと、保存や処理が終わった動画のパスが、下線付きのリンクになります。
リンクを開いても、動画は再生されません。操作と動作は、次のとおりです。

- **Windows Terminal の場合**：Ctrl キーを押しながらクリックすると、エクスプローラーが動画を選んだ状態で開きます。
  エクスプローラーは、ターミナルの前に開くことも、後ろに開くこともあります。見当たらないときは、タスクバーからエクスプローラーを選んでください。
- **macOS 標準の「ターミナル」の場合**：パスの次の行に、`file:///.file/id=6571367.96720/` の形の URL を表示します。⌘ キーを押しながら URL をダブルクリックするか、右クリックして「URL を開く」を選ぶと、Finder が動画を選んだ状態で開きます。この URL は Mac を再起動すると使えなくなることがあります。
- **そのほかのターミナルの場合**：格納先のフォルダのみを開きます。

動画を選んだ状態で開けるのは、新しいものから 50 本までです。
SSH で接続しているときは、リンクになりません。
リンクを使えないときは、[`recslot show`](/recslot/ja/cli/show/) で最後の動画を表示できます。

リンクにマウスを合わせると、ユーザー名を含む実際のパスがターミナルに表示されることがあります。
ログの文字と `--log-file` のファイルでは、ホームフォルダを変数で表示します。

ログがファイルに残るのは、`--log-file` を付けたときだけです。
付けなければ、ターミナルを閉じるとログは残りません。
`--log-file` のファイルには、実行するたびに追記します。

:::note[ログファイルはいつ消してもかまいません]
recslot は `--log-file` のファイルを読み返さず、消したり大きさを抑えたりもしません。
`recslot run` が動いていないときなら、不要になったログファイルを手で消してかまいません。
ほかに recslot が作るファイルと、消してよいかどうかは、[recslot が作るファイル](/recslot/ja/settings/config-file/#recslot-が作るファイル)を参照してください。
:::

## 終了コード

- **0**：録画を終えた（録画中に `recslot stop` で止めた場合を含む）
- **1**：エラー。NVIDIA App にキーを送れずに止めた場合（[キーを送れないとき](/recslot/ja/reference/notes/#キーを送れないとき)を参照）と、recslot 自身が録画できなかった場合（[録画できないとき](/recslot/ja/getting-started/recorders/#録画できないとき)を参照）を含む
- **2**：引数の誤り
- **3**：録画開始前に取り消した。録画を始める前に停止時刻を過ぎた場合を含む
- **4**：recslot が止める前に、録画が止まっていた（[録画が途中で止まったとき](/recslot/ja/reference/notes/#録画が途中で止まったとき)を参照）
- **130**：Ctrl+C で中断した
