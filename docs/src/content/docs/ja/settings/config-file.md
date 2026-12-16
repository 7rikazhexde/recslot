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

状態ファイルと停止の依頼ファイルは `%LOCALAPPDATA%\recslot\` に置かれます。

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
