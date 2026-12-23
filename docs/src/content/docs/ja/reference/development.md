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

コミットの前とコミットメッセージの確定時に、検査を自動で実行するようにします。

```powershell
uv run prek install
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

## テスト

テストファイルの先頭には、何をテストするかを書いた docstring を置きます。
各テストには、次の形の docstring を書きます。

```python
def test_stop_request_while_waiting(self, harness: Harness) -> None:
    """Checks: a stop request 20 seconds before the start.
    Expected: cancelled, with no key sent.
    Notes: anything else worth knowing (optional).
    """
```

- **Checks**：テストが用意する場面、入力、状態
- **Expected**：テストが確かめる期待値
- **Notes**：任意。Issue の番号、理由、テストの限界など

docstring は英語で書きます。
コミット時の hook と CI で `scripts/check_test_docstrings.py` が動き、docstring のないファイルとテストを止めます。

## 秘密の情報と個人の情報の検査

コミットのたびに `scripts/check_secrets.py` が、ファイルとコミットメッセージを調べます。
CI でも、すべてのファイルを調べます。
見つけたときは、ファイル名、行、種類だけを表示し、値そのものは表示しません（CI のログは公開されるためです）。

- **止めるもの**：Discord の bot トークン、Webhook URL、ユーザー ID のような数字、PyPI と GitHub のトークン、秘密鍵、パスの中の Windows のユーザー名
- **止めるファイル**：`config.toml`、`config.toml.bak`、`state.json`、`.env`、ログ、作業記録
- **この PC だけの語**：`.git/info/private-words` に 1 行に 1 語ずつ書くと、その語も止めます。このファイルはコミットされません
- **画像と動画**：中身は検査できないため、全体を目で確かめてから記録したものだけを通します

画像と動画を追加したり撮り直したりしたら、全体を目で確かめてから記録します。

```powershell
uv run python scripts/check_secrets.py --reviewed docs/src/assets/screenshots/gui-ja.png
```

記録は `.github/reviewed-media.json` に、ファイルのハッシュとして残ります。
pull request の本文は hook を通らないため、作る前に同じ検査をかけます。

```powershell
uv run python scripts/check_secrets.py --message PR_BODY.md
```

## リリース

1. 試し実行で、次の版とリリースノートを確かめます。

   ```powershell
   gh workflow run semantic-release.yml -f dry_run=true
   ```

2. リリースします。版はコミットの gitmoji で決まり、インストーラーと Python のパッケージを添付してから公開されます。

   ```powershell
   gh workflow run semantic-release.yml
   ```

3. リリースのコミットを取り込みます。

   ```powershell
   git pull --ff-only
   ```

4. 前の版のパッケージが残っている `dist` を消します。

   ```powershell
   Remove-Item dist -Recurse
   ```

5. リリースのパッケージを `dist` にダウンロードします。

   ```powershell
   gh release download vX.Y.Z --pattern "recslot-X.Y.Z*" --dir dist
   ```

6. ダウンロードしたファイルを、作り直さずにそのまま PyPI に公開します。

   ```powershell
   uv run python scripts/publish_to_pypi.py --skip-build
   ```

ファイルの作成に失敗した場合、リリースは下書きのままです。
次のコマンドで、作り直して添付し、リリースを公開します。

```powershell
gh workflow run installer.yml -f tag=vX.Y.Z
```

公開したリリースのファイルは差し替えられません。
問題があれば、新しい版を出します。
