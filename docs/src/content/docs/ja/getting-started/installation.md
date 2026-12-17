---
title: インストール
---

recslot は [PyPI](https://pypi.org/project/recslot/) で公開しています。
[uv](https://docs.astral.sh/uv/) のツールとして、GUI 付きでインストールするには次のようにします。

```powershell
uv tool install "recslot[gui]"
```

コマンドラインだけを使う場合は、`[gui]` を外します。

```powershell
uv tool install recslot
```

`pip install "recslot[gui]"` でもインストールできます。
インストールできたかは、版を表示して確かめます。

```powershell
recslot --version
```

GUI は次のコマンドで開きます。
コンソールを出さずに、ウィンドウだけを開きます。

```powershell
recslot-gui
```

初回の起動時に、Flet のデスクトップ用クライアントを1回だけダウンロードします。

## スタートメニューのショートカット

スタートメニューに「recslot」のショートカットを作るには、[`scripts/create-shortcut.ps1`](https://github.com/7rikazhexde/recslot/blob/main/scripts/create-shortcut.ps1) をダウンロードして実行します。
`-Desktop` を付けると、デスクトップにも作ります。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File create-shortcut.ps1
```

## 更新とアンインストール

新しい版に更新するには、次のコマンドを実行します。

```powershell
uv tool upgrade recslot
```

アンインストールするには、次のコマンドを実行します。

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

## ウイルス対策ソフト

recslot は、1つにまとめた `.exe`（PyInstaller や `flet pack` で作るもの）としては配布しません。
そのような exe は、Python を一時フォルダに展開してからキー入力を送るため、ウイルス対策ソフトのふるまい検知に止められやすいからです。
`uv tool install` なら、同じコードを通常の Python で動かせます。

`uv tool install` が、`%APPDATA%\uv\tools\recslot\Scripts` に `python.exe` をコピーするところで「アクセスが拒否されました」と失敗することがあります。
その場合は、ウイルス対策ソフトの履歴を確かめてください。
そのファイルが止められている可能性があります。
復元するか、その場所を許可してから、インストールし直してください。
