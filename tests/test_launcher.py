"""Tests for the small files that a link opens to show a video in its folder: what is in them, when
there are none, and which of them stay.
"""

import os
import plistlib
import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest

from recslot import launcher, reveal
from recslot.launcher import launcher_for
from tests.conftest import PATIENCE


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "録画 it's" / "a & $HOME.mp4"
    path.parent.mkdir()
    path.touch()
    return path


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_shortcut(tmp_path: Path, video: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: the shortcut for a video with special characters, opened as a terminal does, with a
    script that writes down what it got instead of reveal.py; and the shortcut asked for twice.
    Expected: the script gets the path of the video; the same file both times.
    Notes: Windows only.
    """
    script, got = tmp_path / "script.py", tmp_path / "got.txt"
    script.write_text(
        "import os, sys\n"
        "place = os.path.dirname(__file__)\n"
        "with open(os.path.join(place, 'new.txt'), 'w', encoding='utf-8') as file:\n"
        "    file.write(sys.argv[1])\n"
        "os.replace(os.path.join(place, 'new.txt'), os.path.join(place, 'got.txt'))\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(reveal, "__file__", str(script))
    made = launcher_for(video, tmp_path / "links")
    assert made is not None and made.suffix == ".lnk"
    assert launcher_for(video, tmp_path / "links") == made
    if sys.platform == "win32":
        os.startfile(made)
    deadline = time.monotonic() + PATIENCE
    while not got.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert got.read_text(encoding="utf-8") == str(video)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_app(tmp_path: Path, video: Path) -> None:
    """Checks: the app for a video with special characters, twice.
    Expected: it is signed and names the video for the Finder; the same app both times.
    Notes: macOS only.
    """
    made = launcher_for(video, tmp_path / "links")
    assert made is not None and made.suffix == ".app"
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(made)], check=True)
    info = plistlib.loads((made / "Contents" / "Info.plist").read_bytes())
    program = made / "Contents" / "MacOS" / info["CFBundleExecutable"]
    assert os.access(program, os.X_OK)
    assert f"/usr/bin/open -R {shlex.quote(str(video))};" in program.read_text(encoding="utf-8")
    subprocess.run(["/bin/sh", "-n", str(program)], check=True)
    assert launcher_for(video, tmp_path / "links") == made
    assert os.listdir(tmp_path / "links") == [made.name]


def test_no_launcher(tmp_path: Path, video: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a place that is a file, a path that is too long, the Python of the Microsoft Store,
    and Linux.
    Expected: none, and no error.
    """
    (tmp_path / "file").touch()
    assert launcher_for(video, tmp_path / "file") is None
    python = tmp_path / "python"
    python.mkdir()
    (python / "pythonw.exe").touch()
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "base_prefix", str(python))
    monkeypatch.setattr(launcher, "_save_shortcut", lambda path, *_: path.touch())
    links = tmp_path / "links"
    assert launcher_for(video, links) is not None
    assert launcher_for(tmp_path / ("a" * 1000), links) is None
    store = tmp_path / "WindowsApps" / "python"
    store.mkdir(parents=True)
    (store / "pythonw.exe").touch()
    monkeypatch.setattr(sys, "base_prefix", str(store))
    assert launcher_for(video, links) is None
    monkeypatch.setattr(sys, "platform", "linux")
    assert launcher_for(video, links) is None


def test_the_newest_stay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: four launchers of both kinds and another file, when two may stay.
    Expected: the two newest and the other file.
    """
    monkeypatch.setattr(launcher, "KEEP", 2)
    for age, name in enumerate(("new.lnk", "newer.app", "old.app", "older.lnk", "other.txt")):
        path = tmp_path / name
        path.mkdir() if path.suffix == ".app" else path.touch()
        os.utime(path, (1_000_000 - age, 1_000_000 - age))
    launcher._remove_old(tmp_path)
    assert sorted(os.listdir(tmp_path)) == ["new.lnk", "newer.app", "other.txt"]


@pytest.mark.skipif(sys.platform == "win32", reason="it would open Explorer")
def test_explorer_is_on_windows_only(tmp_path: Path) -> None:
    """Checks: selecting in Explorer elsewhere than on Windows.
    Expected: it says that it did nothing.
    """
    assert not reveal.select_in_explorer(str(tmp_path))
