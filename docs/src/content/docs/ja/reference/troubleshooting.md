---
title: トラブルシューティング
---

表示される文言や症状から、原因と直し方を探せます。
ここにない問題は、[注意事項](/recslot/ja/reference/notes/)と[不具合の報告](/recslot/ja/reference/bug-report/)を参照してください。

| 症状 | 関係する環境 |
| --- | --- |
| [コマンドが見つからない](#コマンドが見つからない) | Linux、WSL2 |
| [GUI が開かない](#gui-が開かない) | WSL2 |
| [GUI の日本語が四角になる](#gui-の日本語が四角になる) | WSL2 |
| [ファイルを選ぶ画面が開かない](#ファイルを選ぶ画面が開かない) | WSL2 |
| [動画のリンクを押してもフォルダが開かない](#動画のリンクを押してもフォルダが開かない) | Linux、WSL2 |
| [GPU で処理されない](#gpu-で処理されない) | Linux、WSL2 |
| [ffmpeg が古い](#ffmpeg-が古い) | Linux、WSL2 |
| [Wayland で録画できない](#wayland-で録画できない) | Linux |
| [録画が予定より早く終わる](#録画が予定より早く終わる) | Linux |
| [WSL2 でファイルが見つからない](#wsl2-でファイルが見つからない) | WSL2 |

## コマンドが見つからない

```text
recslot-gui: command not found
```

pipx と uv は、コマンドを `$HOME/.local/bin` に置きます。
このフォルダが `PATH` にないと、`uv` や `recslot-gui` が見つかりません。

次のコマンドで `PATH` に追加し、ターミナルを閉じて開き直します。

```sh
pipx ensurepath
```

- 参考：[pipx のインストール](https://pipx.pypa.io/latest/how-to/install-pipx/)、[uv のインストール](https://docs.astral.sh/uv/getting-started/installation/)

## GUI が開かない

`recslot-gui` を実行したターミナルに、次のどちらかが出ます。

```text
error while loading shared libraries: libsecret-1.so.0: cannot open shared object file
```

```text
Couldn't open libGLESv2.so.2: libGLESv2.so.2: cannot open shared object file
```

GUI の表示に必要なライブラリがありません。
WSL2 の Ubuntu には、初めは入っていません。次のコマンドでインストールします。

```sh
sudo apt install libsecret-1-0 libgles2
```

- 参考：[libsecret-1-0](https://packages.ubuntu.com/resolute/libsecret-1-0)、[libgles2](https://packages.ubuntu.com/resolute/libgles2)

## GUI の日本語が四角になる

日本語のフォントがありません。
次のコマンドでインストールし、GUI を開き直します。

```sh
sudo apt install fonts-noto-cjk
```

英語で使う場合は、次のように開きます。

```sh
recslot-gui --lang en
```

- 参考：[fonts-noto-cjk](https://packages.ubuntu.com/resolute/fonts-noto-cjk)、[表示言語](/recslot/ja/settings/config-file/#表示言語)

## ファイルを選ぶ画面が開かない

```text
ファイルやフォルダを選ぶ画面を開けません。
```

ファイルやフォルダを選ぶ画面は、デスクトップの部品（XDG Desktop Portal）が出しています。
WSL2 の Ubuntu には、初めは入っていません。次のコマンドでインストールします。

```sh
sudo apt install xdg-desktop-portal-gtk
```

インストールしなくても、欄にパスを直接入力すれば使えます。
たとえば「処理する動画かフォルダ」の欄に `$HOME/video.mp4` と入力します。

- 参考：[XDG Desktop Portal の説明](https://flatpak.github.io/xdg-desktop-portal/)、[xdg-desktop-portal-gtk](https://packages.ubuntu.com/resolute/xdg-desktop-portal-gtk)

## 動画のリンクを押してもフォルダが開かない

### Ubuntu のデスクトップの場合

```text
ファイルマネージャーを開けませんでした: xdg-open がありません。
```

フォルダを開くコマンド `xdg-open` がありません。
次のコマンドでインストールします。

```sh
sudo apt install xdg-utils
```

- 参考：[xdg-utils](https://packages.ubuntu.com/resolute/xdg-utils)

### WSL2 の場合

```text
ファイルマネージャーを開けませんでした: Windows のエクスプローラーを起動できません。
```

WSL2 では、フォルダを Windows のエクスプローラーで開きます。
WSL から Windows のプログラムを起動する機能が切られていると、開けません。

1. Ubuntu の `/etc/wsl.conf` を開き、`[interop]` の `enabled` が `false` なら `true` にします。

   ```ini
   [interop]
   enabled = true
   ```

2. Windows の PowerShell で次のコマンドを実行し、Ubuntu を開き直します。
   動いている WSL はすべて終了します。

   ```powershell
   wsl --shutdown
   ```

- 参考：[WSL の詳細設定](https://learn.microsoft.com/ja-jp/windows/wsl/wsl-config)、[Windows と Linux のファイル](https://learn.microsoft.com/ja-jp/windows/wsl/filesystems)

## GPU で処理されない

```text
[gpu] failed
falling back to the legacy method
```

GPU で処理できず、CPU で処理し直しました。
動画は正しくできています。NVIDIA GPU がない PC では、いつもこの表示になります。

NVIDIA GPU がある場合は、次の順に確かめます。

1. ドライバーが GPU を認識しているかを確かめます。GPU の名前が出れば、認識しています。

   ```sh
   nvidia-smi
   ```

2. ffmpeg が GPU で変換できるかを確かめます。

   ```sh
   ffmpeg -hide_banner -loglevel error \
     -f lavfi -i testsrc2=s=1280x720:d=1 \
     -c:v h264_nvenc -f null - && echo "GPU: OK"
   ```

- **Ubuntu のデスクトップの場合**：1 で GPU の名前が出なければ、[Ubuntu の説明](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/)の手順で NVIDIA のドライバーをインストールします。
- **WSL2 の場合**：Windows の NVIDIA のドライバーを更新します。Ubuntu の中には、NVIDIA のドライバーを入れないでください（[NVIDIA の説明](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)）。

## ffmpeg が古い

crop処理と resize処理には、ffmpeg 5.1 以降が必要です。
バージョンは次のコマンドで表示できます。

```sh
ffmpeg -version
```

| Ubuntu | パッケージの ffmpeg | recslot |
| --- | --- | --- |
| 26.04 LTS | [8.0](https://packages.ubuntu.com/resolute/ffmpeg) | 使える |
| 24.04 LTS | [6.1](https://packages.ubuntu.com/noble/ffmpeg) | 使える |
| 22.04 LTS | [4.4](https://packages.ubuntu.com/jammy/ffmpeg) | 使えない |

Ubuntu 22.04 の場合は、新しい Ubuntu を使ってください。
WSL2 では、今の Ubuntu を残したまま、26.04 を並べてインストールできます（[Ubuntu の説明](https://ubuntu.com/wsl/docs/latest/howto/install-ubuntu-wsl2/)）。

```powershell
wsl --install Ubuntu-26.04
```

## Wayland で録画できない

GUI には次のように表示されます。ログには、同じ内容が英語で出ます。

| 表示 | 原因 | 直し方 |
| --- | --- | --- |
| 「録画に必要な GStreamer が見つかりません」「GStreamer の部品が見つかりません」 | 画面を受け取る部品がない | [GStreamer](/recslot/ja/getting-started/installation/#gstreamer) をインストールする |
| 「録画する対象が、システムのダイアログで選ばれませんでした」 | ダイアログを閉じた、または 3 分以内に選ばなかった | 予約し直し、画面かウインドウを選んで「共有」を押す |
| 「デスクトップから画面の録画を許可してもらえません」 | 録画する画面を選ぶダイアログを、デスクトップが出せない | Ubuntu の標準のデスクトップで使う |

WSL2 には録画するデスクトップがないため、必要なものをインストールしても録画できません。

## 録画が予定より早く終わる

Wayland では、次のときに、そこまでの録画を保存して終わります。

- 画面をロックした
- トップバーにある、画面を共有していることを示すオレンジ色のボタンを押した
- 録画しているウインドウを閉じた

X11 では、録画しているウインドウを閉じる、最小化する、小さくすると終わります。

続きを録画するときは、予約し直してください。

## WSL2 でファイルが見つからない

Ubuntu を 2 つ以上インストールしていると、ホームフォルダはそれぞれ別です。
どちらも `/home/ユーザー名` と表示されるので、別の Ubuntu を見ていても気づきにくくなります。

インストールしている Ubuntu の一覧を、Windows の PowerShell で表示します。

```powershell
wsl -l -v
```

名前を指定して開きます。

```powershell
wsl -d Ubuntu-26.04
```

Windows のエクスプローラーでは、左の一覧の「Linux」に、Ubuntu ごとのフォルダがあります。
アドレスバーに `\\wsl$` と入力しても開けます。

- 参考：[Ubuntu の説明](https://ubuntu.com/wsl/docs/latest/howto/install-ubuntu-wsl2/)、[Windows と Linux のファイル](https://learn.microsoft.com/ja-jp/windows/wsl/filesystems)
