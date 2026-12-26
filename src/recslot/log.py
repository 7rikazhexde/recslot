"""Event logging to stdout (and optionally a file), plus a single overwritable status line."""

import sys
from pathlib import Path
from typing import TextIO

from recslot.clock import Clock
from recslot.home import hide_home
from recslot.links import with_link


class EventLogger:
    def __init__(
        self,
        clock: Clock,
        stream: TextIO | None = None,
        log_file: Path | None = None,
    ) -> None:
        self._clock = clock
        self._stream = stream if stream is not None else sys.stdout
        self._log_file = log_file
        self._status_width = 0
        # Rewriting a line with "\r" only makes sense on a console; when output is
        # redirected it would just pile up thousands of lines.
        isatty = getattr(self._stream, "isatty", None)
        self._live_status = bool(isatty and isatty())

    def event(self, kind: str, message: str, link: Path | None = None) -> None:
        """``link`` is a path in ``message`` that a click in the terminal shows in its folder."""
        timestamp = self._clock.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] {kind} {hide_home(message)}"
        self.clear_status()
        self._stream.write(with_link(line, link, self._stream) + "\n")
        self._stream.flush()
        if self._log_file is not None:
            self._log_file.parent.mkdir(parents=True, exist_ok=True)
            with self._log_file.open("a", encoding="utf-8") as file:
                file.write(line + "\n")

    def status(self, text: str) -> None:
        if not self._live_status:
            return
        padding = " " * max(0, self._status_width - len(text))
        self._stream.write("\r" + text + padding)
        self._stream.flush()
        self._status_width = len(text)

    def clear_status(self) -> None:
        if self._status_width:
            self._stream.write("\r" + " " * self._status_width + "\r")
            self._stream.flush()
            self._status_width = 0
