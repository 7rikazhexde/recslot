---
title: インストール
---

PowerShell で次のコマンドを実行すると、recslot を GUI 付きでインストールします。
管理者権限は要りません。

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1 | iex"
```

このスクリプトは、[uv](https://docs.astral.sh/uv/) がなければインストールし、uv を使って [PyPI](https://pypi.org/project/recslot/) から recslot をインストールします。
スタートメニューには「recslot」を追加します。

:::caution[実行する前にスクリプトを読む]
このコマンドは、最新のリリースに添付したスクリプトをインターネットから取得して実行します。
実行する前に、スクリプトの内容を確かめてください。
次のコマンドは、内容を表示するだけです。

```powershell
irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1
```

:::

インストールできたかは、版を表示して確かめます。
コマンドが見つからない場合は、新しいターミナルを開いてください。

```powershell
recslot --version
```

GUI は、スタートメニューか次のコマンドで開きます。
コマンドで開いた場合も、コンソールを出さずにウィンドウだけを開きます。

```powershell
recslot-gui
```

初回の起動時に、Flet のデスクトップ用クライアントを1回だけダウンロードします。

録画に必要な [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/) と、crop処理と resize処理に必要な `ffmpeg` と `ffprobe` は、このスクリプトではインストールしません。

## スクリプトのオプション

オプションは、PowerShell でスクリプトをスクリプトブロックとして実行して渡します。
次の例では、デスクトップにもショートカットを作ります。

```powershell
& ([scriptblock]::Create((irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1))) -Desktop
```

- **`-Desktop`**：デスクトップにもショートカットを作ります。
- **`-CliOnly`**：`recslot` コマンドだけをインストールします。GUI とショートカットは入りません。
- **`-Version 0.1.1`**：最新版の代わりに、指定した版をインストールします。
- **`-Uninstall`**：ショートカットと recslot を削除します。
- **`-RemoveSettings`**：`-Uninstall` と一緒に指定すると、設定も削除します。

## Windows のインストーラー

0.1.1 より後のリリースでは、GUI 用の通常のインストーラー `recslot-Setup-X.Y.Z.exe` も[リリースのページ](https://github.com/7rikazhexde/recslot/releases)で配布します。
管理者権限は要りません。
Python と Flet のクライアントを含むので、uv や Python を用意する必要もありません。
`recslot` コマンドは入らないため、コマンドラインも使う場合は上のスクリプトでインストールしてください。

:::caution[SmartScreen の警告]
インストーラーには署名がないため、「Windows によって PC が保護されました」と表示されることがあります。
先に SHA-256 を確かめてください。
リリースのページにある `.sha256` ファイルの値と一致したら、「詳細情報」から「実行」を選びます。
:::

ダウンロードしたファイルの SHA-256 は、次のコマンドで表示します（`X.Y.Z` は版に置き換えてください）。

```powershell
Get-FileHash recslot-Setup-X.Y.Z.exe
```

更新するには、recslot を閉じてから、新しい版のインストーラーを実行します。
アンインストールは、Windows の「設定」の「アプリ」にある「インストールされているアプリ」で行います。
その途中で、設定も削除するかを選べます。

## 手動でインストールする

uv がある環境では、スクリプトを使わずにインストールできます。

```powershell
uv tool install "recslot[gui]"
```

コマンドラインだけを使う場合は、`[gui]` を外します。

```powershell
uv tool install recslot
```

`pip install "recslot[gui]"` でもインストールできます。
どちらの方法でも、ショートカットは作りません。

## 更新とアンインストール

スクリプトか手動でインストールした場合の手順です。

新しい版に更新するには、recslot を閉じてから、インストールのコマンドをもう一度実行するか、次のコマンドを実行します。

```powershell
uv tool upgrade recslot
```

recslot をショートカットごとアンインストールするには、`-Uninstall` を付けてスクリプトを実行します。

```powershell
& ([scriptblock]::Create((irm https://github.com/7rikazhexde/recslot/releases/latest/download/install.ps1))) -Uninstall
```

手動でインストールした場合は、次のコマンドだけで済みます。

```powershell
uv tool uninstall recslot
```

アンインストールしても、`%APPDATA%\recslot` の設定は残ります。
不要なら、フォルダごと消してかまいません（[recslot が作るファイル](/recslot/ja/settings/config-file/#recslot-が作るファイル)を参照）。

## クローンしたフォルダから実行する

クローンしたフォルダのコードを、インストールせずに実行できます。
コマンドラインは、次のように実行します。

```powershell
uv run recslot --help
```

GUI は、`gui` のオプション依存を付けて開きます。

```powershell
uv run --extra gui recslot gui
```

クローンしたフォルダで `uv tool install ".[gui]"` を実行すると、そのコードをツールとしてインストールします。
スタートメニューのショートカットは、クローンしたフォルダで次のスクリプトを実行して作ります。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\create-shortcut.ps1
```

## ウイルス対策ソフト

recslot は、1つにまとめた `.exe`（PyInstaller や `flet pack` で作るもの）としては配布しません。
そのような exe は、Python を一時フォルダに展開してからキー入力を送るため、ウイルス対策ソフトのふるまい検知に止められやすいからです。
`uv tool install` なら、同じコードを通常の Python で動かせます。
Windows のインストーラーも、python.org の署名付きの Python を含む通常のファイルをフォルダにコピーするだけで、1つの exe にはまとめていません。

`uv tool install` が、`%APPDATA%\uv\tools\recslot\Scripts` に `python.exe` をコピーするところで「アクセスが拒否されました」と失敗することがあります。
その場合は、ウイルス対策ソフトの履歴を確かめてください。
そのファイルが止められている可能性があります。
復元するか、その場所を許可してから、インストールし直してください。
