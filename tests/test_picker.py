"""The list that fills the terminal: where its columns are, scrolling and the keys. The windows
and the terminal are made up; only the last test uses a real terminal, on a Mac or Linux.
"""

import os
import re
import subprocess
import sys
import time

import pytest

from recslot.i18n import t
from recslot.picker import WIDTH, draw, parse, run
from recslot.screens import Window
from recslot.windowchoice import cut, width_of

WINDOWS = [Window(n, f"title {n}", f"App {n}", n, 100 + n, 50) for n in range(20)]


def screen(text: str, columns: int = 200) -> list[str]:
    """What a terminal shows; a wide character takes its place and an empty one."""
    lines: dict[int, list[str]] = {}
    row = column = 0
    for part in re.findall(r"\x1b\[[0-9;?]*[A-Za-z]|.", text):
        if match := re.fullmatch(r"\x1b\[(\d+);1H", part):
            row, column = int(match[1]), 0
            lines[row] = [" "] * columns
        elif match := re.fullmatch(r"\x1b\[(\d+)G", part):
            column = int(match[1]) - 1
        elif not part.startswith("\x1b"):
            lines[row][column] = part
            if width_of(part) == 2:
                lines[row][column + 1] = ""
            column += width_of(part)
    return ["".join(lines[row]).rstrip() for row in sorted(lines)]


class TestDraw:
    @pytest.mark.parametrize("columns", [60, 80, 200])
    def test_every_column_is_at_one_place(self, columns: int) -> None:
        """Checks: names and titles that are short, long, Japanese and with emoji, and sizes of
            different length, in a narrow, a usual and a wide terminal.
        Expected: the frame has one width; the titles begin and the sizes end at one place; what
            is too long ends with three dots.
        """
        windows = [
            Window(1, "a", "Safari", 1, 1470, 858),
            Window(2, "とても長い題名" * 20, "ミュージック", 1, 74, 58),
            Window(3, "\U0001f33f " + "x" * 200, "universalAccessAuthWarn", 1, 574, 858),
        ]
        lines = screen(draw(windows, 1, 0, columns, 30))
        assert {width_of(line) for line in lines} == {min(WIDTH, columns)}
        rows = lines[1:4]
        for row, title in zip(rows, ("a", "と", "\U0001f33f"), strict=True):
            assert width_of(row[: row.index(title, 12)]) == 26
        assert rows[1].count("...") == 1 and rows[2].count("...") == 2
        ends = [width_of(row[: row.rindex("8") + 1]) for row in rows]
        assert len(set(ends)) == 1

    def test_nothing_from_a_title_reaches_the_terminal(self) -> None:
        """Checks: a title and a program with escape sequences and line breaks.
        Expected: no more sequences than for a harmless one.
        """
        bad = draw([Window(1, "a\x1b[2J\r\nb", "c\x1b]0;x\x07", 1, 1, 1)], 0, 0, 80, 9)
        good = draw([Window(1, "a", "c", 1, 1, 1)], 0, 0, 80, 9)
        assert bad.count("\x1b") == good.count("\x1b") and "\n" not in bad and "\x07" not in bad

    def test_cut(self) -> None:
        """Checks: a text that just fits, and Japanese that is one place too wide.
        Expected: unchanged; shortened to the width at most, with three dots.
        """
        assert cut("abcdef", 6) == "abcdef"
        assert cut("あいうえ", 7) == "あい..."


class TestRun:
    def choose(self, *keys: str, rows: int = 7) -> tuple[Window | None, list[list[str]]]:
        shown: list[str] = []
        chosen = run(WINDOWS, keys, shown.append, lambda: (80, rows))
        return chosen, [screen(text) for text in shown]

    def test_scrolling(self) -> None:
        """Checks: down past the last line of a terminal with room for five windows, then up once.
        Expected: the list moves by one only when needed; the chosen one is marked and counted.
        """
        chosen, shown = self.choose(*["down"] * 5, "up", "enter")
        assert chosen == WINDOWS[4]
        assert "App 0" in shown[4][1] and "> App 4" in shown[4][5]
        assert "App 1" in shown[5][1] and "> App 5" in shown[5][5] and " 6/20 " in shown[5][0]
        assert "App 1" in shown[6][1] and "> App 4" in shown[6][4]

    def test_far_moves_stop_at_the_ends(self) -> None:
        """Checks: End, a page down, Home, up, a page down.
        Expected: the last, still the last, the first, still the first, five further.
        """
        assert self.choose("end", "enter")[0] == WINDOWS[-1]
        assert self.choose("end", "page_down", "enter")[0] == WINDOWS[-1]
        assert self.choose("end", "home", "up", "enter")[0] == WINDOWS[0]
        assert self.choose("page_down", "enter")[0] == WINDOWS[5]

    def test_cancel_and_waiting(self) -> None:
        """Checks: Esc after a move, the end of the input, and nothing typed for a while.
        Expected: no window, no window; nothing is drawn again without a reason.
        """
        assert self.choose("down", "cancel")[0] is None
        assert self.choose()[0] is None
        assert len(self.choose("", "", "enter")[1]) == 1

    def test_the_list_follows_the_windows(self) -> None:
        """Checks: while the second of three windows is chosen: its title changes; the first one
            is closed; it is closed itself; all are closed.
        Expected: the new title is shown; the choice stays on its window, then goes to the one in
            its place; an empty list is not shown.
        """
        one, two, three = (Window(n, f"tab {n}", "Safari", 1, 9, 9) for n in (1, 2, 3))
        other = Window(2, "video", "Safari", 1, 9, 9)
        lists = iter([[one, other, three], [other, three], [three], []])
        shown: list[str] = []
        keys = ["down", "", "", "", "", "enter"]
        chosen = run([one, two, three], keys, shown.append, lambda: (80, 24), lambda _: next(lists))
        rows = [[line for line in screen(text) if "> " in line[:5]] for text in shown]
        assert [
            title
            for row in rows
            for title in ("tab 1", "tab 2", "video", "tab 3")
            if title in row[0]
        ] == ["tab 1", "tab 2", "video", "video", "tab 3"]
        assert chosen == three

    def test_notes_only_where_there_is_room(self) -> None:
        """Checks: a terminal of 20 lines and one of 7.
        Expected: the note on tabs; no note, as the windows need the lines.
        """
        assert t("cli.choose.tabs") in screen(draw(WINDOWS, 0, 0, 100, 20))[-2]
        small = screen(draw(WINDOWS, 0, 0, 100, 7))
        assert len(small) == 7 and "App 4" in small[-2]

    def test_the_terminal_gets_smaller(self) -> None:
        """Checks: the last window chosen, and then a terminal with fewer lines.
        Expected: drawn again, with the chosen one still to be seen.
        """
        sizes = iter([(80, 12), (80, 12), (60, 5)])
        shown: list[str] = []
        assert run(WINDOWS, ["end", "", "enter"], shown.append, lambda: next(sizes)) == WINDOWS[-1]
        last = screen(shown[-1])
        assert len(last) == 5 and "> App 19" in last[3] and width_of(last[0]) == 60


class TestKeys:
    def test_what_a_terminal_sends(self) -> None:
        """Checks: arrows of both kinds, three at once as from a mouse wheel, paging, Enter, Esc
            alone, and keys without a meaning.
        Expected: their names; "" for the others.
        """
        assert parse(b"\x1b[A\x1bOB\x1b[B\x1b[B") == ["up", "down", "down", "down"]
        assert parse(b"\x1b[5~\x1b[6~\x1b[H\x1b[F") == ["page_up", "page_down", "home", "end"]
        assert parse(b"\r\x1b") == ["enter", "cancel"]
        assert parse(b"x\x1b[1;5C") == ["", ""]


@pytest.mark.skipif(sys.platform == "win32", reason="needs a terminal of Unix")
def test_in_a_terminal() -> None:
    """Checks: the list in a real terminal: down, then Enter.
    Expected: the second window; the screen, the cursor and the line breaks are put back, and so
        is the way the terminal takes keys.
    """
    import pty
    import termios

    code = (
        "from recslot.picker import available, pick; from recslot.screens import Window;"
        "assert available();"
        "print('chose', pick([Window(1, 'a', 'A', 1), Window(2, 'b', 'B', 1)]).program)"
    )
    ours, theirs = pty.openpty()
    before = termios.tcgetattr(theirs)[3]
    process = subprocess.Popen(
        [sys.executable, "-c", code], stdin=theirs, stdout=theirs, stderr=theirs,
        env={**os.environ, "TERM": "xterm"},
    )  # fmt: skip
    try:
        seen = b""
        deadline = time.monotonic() + 30
        while b"\x1b[J" not in seen and time.monotonic() < deadline:
            seen += os.read(ours, 4096)
        os.write(ours, b"\x1b[B\r")
        while b"chose B" not in seen and time.monotonic() < deadline:
            seen += os.read(ours, 4096)
        assert process.wait(10) == 0
        assert seen.index(b"\x1b[?7h\x1b[?25h\x1b[?1049l") < seen.index(b"chose B")
        assert termios.tcgetattr(theirs)[3] == before
    finally:
        process.kill()
        os.close(ours)
        os.close(theirs)
