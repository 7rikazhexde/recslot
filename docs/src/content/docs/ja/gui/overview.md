---
title: GUI の使い方
---

フォームで `recslot run` のオプションを設定して予約できるウィンドウもあります。
GUI は任意の機能で、`gui` のオプション依存（[Flet](https://flet.dev)）が必要です。
コマンドラインは、これがなくても動きます。
`recslot-gui`（または `recslot gui`）で開きます（[インストール](/recslot/ja/getting-started/installation/)を参照）。

![recslot のウィンドウ。左にフォーム、右に残り時間とログがある。](../../../../assets/screenshots/gui-ja.png)

- フォームの項目は `recslot run` のオプションと同じです。空欄の項目には `config.toml` の値か既定値を使います。NVIDIA App から読み取った録画の保存先は、どこから決めたかと合わせて表示します。
- 右側のパネルには、開始まで、続いて停止までの残り時間と、ログを表示します。
- 「停止」ボタンは、予約または録画を止めます（`recslot stop` と同じ動作）。GUI で始めた予約も、`recslot status` と `recslot stop` で確認したり止めたりできます。
- すでに録画中の可能性があるときは、続行するかをダイアログで尋ねます。
- 録画中にウィンドウを閉じると、停止キーを送ってから閉じます。
- 画面は日本語か英語で表示します（[表示言語](/recslot/ja/settings/config-file/#表示言語)を参照）。
  `recslot --lang en gui` のように指定すると英語で開きます。
