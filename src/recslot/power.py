"""Keeping the computer awake while a reservation is active."""

import contextlib
import os
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager

from recslot.portal import awake

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

CAFFEINATE = "/usr/bin/caffeinate"  # part of macOS


@contextmanager
def prevent_sleep() -> Generator[None, None, None]:
    """Prevent system sleep and display power-off until the block exits.

    For Windows, macOS and Linux desktops with a portal. A closed lid still puts a laptop to sleep.
    """
    if sys.platform == "darwin":
        with _caffeinate():
            yield
        return
    if sys.platform.startswith("linux"):
        with awake():
            yield
        return
    if sys.platform != "win32":
        yield
        return

    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    set_state = kernel32.SetThreadExecutionState
    set_state.argtypes = (ctypes.c_uint32,)
    set_state.restype = ctypes.c_uint32

    set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
    try:
        yield
    finally:
        set_state(ES_CONTINUOUS)


@contextmanager
def _caffeinate() -> Generator[None, None, None]:
    process = None
    with contextlib.suppress(OSError):  # a recording that may be cut short is better than none
        process = subprocess.Popen(
            # -d: the display, -i: the Mac; -w: ends with recslot, even if that is killed.
            [CAFFEINATE, "-d", "-i", "-w", str(os.getpid())],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            # Ctrl+C in the terminal must not end it before the recording is saved.
            start_new_session=True,
        )
    try:
        yield
    finally:
        if process is not None:
            process.terminate()
            process.wait()
