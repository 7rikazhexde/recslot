---
title: 開発
---

開発用の環境は、GUI のオプション依存を含めて作ります。
GUI のテストは、`--extra gui` がなくても動きます。

```powershell
uv sync --extra gui
```

テストは pytest で実行します。

```powershell
uv run pytest
```

コードの検査と整形の確認には ruff を使います。

```powershell
uv run ruff check
```

```powershell
uv run ruff format --check
```

編集中は `uv run pytest --testmon` を使うと、前回の `--testmon` 以降の変更に関係するテストだけを実行します（[pytest-testmon](https://testmon.org/)。初回はすべて実行します）。
追跡するのは Python のコードだけです。
コミットの前と、メッセージファイル（`src/recslot/locales/*.toml`）やサブプロセスで動く end-to-end テストだけが通るコードを変えたあとは、`uv run pytest` ですべて実行してください。

コミットの前には [pre-commit](https://pre-commit.com/) が ruff と markdownlint を実行します。
クローンしたら、最初に 1 回だけフックを入れます。

```powershell
uv run pre-commit install
```

すべてのファイルを手で確かめるときは、次のコマンドを実行します。

```powershell
uv run pre-commit run --all-files
```

`scripts\check.ps1` を実行すると、テスト、ruff、pre-commit のフックをまとめて実行します。

## Windows のインストーラー

`packaging/windows/build.py` は、公式の埋め込み用 Python、ロックした依存パッケージ、recslot、Flet のクライアントを1つのフォルダに集め、[Inno Setup](https://jrsoftware.org/isinfo.php) 6 でインストーラーにします。
Inno Setup がない環境では、フォルダを作るところまで実行できます。

```powershell
uv run python packaging/windows/build.py --app-only
```

そのフォルダのアプリは、次のコマンドで起動します。

```powershell
build\installer\app\python\pythonw.exe build\installer\app\recslot-gui.pyw
```

`uv.lock` の Flet を更新したら、`build.py` の `FLET_VERSION` と `FLET_SHA256` も更新してください。
版が違うと、ビルドは止まります。
Python は、`PYTHON_VERSION` と `PYTHON_SHA256` を手で書き換えて更新します。

## リリース

リリースは、GitHub Actions の semantic-release のワークフローで行います。
前回のタグからのコミットの gitmoji で次の版を決め、版の書き換え、`CHANGELOG.md`、タグ、GitHub のリリースまでを作ります。
✨ があれば小さい版（0.x.0）、🐛 や 🔒 などの修正があれば修正の版（0.0.x）が上がります。

まず、試し実行で次の版とリリースノートを確かめます。
結果は、ワークフローのログに出ます。

```powershell
gh workflow run semantic-release.yml -f dry_run=true
```

問題がなければ、本番を実行します。

```powershell
gh workflow run semantic-release.yml
```

リリースを作ったあと、同じ実行の中で Windows のインストーラーを作ってテストし、SHA-256 と一緒に GitHub のリリースに添付します。
この部分だけが失敗した場合は、タグを指定してもう一度実行します。

```powershell
gh workflow run installer.yml -f tag=v0.1.1
```

PyPI への公開は手元で行います。
ワークフローが作ったコミットを取り込んでから、公開のスクリプトを実行します。

```powershell
git pull --ff-only
```

```powershell
uv run python scripts/publish_to_pypi.py
```

最後に、公開したファイルを GitHub のリリースにも添付します（`0.1.1` は公開した版に置き換えてください）。

```powershell
gh release upload v0.1.1 dist/recslot-0.1.1-py3-none-any.whl dist/recslot-0.1.1.tar.gz
```
