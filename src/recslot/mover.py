"""Finding finished recordings in the recorder's folder, and moving them to ``--output``."""

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from recslot.clock import Clock
from recslot.detect import VIDEO_EXTENSIONS, is_recslot_output

DEFAULT_TIMEOUT = timedelta(seconds=60)
DEFAULT_POLL = 0.5
# A file must keep the same size this long before it counts as finished.
DEFAULT_SETTLE = timedelta(seconds=2)
MOVING_SUFFIX = ".recslot-moving"


def list_videos(directory: Path, skip: Path | None = None) -> set[Path]:
    """Recordings in ``directory`` and its subfolders, except those inside ``skip``.

    recslot's own crop/resize outputs are left out.
    """
    try:
        return {
            path
            for path in directory.rglob("*")
            if path.suffix.lower() in VIDEO_EXTENSIONS
            and path.is_file()
            and (skip is None or not path.is_relative_to(skip))
            # An output still being written (maybe by an earlier run) is not a recording.
            and not is_recslot_output(path, directory)
        }
    except OSError:
        return set()


def folder_inside(folder: Path, parent: Path) -> Path | None:
    """``folder`` if it is a subfolder of ``parent`` (not ``parent`` itself), else None.

    The output folder of ``--output`` may sit inside the recording folder; what is
    moved there must not be found again as a new recording.
    """
    try:
        inner, outer = folder.resolve(), parent.resolve()
    except OSError:
        return None
    return folder if inner != outer and inner.is_relative_to(outer) else None


@dataclass
class MoveResult:
    moved: list[tuple[Path, Path]] = field(default_factory=list)
    # New files that never became ready (still growing or still locked).
    pending: list[Path] = field(default_factory=list)


def unique_destination(directory: Path, name: str) -> Path:
    candidate = directory / name
    stem, suffix = Path(name).stem, Path(name).suffix
    index = 1
    while candidate.exists():
        candidate = directory / f"{stem} ({index}){suffix}"
        index += 1
    return candidate


def _try_move(source: Path, output_dir: Path) -> Path | None:
    """Move one file; return None if the recorder still holds it open."""
    probe = source.with_name(source.name + MOVING_SUFFIX)
    try:
        # Renaming in place fails while another process has the file open
        # without delete sharing, which tells us the recorder has let go of it.
        os.rename(source, probe)
    except PermissionError:
        return None
    destination = unique_destination(output_dir, source.name)
    try:
        shutil.move(probe, destination)
    except OSError:
        os.rename(probe, source)
        raise
    return destination


def _released(source: Path) -> Path | None:
    """Return ``source`` once the recorder has let go of it, else None (nothing is moved)."""
    probe = source.with_name(source.name + MOVING_SUFFIX)
    try:
        os.rename(source, probe)
    except PermissionError:
        return None
    os.rename(probe, source)
    return source


def move_new_recordings(
    watch_dir: Path,
    before: set[Path],
    output_dir: Path,
    clock: Clock,
    *,
    timeout: timedelta = DEFAULT_TIMEOUT,
    poll: float = DEFAULT_POLL,
    settle: timedelta = DEFAULT_SETTLE,
) -> MoveResult:
    """Wait for recordings that appeared since ``before`` to be finished, then move them."""
    output_dir.mkdir(parents=True, exist_ok=True)
    return _handle_new_recordings(
        watch_dir,
        before,
        lambda path: _try_move(path, output_dir),
        clock,
        timeout=timeout,
        poll=poll,
        settle=settle,
        skip=folder_inside(output_dir, watch_dir),
    )


def find_new_recordings(
    watch_dir: Path,
    before: set[Path],
    clock: Clock,
    *,
    timeout: timedelta = DEFAULT_TIMEOUT,
    poll: float = DEFAULT_POLL,
    settle: timedelta = DEFAULT_SETTLE,
) -> MoveResult:
    """Wait for recordings that appeared since ``before`` to be finished, leaving them in place.

    ``moved`` then pairs each finished file with itself.
    """
    return _handle_new_recordings(
        watch_dir, before, _released, clock, timeout=timeout, poll=poll, settle=settle
    )


def _handle_new_recordings(
    watch_dir: Path,
    before: set[Path],
    handle: Callable[[Path], Path | None],
    clock: Clock,
    *,
    timeout: timedelta,
    poll: float,
    settle: timedelta,
    skip: Path | None = None,
) -> MoveResult:
    result = MoveResult()
    deadline = clock.now() + timeout
    last_size: dict[Path, int] = {}
    stable_since: dict[Path, datetime] = {}
    while True:
        now = clock.now()
        new = sorted(list_videos(watch_dir, skip) - before)
        for path in new:
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size != last_size.get(path):
                last_size[path] = size
                stable_since[path] = now
                continue
            if size == 0 or now - stable_since[path] < settle:
                continue
            destination = handle(path)
            if destination is not None:
                result.moved.append((path, destination))
                # The destination may be in watch_dir too (--output inside it, or the
                # same folder): it is handled, not a new recording.
                before = before | {path, destination}
        remaining = sorted(list_videos(watch_dir, skip) - before)
        if result.moved and not remaining:
            return result
        if now >= deadline:
            result.pending = remaining
            return result
        clock.sleep(poll)
