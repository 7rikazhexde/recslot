---
title: インストール
---

Windows の場合の手順です。
Mac については、[Mac で使う](/recslot/ja/getting-started/macos/)を参照してください。

## GUI

インストーラーを使います（推奨）。
[最新のリリース](https://github.com/7rikazhexde/recslot/releases/latest)の `recslot-Setup-X.Y.Z.exe` を実行します。

:::note
インストーラーには署名がありません。
Windows の警告が出たら、ファイルの SHA-256 をリリースの `.sha256` ファイルと比べてから、「詳細情報」>「実行」を選んでください。
:::

0.8.0 より後の版では、[GitHub CLI](https://cli.github.com/) でも確かめられます。
次のコマンドは、インストーラーが GitHub 上の recslot のワークフローで作られたことを確かめます。

```powershell
gh attestation verify recslot-Setup-X.Y.Z.exe --repo 7rikazhexde/recslot
```

[uv](https://docs.astral.sh/uv/) でもインストールできます。
次のコマンドは、GUI と CLI の両方をインストールします。
GUI は `recslot-gui` で開きます。

```powershell
uv tool install "recslot[gui]"
```

### GUI の更新

recslot を閉じて、新しい版のインストーラーを実行します。
uv でインストールした場合は、[CLI の更新](#cli-の更新)と同じです。

### GUI のアンインストール

Windows の設定の「インストールされているアプリ」から行います。
uv でインストールした場合は、[CLI のアンインストール](#cli-のアンインストール)と同じです。

## CLI

[uv](https://docs.astral.sh/uv/) で、CLI の [PyPI のパッケージ](https://pypi.org/project/recslot/)をインストールします（推奨）。

```powershell
uv tool install recslot
```

pip を使う場合は、次のコマンドで同じ [PyPI のパッケージ](https://pypi.org/project/recslot/)をインストールします。

```powershell
pip install recslot
```

### CLI の更新

uv でインストールした recslot を、最新の版に更新します。

```powershell
uv tool upgrade recslot
```

pip でインストールした recslot を、最新の版に更新します。

```powershell
pip install -U recslot
```

### CLI のアンインストール

uv でインストールした recslot を削除します。

```powershell
uv tool uninstall recslot
```

pip でインストールした recslot を削除します。

```powershell
pip uninstall recslot
```

## ffmpeg

GUI でも CLI でも、次の処理に `ffmpeg` と `ffprobe` を使います。

| 用途 | 必要な ffmpeg |
| --- | --- |
| crop処理、resize処理 | 5.1 以降（NVENC と CUDA に対応） |
| ffmpeg での録画 | 8.1 以降（NVENC と `gfxcapture` に対応） |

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
