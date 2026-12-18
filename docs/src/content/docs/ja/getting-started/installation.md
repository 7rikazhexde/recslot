---
title: インストール
---

PowerShell で次のコマンドを実行すると、recslot を GUI 付きでインストールします。
管理者権限は要りません。

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1 | iex"
```

このスクリプトは、[uv](https://docs.astral.sh/uv/) がなければインストールし、uv を使って [PyPI](https://pypi.org/project/recslot/) から recslot をインストールします。
スタートメニューには「recslot」を追加します。

:::caution[実行する前にスクリプトを読む]
このコマンドは、インターネットから取得したスクリプトを実行します。
実行する前に、[`scripts/install.ps1`](https://github.com/7rikazhexde/recslot/blob/main/scripts/install.ps1) の内容を確かめてください。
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
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1))) -Desktop
```

- **`-Desktop`**：デスクトップにもショートカットを作ります。
- **`-CliOnly`**：`recslot` コマンドだけをインストールします。GUI とショートカットは入りません。
- **`-Version 0.1.1`**：最新版の代わりに、指定した版をインストールします。
- **`-Uninstall`**：ショートカットと recslot を削除します。
- **`-RemoveSettings`**：`-Uninstall` と一緒に指定すると、設定も削除します。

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

新しい版に更新するには、recslot を閉じてから、インストールのコマンドをもう一度実行するか、次のコマンドを実行します。

```powershell
uv tool upgrade recslot
```

recslot をショートカットごとアンインストールするには、`-Uninstall` を付けてスクリプトを実行します。

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/7rikazhexde/recslot/main/scripts/install.ps1))) -Uninstall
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

`uv tool install` が、`%APPDATA%\uv\tools\recslot\Scripts` に `python.exe` をコピーするところで「アクセスが拒否されました」と失敗することがあります。
その場合は、ウイルス対策ソフトの履歴を確かめてください。
そのファイルが止められている可能性があります。
復元するか、その場所を許可してから、インストールし直してください。
