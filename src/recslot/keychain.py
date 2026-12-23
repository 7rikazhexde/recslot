"""Secrets in the login keychain of macOS, through its own ``security`` command.

Python could ask the keychain itself, but it is not signed by anyone: macOS would ask for
permission again after every update of Python. An item made by ``security`` can be read by
``security`` without a question, so also by other programs of the same user that call it.
"""

import subprocess

from recslot.config import ConfigError
from recslot.i18n import t

SERVICE = "recslot"
# Longer than a command takes: macOS may ask for the password of a locked keychain.
TIMEOUT = 60.0
_NOT_FOUND = 44


def _security(*args: str, commands: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/usr/bin/security", *args],
        input=commands,
        stdin=subprocess.DEVNULL if commands is None else None,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )


def read(name: str) -> str | None:
    """The secret saved as ``name``; None if there is none, or macOS does not give it.

    Plain characters only, as URLs and tokens have: ``security`` shows others in hexadecimal.
    """
    try:
        found = _security("find-generic-password", "-s", SERVICE, "-a", name, "-w")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (found.stdout.strip() or None) if found.returncode == 0 else None


def write(name: str, value: str | None) -> None:
    """Save a secret, or remove it (None). Raises ConfigError, which never shows the secret."""
    try:
        if value is None:
            code = _security("delete-generic-password", "-s", SERVICE, "-a", name).returncode
            if code not in (0, _NOT_FOUND):
                raise ConfigError(t("error.keychain.remove", name=name, code=code))
            return
        # Through the input, as every program can read the command line of another. In
        # hexadecimal, so that nothing in the secret is taken for a part of the command.
        secret = value.encode().hex()
        command = f"add-generic-password -U -s {SERVICE} -a {name} -X {secret}\n"
        code = _security("-i", commands=command).returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        # Not the text of the error: it could hold the command.
        raise ConfigError(t("error.keychain.no_answer", error=type(exc).__name__)) from None
    if code != 0 or read(name) != value:
        raise ConfigError(t("error.keychain.save", name=name, code=code))
