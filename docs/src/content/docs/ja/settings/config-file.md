---
title: 設定ファイル
---

設定ファイルは次の場所に置きます（なくても動きます）。

- **Windows の場合**：`%APPDATA%\recslot\config.toml`
- **macOS、Linux の場合**：`$HOME/.config/recslot/config.toml`

インストールしただけでは作られず、GUI の設定画面で初めて「保存」を押したときに作られます。
CLI のオプションが設定ファイルより優先されます。

## 共通の設定

```toml
lead = 10
margin = "1s"         # 秒数（例：1.5）でも指定できる
language = "ja"       # 表示言語："ja" か "en"
```

このほかの表は、[録画ソフト](#録画ソフト)、[crop処理と resize処理](/recslot/ja/cli/crop-and-resize/#プリセットとリサイズの幅)、[Discord への通知](/recslot/ja/settings/notifications/#通知の内容)を参照してください。

## NVIDIA App の設定（Windows の場合）

```toml
hotkey = "alt+f9"
stop_hotkey = "alt+f9"
# NVIDIA App の設定を読めない場合だけ使う
watch_dir = "%USERPROFILE%\\Videos"
```

ホットキーには、修飾キー（`ctrl`、`alt`、`shift`、`win`）と通常キー（`f1`〜`f24`、`a`〜`z`、`0`〜`9`）を `+` でつないで指定します（大文字と小文字は区別しません）。
たとえば `ctrl+shift+f9` のように書きます。

## フォルダの書き方と表示

フォルダには環境変数を書けます。
recslot が出力するもの（コンソール、`--log-file`、GUI のログ、Discord の通知）でも、ホームフォルダを変数で表示します。
ログを貼り付けても、OS のユーザー名は出ません。

| | Windows の場合 | macOS、Linux の場合 |
| --- | --- | --- |
| ホームフォルダ | `%USERPROFILE%` | `$HOME` |
| 表示の例 | `%USERPROFILE%\Videos` | `$HOME/Movies`（macOS）、`$HOME/ビデオ`（Linux） |

## 表示言語

GUI、Discord の通知、CLI のメッセージは、日本語（`ja`）か英語（`en`）で表示します。
両方の言語がインストールされ、recslot を起動するたびに次の順で言語を決めます。

1. **CLI のオプション**：`--lang ja` か `--lang en`（例：`recslot --lang en gui`、`recslot-gui --lang en`）
2. **環境変数**：`RECSLOT_LANG`
3. **設定ファイル**：`config.toml` の `language`（GUI の設定画面でも変えられます）
4. **OS の言語**：
   - **Windows の場合**：表示言語が日本語なら `ja`、それ以外なら `en`
   - **macOS の場合**：「言語と地域」の優先する言語のうち、recslot が対応する最初の言語
   - **Linux の場合**：システムの言語が日本語なら `ja`、それ以外は `en`

GUI の設定画面で変えた言語は、GUI を開き直すと反映されます。
値の確認で出るエラーメッセージ（config.toml、時刻、ホットキー、crop の値など）も、表示言語に合わせます。
ログの行（`CONFIG`、`VIDEO`、`CROP` など）は、どちらの言語でも英語のままです。
どこで出したログでも同じように読めるようにするためです。

## GUI で設定を編集する

GUI の上部にある歯車のボタン（設定）を押すと、設定の画面が開きます。
`config.toml` があればその値を表示し、変更した値を `config.toml` に保存します。
画面の上の「保存先」はリンクで、押すと Windows ではエクスプローラー、macOS では Finder でファイルを表示します。Linux ではフォルダを開きます。
まだファイルがないときは、その旨を表示します。
空欄の項目は既定値を使います。
保存する前にすべての値を確かめ、それまでのファイルは `config.toml.bak` として残します。
ファイルを書き直すので、ファイル内のコメントは残りません。

**Windows の場合**：

![設定の画面。上から表示、録画、Discord 通知、Discord の /status、crop処理・resize処理の欄が並ぶ。](../../../../assets/screenshots/settings-ja.png)

**macOS の場合**：

![macOS の設定の画面。「録画」の欄は秒読みとマージンだけで、Webhook URL はキーチェーンに保存されている。](../../../../assets/screenshots/mac-settings-ja.png)

**Linux の場合**：

![Ubuntu の設定の画面。Webhook URL と bot トークンを入力する欄はなく、環境変数で設定することが書かれている。](../../../../assets/screenshots/linux-settings-ja.png)

上の画面は、マージン、通知するイベント、resize処理の幅、プリセット「player」を設定した例です。
プリセット「player」は、[crop処理と resize処理の例](/recslot/ja/gui/crop-and-resize/)で選んだ映像の範囲です。
設定の画面はウインドウより縦に長いため、下のほうの欄（crop処理・resize処理など）はスクロールすると表示されます。
続きがあることが分かるように、画面の右端にはスクロールバーを常に表示します。
上の Windows と macOS の画像は、スクロールした 2 枚をつなげて全体を写したもので、スクロールバーは省いています。Linux の画像は、ウインドウを縦に広げて写したものです。

### 表示

- **表示言語**：GUI、通知、メッセージの言語です（`language`）。
  「自動」は OS の言語に合わせます（[表示言語](#表示言語)を参照）。

### 録画

- **秒読み（秒）**：開始の何秒前から秒読みを表示するかです（`lead`）。
  空欄なら 10 秒です。
- **マージン**：この時間だけ早く録画を始め、この時間だけ遅く止めます（`margin`）。
  `1s` や `1.5` のように書きます。
  空欄なら 0 です。

Windows の場合は、NVIDIA App 用に次の欄もあります。

- **開始キー**：録画を始めるホットキーです（`hotkey`）。
  空欄なら `alt+f9` です。
- **停止キー**：録画を止めるホットキーです（`stop_hotkey`）。
  空欄なら開始キーと同じキーを送ります。
- **録画の保存先**：NVIDIA App が録画を保存するフォルダです（`watch_dir`）。
  空欄なら NVIDIA App の設定から読み取ります（[録画の保存先](/recslot/ja/settings/recording-folder/)を参照）。

### Discord 通知

Webhook URL は、Windows の場合は資格情報マネージャー、macOS の場合はキーチェーンに保存します。
Linux の場合は入力する欄がありません。[環境変数のファイル](/recslot/ja/settings/notifications/#環境変数のファイルに書くlinux-の場合)に書いてください。

- **資格情報マネージャー**（Windows）、**キーチェーン**（macOS）、**環境変数**（Linux）：今の Webhook URL を伏せ字で表示します。
  `config.toml` にも `webhook_url` がある場合は、その行も表示します。
- **環境変数に残っている値**（Windows）：以前の版がユーザー環境変数に保存した Webhook URL や bot トークンを、移すか消すかを選びます。
  残っているときだけ表示します（[環境変数に残っている値を移す](/recslot/ja/settings/notifications/#環境変数に残っている値を移すwindows-の場合)を参照）。
- **新しい Webhook URL**（Windows、macOS）：URL を変えるときだけ入力します。
  入力した文字は伏せて表示します。
- **保存済みの Webhook URL を削除する**（Windows、macOS）：チェックを入れて「保存」を押すと、保存した URL を削除し、通知を送らない状態に戻ります。
  保存した URL があるときだけ表示します。
- **表示名**：Discord に表示する名前です（`username`）。
  空欄なら `recslot notify bot` です。
- **メンション（任意）**：通知の先頭に付けるメンションです（`mention`）。
  `<@ユーザー ID>` のように書きます。
- **通知するイベント**：通知を送るイベントです（`events`）。
  各イベントの内容は [Discord への通知](/recslot/ja/settings/notifications/#通知の内容)を参照してください。

Webhook URL そのものは、この画面のどこにも表示しません。
表示するのは `https://discord.com/api/webhooks/****/****` のような伏せ字だけです。
`config.toml` にすでに `webhook_url` がある場合は、そのまま残します。

### Discord の /status

- **状態**：bot が Discord に接続しているかを表示します。
- **bot トークン**（Windows、macOS）：トークンを変えるときだけ入力します。
  設定済みなら `XXXX` のように表示します。
  保存すると、Windows の場合は資格情報マネージャー、macOS の場合はキーチェーンに書き込みます。
  Linux の場合は、環境変数 `RECSLOT_DISCORD_BOT_TOKEN` で設定します。
- **Discord ユーザー ID**：`/status` を送る自分の Discord アカウントの ID です（`[discord_bot]` の `user_id`）。
  変えるときだけ入力します。
  入力した ID も、設定済みの ID も、`XXXX` のように表示します。
- **保存済みの bot トークンとユーザー ID を削除する**：チェックを入れて「保存」を押すと、両方を削除し、bot を使わない状態に戻ります。
  どちらかが設定済みのときだけ表示します。

設定済みのトークンと ID は画面に読み込まないため、この画面からはコピーできません。

準備の手順は、[Discord の /status](/recslot/ja/settings/discord-status/)を参照してください。

### crop処理・resize処理

- **resize処理の幅（px）**：resize処理の幅の初期値です（`[resize]` の `width`）。
  空欄なら縮小しません。
- **名前**と**範囲 W:H:X:Y**：crop処理の範囲のプリセットです（`[crop.presets]`）。
  範囲は元の動画の座標で、幅、高さ、左上の X、左上の Y を `:` でつなぎます。
  ごみ箱のボタンで削除し、「プリセットを追加」で行を増やします。

範囲は、[crop範囲を選ぶ画面](/recslot/ja/gui/crop-and-resize/)で動画を見ながら選んで、プリセットとして保存することもできます。

## 録画ソフト

使う録画ソフトは、`[recorder]` の表で決めます。
GUI では、フォームに最初に表示する値になります。

| 項目 | 内容 | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- | --- |
| `name` | 録画ソフト | `"nvidia"`（省略時）か `"ffmpeg"` | `"screencapturekit"`（省略可） | `"ffmpeg"`（省略可） |
| `folder` | recslot が録画する動画の保存先 | 省略時は `%USERPROFILE%\Videos\recslot`。NVIDIA App では使わない | 省略時は `$HOME/Movies/recslot` | 省略時は `$HOME/ビデオ/recslot`（英語の環境では `$HOME/Videos/recslot`） |
| `sound` | 音を録るかどうか | 省略時は録る。NVIDIA App では使わない | 省略時は録る | 省略時は録る |
| `mute` | 録画中にスピーカーの音を消すかどうか | 効かない | 省略時は消さない | 効かない |

### Windows の場合

次の例では、ffmpeg で録画し、`D:\recordings` に保存します。

```toml
[recorder]
name = "ffmpeg"
folder = "D:\\recordings"
sound = true
```

### macOS の場合

次の例では、`$HOME/recordings` に保存し、録画中は Mac の音を消します。

```toml
[recorder]
folder = "$HOME/recordings"
sound = true
mute = true
```

### Linux の場合

次の例では、`$HOME/recordings` に保存し、音は録りません。

```toml
[recorder]
folder = "$HOME/recordings"
sound = false
```

## 録画中の判定の対象

この設定は、Windows の NVIDIA App など、ホットキーで録画する場合だけに使います。
macOS と Linux の場合は使いません。

開始の前に録画中かどうかを推定するとき、recslot は既定で NVIDIA App の録画だけを数えます（[注意事項](/recslot/ja/reference/notes/)を参照）。
ほかの録画ソフトを使う場合は、`[detect]` の表で対象を変えます。

```toml
[detect]
name_pattern = ""
processes = ["obs64.exe"]
```

- **`name_pattern`**：録画ファイルの名前（拡張子を除く）に含まれる形を、正規表現で書きます。
  空の文字列にすると、名前では絞りません。
  省略すると、NVIDIA App の名前の形（`Desktop 2026.12.17 - 22.11.46.01` の日時の部分）を使います。
- **`processes`**：録画中のファイルを開いているプログラムの名前を並べます。
  大文字と小文字は区別しません。
  空のリストにすると、プログラムでは絞りません。
  省略すると、`nvcontainer.exe`（NVIDIA App）を使います。

上の例は、名前の形が NVIDIA App と違う録画ソフトとして、OBS Studio（`obs64.exe`）を想定した設定です。
OBS Studio には正式に対応していません。
ほかの録画ソフトを使う場合は、ホットキー（`hotkey`）と録画の保存先（`watch_dir`）も、その録画ソフトに合わせてください。

## recslot が作るファイル

recslot が作るファイルを、消してよいかどうかで分けると次のとおりです。

### いつ消してもよいもの

- **`config.toml.bak`**（設定ファイルと同じ場所）：GUI で保存する直前の設定のバックアップ
- **処理した動画**：`名前_crop.mp4` など（元の動画は残っています）
- **確認用の画像**：`recslot detect-crop` が書き出す `名前_detect.png` など
- **`last-video.txt`**（下の `state.json` と同じ場所）：最後にできた動画の場所です。`recslot show` で使います
- **`links` フォルダ**（Windows、macOS の場合）：`recslot run` などの出力のリンクから、動画を選んだ状態で開くためのファイルです。新しいものから 50 個まで残します。消すと、それまでのリンクは使えなくなります
  - **Windows の場合**：`%LOCALAPPDATA%\recslot\links`
  - **macOS の場合**：`$HOME/Library/Caches/recslot/links`

### 予約録画の実行中でなければ消してよいもの

- **ログファイル**：`--log-file` で指定したファイル
- **`state.json`** と **`stop.request`**：予約の状態です。ふだんは `recslot run` が自分で消します
  - **Windows の場合**：`%LOCALAPPDATA%\recslot`
  - **macOS、Linux の場合**：`$HOME/.local/state/recslot`
- **`$HOME/.local/state/recslot/screen-token`**（Linux の Wayland の場合）：選んだ画面を使うための鍵です。消すと、録画する画面をもう一度尋ねます
- **`$HOME/Library/Caches/recslot`**（macOS の場合）：GUI のウインドウ用のアプリです。GUI を閉じてから消してください。必要になると作り直します

### 消すと設定が既定値に戻るもの

- **`config.toml`**：設定ファイル。場所はこのページの先頭にあります

GUI のログはウインドウの中だけにあり、ファイルには保存しません。
残したいときは、「すべてコピー」でコピーしてください（[GUI のログ](/recslot/ja/gui/log/)を参照）。
