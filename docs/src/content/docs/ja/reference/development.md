---
title: 開発
---

このプロジェクトの版とパッケージは、[uv](https://docs.astral.sh/uv/) で管理しています。

## 環境の準備

ソースコードをダウンロードします。

```powershell
git clone https://github.com/7rikazhexde/recslot.git
```

ダウンロードしたフォルダに移動します。

```powershell
cd recslot
```

GUI のパッケージも含めて、開発用の環境を作ります。

```powershell
uv sync --extra gui
```

コミットの前に、検査を自動で実行するようにします。

```powershell
uv run pre-commit install
```

## コマンド

| | コマンド |
| --- | --- |
| GUI を開く | `uv run --extra gui recslot gui` |
| CLI を実行 | `uv run recslot --help` |
| テスト | `uv run pytest` |
| 変更に関係するテストだけ実行 | `uv run pytest --testmon` |
| コードの検査 | `uv run ruff check` |
| コードの整形 | `uv run ruff format` |
| すべての検査 | `scripts\check.ps1` |
| インストーラーの作成 | `uv run python packaging/windows/build.py` |
| このサイトの表示（`docs/` で実行） | `npm ci` のあとに `npm run dev` |

- `--testmon` が追跡するのは Python のコードだけです。コミットの前には、すべてのテストを実行してください。
- インストーラーの作成には [Inno Setup](https://jrsoftware.org/isinfo.php) 6 が必要です。`--app-only` を付けると、その手前で止まります。
- `uv.lock` の Flet を更新したら、`build.py` の `FLET_VERSION` と `FLET_SHA256` も更新してください。

## リリース

1. 試し実行で、次の版とリリースノートを確かめます。

   ```powershell
   gh workflow run semantic-release.yml -f dry_run=true
   ```

2. リリースします。版はコミットの gitmoji で決まり、インストーラーも添付されます。

   ```powershell
   gh workflow run semantic-release.yml
   ```

3. リリースのコミットを取り込みます。

   ```powershell
   git pull --ff-only
   ```

4. PyPI に公開します。

   ```powershell
   uv run python scripts/publish_to_pypi.py
   ```

5. 公開したファイルをリリースに添付します。

   ```powershell
   gh release upload vX.Y.Z dist/recslot-X.Y.Z-py3-none-any.whl dist/recslot-X.Y.Z.tar.gz
   ```

インストーラーだけが失敗した場合は、作り直して添付します。

```powershell
gh workflow run installer.yml -f tag=vX.Y.Z
```
