"""The sound a Linux PC plays, taken with ffmpeg from the sound server.

PipeWire, the sound server of Ubuntu, answers like PulseAudio. The sound is that of everything
that plays: which program it comes from is not told apart.
"""

import contextlib
import os
import subprocess
import threading
import time

from recslot.childjob import tied
from recslot.loopback import CHANNELS, FRAME_BYTES, RATE, LoopbackError, OnSound

# The name the server itself gives to what goes to the speakers.
SOURCE = "@DEFAULT_MONITOR@"
_PIECE = RATE // 50 * FRAME_BYTES  # 20 ms
START_TIMEOUT = 3.0


class PulseCapture:
    """Hands the sound of the PC to ``on_sound``. Made to stand in for LoopbackCapture."""

    def __init__(self, ffmpeg: str, on_sound: OnSound, source: str = SOURCE) -> None:
        self._command = [
            ffmpeg,
            *("-hide_banner", "-loglevel", "error", "-nostdin"),
            *("-f", "pulse", "-sample_rate", str(RATE), "-channels", str(CHANNELS)),
            *("-fragment_size", str(_PIECE), "-i", source),
            *("-f", "s16le", "-flush_packets", "1", "pipe:1"),
        ]
        self._on_sound = on_sound
        self._process: subprocess.Popen[bytes] | None = None
        self._thread: threading.Thread | None = None
        self._first = threading.Event()

    def start(self) -> None:
        """Start the capture; raises LoopbackError if there is no sound to take."""
        self._process = subprocess.Popen(
            tied(self._command),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        self._thread = threading.Thread(
            target=self._read, args=(self._process,), name="recslot-sound", daemon=True
        )
        self._thread.start()
        # The server may send nothing while nothing plays. That is no error.
        self._first.wait(START_TIMEOUT)
        if self._process.poll() is not None:
            _, errors = self._process.communicate()
            lines = errors.decode("utf-8", "replace").strip().splitlines()
            raise LoopbackError(lines[-1] if lines else "ffmpeg ended")

    def stop(self) -> None:
        process = self._process
        if process is None:
            return
        with contextlib.suppress(OSError):
            process.kill()
        process.wait()
        if self._thread is not None:
            self._thread.join(5)
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()

    def _read(self, process: "subprocess.Popen[bytes]") -> None:
        assert process.stdout is not None
        source = process.stdout.fileno()
        rest = b""
        while True:
            try:
                data = os.read(source, 1 << 16)
            except OSError:
                data = b""
            if not data:
                self._first.set()
                return
            now = time.perf_counter()
            data = rest + data
            whole = len(data) // FRAME_BYTES * FRAME_BYTES
            data, rest = data[:whole], data[whole:]
            self._on_sound(now - whole / FRAME_BYTES / RATE, data)
            self._first.set()
