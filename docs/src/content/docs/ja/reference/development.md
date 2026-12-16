---
title: 開発
---

```powershell
uv sync --extra gui   # GUI のテストはこれがなくても動く
uv run pytest
uv run ruff check
uv run ruff format --check
```

編集中は `uv run pytest --testmon` を使うと、前回の `--testmon` 以降の変更に関係するテストだけを実行します（[pytest-testmon](https://testmon.org/)。初回はすべて実行します）。
追跡するのは Python のコードだけです。
コミットの前と、メッセージファイル（`src/recslot/locales/*.toml`）やサブプロセスで動く end-to-end テストだけが通るコードを変えたあとは、`uv run pytest` ですべて実行してください。

コミットの前には [pre-commit](https://pre-commit.com/) が ruff と markdownlint を実行します。

```powershell
uv run pre-commit install           # クローンごとに 1 回
uv run pre-commit run --all-files   # 手動ですべてを確認する
```

`scripts\check.ps1` を実行すると、テスト、ruff、pre-commit のフックをまとめて実行します。
