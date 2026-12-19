---
title: インストール
---

## GUI

インストーラーを使います（推奨）。
[最新のリリース](https://github.com/7rikazhexde/recslot/releases/latest)の `recslot-Setup-X.Y.Z.exe` を実行します。

:::note
インストーラーには署名がありません。
Windows の警告が出たら、ファイルの SHA-256 をリリースの `.sha256` ファイルと比べてから、「詳細情報」>「実行」を選んでください。
:::

[uv](https://docs.astral.sh/uv/) でもインストールできます。
CLI も一緒に入り、GUI は `recslot-gui` で開きます。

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

[uv](https://docs.astral.sh/uv/) でインストールします（推奨）。

```powershell
uv tool install recslot
```

pip でもインストールできます。

```powershell
pip install recslot
```

### CLI の更新

uv の場合：

```powershell
uv tool upgrade recslot
```

pip の場合：

```powershell
pip install -U recslot
```

### CLI のアンインストール

uv の場合：

```powershell
uv tool uninstall recslot
```

pip の場合：

```powershell
pip uninstall recslot
```

## ffmpeg

crop処理と resize処理には、GUI でも CLI でも `ffmpeg`（5.1 以降）と `ffprobe` を使います。
NVENC と CUDA に対応したものを [ffmpeg のダウンロードページ](https://ffmpeg.org/download.html)から入手し、`bin` フォルダを `PATH` に追加してください。

次のコマンドで `h264_nvenc` が表示されれば、準備は完了です。

```powershell
ffmpeg -hide_banner -encoders | Select-String h264_nvenc
```
