"""Recording a window or a display of a Mac with ScreenCaptureKit.

macOS writes the picture and the sound into an MP4 itself, so there are no parts to put
together. The file can be played only once macOS has finished it. The calls to macOS are in
``sck``; this module needs no Mac, so that it can be tested everywhere.
"""

import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from recslot.crop import CropRect
from recslot.ffrecord import BLACK_EDGE, BLACK_SECONDS, CaptureError, CaptureOptions
from recslot.mover import unique_destination
from recslot.screens import Display, Window, WindowTarget

FPS = 60
OLDEST_MACOS = 15  # the first with SCRecordingOutput
# The brightest value of a black picture, of 255.
BLACK_LEVEL = 2
LOOK_AGAIN = 0.5


@dataclass(frozen=True)
class Picture:
    """Four bytes for each dot: blue, green, red and one that is not looked at."""

    width: int
    height: int
    row_bytes: int
    data: bytes

    def is_black(self, region: CropRect | None = None) -> bool:
        """Whether ``region``, or all of it, is black. The very edge is not looked at."""
        left, top, right, bottom = 0, 0, self.width, self.height
        if region is not None:
            inside = region.x + region.width <= right and region.y + region.height <= bottom
            if inside and min(region.width, region.height) > 4 * BLACK_EDGE:
                left, top = region.x, region.y
                right, bottom = left + region.width, top + region.height
        view = memoryview(self.data)
        for y in range(top + BLACK_EDGE, bottom - BLACK_EDGE):
            begin = y * self.row_bytes + (left + BLACK_EDGE) * 4
            row = view[begin : y * self.row_bytes + (right - BLACK_EDGE) * 4]
            if any(max(row[color::4], default=0) > BLACK_LEVEL for color in range(3)):
                return False
        return True


class Stream(Protocol):
    """A recording that macOS makes."""

    def start(self) -> None: ...
    def ended(self) -> bool: ...  # by macOS
    def problem(self) -> str | None: ...  # why, if that is a failure
    def stop(self) -> bool: ...  # whether the file is complete


class Screen(Protocol):
    def version(self) -> int: ...
    def allowed(self) -> bool: ...
    def ask(self) -> None: ...
    def displays(self) -> list[Display]: ...
    def windows(self) -> list[Window]: ...
    def launchers(self) -> frozenset[int]: ...  # the programs that started recslot
    def hidden(self, handle: int) -> bool: ...
    def picture(self, source: Window | Display) -> Picture: ...
    def open(self, source: Window | Display, path: Path, sound: bool) -> Stream: ...


def _mac_screen() -> Screen:
    from recslot.sck import MacScreen

    return MacScreen()


class ScreenCaptureKitRecorder:
    """One recording. ``prepare`` first, then ``check``, ``start`` and ``stop``."""

    name = "screencapturekit"

    def __init__(
        self,
        options: CaptureOptions,
        folder: Path,
        *,
        screen: Callable[[], Screen] = _mac_screen,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.options = options
        self.folder = folder
        self.path: Path | None = None  # the finished recording
        self.sound_problem: str | None = None  # macOS records both or nothing
        self.chosen = ""
        self._make_screen = screen
        self._sleep = sleep
        self._opened: Screen | None = None
        self._stream: Stream | None = None
        self._file: Path | None = None
        self._handle = 0

    @property
    def source(self) -> str:
        return "display" if self.options.window is None else "window"

    @property
    def sound(self) -> bool:
        return self.options.sound

    @property
    def _screen(self) -> Screen:
        if self._opened is None:
            self._opened = self._make_screen()
        return self._opened

    # ---------------------------------------------------------------- before

    def prepare(self) -> None:
        """Whether this Mac can record at all; raises CaptureError."""
        if self._screen.version() < OLDEST_MACOS:
            raise CaptureError("old_macos", version=OLDEST_MACOS)
        if not self._screen.allowed():
            self._screen.ask()
            raise CaptureError("no_permission")
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise CaptureError("no_folder", folder=self.folder) from exc

    def check(self) -> None:
        """Look at the picture without saving it; raises CaptureError if it cannot be recorded."""
        source = self._source()
        hidden = isinstance(source, Window) and source.minimized
        try:
            for attempt in range(round(BLACK_SECONDS / LOOK_AGAIN)):
                if attempt:
                    self._sleep(LOOK_AGAIN)
                if not self._screen.picture(source).is_black(self.options.region):
                    return
        except CaptureError:
            if hidden:
                raise CaptureError("window_hidden") from None
            raise
        raise CaptureError("window_hidden" if hidden else "black")

    def _source(self) -> Window | Display:
        target = self.options.window
        if target is not None:
            window = target.find(self._candidates(target))
            if window is None:
                raise CaptureError("window_missing")
            # Without the title, which may be private.
            self.chosen = f"{window.program}, {window.width} x {window.height} points"
            return window
        number = self.options.display
        for display in self._screen.displays():
            if display.number == number or (not number and display.primary):
                size = f"{display.width} x {display.height} points"
                self.chosen = f"display {display.number}, {size}"
                return display
        raise CaptureError("display_missing", number=number or 1)

    def _candidates(self, target: WindowTarget) -> list[Window]:
        """The windows that ``target`` may mean, those on the screen first.

        A terminal shows the command it runs in its title, so ``--window demo`` would find the
        terminal itself. It counts only when its whole title was given.
        """
        windows = sorted(self._screen.windows(), key=lambda window: window.minimized)
        if target.handle:  # chosen from a list
            return windows
        launchers, wanted = self._screen.launchers(), target.title.lower()
        return [w for w in windows if w.pid not in launchers or w.title.lower() == wanted]

    # ------------------------------------------------------------- recording

    def start(self, now: datetime) -> None:
        """Begin to record; returns once macOS records. Raises CaptureError."""
        source = self._source()
        self._handle = source.handle if isinstance(source, Window) else 0
        path = unique_destination(self.folder, f"recslot {now:%Y-%m-%d %H.%M.%S}.mp4")
        stream = self._screen.open(source, path, self.options.sound)
        try:
            stream.start()
        except BaseException:
            with contextlib.suppress(CaptureError):
                stream.stop()
            with contextlib.suppress(OSError):
                path.unlink(missing_ok=True)
            raise
        self._stream, self._file = stream, path

    def ended(self) -> bool:
        """Whether the recording is over although nobody stopped it (the window was closed)."""
        return self._stream is None or self._stream.ended()

    def paused(self) -> bool:
        """Whether the window is not on the screen, so that its picture may stand still."""
        return bool(self._handle) and self._screen.hidden(self._handle)

    @property
    def writing(self) -> Path | None:
        """The file that grows while recording, or None."""
        return self._file if self.path is None else None

    def stop(self) -> Path:
        """End the recording; raises CaptureError if the file is not complete."""
        stream, path = self._stream, self._file
        assert stream is not None and path is not None
        complete = stream.stop()
        problem = stream.problem()
        if problem is not None:
            raise CaptureError("sck_ended", error=problem, file=path)
        if not complete or not path.is_file() or not path.stat().st_size:
            raise CaptureError("not_finished", file=path)
        self.path = path
        return path
