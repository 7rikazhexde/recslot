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

Run the checks automatically before every commit and on every commit message.

```powershell
uv run prek install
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

## Checks for secrets and personal data

`scripts/check_secrets.py` reads the files and the message of every commit, and CI reads every
file. A finding names the file, the line and the kind, never the value, as CI logs are public.

- **Stopped**: Discord bot tokens, webhook URLs and numbers that look like user IDs, PyPI and GitHub
  tokens, private keys, and Windows user names in paths
- **Stopped files**: `config.toml`, `config.toml.bak`, `state.json`, `.env`, logs and work notes
- **Words of this PC**: words in `.git/info/private-words`, one per line, are stopped too. That file
  is never committed
- **Pictures and videos**: a check cannot read them, so only those looked at and recorded pass

After adding or retaking a picture or a video, look at all of it, then record it:

```powershell
uv run python scripts/check_secrets.py --reviewed docs/src/assets/screenshots/gui-en.png
```

The record is a hash per file in `.github/reviewed-media.json`. A pull request description does not
go through the hooks, so check it before creating the pull request:

```powershell
uv run python scripts/check_secrets.py --message PR_BODY.md
```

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
