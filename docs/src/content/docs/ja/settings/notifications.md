---
title: Discord への通知
---

録画を開始したときと、録画が終わったとき（録画時間と移動したファイルを含む）に、Webhook を使って Discord のチャンネルに通知できます。

必要なときに状態を確かめるには、[Discord の /status](/recslot/ja/settings/discord-status/) を使います。

:::caution[Webhook URL は秘密の情報です]
URL を知っている人は誰でも、そのチャンネルに投稿できます。
プロジェクトのフォルダに置いたり、コミットしたりしないでください。
:::

## Webhook URL の設定

recslot は、次の場所から URL を読み取ります（先に見つかった方を使います）。

| | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- |
| 1 | 環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` | 環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` | 環境変数 `RECSLOT_DISCORD_WEBHOOK_URL` |
| 2 | 資格情報マネージャーの `recslot:RECSLOT_DISCORD_WEBHOOK_URL` という項目 | キーチェーンの `recslot` という項目 | 設定ファイルの `[notify.discord]` にある `webhook_url` |
| 3 | 設定ファイルの `[notify.discord]` にある `webhook_url` | 設定ファイルの `[notify.discord]` にある `webhook_url` | なし |

Windows と macOS では、GUI の設定画面で「新しい Webhook URL」に貼り付けて保存します（[設定ファイル](/recslot/ja/settings/config-file/#gui-で設定を編集する)を参照）。

- **Windows の場合**：資格情報マネージャーに保存します。
- **macOS の場合**：キーチェーンに保存します。
- **Linux の場合**：[環境変数のファイル](#環境変数のファイルに書くlinux-の場合)に書きます。

資格情報マネージャーに保存した値は Windows が暗号化し、ほかの PC には同期しません。
環境変数と違い、起動したほかのプログラムに自動で渡ることもありません。
ただし、自分のアカウントで動くプログラムは、項目の名前を指定すれば読み取れます。

### 環境変数に残っている値を移す（Windows の場合）

recslot 0.10.0 までは、Webhook URL と bot トークンをユーザー環境変数に保存していました。
残っている値は今も使えますが、起動したほかのプログラムにも渡ります。次の手順で移してください。

1. GUI の設定画面を開き、「環境変数に残っている値」で「資格情報マネージャーに移す」を選びます。
2. 「保存」を押します。値が移り、環境変数からは消えます。
3. PC を再起動します。開いたままのプログラムには、前の環境変数が残っているためです。

値がほかの人に知られた可能性があるときは、移す代わりに Discord で作り直し、新しい値を設定画面で保存します。このときも、環境変数の古い値は消えます。

### 環境変数のファイルに書く（Linux の場合）

Ubuntu のデスクトップは、ログインしたときに `$HOME/.config/environment.d/` にある `.conf` ファイルから環境変数を読み込みます（[environment.d の説明](https://manpages.ubuntu.com/manpages/resolute/en/man5/environment.d.5.html)）。
ここに書くと、ターミナルから開いた recslot でも使えます。

1. 自分だけが読めるファイルを作ります。

   ```sh
   mkdir -p ~/.config/environment.d
   touch ~/.config/environment.d/recslot.conf
   chmod 600 ~/.config/environment.d/recslot.conf
   ```

2. ファイルをテキストエディターで開きます。

   ```sh
   nano ~/.config/environment.d/recslot.conf
   ```

3. 次の 1 行を書いて保存します。
   `<id>` と `<token>` は、Discord で作った Webhook の URL に合わせて置き換えてください。

   ```ini
   RECSLOT_DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/<id>/<token>
   ```

4. ログアウトして、ログインし直します。

URL をコマンドに直接書くと、ターミナルの履歴に残ります。上の手順のように、ファイルに書いてください。

### URL の表示

recslot が URL を表示する場所（ログ、`recslot status`、GUI、エラーメッセージ）では、`https://discord.com/api/webhooks/****/****` のように伏せて表示します。
`https://discord.com/api/webhooks/...` 以外の URL は受け付けません。

## 通知の内容

名前、通知するイベント、メンションは、設定ファイルの `[notify.discord]` で変えられます。

```toml
[notify.discord]
username = "recslot notify bot"
events = ["start", "complete"]
mention = ""
```

- **`username`**：Discord に表示する名前です。
- **`events`**：通知するイベントです。
  `"warn"`、`"error"` も指定できます。
- **`mention`**：通知の先頭に付けるメンションです。
  たとえば `"<@自分のユーザー ID>"` と書きます。

| イベント | 通知するとき |
| --- | --- |
| `start` | 録画を始めた直後。開始時刻、停止予定時刻、録画時間、マージン |
| `complete` | 停止して、ファイルを移動したあと。停止時刻、実際の録画時間、結果、移動したファイル |
| `warn` | 録画中の可能性があって予約を取り消したとき、録画が途中で止まったとき、録画ファイルが見つからないとき、録画ソフトとの食い違い、録画中のウインドウが画面に出ていないとき、画面の一部が黒いとき（`start` か `complete` を選んでいれば届く）、ファイルを移動できなかったとき |
| `error` | 予期しないエラー、キーを送れなかったとき |

Windows の NVIDIA App の場合、キーを送れなかったときの通知は、`error` を選んでいなくても届きます。
開始キーの失敗は `start` を、停止キーの失敗は `complete` を選んでいれば通知します（[キーを送れないとき](/recslot/ja/reference/notes/#キーを送れないとき)を参照）。

録画が途中で止まったときの通知は、`warn` を選んでいなくても、`complete` を選んでいれば届きます。
Windows の NVIDIA App の場合、録画ファイルが見つからないときの通知は、`start` を選んでいれば届きます（[録画が途中で止まったとき](/recslot/ja/reference/notes/#録画が途中で止まったとき)を参照）。

[空き容量](/recslot/ja/reference/notes/#空き容量)が足りない可能性があるときの通知は、`warn` を選んでいれば届きます。
録画中の警告は、`start` か `complete` だけを選んでいても届きます。

## 通知を試す

設定できたかは、テストメッセージを送って確かめます。

```sh
recslot notify test
```

通知先は、`recslot status` の `Notifications:` の行に伏せ字で表示されます。

```sh
recslot status
```

GUI では「Discord に通知」のチェックボックスを使います。
チェックボックスを右クリックして「テスト送信」を選ぶと、確認のあとにテストメッセージを送ります。

## 送り方

通知は裏で、起きた順に送ります。タイムアウトは 5 秒です。
ネットワークのエラー（接続できない、タイムアウト）のときは、2 秒後と 5 秒後に送り直します。送るのは最大 3 回です。
Discord が受け付けなかった場合（Webhook の誤りなど）は、送り直しません。
送れなかった場合はログに警告を出すだけで、録画は止めません。
`--dry-run` のときは送りません。
フルパスは送らず、ファイル名だけを送ります。
