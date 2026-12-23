"""Choosing a window in a list that fills the terminal and scrolls.

Terminals do not agree on how wide "…", an emoji or a box line is. So nothing here is lined up
with spaces alone: each column begins at a place that the terminal is told, and what is on the
right is written last, over a title that turned out wider than expected.
"""

import os
import re
import shutil
import sys
import time
from collections.abc import Callable, Generator, Iterable, Sequence
from contextlib import contextmanager

from recslot.captureerror import CaptureError
from recslot.i18n import t
from recslot.prompt import ConsolePrompter
from recslot.screens import Window
from recslot.windowchoice import SIZE_WIDTH, cut, hidden_note, size_of

WIDTH = 100  # the same for every list; less only in a narrower terminal
PROGRAM_COLUMN = 5
TITLE_COLUMN = 27
OPEN = "\x1b[?1049h\x1b[?25l\x1b[?7l"  # another screen, no cursor, no line breaks
CLOSE = "\x1b[?7h\x1b[?25h\x1b[?1049l"
# Between looks at the size of the terminal, which may change.
LOOK_SECONDS = 0.2
# Between looks at the windows, whose titles may change.
RENEW_SECONDS = 1.0
# With fewer lines there is no room for the notes below the list.
NOTES_FROM = 8
# The rest of a key such as an arrow follows its first byte at once.
REST_SECONDS = 0.05

_KEY = re.compile(rb"\x1b(?:\[[0-9;]*[@-~]|O[@-~])|[\s\S]")
_POSIX_KEYS = {
    b"A": "up",
    b"B": "down",
    b"H": "home",
    b"F": "end",
    b"5~": "page_up",
    b"6~": "page_down",
    b"1~": "home",
    b"4~": "end",
}
_WINDOWS_KEYS = {
    "H": "up",
    "P": "down",
    "G": "home",
    "O": "end",
    "I": "page_up",
    "Q": "page_down",
}
_PLAIN_KEYS = {"\r": "enter", "\n": "enter", "\x1b": "cancel", "q": "cancel"}

Keys = Iterable[str]  # "" when no key was pressed for a while
Renew = Callable[[Sequence[Window]], Sequence[Window]]


def available() -> bool:
    """Whether the list can be shown: a person at a terminal that knows control sequences."""
    return ConsolePrompter().interactive and positions_work()


def positions_work() -> bool:
    """Whether text can be put at a place on the screen, not only one after the other."""
    try:
        if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
            return False
        return sys.platform != "win32" or _allow_sequences(sys.stdout.fileno())
    except (AttributeError, ValueError, OSError):
        return False


def _allow_sequences(fd: int) -> bool:
    """The older console of Windows understands them only when asked to."""
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    handle, mode = msvcrt.get_osfhandle(fd), wintypes.DWORD()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(kernel32.SetConsoleMode(handle, mode.value | 0x4))


def pick(windows: Sequence[Window], renew: Renew | None = None) -> Window | None:
    """The window the user chose, or None. ``renew`` gives the list as it is now."""
    looked = time.monotonic()

    def sometimes(shown: Sequence[Window]) -> Sequence[Window]:
        nonlocal looked
        if renew is None or time.monotonic() - looked < RENEW_SECONDS:
            return shown
        try:
            return renew(shown)
        except CaptureError:  # the list stays as it is; the start of the recording tells why
            return shown
        finally:
            looked = time.monotonic()

    with _keyboard() as keys:
        sys.stdout.write(OPEN)
        try:
            return run(windows, keys, _show, lambda: tuple(shutil.get_terminal_size()), sometimes)
        finally:
            _show(CLOSE)


def _show(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


def run(
    windows: Sequence[Window],
    keys: Keys,
    show: Callable[[str], None],
    size: Callable[[], tuple[int, ...]],
    renew: Renew = lambda shown: shown,
) -> Window | None:
    chosen = top = 0
    columns, rows = size()
    room = _room(rows, windows)
    show(draw(windows, chosen, top, columns, rows))
    for key in keys:
        if key == "enter":
            return windows[chosen]
        if key == "cancel":
            return None
        before = (windows, chosen, columns, rows)
        if not key:
            windows, chosen = _renewed(windows, chosen, renew)
        last = len(windows) - 1
        moves = {"up": -1, "down": 1, "page_up": -room, "page_down": room}
        moves |= {"home": -last, "end": last}
        chosen = max(0, min(last, chosen + moves.get(key, 0)))
        columns, rows = size()
        room = _room(rows, windows)
        # Scroll only as far as needed, and leave no empty lines at the end.
        top = max(0, min(top, chosen, len(windows) - room))
        top = max(top, chosen - room + 1)
        if before != (windows, chosen, columns, rows):
            show(draw(windows, chosen, top, columns, rows))
    return None


def _renewed(windows: Sequence[Window], chosen: int, renew: Renew) -> tuple[Sequence[Window], int]:
    """The windows now, and where the chosen one is; the one in its place if it was closed."""
    now = renew(windows)
    if not now:  # all closed: nothing to show instead
        return windows, chosen
    handle = windows[chosen].handle
    places = [place for place, window in enumerate(now) if window.handle == handle]
    return now, places[0] if places else min(chosen, len(now) - 1)


def _notes(rows: int, windows: Sequence[Window]) -> list[str]:
    if rows < NOTES_FROM:
        return []
    return [note for note in (hidden_note(windows), t("cli.choose.tabs")) if note]


def _room(rows: int, windows: Sequence[Window]) -> int:
    """How many windows fit between the lines above and below."""
    return max(1, min(len(windows), rows - 2 - len(_notes(rows, windows))))


def draw(windows: Sequence[Window], chosen: int, top: int, columns: int, rows: int) -> str:
    """The whole screen, as one text for the terminal."""
    width, room = min(WIDTH, columns), _room(rows, windows)
    count = f" {chosen + 1}/{len(windows)} "
    lines = [_edge("┌", "┐", t("cli.choose.title"), width, count)]
    for index in range(top, min(top + room, len(windows))):
        # A thicker line on the right tells which part of the list is shown.
        shown = top * room // len(windows) <= index - top <= (top + room) * room // len(windows)
        right = "┃" if room < len(windows) and shown else "│"
        lines.append(_row(windows[index], index == chosen, width, right))
    for note in _notes(rows, windows):
        lines.append(f"│{_at(PROGRAM_COLUMN)}{cut(note, width - 7)}{_at(width)}│")
    lines.append(_edge("└", "┘", t("cli.choose.keys"), width))
    # Each line is emptied first, as the one before may have been wider.
    return "".join(f"\x1b[{n};1H\x1b[2K{line}" for n, line in enumerate(lines, 1)) + "\x1b[J"


def _at(column: int) -> str:
    return f"\x1b[{column}G"


def _edge(left: str, right: str, text: str, width: int, end: str = "") -> str:
    text = cut(text, max(1, width - 6 - len(end)))
    line = "─" * max(0, width - 2)
    return f"{left}{line}{_at(3)} {text} {_at(width - 1 - len(end))}{end}{_at(width)}{right}"


def _row(window: Window, chosen: bool, width: int, right: str) -> str:
    size_column = width - SIZE_WIDTH - 1
    title = cut(window.title, max(1, size_column - TITLE_COLUMN - 1))
    program = cut(window.program, TITLE_COLUMN - PROGRAM_COLUMN - 1)
    on, off = ("\x1b[7m", "\x1b[0m") if chosen else ("", "")
    return (
        f"│{on}{' ' * max(0, width - 2)}{_at(3)}{'>' if chosen else ' '}"
        f"{_at(PROGRAM_COLUMN)}{program}{_at(TITLE_COLUMN)}{title}"
        f"{_at(size_column)}{size_of(window):>{SIZE_WIDTH}} {off}{_at(width)}{right}"
    )


@contextmanager
def _keyboard() -> Generator[Keys]:
    """The keys as they are pressed, without Enter after each and without showing them."""
    if sys.platform == "win32":
        yield _windows_keys()
        return
    import termios
    import tty

    fd = sys.stdin.fileno()
    before = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)  # Ctrl+C still works
        yield _posix_keys(fd)
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, before)


def _posix_keys(fd: int) -> Keys:
    import select

    while True:
        if not select.select([fd], [], [], LOOK_SECONDS)[0]:
            yield ""
            continue
        typed = os.read(fd, 1024)
        if not typed:
            yield "cancel"
            return
        while re.search(rb"\x1b(?:\[[0-9;]*|O)?\Z", typed):
            if not select.select([fd], [], [], REST_SECONDS)[0]:
                break
            more = os.read(fd, 1024)
            if not more:
                break
            typed += more
        yield from parse(typed)


def parse(typed: bytes) -> list[str]:
    """The names of the keys in what a terminal sent; "" for one without a meaning here."""
    found = []
    for part in _KEY.findall(typed):
        if len(part) > 1:
            found.append(_POSIX_KEYS.get(part[2:], ""))
        else:
            found.append(_PLAIN_KEYS.get(part.decode("latin-1"), ""))
    return found


def _windows_keys() -> Keys:
    if sys.platform != "win32":
        return
    import msvcrt

    waited = 0.0
    while True:
        if not msvcrt.kbhit():
            time.sleep(0.02)
            waited += 0.02
            if waited >= LOOK_SECONDS:
                waited = 0.0
                yield ""
            continue
        key = msvcrt.getwch()
        if key == "\x03":
            raise KeyboardInterrupt
        if key in ("\x00", "\xe0"):
            yield _WINDOWS_KEYS.get(msvcrt.getwch(), "")
        else:
            yield _PLAIN_KEYS.get(key, "")
