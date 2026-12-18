"""The list of videos being processed: the running one, the waiting ones, the finished ones."""

from collections.abc import Callable
from pathlib import Path

import flet as ft

from recslot.crop import JobState, JobStatus, format_duration
from recslot.home import hide_home
from recslot.i18n import t

_ICONS = {
    JobState.WAITING: (ft.Icons.HOURGLASS_EMPTY, ft.Colors.ON_SURFACE_VARIANT),
    JobState.RUNNING: (ft.Icons.MOVIE_EDIT, ft.Colors.PRIMARY),
    JobState.DONE: (ft.Icons.CHECK_CIRCLE, ft.Colors.PRIMARY),
    JobState.FAILED: (ft.Icons.ERROR, ft.Colors.ERROR),
    JobState.CANCELLED: (ft.Icons.CANCEL, ft.Colors.ON_SURFACE_VARIANT),
}

# The running video with its bar, and the padding of the box.
ONE_ROW_HEIGHT = 56


def in_display_order(jobs: list[JobStatus]) -> list[JobStatus]:
    """Running, then waiting in their order, then finished with the latest first."""
    running = [job for job in jobs if job.state is JobState.RUNNING]
    waiting = [job for job in jobs if job.state is JobState.WAITING]
    finished = [job for job in jobs if job.state.finished]
    return running + waiting + finished[::-1]


def title_text(jobs: list[JobStatus]) -> str:
    running = sum(job.state is JobState.RUNNING for job in jobs)
    waiting = sum(job.state is JobState.WAITING for job in jobs)
    if not running and not waiting:
        return t("gui.queue.title")
    return t("gui.queue.title_active", running=running, waiting=waiting)


def state_text(job: JobStatus) -> str:
    """The short text at the end of a job's line."""
    if job.state is JobState.RUNNING:
        if job.percent is None:
            return t("gui.queue.running")
        if job.seconds_left is None:
            return f"{job.percent} %"
        left = format_duration(job.seconds_left)
        return t("gui.queue.progress", percent=job.percent, left=left)
    if job.state is JobState.DONE and job.result is not None:
        # At least a second: "0:00" looks as if nothing had been done.
        return t("gui.queue.done", time=format_duration(max(1.0, job.result.seconds)))
    return t(f"gui.queue.{job.state.value}")


class _Row:
    """One job; its controls are kept and updated, so that the list does not flicker."""

    def __init__(self, job: JobStatus, on_open: Callable[[Path], None]) -> None:
        self.icon = ft.Icon(ft.Icons.HOURGLASS_EMPTY, size=16)
        self.state = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.folder = ft.IconButton(
            ft.Icons.FOLDER_OPEN,
            icon_size=16,
            tooltip=t("gui.queue.open_folder"),
            visible=False,
            on_click=lambda e: on_open(job.job.output),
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
                        ft.Text(
                            job.job.source.name,
                            size=13,
                            expand=True,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            tooltip=hide_home(str(job.job.source)),
                        ),
                        self.state,
                        self.folder,
                    ],
                    spacing=8,
                    height=28,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.bar,
                self.error,
            ],
            spacing=2,
        )

    def show(self, job: JobStatus) -> None:
        self.icon.icon, self.icon.color = _ICONS[job.state]
        self.state.value = state_text(job)
        self.folder.visible = job.state is JobState.DONE
        self.bar.visible = job.state is JobState.RUNNING
        self.bar.value = None if job.percent is None else job.percent / 100
        failed = job.state is JobState.FAILED and job.result is not None
        self.error.visible = failed
        if failed and job.result is not None:
            self.error.value = hide_home(" ".join(job.result.error.split()))
            self.error.tooltip = self.error.value


class QueueView:
    def __init__(self, on_open: Callable[[Path], None], on_clear: Callable[[], None]) -> None:
        self._on_open = on_open
        self._rows: dict[int, _Row] = {}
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
            padding=10,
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

    def show(self, jobs: list[JobStatus], log_open: bool, short: bool = False) -> None:
        ordered = in_display_order(jobs)
        rows: dict[int, _Row] = {}
        for job in ordered:
            row = self._rows.get(job.number) or _Row(job, self._on_open)
            row.show(job)
            rows[job.number] = row
        if list(rows) != list(self._rows):
            self.list.controls = [row.control for row in rows.values()]
        self._rows = rows

        self.title.value = title_text(jobs)
        self.clear_button.visible = any(job.state.finished for job in jobs)
        self.empty.visible = not jobs
        self.list.visible = bool(jobs)
        # An open log gets the room an empty list does not need, and on a short window
        # all but the first line, which is the running video.
        fills = not log_open or (bool(jobs) and not short)
        self.box.height = ONE_ROW_HEIGHT if jobs and not fills else None
        self.box.expand = fills
        self.control.expand = 2 if fills else None
