---
title: Development
---

Set up the development environment with the GUI extra; the GUI tests also run without
`--extra gui`:

```powershell
uv sync --extra gui
```

Run the tests with pytest:

```powershell
uv run pytest
```

Check and format the code with ruff:

```powershell
uv run ruff check
```

```powershell
uv run ruff format --check
```

While editing, `uv run pytest --testmon` runs only the tests affected by the changes since the
last `--testmon` run ([pytest-testmon](https://testmon.org/); the first run runs everything).
It follows Python code only: run the whole `uv run pytest` before committing, and after changing
the message catalogs (`src/recslot/locales/*.toml`) or code that only the end-to-end tests run in
a subprocess.

[pre-commit](https://pre-commit.com/) runs ruff and markdownlint before each commit. Install the
hooks once per clone:

```powershell
uv run pre-commit install
```

To check every file by hand:

```powershell
uv run pre-commit run --all-files
```

`scripts\check.ps1` runs all of the above (tests, ruff and the pre-commit hooks) in one go.

## Releases

Releases are made by the semantic-release workflow in GitHub Actions. It picks the next version
from the gitmoji of the commits since the last tag, then updates the version, `CHANGELOG.md`, the
tag and the GitHub release. ✨ raises the minor version (0.x.0); fixes such as 🐛 and 🔒 raise the
patch version (0.0.x).

First do a dry run to see the next version and the release notes in the workflow's log:

```powershell
gh workflow run semantic-release.yml -f dry_run=true
```

If it looks right, run the release:

```powershell
gh workflow run semantic-release.yml
```

Publishing to PyPI is done locally. Pull the commit the workflow made, then run the publish script:

```powershell
git pull --ff-only
```

```powershell
uv run python scripts/publish_to_pypi.py
```

Last, attach the published files to the GitHub release (replace `0.1.1` with the released version):

```powershell
gh release upload v0.1.1 dist/recslot-0.1.1-py3-none-any.whl dist/recslot-0.1.1.tar.gz
```
