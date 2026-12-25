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

0.9.0 以降では、[GitHub CLI](https://cli.github.com/) でも確かめられます。
次のコマンドは、インストーラーが GitHub 上の recslot のワークフローで作られたことを確かめます。

```powershell
gh attestation verify recslot-Setup-X.Y.Z.exe --repo 7rikazhexde/recslot
```

uv でもインストールできます。
コマンドは、次の macOS、Linux の場合と同じです。

### macOS、Linux の場合

インストーラーはないため、[uv](https://docs.astral.sh/uv/) を使います。
次のコマンドは、GUI と CLI の両方をインストールします。

```sh
uv tool install "recslot[gui]"
```

GUI を開きます。

```sh
recslot-gui
```

最初に録画する前に、[画面の録画の許可](#画面の録画の許可)を確認してください。
Linux の場合は、[ffmpeg と GStreamer](#linux-の場合-1) もインストールします。

## CLI

Windows、macOS、Linux で同じです。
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

### Linux の場合

デスクトップの種類によって違います。
次のコマンドで、`wayland`（Ubuntu の標準）か `x11` かを確かめられます。

```sh
echo $XDG_SESSION_TYPE
```

- **Wayland の場合**：予約すると、共有する画面やウインドウを選ぶシステムのダイアログが開きます。選んで「共有」を押してください。全画面の場合は、ダイアログの「この選択を記憶する」をオンのままにすると、次からは同じ画面を尋ねずに録画します。
- **X11 の場合**：許可の設定は不要です。

:::caution[記憶した画面について]
尋ねずに録画するため、recslot はシステムから受け取った鍵を `$HOME/.local/state/recslot/screen-token` に保存します。
このファイルを読めるのは自分のユーザーだけで、鍵をログに出すことはありません。
消すには、GUI の「画面を選び直す」を押します。
:::

## ffmpeg

GUI でも CLI でも、次の処理に `ffmpeg` と `ffprobe` を使います。

| 用途 | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- |
| crop処理、resize処理 | 5.1 以降（NVENC と CUDA に対応） | Homebrew の ffmpeg | Ubuntu の ffmpeg |
| 録画 | ffmpeg で録画する場合だけ、8.1 以降（NVENC と `gfxcapture` に対応） | 不要 | Ubuntu の ffmpeg、Wayland では GStreamer も |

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

### Linux の場合

ffmpeg と、Wayland での録画に必要なものをインストールします。
X11 の場合は、`ffmpeg` だけで足ります。

```sh
sudo apt install ffmpeg gstreamer1.0-tools gstreamer1.0-pipewire \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good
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
