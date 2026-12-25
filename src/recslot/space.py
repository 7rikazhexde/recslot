"""Whether the disk has room for a recording."""

import shutil
from datetime import timedelta
from pathlib import Path

# Bytes a second before anything is measured: 28 Mbit/s, seen for a playing video with up to 60
# pictures a second. The real size depends on the picture and on the settings of the recorder.
TYPICAL_RATE = 28_000_000 / 8
# The size of a shorter recording says little about the rest of it.
MEASURE_AFTER = timedelta(seconds=60)
# Left free on top of the recording, as a full disk is a problem for the whole computer.
RESERVE = 1024**3


def free_space(folder: Path) -> int | None:
    """Bytes free where ``folder`` is or will be made; None if that cannot be told."""
    for place in (folder, *folder.parents):
        if place.is_dir():
            try:
                return shutil.disk_usage(place).free
            except OSError:
                return None
    return None


def rate_of(written: int, elapsed: timedelta) -> float:
    """Bytes a second of a recording so far, or the typical ones if it is too early to tell."""
    if written <= 0 or elapsed < MEASURE_AFTER:
        return TYPICAL_RATE
    return written / elapsed.total_seconds()


def space_needed(
    left: timedelta, *, joined: bool, rate: float = TYPICAL_RATE, written: int = 0
) -> int:
    """Bytes that must be free to record for ``left`` more.

    ``joined``: the recording is copied into a new file at the end, so for a moment all of it is
    there twice, ``written`` included.
    """
    growth = round(rate * max(0.0, left.total_seconds()))
    return growth + (written + growth if joined else 0) + RESERVE
