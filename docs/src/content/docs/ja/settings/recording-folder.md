---
title: 録画の保存先
---

録画の保存先の決まり方は、使う録画ソフトによって違います。
どのフォルダを使ったか、どこから決めたかはログに表示します。

| | Windows：NVIDIA App | Windows：ffmpeg | macOS | Linux |
| --- | --- | --- | --- | --- |
| 保存する場所を決めるもの | NVIDIA App の設定 | recslot の設定 | recslot の設定 | recslot の設定 |
| 最初の保存先 | ギャラリーの場所 | `%USERPROFILE%\Videos\recslot` | `$HOME/Movies/recslot` | `$HOME/ビデオ/recslot`（英語の環境では `$HOME/Videos/recslot`） |

## 保存先を変える

### Windows の NVIDIA App の場合

recslot から NVIDIA App の保存先は変えられません。
別の場所に保存するには、NVIDIA App（Alt+Z で開く）でギャラリーの場所を変えるか、`--output` で録画を移動します。

recslot は、次の順で NVIDIA App の保存先を調べます。

1. `--watch-dir` の指定（CLI のみ）
2. NVIDIA App のギャラリーの場所（設定 > ファイルと空きディスク領域 > ギャラリーの場所）。レジストリから自動で読み取る
3. 設定ファイルの `watch_dir`（NVIDIA App の設定を読めない場合）

`--watch-dir` は、録画ソフトの保存先を recslot に教えるだけです。
NVIDIA App のギャラリーの場所を含まないフォルダを指定すると、録画が見つからない旨の警告をログに出します。

### Windows の ffmpeg、macOS、Linux の場合

次の順で保存先を決めます。

1. GUI の「録画の保存先」の欄、または CLI の `--watch-dir`
2. 設定ファイルの `[recorder]` にある `folder`（[録画ソフト](/recslot/ja/settings/config-file/#録画ソフト)を参照）
3. 最初の保存先

フォルダがなければ作ります。

Linux の最初の保存先は、Ubuntu が決めている「ビデオ」のフォルダの中です。
「ビデオ」のフォルダの場所は、次のコマンドで表示できます。

```sh
xdg-user-dir VIDEOS
```

## GUI で保存先を開く

GUI では保存先をリンクで表示し、クリックすると Windows ではエクスプローラー、macOS では Finder、Linux ではファイルマネージャーで開きます。

## 録画を別のフォルダに移す

`--output DIR` を指定すると、今回の録画ファイルを、書き終わるのを待ってから `DIR` に移動します。
`DIR` に同じ名前のファイルがあっても上書きせず、`名前 (1).mp4` のような名前にします。
`DIR` は保存先の中のフォルダでもかまいません。
録画ソフトが保存するフォルダを指定した場合、録画はその場所に残ります。
どちらの場合も、移動と処理はどの録画も1回だけです。

## NVIDIA App の保存先の監視（Windows の場合）

NVIDIA App で録画する場合、recslot は保存先のフォルダを監視します。
目的は、すでに録画中かどうかの推定、停止キーのあとに録画が止まったかの確認、`--output` で移動するファイルの特定の3つです。
Windows の ffmpeg、macOS、Linux では recslot が直接録画するため、監視しません。

NVIDIA App は、録画中のファイルをギャラリーの場所のサブフォルダ（たとえば `Desktop`）に直接書き込みます。
そのため、そこを見れば録画中かどうかを推定できます。
推定の条件は、[注意事項](/recslot/ja/reference/notes/#録画中かどうかの推定)を参照してください。

停止キーを送ったあと、recslot は保存先をもう一度調べます。
動画ファイルがまだ大きくなり続けていれば、録画ソフトの状態と食い違っている可能性があると警告します。
たとえば、すでに動いていた録画を開始キーで止めてしまい、停止キーで新しい録画が始まった場合です。
その場合は、録画中であることを確かめてから、次のコマンドで停止キーを 1 回送ってください。

```powershell
recslot stop --force
```
