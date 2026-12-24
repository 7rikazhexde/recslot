"""Choosing the window to record by words or by its number in a list, on Windows and on a Mac. The
windows are made up, and nothing is recorded.
"""

import io
import os
import sys
from argparse import Namespace
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from recslot import cli
from recslot.captureerror import CaptureError
from recslot.cli import UsageError, build_parser, choose_window, cmd_run, resolve_recorder
from recslot.config import Config
from recslot.ffrecord import CaptureOptions
from recslot.i18n import current_language, set_language
from recslot.screens import Window, WindowTarget
from recslot.windowchoice import matching, renew, table
from tests.test_sckrecord import FakeScreen, make

VIDEO = Window(1, "demo - video", "Safari", 100, 1470, 858)
MUSIC = Window(2, "demo - music", "Music", 200, 980, 600)
AWAY = Window(3, "demo - away", "Browser", 300, 800, 600, True)
TERMINAL = Window(4, "recslot run --window demo", "Terminal", 400, 860, 500)


RUN = ("run", "--now", "--duration", "10s")


@pytest.fixture(autouse=True)
def english() -> Iterator[None]:
    before = current_language()
    set_language("en")
    yield
    set_language(before)


def answers(*given: str) -> Callable[[str], str]:
    left = list(given)

    def ask(prompt: str) -> str:
        if not left:
            raise EOFError
        return left.pop(0)

    return ask


def pick(
    window: str, *windows: Window, given: tuple[str, ...] = (), interactive: bool = True
) -> tuple[bool, Namespace, str]:
    out, found = io.StringIO(), (list(windows), frozenset({TERMINAL.pid}))
    args = Namespace(window=window, window_target=None, dry_run=False)
    chosen = choose_window(
        args, stdout=out, look=lambda: found, interactive=interactive, ask=answers(*given)
    )
    return chosen, args, out.getvalue()


class TestMatching:
    def test_words(self) -> None:
        """Checks: a part of the title in another case, no words, and the title of the terminal.
        Expected: the windows with it, those on the screen first and without the terminal; all
            of them; only the terminal.
        """
        windows, launchers = [AWAY, TERMINAL, VIDEO, MUSIC], {TERMINAL.pid}
        assert matching(windows, "DEMO", launchers) == [MUSIC, VIDEO, AWAY]
        assert matching(windows, "", launchers) == [MUSIC, VIDEO, TERMINAL, AWAY]
        assert matching(windows, TERMINAL.title, launchers) == [TERMINAL]


class TestRenew:
    def test_places_stay(self) -> None:
        """Checks: a list for "demo": one window shows another tab now, one is closed, and two are
            new, of which one has the word.
        Expected: the first stays in its place with its new title; the new one with the word is
            last.
        """
        tab = Window(VIDEO.handle, "start page", "Safari", 100, 1470, 858)
        new, other = Window(8, "a demo", "A", 1, 9, 9), Window(9, "x", "A", 1, 9, 9)
        assert renew([VIDEO, MUSIC], [other, new, tab], "demo", ()) == [tab, new]


class TestTable:
    def test_columns_and_control_characters(self) -> None:
        """Checks: a Japanese name, a long title, and a title with an escape sequence.
        Expected: the columns line up in a terminal, where Japanese takes two places; the title
            is cut; nothing in it can change the terminal.
        """
        japanese = Window(5, "曲", "ミュージック", 1, 10, 20)
        lines = table([japanese, Window(6, "x" * 90, "Safari", 1, 30, 40)])
        assert lines[0] == "   1  ミュージック" + " " * 10 + "曲" + " " * 46 + " " * 7 + "10x20  "
        assert lines[1] == "   2  Safari" + " " * 16 + "x" * 45 + "..." + " " * 7 + "30x40  "
        assert "\x1b" not in table([Window(7, "a\x1b[2Jb\n", "Safari", 1, 1, 1)])[0]

    def test_in_a_terminal(self) -> None:
        """Checks: the list for a terminal of 80 places.
        Expected: the terminal is told where the title and the size begin; both fit.
        """
        line = table([Window(6, "x" * 90, "Safari", 1, 30, 40)], 80)[0]
        assert line.startswith("   1  Safari\x1b[29G" + "x" * 34 + "...\x1b[67G")
        assert line.endswith("  30x40  ") and 66 + 13 < 80


class TestChoose:
    def test_one_match_asks_nothing(self) -> None:
        """Checks: words that one window has.
        Expected: that window, remembered by its handle and the words; no list.
        """
        chosen, args, out = pick("video", VIDEO, MUSIC, TERMINAL)
        assert chosen and out == ""
        assert args.window_target == WindowTarget(VIDEO.title, "Safari", VIDEO.handle, "video")

    def test_several_matches(self) -> None:
        """Checks: words that two windows have, answered wrongly and then with a full-width 2.
        Expected: a list of these two only, a hint for each wrong answer, and the second window.
        """
        other = Window(9, "notes", "Notes", 1, 1, 1)
        chosen, args, out = pick(
            "demo", VIDEO, MUSIC, TERMINAL, other, given=("x", "3", "0", "\uff12")
        )
        assert chosen and args.window_target.handle == VIDEO.handle
        assert "Notes" not in out and "Terminal" not in out
        assert out.count("from 1 to 2") == 3

    def test_without_words_every_window_is_offered(self) -> None:
        """Checks: --window alone with a single window open, which is the terminal.
        Expected: it is asked for all the same, and can be chosen.
        """
        chosen, args, out = pick("", TERMINAL, given=("1",))
        assert chosen and "Terminal" in out
        assert args.window_target.handle == TERMINAL.handle

    @pytest.mark.parametrize("given", [("",), ()])
    def test_no_choice(self, given: tuple[str, ...]) -> None:
        """Checks: Enter alone, and the end of the input.
        Expected: nothing is chosen.
        """
        chosen, args, _ = pick("demo", VIDEO, MUSIC, given=given)
        assert not chosen and args.window_target is None

    def test_nobody_to_ask(self) -> None:
        """Checks: a script, where no number can be typed: two matches on the screen; one there
            and one minimized; no words and two windows; no window at all.
        Expected: an error; the one on the screen; an error; an error.
        """
        for windows, words, key in (
            ((VIDEO, MUSIC), "demo", "window_ambiguous"),
            ((VIDEO, MUSIC), "", "window_ambiguous"),
            ((), "", "window_missing"),
        ):
            with pytest.raises(CaptureError) as info:
                pick(words, *windows, interactive=False)
            assert info.value.key == key
        _, args, _ = pick("demo", AWAY, VIDEO, interactive=False)
        assert args.window_target.handle == VIDEO.handle

    def test_input_from_the_null_device(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: standard input from the null device, and two matches on the screen.
        Expected: an error and no list, as in a script; not "nothing was chosen".
        Notes: on Windows, isatty() is true for NUL, so only there can this fail.
        """
        out = io.StringIO()
        args = Namespace(window="demo", window_target=None, dry_run=False)
        with open(os.devnull) as null:
            monkeypatch.setattr(sys, "stdin", null)
            with pytest.raises(CaptureError) as info:
                choose_window(args, stdout=out, look=lambda: ([VIDEO, MUSIC], frozenset()))
        assert info.value.key == "window_ambiguous" and out.getvalue() == ""

    def test_a_window_that_opens_later(self) -> None:
        """Checks: words that no window has yet.
        Expected: no error now; it is looked for when the recording starts.
        """
        chosen, args, _ = pick("later", VIDEO)
        assert chosen and args.window_target is None


class TestWhenItStarts:
    def start(self, folder: Path, target: WindowTarget, *windows: Window) -> Window:
        recorder, screen = make(folder, CaptureOptions(target))
        screen.open_windows = list(windows)
        recorder.check()
        found = screen.looked[0]
        assert isinstance(found, Window)
        return found

    def test_the_title_changed(self, tmp_path: Path) -> None:
        """Checks: the chosen window with another title, and a new window with the old title.
        Expected: the chosen one.
        """
        target = WindowTarget(VIDEO.title, "Safari", VIDEO.handle, "demo")
        changed = Window(1, "next song", "Safari", 100, 1470, 858)
        assert self.start(tmp_path, target, MUSIC, changed) == changed

    def test_it_was_closed(self, tmp_path: Path) -> None:
        """Checks: the chosen window closed: one other window has the words; two have them; it
            was chosen from the list of all windows.
        Expected: that one; an error; an error, not some other window.
        """
        target = WindowTarget("old title", "Safari", 77, "demo")
        assert self.start(tmp_path, target, MUSIC) == MUSIC
        with pytest.raises(CaptureError) as info:
            self.start(tmp_path, target, MUSIC, VIDEO)
        assert info.value.key == "window_ambiguous"
        with pytest.raises(CaptureError) as info:
            self.start(tmp_path, WindowTarget("old title", "Safari", 77), MUSIC)
        assert info.value.key == "window_missing"


class TestCommands:
    def test_the_option(self) -> None:
        """Checks: --window alone, before another option, and with a title.
        Expected: no title, no title, the title.
        """
        parse = build_parser().parse_args
        run = ["run", "--duration", "10s"]
        assert parse([*run, "--now", "--window"]).window == ""
        assert parse([*run, "--window", "--now"]).window == ""
        assert parse([*run, "--now", "--window", "demo"]).window == "demo"

    def test_the_recorder_of_windows(self) -> None:
        """Checks: --window alone on Windows, where NVIDIA App is the default, and with
            --recorder nvidia, which records no window.
        Expected: ffmpeg; an error before any list is shown.
        """
        args = build_parser().parse_args([*RUN, "--window"])
        assert resolve_recorder(args, Config()) == "ffmpeg"
        args = build_parser().parse_args([*RUN, "--window", "--recorder", "nvidia"])
        with pytest.raises(UsageError):
            cmd_run(args, Config())

    def test_cancelled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: `run --window` when the user chooses nothing.
        Expected: nothing is reserved, it is said, and the exit code is not 0.
        """

        def refuse(*_: object, **__: object) -> None:
            raise AssertionError("a reservation was made")

        monkeypatch.setattr(cli, "choose_window", lambda args, stdout: False)
        monkeypatch.setattr(cli, "build_runner", refuse)
        out = io.StringIO()
        args = build_parser().parse_args([*RUN, "--window"])
        assert cmd_run(args, Config(), stdout=out) != 0
        assert "No window was chosen" in out.getvalue()

    def test_the_list(
        self, mac: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: `recslot windows` on a Mac, with and without the permission.
        Expected: the displays and numbered windows; an error that names the permission.
        """
        screen = FakeScreen()
        monkeypatch.setattr(cli, "mac_screen", lambda: screen)
        assert cli.main(["--lang", "en", "windows"]) == 0
        out = capsys.readouterr().out
        assert "2: 1470x956 (main)" in out and "1  Browser" in out and "another desktop" in out
        screen.permission = False
        assert cli.main(["--lang", "en", "windows"]) == 1
        assert "error: macOS does not allow" in capsys.readouterr().err

    def test_the_list_of_windows(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: `recslot windows` on Windows, with a minimized window.
        Expected: the same numbered list; a minimized window has no size there.
        """
        monkeypatch.setattr(cli, "list_windows", lambda: [AWAY, VIDEO])
        monkeypatch.setattr(cli, "launchers", frozenset)
        assert cli.main(["--lang", "en", "windows"]) == 0
        assert capsys.readouterr().out.splitlines()[-2:] == [
            "   2  Browser               demo - away" + " " * 48 + "- *",
            "      * minimized",
        ]
