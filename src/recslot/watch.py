"""Watching the recording of a reservation, to notice when it stops by itself.

The hotkey only toggles the recorder: sent after the recording has already stopped, the
stop hotkey would start a new one that nothing stops.
"""

from collections.abc import Callable
from datetime import datetime
from enum import Enum
from pathlib import Path

from recslot.detect import NVIDIA_RECORDER, Recorder
from recslot.holders import file_holders
from recslot.mover import list_videos


class Watched(Enum):
    ONGOING = "ongoing"  # the recorder has the file open
    STOPPED = "stopped"  # the recorder let go of the file, which does not grow
    # The recorder does not seem to have the file open, but it changed since the last check: its
    # last part was written just before it stopped, or another program than expected writes it.
    CHANGED = "changed"
    MISSING = "missing"  # no file of this recording
    UNKNOWN = "unknown"  # cannot tell


class RecordingWatch:
    """The files that appeared in ``directory`` since ``before``, as the recorder writes them.

    One STOPPED is not proof, as the first check has no earlier size to compare with: only
    two in a row, some seconds apart, say that the recording is over.
    """

    def __init__(
        self,
        directory: Path,
        before: set[Path],
        *,
        recorder: Recorder = NVIDIA_RECORDER,
        holders: Callable[[Path], list[str] | None] | None = None,
    ) -> None:
        self._directory = directory
        self._before = before
        self._recorder = recorder
        self._holders = holders or file_holders
        self._sizes: dict[Path, int] = {}
        self._last_written: float | None = None

    def check(self) -> Watched:
        if not self._directory.is_dir():
            return Watched.UNKNOWN
        sizes: dict[Path, int] = {}
        written: list[float] = []
        for path in list_videos(self._directory) - self._before:
            if not self._recorder.takes_name(path):
                continue
            try:
                stat = path.stat()
            except OSError:
                return Watched.UNKNOWN
            sizes[path] = stat.st_size
            written.append(stat.st_mtime)
        earlier, self._sizes = self._sizes, sizes
        if not sizes:
            return Watched.MISSING
        self._last_written = max(written)

        unknown = changed = False
        for path, size in sizes.items():
            writers = self._holders(path)
            if writers is not None and self._is_recorder(writers):
                return Watched.ONGOING
            unknown = unknown or writers is None
            changed = changed or size != earlier.get(path, size)
        if unknown:
            return Watched.UNKNOWN
        return Watched.CHANGED if changed else Watched.STOPPED

    def _is_recorder(self, writers: list[str]) -> bool:
        if not self._recorder.processes:
            return bool(writers)
        return bool(self._recorder.processes & {name.lower() for name in writers})

    @property
    def written(self) -> int:
        """The size of the recording in bytes, as seen by the last check."""
        return sum(self._sizes.values())

    @property
    def stopped_at(self) -> datetime | None:
        """When the recording was last written, as seen by the last check."""
        if self._last_written is None:
            return None
        return datetime.fromtimestamp(self._last_written).astimezone()
