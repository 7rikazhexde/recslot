"""Tests for the links in the output of the command line: where they lead, and
when there are none.
"""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from recslot import links
from recslot.links import folder_uri, numbered_uri, with_link
from recslot.log import EventLogger
from tests.conftest import FakeClock


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> Terminal:
    for name in (
        "SSH_CONNECTION",
        "TERMINAL_EMULATOR",
        "TERM_PROGRAM",
        "WSL_DISTRO_NAME",
        "WT_SESSION",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(links, "positions_work", lambda stream: stream.isatty())
    monkeypatch.setattr(links, "launcher_for", lambda path: None)
    return Terminal()


def test_link_leads_to_the_folder(tmp_path: Path) -> None:
    """Checks: a video, a folder, and a video in a folder with a space, Japanese and an escape.
    Expected: the folder each time, never the video; only printable ASCII in the address.
    """
    video = tmp_path / "a.mp4"
    video.touch()
    assert folder_uri(video, {}) == folder_uri(tmp_path, {}) == tmp_path.as_uri()
    uri = folder_uri(tmp_path / "録画 \x1b]8" / "a.mp4", {})
    assert uri is not None and uri.endswith("/%E9%8C%B2%E7%94%BB%20%1B%5D8")


def test_no_link_that_cannot_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a connection over SSH, an address that is too long, and an app on a Mac.
    Expected: no link.
    """
    assert folder_uri(tmp_path, {"SSH_CONNECTION": "a 1 b 22"}) is None
    assert folder_uri(tmp_path / ("a" * 2100) / "a.mp4", {}) is None
    monkeypatch.setattr(sys, "platform", "darwin")
    assert folder_uri(tmp_path / "x.app" / "a.mp4", {}) is None


@pytest.mark.skipif(sys.platform != "win32", reason="network paths of Windows")
def test_no_link_to_a_network_folder() -> None:
    """Checks: a video in a shared folder of another computer.
    Expected: no link.
    Notes: Windows only.
    """
    assert folder_uri(Path("//server/share/a.mp4"), {}) is None


@pytest.mark.skipif(sys.platform == "win32", reason="Linux paths")
def test_wsl(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a Linux path in WSL, in Windows Terminal and in another terminal.
    Expected: the address Windows knows it by; the usual one.
    Notes: skipped on Windows.
    """
    monkeypatch.setattr(sys, "platform", "linux")
    video, wsl = Path("/no such/a.mp4"), {"WSL_DISTRO_NAME": "Ubuntu-26.04"}
    assert (
        folder_uri(video, {**wsl, "WT_SESSION": "1"})
        == "file://wsl.localhost/Ubuntu-26.04/no%20such"
    )
    assert folder_uri(video, wsl) == "file:///no%20such"


def test_only_in_a_terminal(terminal: Terminal, tmp_path: Path) -> None:
    """Checks: the same text for a terminal and for a file, and a text without the path.
    Expected: the last place of the path is the link; the other two are unchanged.
    """
    video = tmp_path / "a.mp4"
    text = f"{video} -> {video} (1 MB)"
    link = f"\x1b]8;;{tmp_path.as_uri()}\x1b\\\x1b[4m{video}\x1b[24m\x1b]8;;\x1b\\"
    assert with_link(text, video, terminal) == f"{video} -> {link} (1 MB)"
    assert with_link(text, video, io.StringIO()) == text
    assert with_link("text", video, terminal) == "text"


def test_terminal_of_macos(
    terminal: Terminal, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: a saved video in Terminal of macOS, over SSH, and with a folder without a number.
    Expected: the address of its folder underlined on the next line; else the text.
    """
    asked: list[Path] = []
    numbers = iter(["file:///.file/id=1.2/", None])

    def number(folder: Path) -> str | None:
        asked.append(folder)
        return next(numbers)

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(links, "numbered_uri", number)
    monkeypatch.setenv("TERM_PROGRAM", "Apple_Terminal")
    video = tmp_path / "a.mp4"
    text = f"SAVED {video} (1 MB)"
    assert with_link(text, video, terminal) == f"{text}\n  \x1b[4mfile:///.file/id=1.2/\x1b[24m"
    assert with_link(text, video, terminal) == text
    monkeypatch.setenv("SSH_CONNECTION", "a 1 b 22")
    assert with_link(text, video, terminal) == text
    assert asked == [tmp_path, tmp_path]


def test_a_click_selects(
    terminal: Terminal, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: a video and a missing one, on Windows, in another terminal there and on Linux, and
    in Terminal of macOS.
    Expected: the link leads to the launcher for a video that exists; else to the folder.
    """
    launcher, video = tmp_path / "x.lnk", tmp_path / "a.mp4"
    video.touch()
    monkeypatch.setattr(links, "launcher_for", lambda path: launcher)

    def target(path: Path) -> str:
        return with_link(str(path), path, terminal).split(";;", 1)[1].split("\x1b", 1)[0]

    folder = tmp_path.as_uri()
    monkeypatch.setattr(sys, "platform", "win32")
    assert target(video) == launcher.as_uri()
    assert target(tmp_path / "missing.mp4") == folder
    assert target(tmp_path) == folder
    for name in ("TERM_PROGRAM", "TERMINAL_EMULATOR"):
        monkeypatch.setenv(name, "other")
        assert target(video) == folder
        monkeypatch.delenv(name)
    monkeypatch.setattr(sys, "platform", "linux")
    assert target(video) == folder
    monkeypatch.setattr(sys, "platform", "darwin")
    assert target(video) == folder
    monkeypatch.setenv("TERM_PROGRAM", "Apple_Terminal")
    monkeypatch.setattr(links, "numbered_uri", lambda path: f"file:///.file/id={path.name}/")
    assert "id=x.lnk/" in with_link(str(video), video, terminal)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_numbered_uri(tmp_path: Path) -> None:
    """Checks: the address of a folder on a Mac, and of one that does not exist.
    Expected: one that macOS leads back to the folder and that holds no name; none.
    Notes: macOS only.
    """
    from CoreFoundation import (  # pyright: ignore[reportMissingImports]
        CFURLCopyFileSystemPath,
        CFURLCreateFilePathURL,
        CFURLCreateWithString,
    )

    folder = tmp_path / "secret name"
    folder.mkdir()
    uri = numbered_uri(folder)
    assert uri is not None and "secret" not in uri
    url, _ = CFURLCreateFilePathURL(None, CFURLCreateWithString(None, uri, None), None)
    assert Path(str(CFURLCopyFileSystemPath(url, 0))).samefile(folder)
    assert numbered_uri(tmp_path / "missing") is None


def test_log(terminal: Terminal, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: an event with a path in the home folder, in a terminal and in the log file.
    Expected: the text of the link hides the home folder; the file has no control sequence.
    """
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    log_file, video = tmp_path / "recslot.log", tmp_path / "a.mp4"
    EventLogger(FakeClock(), terminal, log_file).event("SAVED", f"{video} (1 MB)", video)
    shown = f"%USERPROFILE%{os.sep}a.mp4"
    assert (
        f"SAVED \x1b]8;;{tmp_path.as_uri()}\x1b\\\x1b[4m{shown}\x1b[24m\x1b]8;;\x1b\\ (1 MB)"
        in (terminal.getvalue())
    )
    assert log_file.read_text(encoding="utf-8").endswith(f"SAVED {shown} (1 MB)\n")


@pytest.mark.skipif(sys.platform == "win32", reason="needs a terminal of Unix")
@pytest.mark.parametrize(("term", "linked"), [("xterm", True), ("dumb", False)])
def test_in_a_terminal(tmp_path: Path, term: str, linked: bool) -> None:
    """Checks: a path written to a real terminal, and to one that knows no control sequences.
    Expected: a link; the text alone.
    Notes: skipped on Windows.
    """
    import pty

    code = (
        "import sys; from pathlib import Path; from recslot.links import with_link;"
        "print(with_link(sys.argv[1], Path(sys.argv[1]), sys.stdout), 'end')"
    )
    ours, theirs = pty.openpty()
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("SSH_CONNECTION", "TERM_PROGRAM", "WT_SESSION")
    }
    try:
        subprocess.run(
            [sys.executable, "-c", code, str(tmp_path)],
            stdout=theirs, env={**env, "TERM": term}, check=True, timeout=60,
        )  # fmt: skip
        seen = b""
        while b"end" not in seen:
            seen += os.read(ours, 4096)
    finally:
        os.close(ours)
        os.close(theirs)
    assert (b"\x1b]8;;file:///" in seen) is linked
