---
title: 設定ファイル
---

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

## 表示言語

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

## GUI で設定を編集する

GUI の上部にある歯車のボタン（設定）を押すと、設定の画面が開きます。
`config.toml` があればその値を表示し、変更した値を `config.toml` に保存します。
空欄の項目は既定値を使います。
保存する前にすべての値を確かめ、それまでのファイルは `config.toml.bak` として残します。
ファイルを書き直すので、ファイル内のコメントは残りません。

同じ画面で、ユーザー環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` を設定したり削除したりすることもできます。
URL の入力欄は入力した文字を伏せて表示し、URL そのものは表示しません。
表示するのは `https://discord.com/api/webhooks/****/****` のような伏せ字だけです。
`config.toml` にすでに `webhook_url` がある場合は、そのまま残します。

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

recslot が作るファイルと、消してよいかどうかは次のとおりです。
表の条件を守れば、どれを消しても recslot は動きます。
状態ファイルと停止の依頼ファイルは、必要になったときに recslot が作り直します。

| ファイル | 場所 | 中身と消してよいか |
| --- | --- | --- |
| 設定ファイル | `%APPDATA%\recslot\config.toml` | 自分で書くか、GUI の設定画面で保存したもの。消すと既定値で動く |
| 設定のバックアップ | `%APPDATA%\recslot\config.toml.bak` | GUI で保存する直前の設定。いつ消してもよい |
| 状態ファイル | `%LOCALAPPDATA%\recslot\state.json` | `recslot run` の実行中だけあり、終わると消える。`run` が動いていないのに残っていれば消してよい |
| 停止の依頼ファイル | `%LOCALAPPDATA%\recslot\stop.request` | `recslot stop` が作り、`run` が読んで消す。`run` が動いていないのに残っていれば消してよい |
| ログファイル | `--log-file` で指定した場所 | 実行するたびに追記する。recslot は読み返さないので、`run` が動いていないときならいつ消してもよい |
| 処理した動画 | 元の動画と同じ場所など | `名前_crop.mp4` などの出力。元の動画は消さずに残す（[動画の crop処理と resize処理](/recslot/ja/cli/crop-and-resize/)を参照） |
| 確認用の画像 | 解析した動画と同じ場所 | `recslot detect-crop` が書き出す `名前_detect.png` などの画像。確かめ終わったら消してよい |

GUI のログはウィンドウの中だけにあり、ファイルには保存しません。
残したいときは、「すべてコピー」でコピーしてください（[GUI のログ](/recslot/ja/gui/log/)を参照）。
