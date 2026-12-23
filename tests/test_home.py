"""Showing the home folder as %USERPROFILE% in output."""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from recslot.config import parse_config
from recslot.home import WINDOWS_VARIABLE, expand, hide_home, home_dir
from recslot.log import EventLogger
from recslot.notify import DiscordSettings, Notification, build_payload
from tests.conftest import TEST_HOME, FakeClock

HOME = "C:\\Users\\someone"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("C:\\Users\\someone\\Videos\\a.mp4", "%USERPROFILE%\\Videos\\a.mp4"),
        ("c:\\users\\SOMEONE\\Videos", "%USERPROFILE%\\Videos"),
        ("C:/Users/someone/Videos", "%USERPROFILE%/Videos"),
        ("C:\\Users\\someone/Videos/test1", "%USERPROFILE%/Videos/test1"),
        ("'C:\\\\Users\\\\someone\\\\Videos'", "'%USERPROFILE%\\\\Videos'"),
        ("folder C:\\Users\\someone", "folder %USERPROFILE%"),
        ("C:\\Users\\someone2\\Videos", "C:\\Users\\someone2\\Videos"),
        ("C:\\Users\\someone\\x, C:\\Users\\someone\\y", "%USERPROFILE%\\x, %USERPROFILE%\\y"),
        ("D:\\Videos\\a.mp4", "D:\\Videos\\a.mp4"),
    ],
)
def test_hide_home(text: str, expected: str) -> None:
    """Checks: hide_home with backslashes, other letter case, slashes, mixed slashes, escaped
        backslashes, the home folder alone, a similar user name, two paths, and another drive.
    Expected: the home folder is replaced by %USERPROFILE% each time it appears; other paths are
        kept.
    """
    assert hide_home(text, HOME) == expected


def test_hide_home_reads_the_environment() -> None:
    """Checks: hide_home without a home argument.
    Expected: the home folder from USERPROFILE (set by conftest for every test) is replaced.
    """
    # conftest sets USERPROFILE for every test.
    assert hide_home(f"{TEST_HOME}\\Videos") == f"{WINDOWS_VARIABLE}\\Videos"


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({"USERPROFILE": "C:\\Users\\a\\"}, "C:\\Users\\a"),
        ({"HOME": "/home/a"}, "/home/a"),
        ({"USERPROFILE": "C:\\"}, None),
        ({"HOME": "/"}, None),
        ({}, None),
    ],
)
def test_home_dir(environ: dict[str, str], expected: str | None) -> None:
    """Checks: home_dir with USERPROFILE ending in a backslash, HOME, a drive root, "/", and
        nothing.
    Expected: the folder without its trailing separator; None for a root or no variable.
    Notes: a root is never hidden, as it would replace every path.
    """
    assert home_dir(environ) == expected


@pytest.mark.skipif(os.name != "nt", reason="%VAR% is expanded on Windows only")
def test_config_watch_dir_expands_userprofile() -> None:
    """Checks: a watch_dir in config.toml that starts with %USERPROFILE%.
    Expected: the variable is expanded to the home folder.
    Notes: Windows only.
    """
    config = parse_config({"watch_dir": "%USERPROFILE%\\Videos"})
    assert config.watch_dir == Path(TEST_HOME) / "Videos"


def test_logger_hides_home_in_console_and_file(tmp_path: Path) -> None:
    """Checks: an event whose text holds the home folder, written to the console and the log file.
    Expected: both show %USERPROFILE% and neither holds the home folder.
    """
    out = io.StringIO()
    log_file = tmp_path / "recslot.log"
    EventLogger(FakeClock(), out, log_file).event("WATCH", f"recording folder {TEST_HOME}\\Videos")
    for text in (out.getvalue(), log_file.read_text(encoding="utf-8")):
        assert "WATCH recording folder %USERPROFILE%\\Videos" in text
        assert TEST_HOME not in text


def test_notification_hides_home() -> None:
    """Checks: a Discord notification whose field and detail hold paths in the home folder.
    Expected: the payload holds %USERPROFILE% and not the user name.
    """
    notification = Notification(
        "warn", "t", (("出力", f"{TEST_HOME}\\a.mp4"),), f"{TEST_HOME}\\b.mp4: failed"
    )
    payload = build_payload(DiscordSettings("https://discord.com/api/webhooks/1/x"), notification)
    text = str(payload)
    assert TEST_HOME.split("\\")[-1] not in text
    assert "%USERPROFILE%" in text


@pytest.mark.skipif(os.name == "nt", reason="Windows expands %USERPROFILE% itself")
@pytest.mark.parametrize(
    "typed", ["$HOME/Movies/recslot", "%USERPROFILE%/Movies/recslot", "~/Movies/recslot"]
)
def test_a_shown_folder_is_found_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, typed: str
) -> None:
    """Checks: a folder as the GUI shows it, as Windows would, and with ~; and the same folder in
        config.toml.
    Expected: the folder in the home folder, not one that is called %USERPROFILE%.
    Notes: skipped on Windows.
    """
    monkeypatch.delenv("USERPROFILE")
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    folder = tmp_path / "me" / "Movies" / "recslot"
    assert expand(typed) == str(folder)
    assert parse_config({"recorder": {"folder": typed}}).recorder.save_folder == folder


def test_shown_as_home_on_a_mac() -> None:
    """Checks: recslot imported anew on this system, and a path in the home folder.
    Expected: %USERPROFILE% on Windows, $HOME elsewhere.
    Notes: in a subprocess, as the tests set the variable of Windows.
    """
    code = "from recslot.home import hide_home; print(hide_home('/Users/a/Movies', '/Users/a'))"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30
    )
    variable = "%USERPROFILE%" if sys.platform == "win32" else "$HOME"
    assert result.stdout.strip() == f"{variable}/Movies"
