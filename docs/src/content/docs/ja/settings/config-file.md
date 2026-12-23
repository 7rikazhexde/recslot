---
title: 設定ファイル
---

設定ファイルは `%APPDATA%\recslot\config.toml` に置きます（なくても動きます）。
インストールしただけでは作られず、GUI の設定画面で初めて「保存」を押したときに作られます。
CLI のオプションが設定ファイルより優先されます。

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

## 表示言語

GUI、Discord の通知、CLI のメッセージは、日本語（`ja`）か英語（`en`）で表示します。
両方の言語がインストールされ、recslot を起動するたびに次の順で言語を決めます。

1. **CLI のオプション**：`--lang ja` か `--lang en`（例：`recslot --lang en gui`、`recslot-gui --lang en`）
2. **環境変数**：`RECSLOT_LANG`
3. **設定ファイル**：`config.toml` の `language`（GUI の設定画面でも変えられます）
4. **Windows の表示言語**：日本語なら `ja`、それ以外なら `en`。Mac では「言語と地域」の優先する言語のうち、recslot が対応する最初の言語

GUI の設定画面で変えた言語は、GUI を開き直すと反映されます。
値の確認で出るエラーメッセージ（config.toml、時刻、ホットキー、crop の値など）も、表示言語に合わせます。
ログの行（`CONFIG`、`VIDEO`、`CROP` など）は、どちらの言語でも英語のままです。
どこで出したログでも同じように読めるようにするためです。

## GUI で設定を編集する

GUI の上部にある歯車のボタン（設定）を押すと、設定の画面が開きます。
`config.toml` があればその値を表示し、変更した値を `config.toml` に保存します。
画面の上の「保存先」はリンクで、押すとエクスプローラーでファイルを表示します。
まだファイルがないときは、その旨を表示します。
空欄の項目は既定値を使います。
保存する前にすべての値を確かめ、それまでのファイルは `config.toml.bak` として残します。
ファイルを書き直すので、ファイル内のコメントは残りません。

![設定の画面。上から表示、録画、Discord 通知、Discord の /status、crop処理・resize処理の欄が並ぶ。](../../../../assets/screenshots/settings-ja.png)

上の画面は、マージン、通知するイベント、resize処理の幅、プリセット「player」を設定した例です。
プリセット「player」は、[crop処理と resize処理の例](/recslot/ja/gui/crop-and-resize/)で選んだ VLC の映像の範囲です。
設定の画面はウィンドウより縦に長いため、下のほうの欄（crop処理・resize処理など）はスクロールすると表示されます。
続きがあることが分かるように、画面の右端にはスクロールバーを常に表示します。
上の画像は、スクロールした 2 枚をつなげて全体を写したもので、スクロールバーは省いています。

### 表示

- **表示言語**：GUI、通知、メッセージの言語です（`language`）。
  「自動」は Windows の表示言語に合わせます（[表示言語](#表示言語)を参照）。

### 録画

- **開始キー**：録画を始めるホットキーです（`hotkey`）。
  空欄なら `alt+f9` です。
- **停止キー**：録画を止めるホットキーです（`stop_hotkey`）。
  空欄なら開始キーと同じキーを送ります。
- **録画の保存先**：録画ソフトが録画を保存するフォルダです（`watch_dir`）。
  空欄なら NVIDIA App の設定から読み取ります（[録画の保存先](/recslot/ja/settings/recording-folder/)を参照）。
- **秒読み（秒）**：開始の何秒前から秒読みを表示するかです（`lead`）。
  空欄なら 10 秒です。
- **マージン**：開始キーをこの時間だけ早く、停止キーをこの時間だけ遅く送ります（`margin`）。
  `1s` や `1.5` のように書きます。
  空欄なら 0 です。

### Discord 通知

- **環境変数**：今の Webhook URL を伏せ字で表示します。
  `config.toml` にも `webhook_url` がある場合は、その行も表示します。
- **新しい Webhook URL**：URL を変えるときだけ入力します。
  保存すると、ユーザー環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` に書き込みます。
  入力した文字は伏せて表示します。
- **保存済みの Webhook URL を削除する**：チェックを入れて「保存」を押すと、ユーザー環境変数を削除し、通知を送らない状態に戻ります。
  環境変数があるときだけ表示します。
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
- **bot トークン**：トークンを変えるときだけ入力します。
  設定済みなら `XXXX` のように表示します。
  保存すると、ユーザー環境変数 `RECSLOT_DISCORD_BOT_TOKEN` に書き込みます。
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
次の例では、ffmpeg で録画し、`D:\recordings` に保存します。

```toml
[recorder]
name = "ffmpeg"
folder = "D:\\recordings"
sound = true
```

- **`name`**：`"nvidia"` か `"ffmpeg"`。省略すると `"nvidia"` です。
- **`folder`**：ffmpeg で録画した動画の保存先。省略すると `%USERPROFILE%\Videos\recslot` です。
- **`sound`**：ffmpeg で音を録るかどうか。省略すると録ります。
- **`mute`**：録画中に Mac の音を消すかどうか。省略すると消しません。Windows では効きません。

Mac では、`name` は `"screencapturekit"` だけなので省略できます。
`folder` を省略すると `$HOME/Movies/recslot` です。

## 録画中の判定の対象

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
OBS Studio での動作は確かめていません。
ほかの録画ソフトを使う場合は、ホットキー（`hotkey`）と録画の保存先（`watch_dir`）も、その録画ソフトに合わせてください。

## recslot が作るファイル

recslot が作るファイルを、消してよいかどうかで分けると次のとおりです。

### いつ消してもよいもの

- **`%APPDATA%\recslot\config.toml.bak`**：GUI で保存する直前の設定のバックアップ
- **処理した動画**：`名前_crop.mp4` など（元の動画は残っています）
- **確認用の画像**：`recslot detect-crop` が書き出す `名前_detect.png` など

### 予約録画の実行中でなければ消してよいもの

- **ログファイル**：`--log-file` で指定したファイル
- **`%LOCALAPPDATA%\recslot\state.json`** と **`stop.request`**：ふだんは `recslot run` が自分で消します

### 消すと設定が既定値に戻るもの

- **`%APPDATA%\recslot\config.toml`**：設定ファイル

GUI のログはウィンドウの中だけにあり、ファイルには保存しません。
残したいときは、「すべてコピー」でコピーしてください（[GUI のログ](/recslot/ja/gui/log/)を参照）。
