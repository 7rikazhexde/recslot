---
title: 途中停止と状態表示
---

## `recslot stop`：途中停止

実行中の `recslot run` を止めるには、別のターミナルで次のコマンドを実行します。

```sh
recslot stop
```

- `run` が待機中なら、録画せずに予約を取り消します。
- `run` が録画中なら、`run` 側が録画を止めて終了します。
  - **Windows の NVIDIA App の場合**：停止キーを送ります。録画がすでに止まっていれば、キーは送りません。
  - **Windows の ffmpeg、macOS、Linux の場合**：recslot が録画を止めて保存します。
- `stop` は、`run` の終了を最大 5 秒待って結果を表示します。

`run` を実行しているターミナルで Ctrl+C を押した場合も、同じ扱いです。

### 手動で始めた録画を止める

#### Windows の場合

`--force` を付けると、実行中の `run` がないときに、NVIDIA App の停止キー（設定ファイルの値、なければ `alt+f9`）を直接 1 回送ります。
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

#### macOS、Linux の場合

recslot の外で始めた録画は止められません。
その録画を始めたアプリで止めてください。

## `recslot status`：状態表示

実行中の `run` の有無と状態を表示します。

```sh
recslot status
```

表示するのは、状態（`waiting`、`recording`、`stopping`）、録画ソフト、開始と停止の予定時刻、残り時間、PID です。
録画ソフトによって、次の内容も表示します。

- **Windows の NVIDIA App の場合**：録画ファイルの増え方から推定した録画状態（`recording_likely`、`not_detected`）です。
  録画の保存先が分かっているときに表示します。
  予約が録画中なのに増えているファイルがないときは、録画が止まっている可能性があることも表示します。
  推定の仕組みは[注意事項](/recslot/ja/reference/notes/#録画中かどうかの推定)を参照してください。
- **Windows の ffmpeg、macOS、Linux の場合**：録画する範囲（ウインドウか全画面）と音です。ウインドウの題名は表示しません。

### 別のフォルダの録画状態を調べる（Windows の場合）

NVIDIA App の録画状態を別のフォルダで調べるときは、`--watch-dir` でフォルダを指定します。
次の例では、`Videos` フォルダに録画中のファイルがあるかを調べます。

```powershell
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

:::note
同時に実行できる `recslot run` は 1 つだけです。
:::
