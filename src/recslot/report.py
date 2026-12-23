"""The state of recslot in a few lines, for someone who is not at the PC.

It names no file and no folder: the answer leaves the PC.
"""

import contextlib
import shutil
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from recslot.crop import JobState, JobStatus, format_duration
from recslot.detect import DEFAULT_INTERVAL, Detection, Recorder, detect_recording
from recslot.holders import file_holders
from recslot.i18n import t
from recslot.runner import format_bytes
from recslot.schedule import format_timedelta
from recslot.state import RunState, Status


@dataclass(frozen=True)
class Report:
    kind: str  # a kind of recslot.notify, for the colour
    title: str
    fields: tuple[tuple[str, str], ...] = ()


def recording_file_state(
    path: Path,
    recorder: Recorder,
    *,
    sleep: Callable[[float], None] = time.sleep,
    holders: Callable[[Path], list[str] | None] = file_holders,
) -> tuple[Detection, int | None]:
    """Whether the recording at ``path`` goes on, and its size."""
    try:
        before = path.stat().st_size
        sleep(DEFAULT_INTERVAL)
        size = path.stat().st_size
    except OSError:
        return Detection.UNKNOWN, None
    if size > before:
        return Detection.RECORDING_LIKELY, size
    # The recorder may write in larger steps than the interval.
    writers = holders(path)
    if writers is None:
        return Detection.UNKNOWN, size
    names = {name.lower() for name in writers}
    open_there = bool(names & recorder.processes) if recorder.processes else bool(names)
    return (Detection.RECORDING_LIKELY if open_there else Detection.NOT_DETECTED), size


def build_report(
    state: RunState | None,
    now: datetime,
    *,
    recorder: Recorder,
    recording_file: Path | None = None,
    watch_dir: Path | None = None,
    jobs: Sequence[JobStatus] = (),
    last_result: str = "",
    file_state: Callable[[Path, Recorder], tuple[Detection, int | None]] = recording_file_state,
    detector: Callable[..., Detection] = detect_recording,
    free_space: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free,
) -> Report:
    """Look at the recording (a few seconds) and describe everything that goes on."""
    kind = "complete"
    fields: list[tuple[str, str]] = []
    if state is None:
        title = t("report.idle")
        if last_result:
            fields.append((t("report.last"), last_result))
    else:
        title = t(f"report.{state.status}")
        fields.append((t("report.recorder"), state.describe_recorder()))
        fields.append((t("report.start"), _time(state.recording_started_at or state.start_at)))
        fields.append((t("report.stop"), _time(state.stop_at)))
        target = state.start_at if state.status is Status.WAITING else state.stop_at
        if state.status is not Status.STOPPING:
            key = "until_start" if state.status is Status.WAITING else "left"
            fields.append((t(f"report.{key}"), format_timedelta(target - now)))
    if state is not None and state.status is Status.RECORDING:
        size: int | None = None
        if recording_file is not None:
            detection, size = file_state(recording_file, recorder)
        elif state.records_itself:  # started with `recslot run`, which watches the recorder
            detection = Detection.UNKNOWN
        else:
            detection = detector(watch_dir, recorder=recorder)
        kind = "warn" if detection is Detection.NOT_DETECTED else "start"
        text = t(f"report.file.{detection}")
        if size is not None:
            text = t("report.file.size", text=text, size=format_bytes(size))
        fields.append((t("report.file.name"), text))
    processing = _processing(jobs)
    if processing:
        fields.append((t("report.processing"), processing))
    folder = recording_file.parent if recording_file is not None else watch_dir
    if folder is not None:
        with contextlib.suppress(OSError):  # a drive that is away now
            fields.append((t("report.free"), format_bytes(free_space(folder))))
    return Report(kind, title, tuple(fields))


def _time(value: datetime) -> str:
    return f"{value:%m/%d %H:%M:%S}"


def _processing(jobs: Sequence[JobStatus]) -> str:
    running = [job for job in jobs if job.state is JobState.RUNNING]
    waiting = sum(job.state is JobState.WAITING for job in jobs)
    if not running and not waiting:
        return ""
    text = t("report.jobs", running=len(running), waiting=waiting)
    if running and running[0].percent is not None and running[0].seconds_left is not None:
        left = format_duration(running[0].seconds_left)
        text += "\n" + t("gui.queue.progress", percent=running[0].percent, left=left)
    return text
