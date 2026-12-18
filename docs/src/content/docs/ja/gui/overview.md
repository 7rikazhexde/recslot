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

## ライトモードとダークモード

ウィンドウは、初めは Windows の設定に合わせて、ライトモードかダークモードで開きます。
右上の月のボタンを押すと、ライトモードとダークモードを切り替えます。
切り替えた結果は保存しないので、次に開いたときは Windows の設定に合わせた表示に戻ります。

![ライトモードの recslot のウィンドウ。](../../../../assets/screenshots/gui-light-ja.png)

![ダークモードの recslot のウィンドウ。](../../../../assets/screenshots/gui-dark-ja.png)

## バージョンとアプリの情報

右上の設定ボタンの左にある情報ボタンを押すと、「recslot について」の画面を開きます。
recslot のバージョンとライセンスを表示し、ドキュメント、リリース、GitHub のリポジトリへのリンクを置いています。

![「recslot について」の画面。バージョンとリンクがある。](../../../../assets/screenshots/about-ja.png)

「バージョン情報」を押すと、recslot、Python、Flet、`PATH` にある `ffmpeg`、Windows のバージョンを別のウィンドウに表示します。
「コピー」を押すと、すべてを文字としてコピーします。
[不具合を報告する](/recslot/ja/reference/bug-report/)ときに貼り付けてください。

![「バージョン情報」のウィンドウ。「コピー」と「閉じる」のボタンがある。](../../../../assets/screenshots/versions-ja.png)

## 予約から処理の完了までの例

次の動画では、VLC でサンプル動画を再生している画面を、NVIDIA App で実際に録画しています。

- **予約**：開始時刻を 24 秒後に、録画時間を 10 秒にします。移動先は `C:\recslot-demo\out` です。
- **処理**：プリセット「desktop-vlc」（`896:504:18:212`）で crop処理をし、幅 640 に resize処理をします。プリセットの範囲は、録画の中の VLC の映像の部分です。
- **流れ**：残り時間が減って録画が始まり、10 秒後に止まります。そのあと、録画を移動先に移して crop処理と resize処理をし、ログに完了の行が出ます。

右上に一時的に出る四角は、NVIDIA App の録画の開始と停止の通知です。
動画は、VLC と recslot のウィンドウの部分だけを切り出して並べたものです。

<video controls muted playsinline preload="none" poster="/recslot/videos/reserve-flow-ja.jpg" width="1280" height="674" src="/recslot/videos/reserve-flow-ja.mp4"></video>
