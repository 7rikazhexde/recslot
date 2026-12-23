"""ScreenCaptureKit in a process of its own, which ends with the recording.

macOS (seen on 27.2) mixes up programs that are the same executable, as all programs of Python
are: while one of them that has used ScreenCaptureKit is still open, even an idle one, the
others get no answer, and a recording may never begin. A window of recslot stays open for hours,
so it must not use ScreenCaptureKit itself. A helper that hangs can also be replaced.

The two sides talk in pickled messages: a request is a name and its arguments, an answer is
``(True, value)`` or ``(False, key, values)`` for a CaptureError. When the pipe closes because
recslot was killed, the helper ends the recording, so that the file is complete.
"""

import contextlib
import os
import pickle
import queue
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

from recslot.captureerror import CaptureError
from recslot.sckrecord import Picture, Screen, Stream
from recslot.screens import Display, Window

IDLE_SECONDS = 30.0  # longer than from the check until the start
PICTURE_LIMIT = 4.0
START_LIMIT = 8.0
ASK_LIMIT = 5.0
STOP_LIMIT = 200.0  # the index of a long recording takes a while
TRIES = 2


# ------------------------------------------------------------------ the helper


def serve(screen: Screen, requests: IO[bytes], answers: IO[bytes], idle: float) -> None:
    """Answer until the pipe closes, the recording is over, or nothing was asked for long."""
    waiting: queue.Queue[tuple[Any, ...] | None] = queue.Queue()

    def read() -> None:
        with contextlib.suppress(EOFError, OSError, pickle.UnpicklingError):
            while True:
                waiting.put(pickle.load(requests))
        waiting.put(None)

    threading.Thread(target=read, name="recslot-requests", daemon=True).start()
    stream: Stream | None = None
    try:
        while True:
            try:
                request = waiting.get(timeout=idle if stream is None else None)
            except queue.Empty:
                return
            if request is None:
                return
            name, *args = request
            answer: tuple[Any, ...]
            try:
                if name == "picture":
                    answer = (True, screen.picture(*args))
                elif name == "start":
                    stream = screen.open(*args)
                    stream.start()
                    answer = (True, None)
                else:
                    assert stream is not None
                    if name == "ended":
                        answer = (True, stream.ended())
                    else:  # stop
                        over, stream = stream, None
                        complete = over.stop()
                        answer = (True, (complete, over.problem()))
            except CaptureError as exc:
                answer = (False, exc.key, exc.values)
            pickle.dump(answer, answers)
            answers.flush()
            if name == "stop":
                return
    except OSError:  # recslot is gone
        return
    finally:
        if stream is not None:
            with contextlib.suppress(CaptureError):
                stream.stop()


def main() -> None:
    from recslot.sck import MacScreen

    # Whatever the system prints must not get between the answers.
    answers = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    serve(MacScreen(), sys.stdin.buffer, answers, IDLE_SECONDS)
    os._exit(0)  # not held up by a call that hangs


# --------------------------------------------------------------- recslot's side


class Helper:
    def __init__(self, command: list[str] | None = None) -> None:
        self._process = subprocess.Popen(
            command or [sys.executable, "-m", "recslot.sckhelper"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,  # Ctrl+C is for recslot, which then stops the recording
        )
        self._answers: queue.Queue[tuple[Any, ...] | None] = queue.Queue()
        threading.Thread(target=self._read, name="recslot-answers", daemon=True).start()

    def _read(self) -> None:
        assert self._process.stdout is not None
        with contextlib.suppress(EOFError, OSError, pickle.UnpicklingError, ValueError):
            while True:
                self._answers.put(pickle.load(self._process.stdout))
        self._answers.put(None)

    def alive(self) -> bool:
        return self._process.poll() is None

    def ask(self, limit: float, *request: object) -> Any:
        """The answer; raises CaptureError, "no_answer" if there is none within ``limit``."""
        assert self._process.stdin is not None
        try:
            pickle.dump(request, self._process.stdin)
            self._process.stdin.flush()
            answer = self._answers.get(timeout=limit)
        except (OSError, ValueError, queue.Empty):
            answer = None
        if answer is None:
            raise CaptureError("no_answer")
        if not answer[0]:
            raise CaptureError(answer[1], **answer[2])
        return answer[1]

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._process.kill()
        self._process.wait()
        with contextlib.suppress(OSError):  # what was not sent any more
            if self._process.stdin is not None:
                self._process.stdin.close()


class HelperStream:
    def __init__(self, screen: "HelperScreen", source: Window | Display, path: Path, sound: bool):
        self._screen = screen
        self._request = (source, path, sound)
        self._helper: Helper | None = None
        self._problem: str | None = None

    def start(self) -> None:
        self._helper = self._screen.request(START_LIMIT, "start", *self._request)[0]

    def ended(self) -> bool:
        if self._helper is None:
            return True
        try:
            return bool(self._helper.ask(ASK_LIMIT, "ended"))
        except CaptureError:
            # A slow answer would be taken for the one to the next question.
            self._lose()
            return True

    def problem(self) -> str | None:
        return self._problem

    def stop(self) -> bool:
        helper, self._helper = self._helper, None
        if helper is None:
            return False
        try:
            complete, self._problem = helper.ask(STOP_LIMIT, "stop")
        finally:
            helper.close()
        return bool(complete)

    def _lose(self) -> None:
        if self._helper is not None:
            self._helper.close()
            self._helper = None
        self._problem = "the process that records ended or hangs"


class HelperScreen:
    """What ``lists`` knows without ScreenCaptureKit, and a helper for the rest."""

    def __init__(self, lists: Screen, make: Callable[[], Helper] = Helper) -> None:
        self._lists = lists
        self._make = make
        self._helper: Helper | None = None
        self.version = lists.version
        self.allowed = lists.allowed
        self.ask = lists.ask
        self.displays = lists.displays
        self.windows = lists.windows
        self.launchers = lists.launchers
        self.hidden = lists.hidden

    def request(self, limit: float, *request: object) -> tuple[Helper, Any]:
        """The answer, and who gave it. A helper that does not answer is replaced."""
        for left in reversed(range(TRIES)):
            helper = self._helper
            if helper is None or not helper.alive():
                helper = self._helper = self._make()
            try:
                return helper, helper.ask(limit, *request)
            except CaptureError as exc:
                if exc.key == "no_answer":
                    helper.close()
                    self._helper = None
                    if left:
                        continue
                raise
        raise AssertionError

    def picture(self, source: Window | Display) -> Picture:
        picture: Picture = self.request(PICTURE_LIMIT, "picture", source)[1]
        return picture

    def open(self, source: Window | Display, path: Path, sound: bool) -> HelperStream:
        return HelperStream(self, source, path, sound)


if __name__ == "__main__":
    main()
