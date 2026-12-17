"""Keeping Windows awake while a reservation is active."""

import sys
from collections.abc import Generator
from contextlib import contextmanager

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


@contextmanager
def prevent_sleep() -> Generator[None, None, None]:
    """Prevent system sleep and display power-off until the block exits.

    Does nothing on platforms other than Windows.
    """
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
