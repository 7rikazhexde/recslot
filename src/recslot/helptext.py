"""The help of the command line, also in Japanese.

argparse counts each character as one column, but a terminal gives a Japanese one two. Long
lines then run over the edge and go on at the very left, outside their column.
"""

import argparse
import re
import textwrap

from recslot.i18n import t
from recslot.windowchoice import width_of

# A word of narrow characters, a gap, or one wide character. Closing marks stay with what is
# before them and opening ones with what follows, as no line begins or ends with them.
_OPENING = "（「『"
_CLOSING = "、。）」』ー？ぁぃぅぇぉっゃゅょァィゥェォッャュョ"
_PIECE = re.compile(rf"\s+|[{_OPENING}]*(?:[!-~]+|[^\s!-~])[{_CLOSING}]*")


def wrap(text: str, width: int) -> list[str]:
    """``text`` in lines of at most ``width`` columns."""
    text = " ".join(text.split())
    if width_of(text) == len(text):  # nothing wide: as argparse does it
        return textwrap.wrap(text, width)
    lines = [""]
    for piece in _PIECE.findall(text):
        if lines[-1] and width_of(lines[-1] + piece.rstrip()) > width:
            lines.append("")
        lines[-1] += piece if lines[-1] else piece.lstrip()
    return [line.rstrip() for line in lines if line.strip()]


class HelpFormatter(argparse.HelpFormatter):
    def _split_lines(self, text: str, width: int) -> list[str]:
        return wrap(text, width)

    def _fill_text(self, text: str, width: int, indent: str) -> str:
        return "\n".join(indent + line for line in wrap(text, width - len(indent)))


class Parser(argparse.ArgumentParser):
    """Its subcommands are of this class too, as argparse makes them like their parent."""

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("formatter_class", HelpFormatter)
        super().__init__(**{**kwargs, "add_help": False})  # type: ignore[arg-type]
        self.add_argument("-h", "--help", action="help", help=t("cli.help.help"))
