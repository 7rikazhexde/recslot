"""Yes/no confirmation with a timeout that can also be aborted by a stop request."""

import sys
import time
from collections.abc import Callable
from enum import Enum
from typing import Protocol, TextIO


class Answer(Enum):
    YES = "yes"
    NO = "no"
    TIMEOUT = "timeout"
    ABORTED = "aborted"


class Prompter(Protocol):
    @property
    def interactive(self) -> bool: ...

    def confirm(self, message: str, timeout: float, should_abort: Callable[[], bool]) -> Answer: ...


def _is_windows_console(fd: int) -> bool:
    """Return True only for a real console input handle.

    isatty() is also true for the NUL device (e.g. ``< NUL``), which must count
    as non-interactive; GetConsoleMode succeeds only on console handles.
    """
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.GetConsoleMode.restype = wintypes.BOOL
    mode = wintypes.DWORD()
    return bool(kernel32.GetConsoleMode(msvcrt.get_osfhandle(fd), ctypes.byref(mode)))


def interpret(answer: str) -> Answer:
    return Answer.YES if answer.strip().lower() in {"y", "yes"} else Answer.NO


class ConsolePrompter:
    POLL_INTERVAL = 0.1

    def __init__(self, stdin: TextIO | None = None, stream: TextIO | None = None) -> None:
        self._stdin = stdin if stdin is not None else sys.stdin
        self._stream = stream if stream is not None else sys.stdout

    @property
    def interactive(self) -> bool:
        try:
            if not self._stdin.isatty():
                return False
            if sys.platform == "win32":
                return _is_windows_console(self._stdin.fileno())
            return True
        except (AttributeError, ValueError, OSError):
            return False

    def confirm(self, message: str, timeout: float, should_abort: Callable[[], bool]) -> Answer:
        self._stream.write(message)
        self._stream.flush()
        if sys.platform == "win32":
            result = self._read_windows(timeout, should_abort)
        else:
            result = self._read_posix(timeout, should_abort)
        if isinstance(result, Answer):
            self._stream.write("\n")
            self._stream.flush()
            return result
        return interpret(result)

    def _read_windows(self, timeout: float, should_abort: Callable[[], bool]) -> str | Answer:
        import msvcrt

        # Discard keys typed while waiting for the start time, so that a stray
        # earlier "y" or Enter is not taken as the answer.
        while msvcrt.kbhit():
            msvcrt.getwch()
        deadline = time.monotonic() + timeout
        buffer: list[str] = []
        while True:
            # msvcrt has no blocking read with a timeout, so poll the console.
            while msvcrt.kbhit():
                char = msvcrt.getwch()
                if char in ("\r", "\n"):
                    msvcrt.putwch("\n")
                    return "".join(buffer)
                if char == "\x03":
                    raise KeyboardInterrupt
                if char == "\x08":
                    if buffer:
                        buffer.pop()
                        for c in ("\b", " ", "\b"):
                            msvcrt.putwch(c)
                    continue
                if char in ("\x00", "\xe0"):
                    msvcrt.getwch()  # discard the second half of a special key
                    continue
                buffer.append(char)
                msvcrt.putwch(char)
            if should_abort():
                return Answer.ABORTED
            if time.monotonic() >= deadline:
                return Answer.TIMEOUT
            time.sleep(self.POLL_INTERVAL)

    def _read_posix(self, timeout: float, should_abort: Callable[[], bool]) -> str | Answer:
        import select

        deadline = time.monotonic() + timeout
        while True:
            ready, _, _ = select.select([self._stdin], [], [], self.POLL_INTERVAL)
            if ready:
                return self._stdin.readline()
            if should_abort():
                return Answer.ABORTED
            if time.monotonic() >= deadline:
                return Answer.TIMEOUT
