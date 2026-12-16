---
title: 途中停止と状態表示
---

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

## `recslot status`：状態表示

```powershell
recslot status
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

実行中の `run` の有無、状態（`waiting`、`recording`、`stopping`）、開始と停止の予定時刻、残り時間、PID を表示します。
保存先フォルダが設定されていれば、録画ファイルの増加から推定した録画状態もあわせて表示します。

同時に実行できる `recslot run` は1つだけです。
