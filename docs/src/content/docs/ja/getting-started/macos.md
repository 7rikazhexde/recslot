---
title: Mac で使う
---

Mac では、macOS の機能である ScreenCaptureKit で録画します。
NVIDIA App、ホットキー、NVIDIA GPU は使いません。
0.8.0 より後の版で使えます。

## 必要なもの

| | 用途 |
| --- | --- |
| Apple シリコンの Mac と macOS 15 以降 | 録画 |
| Python 3.12 以上 | recslot の実行。なければ [uv](https://docs.astral.sh/uv/) が用意する |
| `ffmpeg` と `ffprobe` | crop処理、resize処理のみ |

## インストール

Mac 用のインストーラーはありません。
次のコマンドは、uv で GUI と CLI の両方をインストールします。

```bash
uv tool install "recslot[gui]"
```

ffmpeg は [Homebrew](https://brew.sh/ja/) でインストールします。

```bash
brew install ffmpeg
```

GUI を開きます。

```bash
recslot-gui
```

## 録画を許可する

最初に、画面の録画を許可するかを macOS が尋ねます。
許可は、recslot を起動したアプリ（ターミナルなど）に対するものです。

1. 「システム設定」>「プライバシーとセキュリティ」にある画面収録の項目を開きます。
2. recslot を起動するアプリを許可します。
3. そのアプリを終了して、開き直します。

## 録画する

GUI では、「全画面」か「ウインドウ」を選び、時刻を設定して「予約を開始」を押します。

CLI では、次のコマンドでメインのディスプレイ全体を 21:00 から 22:30 まで録画します。

```bash
recslot run --start 21:00 --end 22:30
```

1 つのウインドウを 30 分録画します。
ウインドウは一覧から選びます。

```bash
recslot run --now --duration 30m --window
```

- **音**：全画面なら、流れている音をすべて録音します。ウインドウなら、そのアプリの音だけです。同じアプリのウインドウやタブが複数あれば、すべての音が入ります。
- **録画の保存先**：最初は `$HOME/Movies/recslot` です。
- **スリープ**：待機中と録画中は、Mac も画面もスリープしません。ただし、ノート型のふたを閉じるとスリープします。画面はロックしないでください。ロック中は録画できないことがあります。
- **真っ黒な画面**：開始前に 3 秒間ずっと真っ黒なら、録画しません。録画を禁止している動画は、真っ黒に映ります。
- **ウインドウを閉じた場合**：録画中のウインドウを閉じると、そこまでを保存して終わります。

## 録画中に Mac の音を消す

GUI で「録画中は Mac の音を消す」にチェックを入れるか、`--mute` を付けます。
スピーカーの音は消えますが、録画には音が入ります。
録画が終わると音は元に戻ります。
recslot が強制終了した場合も戻ります。

```bash
recslot run --now --duration 30m --mute
```

毎回消す場合は、[設定ファイル](/recslot/ja/settings/config-file/#録画ソフト)に書きます。

```toml
[recorder]
mute = true
```

## crop処理と resize処理

使い方は Windows と同じです。
NVIDIA GPU の代わりに、Mac の動画処理機能（VideoToolbox）を使います。
使えないときは、CPU だけで処理します。
`--crf` は使えますが、`--nvenc-preset` は効きません。
幅が 4096 ピクセルを超える動画は、H.265 で保存します。

## 保存場所

| | 場所 |
| --- | --- |
| 設定 | `$HOME/.config/recslot/config.toml` |
| Discord の Webhook URL と bot のトークン | キーチェーンの `recslot` という項目 |
| 予約の状態 | `$HOME/.local/state/recslot` |
| ウインドウ用のアプリ（必要になると作り直す） | `$HOME/Library/Caches/recslot` |

Discord の `/status` に答えるのは、1 台だけです。
2 台で同時に使う場合は、bot を 1 台ずつ用意してください。
