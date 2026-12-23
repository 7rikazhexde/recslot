"""The webhook URL and the bot token in the keychain of a Mac. The secrets here are made up, and
the ``security`` command is a stand-in.
"""

import shlex
import subprocess
import sys

import pytest

from recslot import keychain
from recslot.cli import describe_notifications
from recslot.config import Config, ConfigError
from recslot.notify import ENV_WEBHOOK_URL
from recslot.settings import UserEnvironment, with_saved
from tests.test_settings import REAL_READ, REAL_WRITE

SECRET = 'https://discord.com/api/webhooks/1234/a"b c'


class FakeSecurity:
    """Keeps items like the keychain; ``lines`` are the command lines others could read."""

    def __init__(self) -> None:
        self.items: dict[str, str] = {}
        self.lines: list[str] = []
        self.code = 0

    def __call__(self, *args: str, commands: str | None = None) -> subprocess.CompletedProcess[str]:
        self.lines.append(" ".join(args))
        words = shlex.split(commands) if commands else list(args)
        name = words[words.index("-a") + 1]
        assert words[words.index("-s") + 1] == "recslot"
        code, out = self.code, ""
        if not code and words[0] == "add-generic-password":
            self.items[name] = bytes.fromhex(words[words.index("-X") + 1]).decode()
        elif not code and name not in self.items:
            code = 44
        elif not code and words[0] == "delete-generic-password":
            del self.items[name]
        elif not code:
            out = self.items[name] + "\n"
        return subprocess.CompletedProcess(args, code, out, "")


@pytest.fixture
def security(monkeypatch: pytest.MonkeyPatch) -> FakeSecurity:
    fake = FakeSecurity()
    monkeypatch.setattr("recslot.keychain._security", fake)
    return fake


def test_save_read_and_remove(security: FakeSecurity) -> None:
    """Checks: a secret with a quote and a space is saved, replaced, read and removed twice.
    Expected: it is read as it was; removing a missing one is no error; no command line has it.
    """
    assert keychain.read("A") is None
    keychain.write("A", "old")
    keychain.write("A", SECRET)
    assert keychain.read("A") == SECRET
    keychain.write("A", None)
    keychain.write("A", None)
    assert keychain.read("A") is None
    assert not any(SECRET in line or SECRET.encode().hex() in line for line in security.lines)


def test_errors_do_not_show_the_secret(
    security: FakeSecurity, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: security refuses to save and to remove, and then does not answer.
    Expected: a ConfigError without the secret; reading finds nothing.
    """
    security.code = 51
    for value in (SECRET, None):
        with pytest.raises(ConfigError, match="51") as info:
            keychain.write("A", value)
        assert "webhooks" not in str(info.value)

    def hang(*args: str, commands: str | None = None) -> None:
        raise subprocess.TimeoutExpired([commands or ""], 1)

    monkeypatch.setattr("recslot.keychain._security", hang)
    with pytest.raises(ConfigError) as info:
        keychain.write("A", SECRET)
    assert SECRET.encode().hex() not in str(info.value)
    assert keychain.read("A") is None


def test_a_mac_saves_in_the_keychain(
    security: FakeSecurity, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: UserEnvironment on a Mac.
    Expected: it writes to the keychain and reads from it.
    """
    monkeypatch.setattr(sys, "platform", "darwin")
    REAL_WRITE(UserEnvironment(), ENV_WEBHOOK_URL, SECRET)
    assert security.items == {ENV_WEBHOOK_URL: SECRET}
    assert REAL_READ(UserEnvironment(), ENV_WEBHOOK_URL) == SECRET


def test_the_environment_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a saved URL with the variable missing, set, and empty.
    Expected: the saved one only when the variable is missing.
    """
    UserEnvironment().write(ENV_WEBHOOK_URL, "saved")
    monkeypatch.delenv(ENV_WEBHOOK_URL, raising=False)
    assert with_saved([ENV_WEBHOOK_URL])[ENV_WEBHOOK_URL] == "saved"
    for value in ("mine", ""):
        monkeypatch.setenv(ENV_WEBHOOK_URL, value)
        assert with_saved([ENV_WEBHOOK_URL])[ENV_WEBHOOK_URL] == value


def test_commands_use_the_keychain_on_a_mac_only(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    """Checks: the notifications that recslot status shows, with a URL saved but no variable.
    Expected: off on Windows, where a new terminal has the variable; on, and masked, on a Mac.
    """
    monkeypatch.delenv(ENV_WEBHOOK_URL, raising=False)
    UserEnvironment().write(ENV_WEBHOOK_URL, "https://discord.com/api/webhooks/1234/abcd")
    assert "[notify.discord]" in describe_notifications(Config())
    request.getfixturevalue("mac")
    shown = describe_notifications(Config())
    assert "****" in shown and "abcd" not in shown
