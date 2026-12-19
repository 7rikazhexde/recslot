---
title: Development
---

The version and the packages of this project are managed with [uv](https://docs.astral.sh/uv/).

## Set up

Download the source code.

```powershell
git clone https://github.com/7rikazhexde/recslot.git
```

Move to its folder.

```powershell
cd recslot
```

Create the development environment, with the packages for the GUI.

```powershell
uv sync --extra gui
```

Run the checks automatically before every commit.

```powershell
uv run pre-commit install
```

## Commands

| | Command |
| --- | --- |
| Open the GUI | `uv run --extra gui recslot gui` |
| Run the CLI | `uv run recslot --help` |
| Test | `uv run pytest` |
| Test only what changed | `uv run pytest --testmon` |
| Lint | `uv run ruff check` |
| Format | `uv run ruff format` |
| Run all checks | `scripts\check.ps1` |
| Build the installer | `uv run python packaging/windows/build.py` |
| Show this site (in `docs/`) | `npm ci`, then `npm run dev` |

- `--testmon` follows Python code only. Run all tests before a commit.
- Building the installer needs [Inno Setup](https://jrsoftware.org/isinfo.php) 6. `--app-only` stops before it.
- After updating Flet in `uv.lock`, update `FLET_VERSION` and `FLET_SHA256` in `build.py` too.

## Release

1. Check the next version and the notes with a dry run.

   ```powershell
   gh workflow run semantic-release.yml -f dry_run=true
   ```

2. Release. The version comes from the gitmoji of the commits, and the installer is attached.

   ```powershell
   gh workflow run semantic-release.yml
   ```

3. Pull the release commit.

   ```powershell
   git pull --ff-only
   ```

4. Publish to PyPI.

   ```powershell
   uv run python scripts/publish_to_pypi.py
   ```

5. Attach the published files to the release.

   ```powershell
   gh release upload vX.Y.Z dist/recslot-X.Y.Z-py3-none-any.whl dist/recslot-X.Y.Z.tar.gz
   ```

If only the installer failed, build and attach it again.

```powershell
gh workflow run installer.yml -f tag=vX.Y.Z
```
