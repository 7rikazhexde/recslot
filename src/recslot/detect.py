"""Estimating whether a recording is in progress by watching video files grow."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from recslot.crop import (
    BATCH_FOLDER,
    CROP_RESIZE_SUFFIX,
    CROP_SUFFIX,
    RESIZE_FOLDER,
    RESIZE_SUFFIX,
)
from recslot.holders import file_holders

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


# NVIDIA App names a recording after the captured app and the time it started,
# e.g. "Desktop 2026.12.17 - 22.11.46.01.mp4" (Instant Replay adds ".DVR").
NVIDIA_NAME_PATTERN = r"\d{4}\.\d{2}\.\d{2} - \d{2}\.\d{2}\.\d{2}\.\d{2}"
# The NVIDIA App program that keeps a recording open while it writes it.
NVIDIA_PROCESSES = ("nvcontainer.exe",)


@dataclass(frozen=True)
class Recorder:
    """Which growing videos count as a recording of the recorder.

    ``name_pattern`` (searched in the file name without its extension) keeps only
    the recorder's file names; None takes any name. ``processes`` (lower-case
    program names) keeps only files that one of them has open; empty takes any
    writer. A file whose writers cannot be found out still counts, so a failed
    lookup never hides a recording.
    """

    name_pattern: re.Pattern[str] | None = None
    processes: frozenset[str] = frozenset()

    def takes_name(self, path: Path) -> bool:
        return self.name_pattern is None or self.name_pattern.search(path.stem) is not None


ANY_RECORDER = Recorder()
NVIDIA_RECORDER = Recorder(re.compile(NVIDIA_NAME_PATTERN), frozenset(NVIDIA_PROCESSES))

# Called with a growing video that is not counted and the programs writing it.
IgnoreReporter = Callable[[Path, list[str]], None]


class Detection(StrEnum):
    RECORDING_LIKELY = "recording_likely"
    NOT_DETECTED = "not_detected"
    UNKNOWN = "unknown"


def _recent_video_sizes(directory: Path, limit: int | None, recorder: Recorder) -> dict[Path, int]:
    entries: list[tuple[float, Path, int]] = []
    for path in directory.rglob("*"):
        if (
            path.suffix.lower() not in VIDEO_EXTENSIONS
            or is_recslot_output(path, directory)
            or not recorder.takes_name(path)
        ):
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
    recorder: Recorder = ANY_RECORDER,
    holders: Callable[[Path], list[str] | None] = file_holders,
    on_ignore: IgnoreReporter | None = None,
) -> Detection:
    if watch_dir is None or not watch_dir.is_dir():
        return Detection.UNKNOWN
    try:
        # Record every file first so that a file entering the newest few later is
        # compared with its real earlier size rather than treated as new.
        before = _recent_video_sizes(watch_dir, None, recorder)
        sleep(interval)
        after = _recent_video_sizes(watch_dir, limit, recorder)
    except OSError:
        return Detection.UNKNOWN

    for path, size in after.items():
        # A file that newly appeared with content also counts as growing.
        if size <= before.get(path, 0):
            continue
        if not recorder.processes:
            return Detection.RECORDING_LIKELY
        writers = holders(path)
        if writers is None or recorder.processes & {name.lower() for name in writers}:
            return Detection.RECORDING_LIKELY
        if on_ignore is not None:
            on_ignore(path, writers)
    return Detection.NOT_DETECTED
