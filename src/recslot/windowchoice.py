"""Finding the window to record to record: by a part of its title, or by its number in a list."""

import unicodedata
from collections.abc import Callable, Collection, Sequence

from recslot import config
from recslot.captureerror import CaptureError
from recslot.i18n import t
from recslot.screens import Window, WindowTarget

PROGRAM_WIDTH = 20
TITLE_WIDTH = 48


def matching(
    windows: Sequence[Window], words: str, launchers: Collection[int] = ()
) -> list[Window]:
    """The windows whose title has ``words``, or is ``words``; all of them without words.

    A terminal shows the command it runs in its title, so ``--window demo`` would find the
    terminal itself. So ``launchers``, the programs that started recslot, count only when their
    whole title is given.
    """
    # Those on the screen first, and then by name: the front-to-back order changes all the time.
    ordered = sorted(windows, key=lambda w: (w.minimized, w.program.lower(), w.title.lower()))
    wanted = words.lower()
    if not wanted:
        return ordered
    whole = [window for window in ordered if window.title.lower() == wanted]
    if whole:
        return whole
    return [w for w in ordered if wanted in w.title.lower() and w.pid not in launchers]


def only_one(windows: Sequence[Window]) -> Window:
    """The one that is meant when nobody can be asked; raises CaptureError."""
    if not windows:
        raise CaptureError("window_missing")
    found = [window for window in windows if not window.minimized] or list(windows)
    if len(found) > 1:
        raise CaptureError("window_ambiguous", count=len(found))
    return found[0]


def find(
    target: WindowTarget, windows: Sequence[Window], launchers: Callable[[], Collection[int]]
) -> Window:
    """The window that ``target`` means now; raises CaptureError if that is not clear."""
    words = target.words
    if target.handle:  # chosen before
        window = target.find(windows)
        if window is not None:
            return window
        if not words:
            raise CaptureError("window_missing")
    else:
        words = target.title
    return only_one(matching(windows, words, launchers()))


def target_of(window: Window, words: str) -> WindowTarget:
    return WindowTarget(window.title, window.program, window.handle, words)


def choose(
    windows: Sequence[Window],
    words: str,
    *,
    interactive: bool,
    ask: Callable[[str], str],
    echo: Callable[[str], None],
) -> Window | None:
    """One of ``windows``, which match ``words``; None if the user chose none.

    Asks only when there is a choice, or when no title was given at all.
    """
    if words and len(windows) == 1:
        return windows[0]
    if not windows or not interactive:
        return only_one(windows)
    echo(t("cli.choose.title"))
    for line in table(windows):
        echo(line)
    while True:
        try:
            answer = unicodedata.normalize("NFKC", ask(t("cli.choose.number"))).strip()
        except EOFError:
            return None
        if not answer:
            return None
        if answer.isdecimal() and 1 <= int(answer) <= len(windows):
            return windows[int(answer) - 1]
        echo(t("cli.choose.wrong", count=len(windows)))


def table(windows: Sequence[Window]) -> list[str]:
    """A numbered line for each window: the program, the title and the size."""
    width = max((_width(_cut(w.program, PROGRAM_WIDTH)) for w in windows), default=0)
    title_width = max((_width(_cut(w.title, TITLE_WIDTH)) for w in windows), default=0)
    lines = []
    for number, window in enumerate(windows, 1):
        size = t("cli.windows.size", width=window.width, height=window.height)
        if window.minimized and config.on_mac():
            size += "  " + t("cli.windows.hidden")
        elif window.minimized:  # Windows gives no useful size then
            size = t("cli.windows.minimized")
        program = _pad(_cut(window.program, PROGRAM_WIDTH), width)
        title = _pad(_cut(window.title, TITLE_WIDTH), title_width)
        lines.append(f"{number:>4}  {program}  {title}  {size}")
    return lines


def _width(text: str) -> int:
    """How many columns a terminal needs: Japanese characters take two."""
    return sum(
        0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
        for c in text
    )


def _cut(text: str, width: int) -> str:
    # A title comes from any program: a control character could change the terminal.
    text = "".join(c if c.isprintable() else " " for c in text)
    if _width(text) <= width:
        return text
    while _width(text) > width - 1:
        text = text[:-1]
    return text + "…"


def _pad(text: str, width: int) -> str:
    return text + " " * (width - _width(text))
