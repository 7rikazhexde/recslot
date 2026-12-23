"""Finding the window to record to record: by a part of its title, or by its number in a list."""

import unicodedata
from collections.abc import Callable, Collection, Sequence

from recslot import config
from recslot.captureerror import CaptureError
from recslot.i18n import t
from recslot.screens import Window, WindowTarget

PROGRAM_WIDTH = 20
TITLE_WIDTH = 48
TITLE_COLUMN = 29  # in the numbered list, counted from 1
SIZE_WIDTH = 13  # "10000x10000 *"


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


def renew(
    shown: Sequence[Window], windows: Sequence[Window], words: str, launchers: Collection[int]
) -> list[Window]:
    """``shown`` as it is now, for a list that stays open.

    Each window keeps its place, also when its title no longer has ``words`` (another tab was
    opened). A closed one goes, and a new one comes last, so that no line moves by itself.
    """
    now = {window.handle: window for window in windows}
    kept = [now[window.handle] for window in shown if window.handle in now]
    known = {window.handle for window in shown}
    new = [w for w in matching(windows, words, launchers) if w.handle not in known]
    return kept + new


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
    pick: Callable[[Sequence[Window]], Window | None] | None = None,
) -> Window | None:
    """One of ``windows``, which match ``words``; None if the user chose none.

    Asks only when there is a choice, or when no title was given at all: with ``pick``, a list
    that fills the terminal, or else with ``ask`` for a number.
    """
    if words and len(windows) == 1:
        return windows[0]
    if not windows or not interactive:
        return only_one(windows)
    if pick is not None:
        return pick(windows)
    echo(t("cli.choose.by_number"))
    for line in table(windows):
        echo(line)
    echo(t("cli.choose.tabs"))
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


def table(windows: Sequence[Window], columns: int = 0) -> list[str]:
    """A numbered line for each window: the program, the title and the size on the right.

    ``columns`` is the width of the terminal if text can be put at a place there. Without it,
    as in a file, the lines are filled with spaces.
    """
    title_width = TITLE_WIDTH
    if columns:
        others = TITLE_COLUMN + SIZE_WIDTH + 1
        title_width = max(10, min(TITLE_WIDTH, columns - others))
    lines = []
    for number, window in enumerate(windows, 1):
        program, title = cut(window.program, PROGRAM_WIDTH), cut(window.title, title_width)
        size = f"{size_of(window):>{SIZE_WIDTH}}"
        if columns:  # right even where the terminal counts the width of a character differently
            line = f"\x1b[{TITLE_COLUMN}G{title}\x1b[{TITLE_COLUMN + title_width + 1}G{size}"
            lines.append(f"{number:>4}  {program}{line}")
        else:
            lines.append(
                f"{number:>4}  {_pad(program, PROGRAM_WIDTH)}  {_pad(title, title_width)} {size}"
            )
    note = hidden_note(windows)
    return [*lines, f"      {note}"] if note else lines


def size_of(window: Window) -> str:
    """The size, with a mark if the window is not on the screen."""
    if window.minimized and not config.on_mac():
        return "- *"  # Windows gives no useful size then
    size = t("cli.windows.size", width=window.width, height=window.height)
    return f"{size} *" if window.minimized else f"{size}  "


def hidden_note(windows: Sequence[Window]) -> str:
    """What the mark means, if a window has it."""
    if not any(window.minimized for window in windows):
        return ""
    return "* " + t("cli.windows.hidden" if config.on_mac() else "cli.windows.minimized")


def width_of(text: str) -> int:
    """About how many columns a terminal needs: Japanese characters take two."""
    return sum(
        0
        if unicodedata.category(c) in ("Mn", "Me", "Cf")
        else 2
        if unicodedata.east_asian_width(c) in "WF"
        else 1
        for c in text
    )


def cut(text: str, width: int) -> str:
    """``text``, or its beginning and "..." if it is too long."""
    # A title comes from any program: a control character could change the terminal. Characters
    # without a shape of their own, which join emoji, are not needed.
    text = "".join(c if c.isprintable() else " " for c in text if unicodedata.category(c) != "Cf")
    if width_of(text) <= width:
        return text
    while text and width_of(text) > width - 3:
        text = text[:-1]
    return text.rstrip() + "..."


def _pad(text: str, width: int) -> str:
    return text + " " * (width - width_of(text))
