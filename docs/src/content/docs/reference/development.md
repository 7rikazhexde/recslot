---
title: Development
---

The version and the packages of this project are managed with [uv](https://docs.astral.sh/uv/).

## Set up

Download the source code.

```sh
git clone https://github.com/7rikazhexde/recslot.git
```

Move to its folder.

```sh
cd recslot
```

Create the development environment, with the packages for the GUI.

```sh
uv sync --extra gui
```

Run the checks automatically before every commit and on every commit message.

```sh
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
| Run all checks (on Windows) | `scripts\check.ps1` |
| Run all checks (on macOS and Linux) | `uv run prek run --all-files` and `uv run pytest` |
| Build the installer (on Windows) | `uv run python packaging/windows/build.py` |
| Show this site (in `docs/`) | `npm ci`, then `npm run dev` |

- `--testmon` follows Python code only. Run all tests before a commit.
- Building the installer needs [Inno Setup](https://jrsoftware.org/isinfo.php) 6. `--app-only` stops before it.
- After updating Flet in `uv.lock`, update `FLET_VERSION` and `FLET_SHA256` in `build.py` too.

## Tests

Each test file opens with a docstring that says what it tests. Each test has a docstring in this form:

```python
def test_stop_request_while_waiting(self, harness: Harness) -> None:
    """Checks: a stop request 20 seconds before the start.
    Expected: cancelled, with no key sent.
    Notes: anything else worth knowing (optional).
    """
```

- **Checks**: the case, the input or the state that the test sets up
- **Expected**: what the test asserts
- **Notes**: optional; an issue number, a reason, or a limit of the test

A commit hook and CI run `scripts/check_test_docstrings.py`, which stops a file or a test without
them.

## Tests on macOS in CI

:::note[A temporary measure, as GitHub is short of Macs]
GitHub Actions has been short of Macs with Apple silicon since November 2026. Tests were
cancelled while they waited for one, and CI failed again and again. They run on an Intel Mac
instead, which is easier to get. This does not mean that recslot supports Intel Macs.
:::

- CI runs the macOS tests on an Intel Mac (`macos-26-intel`). They use a fake recorder, so no real
  recording is checked.
- Apple silicon is checked on a real Mac. After a change to the macOS parts, run `uv run pytest`
  and make a short recording on a Mac with Apple silicon before a release.

## Tests on Linux

CI also runs the tests on Ubuntu. They use a fake desktop, so no real recording is checked. After a change to
the Linux parts, make a short recording of a screen and of a window on an Ubuntu desktop, with Wayland and with
X11, before a release.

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

```sh
uv run python scripts/check_secrets.py --reviewed docs/src/assets/screenshots/gui-en.png
```

The record is a hash per file in `.github/reviewed-media.json`. A pull request description does not
go through the hooks, so check it before creating the pull request:

```sh
uv run python scripts/check_secrets.py --message PR_BODY.md
```

## Release

1. Check the next version and the notes with a dry run.

   ```sh
   gh workflow run semantic-release.yml -f dry_run=true
   ```

2. Release. The version comes from the gitmoji of the commits, and the installer and the Python
   packages are attached before the release is published.

   ```sh
   gh workflow run semantic-release.yml
   ```

3. Approve the upload to PyPI. The "Publish to PyPI" run starts by itself after the release is
   published and waits: open it on the [Actions page](https://github.com/7rikazhexde/recslot/actions/workflows/pypi.yml),
   select **Review deployments**, then approve `pypi`.

4. Pull the release commit.

   ```sh
   git pull --ff-only
   ```

If a build failed, the release is still a draft. Build and attach the files again, and publish the release.
The upload to PyPI then starts as above.

```sh
gh workflow run installer.yml -f tag=vX.Y.Z
```

If only the upload to PyPI failed, run it again.

```sh
gh workflow run pypi.yml -f tag=vX.Y.Z
```

No PyPI token is needed: PyPI accepts the upload from this workflow
([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)).

The files of a published release cannot be replaced. Release a new version instead.
