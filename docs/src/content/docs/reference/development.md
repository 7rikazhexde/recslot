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

## Windows installer

`packaging/windows/build.py` puts the official embeddable Python, the locked packages, recslot and
the Flet client into one folder, and packs it with [Inno Setup](https://jrsoftware.org/isinfo.php)
6. Without Inno Setup, you can stop at the folder:

```powershell
uv run python packaging/windows/build.py --app-only
```

Start the app in that folder like this:

```powershell
build\installer\app\python\pythonw.exe build\installer\app\recslot-gui.pyw
```

When Flet is updated in `uv.lock`, update `FLET_VERSION` and `FLET_SHA256` in `build.py` too; the
build stops if they differ. Python is updated by hand with `PYTHON_VERSION` and `PYTHON_SHA256`.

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

After the release, the same run builds the Windows installer, tests it and attaches it to the GitHub
release with its SHA-256. If only that part fails, run it again for the tag:

```powershell
gh workflow run installer.yml -f tag=v0.1.1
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
