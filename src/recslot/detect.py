"""Estimating whether a recording is in progress by watching video files grow."""

import re
import time
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from recslot.crop import (
    BATCH_FOLDER,
    CROP_RESIZE_SUFFIX,
    CROP_SUFFIX,
    RESIZE_FOLDER,
    RESIZE_SUFFIX,
)

VIDEO_EXTENSIONS = frozenset({".mp4", ".mkv", ".mov", ".flv"})
DEFAULT_INTERVAL = 3.0
# Only the newest few files matter: an active recording is always among the
# most recently modified ones.
DEFAULT_CANDIDATES = 3


# What crop/resize writes: name_crop.mp4, name_resize.mp4, name_crop_resize.mp4, and
# name_crop_2.mp4 and so on when the name is taken (crop.unique_path).
_OUTPUT_STEM = re.compile(
    r"(?:{})(?:_\d+)?$".format(
        "|".join(re.escape(s) for s in (CROP_RESIZE_SUFFIX, CROP_SUFFIX, RESIZE_SUFFIX))
    )
)
_OUTPUT_FOLDERS = frozenset({BATCH_FOLDER, RESIZE_FOLDER})


def is_recslot_output(path: Path, root: Path) -> bool:
    """Whether ``path`` (under ``root``) is a video that recslot's crop/resize writes.

    Such a file grows while ffmpeg writes it, possibly from an earlier run or a
    closed GUI; it must not be taken for a recording.
    """
    if _OUTPUT_STEM.search(path.stem):
        return True
    try:
        folders = path.relative_to(root).parts[:-1]
    except ValueError:
        folders = ()
    return any(folder.lower() in _OUTPUT_FOLDERS for folder in folders)


class Detection(StrEnum):
    RECORDING_LIKELY = "recording_likely"
    NOT_DETECTED = "not_detected"
    UNKNOWN = "unknown"


def _recent_video_sizes(directory: Path, limit: int | None) -> dict[Path, int]:
    entries: list[tuple[float, Path, int]] = []
    for path in directory.rglob("*"):
        if path.suffix.lower() not in VIDEO_EXTENSIONS or is_recslot_output(path, directory):
            continue
        try:
            # Path.stat() opens the file on Windows and so reports the live size,
            # unlike directory-listing data which can lag behind for open files.
            stat = path.stat()
        except OSError:
            continue
        if path.is_file():
            entries.append((stat.st_mtime, path, stat.st_size))
    entries.sort(key=lambda entry: entry[0], reverse=True)
    return {path: size for _, path, size in entries[:limit]}


def detect_recording(
    watch_dir: Path | None,
    interval: float = DEFAULT_INTERVAL,
    sleep: Callable[[float], None] = time.sleep,
    limit: int = DEFAULT_CANDIDATES,
) -> Detection:
    if watch_dir is None or not watch_dir.is_dir():
        return Detection.UNKNOWN
    try:
        # Record every file first so that a file entering the newest few later is
        # compared with its real earlier size rather than treated as new.
        before = _recent_video_sizes(watch_dir, None)
        sleep(interval)
        after = _recent_video_sizes(watch_dir, limit)
    except OSError:
        return Detection.UNKNOWN

    for path, size in after.items():
        # A file that newly appeared with content also counts as growing.
        if size > before.get(path, 0):
            return Detection.RECORDING_LIKELY
    return Detection.NOT_DETECTED
