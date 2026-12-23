---
title: インストール
---

## GUI

### Windows の場合

インストーラーを使います（推奨）。
[最新のリリース](https://github.com/7rikazhexde/recslot/releases/latest)の `recslot-Setup-X.Y.Z.exe` を実行し、スタートメニューから開きます。

:::note
インストーラーには署名がありません。
Windows の警告が出たら、ファイルの SHA-256 をリリースの `.sha256` ファイルと比べてから、「詳細情報」>「実行」を選んでください。
:::

0.8.0 より後の版では、[GitHub CLI](https://cli.github.com/) でも確かめられます。
次のコマンドは、インストーラーが GitHub 上の recslot のワークフローで作られたことを確かめます。

```powershell
gh attestation verify recslot-Setup-X.Y.Z.exe --repo 7rikazhexde/recslot
```

uv でもインストールできます。
コマンドは、次の macOS の場合と同じです。

### macOS の場合

インストーラーはないため、[uv](https://docs.astral.sh/uv/) を使います。
次のコマンドは、GUI と CLI の両方をインストールします。

```sh
uv tool install "recslot[gui]"
```

GUI を開きます。

```sh
recslot-gui
```

続けて、[画面の録画を許可](#画面の録画の許可)してください。

## CLI

Windows と macOS で同じです。
GUI を uv でインストールした場合は、CLI も入っています。

[uv](https://docs.astral.sh/uv/) で、[PyPI のパッケージ](https://pypi.org/project/recslot/)をインストールします（推奨）。

```sh
uv tool install recslot
```

pip を使う場合は、次のコマンドで同じパッケージをインストールします。

```sh
pip install recslot
```

## 画面の録画の許可

### Windows の場合

許可の設定は不要です。

### macOS の場合

最初に、画面の録画を許可するかを macOS が尋ねます。
許可は、recslot を起動したアプリ（ターミナルなど）に対するものです。

1. 「システム設定」>「プライバシーとセキュリティ」にある画面収録の項目を開きます。
2. recslot を起動するアプリを許可します。
3. そのアプリを終了して、開き直します。

## ffmpeg

GUI でも CLI でも、次の処理に `ffmpeg` と `ffprobe` を使います。

| 用途 | Windows の場合 | macOS の場合 |
| --- | --- | --- |
| crop処理、resize処理 | 5.1 以降（NVENC と CUDA に対応） | Homebrew の ffmpeg |
| 録画 | ffmpeg で録画する場合だけ、8.1 以降（NVENC と `gfxcapture` に対応） | 不要 |

### Windows の場合

[ffmpeg のダウンロードページ](https://ffmpeg.org/download.html)から入手し、`bin` フォルダを `PATH` に追加してください。
動作は、[gyan.dev](https://www.gyan.dev/ffmpeg/builds/) の release full build 9.1 で確かめています。

`ffmpeg` が GPU でのエンコードに対応しているかを確かめます。
`h264_nvenc` が表示されれば、対応しています。

```powershell
ffmpeg -hide_banner -encoders | Select-String h264_nvenc
```

ffmpeg で録画する場合は、画面を取り込む機能があるかも確かめます。
`gfxcapture` が表示されれば、対応しています。

```powershell
ffmpeg -hide_banner -filters | Select-String gfxcapture
```

### macOS の場合

[Homebrew](https://brew.sh/ja/) でインストールします。
動作は、ffmpeg 9.1 で確かめています。

```sh
brew install ffmpeg
```

## 更新

### インストーラーを使った場合（Windows）

recslot を閉じて、新しい版のインストーラーを実行します。

### uv か pip を使った場合

uv でインストールした recslot を、最新の版に更新します。

```sh
uv tool upgrade recslot
```

pip でインストールした recslot を、最新の版に更新します。

```sh
pip install -U recslot
```

## アンインストール

### インストーラーを使った場合（Windows）

Windows の設定の「インストールされているアプリ」から行います。

### uv か pip を使った場合

uv でインストールした recslot を削除します。

```sh
uv tool uninstall recslot
```

pip でインストールした recslot を削除します。

```sh
pip uninstall recslot
```

設定ファイルなどは残ります（[recslot が作るファイル](/recslot/ja/settings/config-file/#recslot-が作るファイル)を参照）。
