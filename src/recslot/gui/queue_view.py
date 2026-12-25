"""The list of videos: the one being recorded, then those being processed, waiting or finished."""

import functools
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import flet as ft

from recslot.crop import JobState, JobStatus, format_duration
from recslot.home import hide_home
from recslot.i18n import t
from recslot.runner import format_size

_ICONS = {
    JobState.WAITING: (ft.Icons.HOURGLASS_EMPTY, ft.Colors.ON_SURFACE_VARIANT),
    JobState.RUNNING: (ft.Icons.MOVIE_EDIT, ft.Colors.PRIMARY),
    JobState.DONE: (ft.Icons.CHECK_CIRCLE, ft.Colors.PRIMARY),
    JobState.FAILED: (ft.Icons.ERROR, ft.Colors.ERROR),
    JobState.CANCELLED: (ft.Icons.CANCEL, ft.Colors.ON_SURFACE_VARIANT),
}

# The box is as tall as its rows, up to MAX_HEIGHT (about four of them); then it scrolls.
PADDING = 10
ROW_HEIGHT = 28
ROW_SPACING = 6
BAR_HEIGHT = 6
ERROR_HEIGHT = 20
MAX_HEIGHT = 170
# On a short window with the log open: the running video only.
SHORT_MAX_HEIGHT = 56


class RecordingState(Enum):
    RECORDING = "recording"
    SAVING = "saving"  # the stop hotkey is sent; the file is being checked and moved
    RECORDED = "recorded"
    STOPPED = "stopped"  # stopped before its time; recorded up to there
    NOT_STOPPED = "not_stopped"  # the stop hotkey could not be sent

    @property
    def finished(self) -> bool:
        return self not in (RecordingState.RECORDING, RecordingState.SAVING)


_RECORDING_ICONS = {
    RecordingState.RECORDING: (ft.Icons.FIBER_MANUAL_RECORD, ft.Colors.RED),
    RecordingState.SAVING: (ft.Icons.SAVE, ft.Colors.ON_SURFACE_VARIANT),
    RecordingState.RECORDED: (ft.Icons.VIDEOCAM, ft.Colors.ON_SURFACE_VARIANT),
    RecordingState.STOPPED: (ft.Icons.VIDEOCAM, ft.Colors.ON_SURFACE_VARIANT),
    RecordingState.NOT_STOPPED: (ft.Icons.WARNING, ft.Colors.ERROR),
}


@dataclass(frozen=True)
class Recording:
    """The file of the current recording or of an earlier one."""

    path: Path
    state: RecordingState
    growing: Path | None = None  # while it is not yet saved under its name


def box_height(jobs: list[JobStatus], limit: int, recordings: int = 0) -> int:
    rows = len(jobs) + recordings
    content = (
        sum(
            ROW_HEIGHT
            + (BAR_HEIGHT if job.state is JobState.RUNNING else 0)
            + (ERROR_HEIGHT if job.state is JobState.FAILED else 0)
            for job in jobs
        )
        + ROW_HEIGHT * recordings
    )
    return min(limit, content + ROW_SPACING * (rows - 1) + 2 * PADDING)


def title_text(jobs: list[JobStatus]) -> str:
    running = sum(job.state is JobState.RUNNING for job in jobs)
    waiting = sum(job.state is JobState.WAITING for job in jobs)
    if not running and not waiting:
        return t("gui.queue.title")
    return t("gui.queue.title_active", running=running, waiting=waiting)


def state_text(job: JobStatus, size: str = "") -> str:
    """The short text at the end of a job's line; ``size`` is that of its output."""
    if job.state is JobState.RUNNING:
        if job.percent is None:
            return t("gui.queue.running")
        if job.seconds_left is None:
            return f"{job.percent} %"
        left = format_duration(job.seconds_left)
        return t("gui.queue.progress", percent=job.percent, left=left)
    if job.state is JobState.DONE:
        return t("gui.queue.done", size=size)
    return t(f"gui.queue.{job.state.value}")


class _Row:
    """One video; its controls are kept and updated, so that the list does not flicker."""

    def __init__(
        self,
        source: Path,
        output: Path,
        on_open: Callable[[Path], None],
        on_copy: Callable[[str], Awaitable[None]],
        on_cancel: Callable[[], None] | None = None,
    ) -> None:
        # The name of the saved file. Its end tells the results of one recording apart, so a
        # narrow window shortens only the part before it.
        self.name = output.name
        self.path = output
        head = source.stem if output.name.startswith(source.stem) else output.stem
        self.size = ""  # of the recording or the output, kept once the file is gone
        self.icon = ft.Icon(ft.Icons.HOURGLASS_EMPTY, size=16)
        self.state = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.head = ft.Text(
            head,
            size=13,
            expand=True,
            expand_loose=True,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self.ending = ft.Text(self.name.removeprefix(head), size=13, no_wrap=True)

        async def copy(e: ft.TapEvent[ft.GestureDetector]) -> None:
            await on_copy(self.name)

        # Only as wide as the name, so that a click beside it does nothing.
        self.name_area = ft.GestureDetector(
            content=ft.Row([self.head, self.ending], spacing=0, tight=True),
            mouse_cursor=ft.MouseCursor.CLICK,
            on_tap=copy,
            expand=True,
            expand_loose=True,
        )
        self.file_button = ft.IconButton(
            ft.Icons.VIDEO_FILE_OUTLINED,
            icon_size=16,
            tooltip=t("gui.queue.show_file", name=output.name),
            visible=False,
            on_click=lambda e: on_open(output),
            style=ft.ButtonStyle(padding=4),
            width=28,
            height=28,
        )
        self._show_file(exists=False, finished=False)
        # In the place of the file button, which shows only once the job is done.
        self.cancel_button = ft.IconButton(
            ft.Icons.CLOSE,
            icon_size=16,
            tooltip=t("gui.queue.cancel"),
            visible=False,
            on_click=lambda e: on_cancel() if on_cancel is not None else None,
            style=ft.ButtonStyle(padding=4),
            width=28,
            height=28,
        )
        # value None: a moving bar, for a job whose progress is unknown.
        self.bar = ft.ProgressBar(value=None, visible=False, border_radius=4)
        self.error = ft.Text(
            "",
            size=12,
            color=ft.Colors.ERROR,
            visible=False,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self.control = ft.Column(
            [
                ft.Row(
                    [
                        self.icon,
                        ft.Row([self.name_area], expand=True),
                        self.state,
                        self.file_button,
                        self.cancel_button,
                    ],
                    spacing=8,
                    height=ROW_HEIGHT,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.bar,
                self.error,
            ],
            spacing=2,
        )

    def _show_file(self, exists: bool, finished: bool) -> None:
        """Offer the file of a finished row, or say that the user deleted or moved it.

        recslot cannot tell the two apart, nor where the file went.
        """
        self.file_button.visible = finished and exists
        gone = finished and not exists
        self.state.tooltip = t("gui.queue.file_gone") if gone else None
        about = f"{t('gui.queue.file_gone')}\n{self.name}" if gone else hide_home(str(self.path))
        self.name_area.tooltip = f"{about}\n{t('gui.queue.copy_name')}"

    def show_job(self, job: JobStatus) -> None:
        self.icon.icon, self.icon.color = _ICONS[job.state]
        done = job.state is JobState.DONE
        exists = done and job.job.output.is_file()
        if exists and not self.size:
            self.size = format_size(job.job.output)
        self.state.value = state_text(job, self.size or "?")
        self._show_file(exists, done)
        self.cancel_button.visible = not job.state.finished
        self.bar.visible = job.state is JobState.RUNNING
        self.bar.value = None if job.percent is None else job.percent / 100
        failed = job.state is JobState.FAILED and job.result is not None
        self.error.visible = failed
        if failed and job.result is not None:
            self.error.value = hide_home(" ".join(job.result.error.split()))
            self.error.tooltip = self.error.value

    def show_recording(self, recording: Recording) -> None:
        self.icon.icon, self.icon.color = _RECORDING_ICONS[recording.state]
        exists = recording.path.is_file()
        file = recording.path if exists else recording.growing
        if file is not None and file.is_file():
            # --output moves it away, possibly before the run ends
            self.size = format_size(file)
        if self.size:
            self.state.value = t(f"gui.queue.{recording.state.value}", size=self.size)
        self._show_file(exists, recording.state.finished)


class QueueView:
    def __init__(
        self,
        on_open: Callable[[Path], None],
        on_clear: Callable[[], None],
        on_cancel: Callable[[JobStatus], None],
        on_copy: Callable[[str], Awaitable[None]],
    ) -> None:
        self._on_open = on_open
        self._on_copy = on_copy
        self._on_cancel = on_cancel
        self._rows: dict[int | Path, _Row] = {}
        # The finished rows, in the order in which they finished.
        self._finished: list[int | Path] = []
        self.title = ft.Text(t("gui.queue.title"), size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.clear_button = ft.TextButton(
            t("gui.queue.clear"),
            tooltip=t("gui.queue.clear_tooltip"),
            visible=False,
            on_click=lambda e: on_clear(),
        )
        self.empty = ft.Text(t("gui.queue.empty"), size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.list = ft.ListView([], spacing=6, expand=True, visible=False)
        self.box = ft.Container(
            content=ft.Column([self.empty, self.list], spacing=0),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border_radius=12,
            padding=PADDING,
        )
        self.control = ft.Column(
            [
                ft.Row(
                    [self.title, ft.Container(expand=True), self.clear_button],
                    height=32,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.box,
            ],
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def show(
        self, jobs: list[JobStatus], recordings: Sequence[Recording] = (), short: bool = False
    ) -> None:
        """Update the list; ``short`` leaves it room for little more than one line.

        The current recording, the running job, those waiting in their order, then
        everything finished with the latest first.
        """
        shown: dict[int | Path, _Row] = {}
        for recording in recordings:
            path = recording.path
            shown[path] = self._rows.get(path) or _Row(path, path, self._on_open, self._on_copy)
            shown[path].show_recording(recording)
        for job in jobs:
            row = self._rows.get(job.number)
            if row is None:
                cancel = functools.partial(self._on_cancel, job)
                row = _Row(job.job.source, job.job.output, self._on_open, self._on_copy, cancel)
            row.show_job(job)
            shown[job.number] = row

        ended: list[int | Path] = [item.path for item in recordings if item.state.finished]
        ended += [job.number for job in jobs if job.state.finished]
        self._finished = [key for key in self._finished if key in ended]
        self._finished += [key for key in ended if key not in self._finished]
        order: list[int | Path] = [item.path for item in recordings if not item.state.finished]
        order += [job.number for job in jobs if job.state is JobState.RUNNING]
        order += [job.number for job in jobs if job.state is JobState.WAITING]
        rows = {key: shown[key] for key in order + self._finished[::-1]}
        if list(rows) != list(self._rows):
            self.list.controls = [row.control for row in rows.values()]
        self._rows = rows

        self.title.value = title_text(jobs)
        self.clear_button.visible = bool(ended)
        self.empty.visible = not rows
        self.list.visible = bool(rows)
        limit = SHORT_MAX_HEIGHT if short else MAX_HEIGHT
        self.box.height = box_height(jobs, limit, len(recordings)) if rows else None
