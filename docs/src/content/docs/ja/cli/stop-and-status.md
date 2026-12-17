---
title: 途中停止と状態表示
---

## `recslot stop`：途中停止

実行中の `recslot run` を止めるには、別のターミナルで次のコマンドを実行します。

```powershell
recslot stop
```

- `run` が待機中なら、キーを送らずに予約を取り消します。
- `run` が録画中なら、`run` 側が停止キーを送ってから終了します。
- `stop` は、`run` の終了を最大 5 秒待って結果を表示します。

`run` を実行しているターミナルで Ctrl+C を押した場合も、同じ扱いです。
録画開始前なら何も送りません。
録画中なら、録画が開いたままにならないよう、停止キーを 1 回送ってから終了します。

### 手動で始めた録画を止める

`--force` を付けると、実行中の `run` がないときに、停止キー（設定ファイルの値、なければ `alt+f9`）を直接 1 回送ります。
recslot の外で始めた録画を止めたいときや、録画ソフトの状態が食い違ったときに使います。

```powershell
recslot stop --force
```

:::caution[録画していないときに `--force` を使わないでください]
ホットキーはトグル動作なので、録画していないときに送ると、そのキーで録画が始まります。
録画中であることを確かめてから使ってください。
:::

管理者権限のアプリが前面にあって停止キーを送れなかった場合は、キーを送らずに終了コード 1 で終わります。
送り直しはしません（[キーを送れないとき](/recslot/ja/reference/notes/#キーを送れないとき)を参照）。

## `recslot status`：状態表示

実行中の `run` の有無と状態を表示します。

```powershell
recslot status
```

表示するのは、状態（`waiting`、`recording`、`stopping`）、開始と停止の予定時刻、残り時間、PID です。
録画の保存先が分かっていれば、録画ファイルの増え方から推定した録画状態（`recording_likely`、`not_detected`）もあわせて表示します。
推定の仕組みは[注意事項](/recslot/ja/reference/notes/)を参照してください。

別のフォルダの録画状態を調べるときは、`--watch-dir` でフォルダを指定します。

```powershell
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

:::note
同時に実行できる `recslot run` は 1 つだけです。
:::
