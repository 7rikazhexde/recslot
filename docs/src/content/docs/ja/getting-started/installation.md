---
title: インストール
---

## GUI

### Windows の場合

インストーラーを使います（推奨）。\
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

最初に録画する前に、[画面の録画の許可](#画面の録画の許可)を確認してください。

### Linux の場合

インストーラーはないため、[uv](https://docs.astral.sh/uv/) を使います。
uv は、Ubuntu のパッケージにある [pipx](https://pipx.pypa.io/latest/how-to/install-pipx/) でインストールできます。
すでに uv がある場合は、1 で `ffmpeg` だけを入れ、3 に進みます。

1. ターミナルを開き、ffmpeg と pipx をインストールします。

   ```sh
   sudo apt update
   sudo apt install ffmpeg pipx
   ```

2. uv をインストールし、コマンドの場所を `PATH` に追加します。
   終わったら、ターミナルを閉じて開き直します。

   ```sh
   pipx install uv
   pipx ensurepath
   ```

3. recslot をインストールします。
   GUI と CLI の両方が入ります。

   ```sh
   uv tool install "recslot[gui]"
   ```

4. GUI を開きます。
   初めて開いたときだけ、画面の表示に使うプログラム（Flet）を GitHub からダウンロードします。

   ```sh
   recslot-gui
   ```

Ubuntu 24.04 の場合は、[GStreamer](#gstreamer) もあるかを確かめてください。
NVIDIA GPU を使う場合は、[GPU を使う](#gpu-を使う)も参照してください。

### WSL2 の場合

Windows の中の Ubuntu（WSL2）では、crop処理と resize処理を使えます。
録画はできません。
WSL2 には Ubuntu のデスクトップ画面がなく、Ubuntu のアプリは 1 つずつ Windows のウインドウとして表示されます（[WSLg の説明](https://github.com/microsoft/wslg#wslg-architecture-overview)）。
画面を管理しているのは Windows なので、Ubuntu の中の recslot からは録画できません。
Windows の画面を録画するには、Windows 版の recslot を使ってください。

1. Windows の PowerShell で Ubuntu 26.04 をインストールします（[Ubuntu の説明](https://ubuntu.com/wsl/docs/latest/howto/install-ubuntu-wsl2/)）。
   最初に、Ubuntu で使うユーザー名とパスワードを決めます。

   ```powershell
   wsl --install Ubuntu-26.04
   ```

2. Ubuntu のターミナルで、必要なものをインストールします。
   WSL2 の Ubuntu には、デスクトップ版にある部品の一部が入っていないため、`ffmpeg` と `pipx` のほかにも必要です。

   ```sh
   sudo apt update
   sudo apt install ffmpeg pipx libsecret-1-0 libgles2 \
     xdg-desktop-portal-gtk fonts-noto-cjk
   ```

3. [Linux の場合](#linux-の場合)の 2 から 4 を行います。

| パッケージ | 使うところ |
| --- | --- |
| `ffmpeg` | crop処理、resize処理 |
| `pipx` | uv のインストール |
| `libsecret-1-0`、`libgles2` | GUI の表示。CLI だけを使う場合は不要 |
| `xdg-desktop-portal-gtk` | GUI でファイルやフォルダを選ぶ画面。パスを直接入力する場合は不要 |
| `fonts-noto-cjk` | GUI の日本語の表示。英語で使う場合は不要 |

GUI は、Windows のウインドウと並んで開きます。
動画のリンクを押すと、保存先のフォルダを Windows のエクスプローラーで開きます。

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

デスクトップが Wayland か X11 かによって違います。
次のコマンドで `wayland` か `x11` と表示されます。

```sh
echo $XDG_SESSION_TYPE
```

**X11 の場合**、許可の設定は不要です。

**Wayland の場合**、予約すると、録画する画面やウインドウを選ぶ Ubuntu のダイアログが開きます。

1. 録画する画面かウインドウを選びます。
2. 右上の「共有」を押します。

![Ubuntu の「画面を共有」のダイアログ。一覧で「recslot sample」のウインドウを選んでいる。](../../../../assets/screenshots/linux-choose-window-ja.png)

全画面の場合は、「この選択を記憶する」をオンのままにすると、次からはダイアログを開かずに同じ画面を録画します。
ウインドウの場合は、予約のたびに選びます。

:::caution[記憶した画面について]
ダイアログを開かずに録画するため、recslot は Ubuntu から受け取った鍵を `$HOME/.local/state/recslot/screen-token` に保存します。
このファイルを読めるのは自分のユーザーだけで、鍵をログに出すことはありません。
消すには、GUI の「画面を選び直す」を押します。
:::

## ffmpeg

GUI でも CLI でも、次の処理に `ffmpeg` と `ffprobe` を使います。

| 用途 | Windows の場合 | macOS の場合 | Linux の場合 |
| --- | --- | --- | --- |
| crop処理、resize処理 | 5.1 以降（NVENC と CUDA に対応） | Homebrew の ffmpeg | 5.1 以降（Ubuntu 24.04 以降のパッケージ） |
| 録画 | ffmpeg で録画する場合だけ、8.1 以降（NVENC と `gfxcapture` に対応） | 不要 | 同じ ffmpeg。Wayland では [GStreamer](#gstreamer) も |

### Windows の場合

[ffmpeg のダウンロードページ](https://ffmpeg.org/download.html)から入手し、`bin` フォルダを `PATH` に追加してください。
[gyan.dev](https://www.gyan.dev/ffmpeg/builds/) の release full build 9.1 で動作します。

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
ffmpeg 9.1 で動作します。

```sh
brew install ffmpeg
```

### Linux の場合

Ubuntu のパッケージを使います。
バージョンは、[Ubuntu 26.04 では 8.0](https://packages.ubuntu.com/resolute/ffmpeg)、24.04 では 6.1 です。

```sh
sudo apt install ffmpeg
```

## GStreamer

Linux の Wayland で録画するときに使います。
X11、WSL2、Windows、macOS では不要です。

次のコマンドで `OK` と表示されれば、録画に必要なものはそろっています。
Ubuntu 26.04 のデスクトップには、初めから入っています。

```sh
gst-inspect-1.0 --exists pipewiresrc && \
  gst-inspect-1.0 --exists matroskamux && echo OK
```

表示されなければ、次のコマンドでインストールします。

```sh
sudo apt install gstreamer1.0-tools gstreamer1.0-pipewire \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good
```

## GPU を使う

### Windows の場合

NVIDIA GPU が必要です。
`ffmpeg` が GPU でのエンコードに対応しているかは、[ffmpeg](#windows-の場合-2) のコマンドで確かめます。

### macOS の場合

設定は不要です。
Mac の動画処理機能（VideoToolbox）を使います。

### Linux の場合

NVIDIA GPU があれば自動で使い、なければ CPU で処理します。
設定する項目はありませんが、NVIDIA のドライバーが必要です。

- **Ubuntu のデスクトップの場合**：[Ubuntu の説明](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/)の手順で、NVIDIA のドライバーをインストールします。
- **WSL2 の場合**：Windows に NVIDIA のドライバーが入っていれば使えます。Ubuntu の中には入れないでください。

:::caution[WSL2 の Ubuntu には NVIDIA のドライバーを入れないでください]
NVIDIA は、Windows のドライバーだけを使い、WSL の中には Linux 用のディスプレイドライバーを入れないように[案内しています](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)。
:::

GPU を使えるかは、次のコマンドで確かめます。
テスト用の映像を GPU で変換し、成功すると `GPU: OK` と表示します。

```sh
ffmpeg -hide_banner -loglevel error \
  -f lavfi -i testsrc2=s=1280x720:d=1 \
  -c:v h264_nvenc -f null - && echo "GPU: OK"
```

crop処理と resize処理では、GPU で処理するとログに `[gpu] done`、CPU で処理すると `[legacy] done` と出ます。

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
