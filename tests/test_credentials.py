"""The webhook URL and the bot token in the Credential Manager of Windows. The secrets here are
made up, and Windows is a stand-in except in the one test that says so.
"""

import ctypes
import os
import sys
import uuid
from typing import Any

import pytest

from recslot import credentials
from recslot.config import ConfigError
from recslot.notify import ENV_WEBHOOK_URL
from recslot.settings import UserEnvironment
from tests.test_settings import REAL_FORGET, REAL_LEFT_OVER, REAL_READ, REAL_WRITE

SECRET = "https://discord.com/api/webhooks/1234/abcd"

# Taken before the fixtures replace it.
REAL_ADVAPI32 = credentials._advapi32


class FakeAdvapi32:
    """Keeps credentials like Windows; ``error`` is what every call fails with, if not 0."""

    def __init__(self) -> None:
        self.items: dict[str, tuple[bytes, int]] = {}
        self.error = self.last = 0
        self.freed = 0
        self._given: list[Any] = []

    def CredWriteW(self, reference: Any, flags: int) -> bool:
        self.last = self.error
        if self.error:
            return False
        item = reference._obj
        blob = ctypes.string_at(item.CredentialBlob, item.CredentialBlobSize)
        self.items[item.TargetName] = (blob, item.Persist)
        return True

    def CredReadW(self, target: str, kind: int, flags: int, reference: Any) -> bool:
        self.last = self.error or (0 if target in self.items else 1168)
        if self.last:
            return False
        blob = self.items[target][0]
        kept = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        item = credentials._Credential(
            CredentialBlobSize=len(blob),
            CredentialBlob=ctypes.cast(kept, ctypes.POINTER(ctypes.c_ubyte)),
        )
        self._given += [kept, item]
        reference._obj.contents = item
        return True

    def CredDeleteW(self, target: str, kind: int, flags: int) -> bool:
        self.last = self.error or (0 if target in self.items else 1168)
        if self.last:
            return False
        del self.items[target]
        return True

    def CredFree(self, pointer: Any) -> None:
        self.freed += 1


@pytest.fixture
def windows(monkeypatch: pytest.MonkeyPatch) -> FakeAdvapi32:
    fake = FakeAdvapi32()
    monkeypatch.setattr("recslot.credentials._advapi32", lambda: fake)
    monkeypatch.setattr("recslot.credentials._last_error", lambda: fake.last)
    return fake


def test_save_read_and_remove(windows: FakeAdvapi32) -> None:
    """Checks: a secret is saved, replaced, read and removed twice.
    Expected: it is read as it was, stays on this computer only (persistence 2), and removing a
        missing one is no error; what Windows gave is freed.
    """
    assert credentials.read("A") is None
    credentials.write("A", "old")
    credentials.write("A", SECRET)
    assert credentials.read("A") == SECRET
    assert windows.items == {"recslot:A": (SECRET.encode(), 2)}
    credentials.write("A", None)
    credentials.write("A", None)
    assert credentials.read("A") is None
    assert windows.freed == 3  # every read that found one: two after saving, one here


def test_errors_do_not_show_the_secret(windows: FakeAdvapi32) -> None:
    """Checks: Windows refuses to save and to remove.
    Expected: a ConfigError with the code, without the secret; reading finds nothing.
    """
    windows.error = 1312
    for value in (SECRET, None):
        with pytest.raises(ConfigError, match="1312") as info:
            credentials.write("A", value)
        assert "webhooks" not in str(info.value)
    assert credentials.read("A") is None


def test_windows_prefers_a_value_left_in_the_variables(
    windows: FakeAdvapi32, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: UserEnvironment on Windows with a value still in the user's environment variables,
        when saving fails and when it works.
    Expected: the value is used and stays until a new one is saved; then it is removed there.
    """
    left = {ENV_WEBHOOK_URL: "old"}
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(UserEnvironment, "left_over", lambda self, name: left.get(name))
    monkeypatch.setattr(UserEnvironment, "forget_left_over", lambda self, name: left.pop(name))
    store = UserEnvironment()
    assert REAL_READ(store, ENV_WEBHOOK_URL) == "old"
    windows.error = 1312
    with pytest.raises(ConfigError):
        REAL_WRITE(store, ENV_WEBHOOK_URL, SECRET)
    assert left
    windows.error = 0
    REAL_WRITE(store, ENV_WEBHOOK_URL, SECRET)
    assert not left and REAL_READ(store, ENV_WEBHOOK_URL) == SECRET


@pytest.mark.skipif(
    sys.platform != "win32" or not os.environ.get("CI"),
    reason="changes the real Credential Manager and registry: only on a throwaway Windows",
)
def test_with_the_real_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a made-up secret under a made-up name, in the real registry and then saved in the
        real Credential Manager, replaced and removed.
    Expected: each step is read back, and nothing is left in either place.
    """
    import winreg

    monkeypatch.setattr("recslot.credentials._advapi32", REAL_ADVAPI32)
    name, store = f"RECSLOT_TEST_{uuid.uuid4().hex}", UserEnvironment()
    monkeypatch.setattr(UserEnvironment, "left_over", REAL_LEFT_OVER)
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, "old")
        assert REAL_READ(store, name) == "old" and credentials.read(name) is None
        for value in (SECRET, "ü" + SECRET):
            REAL_WRITE(store, name, value)
            assert REAL_LEFT_OVER(store, name) is None
            assert REAL_READ(store, name) == value
    finally:
        REAL_WRITE(store, name, None)
        REAL_FORGET(store, name)
    assert REAL_READ(store, name) is None
