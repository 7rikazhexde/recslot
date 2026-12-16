---
title: Discord への通知
---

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
