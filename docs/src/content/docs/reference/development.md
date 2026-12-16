---
title: Development
---

```powershell
uv sync --extra gui   # the GUI tests also run without it
uv run pytest
uv run ruff check
uv run ruff format --check
```

While editing, `uv run pytest --testmon` runs only the tests affected by the changes since the
last `--testmon` run ([pytest-testmon](https://testmon.org/); the first run runs everything).
It follows Python code only: run the whole `uv run pytest` before committing, and after changing
the message catalogs (`src/recslot/locales/*.toml`) or code that only the end-to-end tests run in
a subprocess.

[pre-commit](https://pre-commit.com/) runs ruff and markdownlint before each commit:

```powershell
uv run pre-commit install           # once per clone
uv run pre-commit run --all-files   # check everything by hand
```

`scripts\check.ps1` runs all of the above (tests, ruff and the pre-commit hooks) in one go.
