"""The check that keeps secrets and personal data out of commits. All values are made up here."""

import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "check_secrets", Path(__file__).parent.parent / "scripts" / "check_secrets.py"
)
assert _spec and _spec.loader
check_secrets = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_secrets)

# Put together at run time, so that this file passes the check itself.
TOKEN = "M" + "a1" * 12 + "." + "Gx" * 3 + "." + "b2" * 19
WEBHOOK = "https://discord.com/api/" + "webhooks/" + "1029384756" * 2 + "/" + "c3" * 34
USER_ID = "40718" + "2956301847"[::-1] + "26"


def kinds(text: str, words: tuple[bytes, ...] = ()) -> list[str]:
    return [kind for _, kind in check_secrets.scan(text.encode(), words)]


@pytest.mark.parametrize(
    "text",
    [
        TOKEN,
        f'token = "{TOKEN}"',
        WEBHOOK,
        f'user_id = "{USER_ID}"',
        f"<@{USER_ID}>",
        "pypi-" + "A" * 60,
        "ghp_" + "a" * 36,
        "C:" + "\\Users\\taro\\Videos",
        "C:" + "\\\\Users\\\\taro\\\\Videos",
        "c:" + "/users/taro/x",
    ],
)
def test_found(text: str) -> None:
    """Checks: a bot token, a webhook URL, a user ID (in a setting and as a mention), PyPI and
        GitHub tokens, and Windows user paths written three ways.
    Expected: each text is reported.
    Notes: the secrets are put together at run time, so this file passes the check itself.
    """
    assert kinds(text)


@pytest.mark.parametrize(
    "text",
    [
        "123456789012345678",
        "999999999999999999",
        "C:\\Users\\<name>\\Videos",
        "%USERPROFILE%\\Videos",
        "https://discord.com/api/webhooks/****/****",
        "RECSLOT_DISCORD_BOT_TOKEN",
        "sha256:" + "0123456789abcdef" * 4,
    ],
)
def test_allowed(text: str) -> None:
    """Checks: 18-digit numbers that are not IDs, a placeholder user name, %USERPROFILE%, a masked
        webhook, the token's variable name, and a hash.
    Expected: nothing is reported.
    """
    assert kinds(text) == []


def test_found_inside_a_picture() -> None:
    """Checks: a PNG whose bytes hold a token and a user path.
    Expected: both are found.
    """
    data = b"\x89PNG\0" + TOKEN.encode() + b"\0" + b"C:" + b"\\Users\\taro\\x"
    assert len(list(check_secrets.scan(data))) == 2


def test_words_known_only_here() -> None:
    """Checks: a word from .git/info/private-words in other letter case.
    Expected: it is reported.
    """
    assert kinds("a Private-Folder here", (b"private-folder",))


def test_the_value_is_never_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: main on a file and on a commit message that hold a token, a webhook and a user ID,
        with a private word in the file name.
    Expected: exit code 1, and the output names the line and the kind but holds none of the values.
    Notes: CI logs are public.
    """
    monkeypatch.setattr(check_secrets, "ROOT", tmp_path)
    monkeypatch.setattr(check_secrets, "REVIEWED", tmp_path / "reviewed.json")
    monkeypatch.setattr(check_secrets, "private_words", lambda: [b"hidden-name"])
    file = tmp_path / "hidden-name.txt"
    file.write_text(f"{TOKEN}\n{WEBHOOK}\n{USER_ID}\n", encoding="utf-8")
    assert check_secrets.main([str(file)]) == 1
    assert check_secrets.main(["--message", str(file)]) == 1
    shown = capsys.readouterr()
    for secret in (TOKEN, WEBHOOK, USER_ID):
        assert secret not in shown.out + shown.err
    assert "commit message:1: Discord bot token" in shown.err


@pytest.mark.parametrize(
    ("name", "private"),
    [
        ("config.toml", True),
        ("docs/config.toml.bak", True),
        ("run.log", True),
        (".env", True),
        ("WORKLOG.md", True),
        ("pyproject.toml", False),
        ("docs/src/content/docs/gui/log.md", False),
    ],
)
def test_private_files(name: str, private: bool) -> None:
    """Checks: file names: config.toml, its backup, a log, .env, WORKLOG.md, pyproject.toml and a
        docs page about the log.
    Expected: only recslot's and this PC's own files are private.
    """
    assert bool(check_secrets.PRIVATE_FILES.search(name)) is private


def test_a_picture_must_be_looked_at(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a picture before and after --reviewed, and after it is taken again.
    Expected: refused, then passed with its hash recorded, then refused again once its bytes change.
    """
    monkeypatch.setattr(check_secrets, "ROOT", tmp_path)
    monkeypatch.setattr(check_secrets, "REVIEWED", tmp_path / "reviewed.json")
    monkeypatch.setattr(check_secrets, "private_words", list)
    picture = tmp_path / "shot.png"
    picture.write_bytes(b"\x89PNG one")
    assert check_secrets.main([str(picture)]) == 1
    assert check_secrets.main(["--reviewed", str(picture)]) == 0
    assert list(json.loads((tmp_path / "reviewed.json").read_text())) == ["shot.png"]
    assert check_secrets.main([str(picture)]) == 0
    picture.write_bytes(b"\x89PNG two")  # taken again
    assert check_secrets.main([str(picture)]) == 1
