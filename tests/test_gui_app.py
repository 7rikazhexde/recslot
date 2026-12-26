"""The window's behavior on a fake page: no Flet client is started. A fake session stands in for the
reservation, and a real crop queue runs a fake ffmpeg that ends only when the test says so. The
bot is faked too, with a made up token and user.
"""

import asyncio
import threading
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar

import pytest

pytest.importorskip("flet")

import flet as ft

from recslot.config import Config, parse_config
from recslot.crop import (
    CropJob,
    Cropper,
    CropQueue,
    CropRect,
    JobState,
    JobStatus,
    Printer,
)
from recslot.discord_bot import ENV_BOT_TOKEN, BotSettings, BotState
from recslot.gui.app import SELECTOR_WIDTH, RecslotApp
from recslot.gui.queue_view import (
    BAR_HEIGHT,
    MAX_HEIGHT,
    ROW_HEIGHT,
    Recording,
    RecordingState,
    box_height,
    state_text,
)
from recslot.gui.session import ConfirmRequest, FormError, FormValues, Progress
from recslot.home import hide_home
from recslot.i18n import t
from recslot.notify import ENV_WEBHOOK_URL
from recslot.runner import Outcome
from recslot.state import Status

CONFIG = parse_config(
    {"crop": {"presets": {"player": "640:360:100:50"}}, "resize": {"width": 640}},
    "config.toml",
)


class FakeWindow:
    def __init__(self) -> None:
        self.width: float = 1000
        self.height: float = 960
        self.destroyed = False

    async def destroy(self) -> None:
        self.destroyed = True


class FakePage:
    def __init__(self) -> None:
        self.window = FakeWindow()
        self.width: float | None = None
        self.height: float | None = None
        self.controls: list[ft.Control] = []
        self.dialogs: list[Any] = []
        self.platform_brightness = ft.Brightness.LIGHT
        self.tasks: list[Callable[[], Any]] = []
        self.theme_mode: ft.ThemeMode | None = None

    def add(self, *controls: ft.Control) -> None:
        self.controls += controls

    def update(self) -> None:
        pass

    def run_task(self, handler: Callable[[], Any]) -> None:
        self.tasks.append(handler)  # started by the real page; kept here to look at

    def show_dialog(self, dialog: object) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> object:
        return self.dialogs.pop()


class FakeSession:
    """Stands in for RunSession; the crop queue is a real one."""

    def __init__(self, crop_queue: CropQueue) -> None:
        self.crop_queue = crop_queue
        self.running = False
        self.error: str | None = None
        self.started: list[FormValues] = []
        self.processed: list[tuple[str, str, str]] = []
        self.calls: list[str] = []
        self.shown = Progress(None, None, None, None)
        self.recording_file: Path | None = None
        self.growing: Path | None = None
        self.earlier_recordings: list[Path] = []
        self.recording_outcomes: dict[Path, Outcome] = {}

    def start(self, form: FormValues) -> None:
        if self.error:
            raise FormError(self.error)
        self.started.append(form)
        self.running = True

    def stop(self) -> None:
        self.calls.append("stop")

    def wait(self, timeout: float | None = None) -> None:
        self.calls.append("wait")
        self.running = False

    def progress(self) -> Progress:
        return self.shown

    def process_videos(self, target: str, preset: str, width: str, notifier: object) -> int:
        if self.error:
            raise FormError(self.error)
        self.processed.append((target, preset, width))
        return 2

    def update_config(self, config: Config) -> None:
        self.calls.append("update_config")


class Ffmpeg:
    """A crop queue whose "ffmpeg" ends only when the test says so."""

    def __init__(self) -> None:
        self.release = threading.Event()
        self.started = threading.Event()
        self.code = 0
        self.queue = CropQueue(self._cropper)

    def _cropper(self, echo: Printer) -> Cropper:
        cropper = Cropper(ffmpeg="ffmpeg", prober=lambda path: None, echo=echo, show_commands=False)

        def run(command: object) -> int:
            self.started.set()
            while not self.release.wait(0.01):
                if cropper.control is not None and cropper.control.cancelled:
                    cropper.control.finish(1, False)
                    return 1
            return self.code

        cropper.runner = run
        return cropper

    def submit(self, folder: Path, name: str, log: Printer = lambda line: None) -> None:
        job = CropJob(folder / name, folder / f"out_{name}", CropRect(640, 360, 0, 0))
        self.queue.submit(job, log, lambda result: None)


@pytest.fixture
def ffmpeg() -> Iterator[Ffmpeg]:
    fake = Ffmpeg()
    yield fake
    fake.release.set()
    assert fake.queue.wait(60)


class App:
    """RecslotApp with the fakes it runs on."""

    def __init__(self, ffmpeg: Ffmpeg, config_path: Path) -> None:
        self.page = FakePage()
        self.app = RecslotApp(self.page, CONFIG, None, config_path)  # type: ignore[arg-type]
        self.session = FakeSession(ffmpeg.queue)
        self.app.session = self.session  # type: ignore[assignment]

    @property
    def shown_log(self) -> str:
        return "".join(span.text or "" for span in self.app.log_text.spans or [])

    def press(self, button: Any) -> None:
        button.on_click(SimpleNamespace(control=button))

    def dialog_button(self, label: str) -> Callable[[], None]:
        dialog = self.page.dialogs[-1]
        button = next(action for action in dialog.actions if action.content == label)

        def press() -> None:
            result = button.on_click(SimpleNamespace(control=button))
            if asyncio.iscoroutine(result):
                asyncio.run(result)

        return press

    def close_window(self) -> None:
        event = SimpleNamespace(type=ft.WindowEventType.CLOSE)
        asyncio.run(self.app._on_window_event(event))  # type: ignore[arg-type]


@pytest.fixture
def app(ffmpeg: Ffmpeg, tmp_path: Path) -> App:
    return App(ffmpeg, tmp_path / "config.toml")


class TestStartAndStopChoice:
    def test_each_choice_shows_its_field(self, app: App) -> None:
        """Checks: the start and stop choices, at first and after choosing a start time and an end
            time.
        Expected: only the duration at first; then the start and end time fields, without the
            duration.
        """
        gui = app.app
        assert not gui.start_time.visible
        assert gui.duration.visible
        assert not gui.end_time.visible

        gui.start_mode.selected = ["time"]
        gui.stop_mode.selected = ["end"]
        gui._on_mode_change(SimpleNamespace())  # type: ignore[arg-type]

        assert gui.start_time.visible
        assert not gui.duration.visible
        assert gui.end_time.visible

    def test_the_fields_show_how_their_text_is_read(self, app: App) -> None:
        """Checks: an end time of 24:01, then 0:01, after a start of 23:59:59.
        Expected: 24:01 is marked as an error with a red border and a tip; 0:01 is marked as the
            next day.
        """
        gui = app.app
        gui.start_mode.selected = ["time"]
        gui.stop_mode.selected = ["end"]
        gui.start_time.value = "23:59:59"
        end = t("gui.form.end_time")

        gui.end_time.value = "24:01"
        gui._drain()
        assert gui.end_time.label == t("gui.form.mark_error", name=end)
        assert gui.end_time.border_color == ft.Colors.ERROR
        assert "24:01" in str(gui.end_time.tooltip)

        gui.end_time.value = "0:01"
        gui._drain()
        assert gui.end_time.label == t("gui.form.mark_next_day", name=end)
        assert gui.end_time.border_color is None
        assert gui.end_time.tooltip is None

    def test_the_start_time_is_marked_too(self, app: App) -> None:
        """Checks: start times that cannot be read: 24:01, 24:00900 and 8:0.
        Expected: each is marked as an error with a red border.
        """
        gui = app.app
        gui.start_mode.selected = ["time"]
        for text in ("24:01", "24:00900", "8:0"):
            gui.start_time.value = text
            gui._drain()
            name = t("gui.form.start_time")
            assert gui.start_time.label == t("gui.form.mark_error", name=name)
            assert gui.start_time.border_color == ft.Colors.ERROR

    def test_an_unfinished_time_is_marked_when_the_field_is_left(self, app: App) -> None:
        """Checks: an end time of 8:0 while typing, then after leaving the field.
        Expected: not marked while typing; marked as an error once left.
        """
        gui = app.app
        gui.stop_mode.selected = ["end"]
        field = gui.end_time
        event: Any = SimpleNamespace(control=field)
        gui._on_time_focus(event)
        field.value = "8:0"
        gui._drain()
        assert field.label == t("gui.form.end_time")

        gui._on_field_blur(event)
        gui._drain()
        assert field.label == t("gui.form.mark_error", name=t("gui.form.end_time"))

    @pytest.mark.parametrize(
        ("start", "end", "duration"),
        [("", "24:01", ""), ("", "8:0", ""), ("24:00", "8:00", ""), ("", "", "25h")],
    )
    def test_a_marked_field_does_not_start(
        self, app: App, start: str, end: str, duration: str
    ) -> None:
        """Checks: Start with a marked end time, start time or duration (25h), the cursor still in
            the field.
        Expected: nothing starts and the error is shown.
        """
        gui = app.app
        gui.start_mode.selected = ["time"] if start else ["now"]
        gui.stop_mode.selected = ["end"] if end else ["duration"]
        gui.start_time.value, gui.end_time.value, gui.duration.value = start, end, duration
        gui.typing_in = gui.end_time  # the cursor is still in the field

        app.press(gui.start_button)

        assert app.session.started == []
        assert gui.error.visible
        assert (start or end or duration) in (gui.error.value or "") or duration

    def test_a_past_start_says_why_after_the_button_and_keeps_the_time(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a start time an hour ago, before and after Start, as the clock moves on,
        and after choosing "now".
        Expected: before Start only the label is marked; after it the reason is under the
        button and under the start row, with the current time kept up to date; "now" clears both.
        """
        now = [datetime(2026, 12, 22, 10, 0, 20)]

        class Clock(datetime):
            @classmethod
            def now(cls, tz: Any = None) -> "Clock":  # type: ignore[override]
                return now[0]  # type: ignore[return-value]

        monkeypatch.setattr("recslot.gui.app.datetime", Clock)
        gui = app.app
        gui.start_mode.selected = ["time"]
        gui.start_time.value = "9:00"
        gui._drain()
        assert gui.start_time.label == t("gui.form.mark_past", name=t("gui.form.start_time"))
        assert not gui.start_time_error.visible and not gui.error.visible

        app.press(gui.start_button)
        reason = t("error.schedule.past", start="09:00:00", now="10:00:20")
        assert app.session.started == []
        assert gui.error.visible and gui.error.value == reason
        assert gui.start_time_error.visible and gui.start_time_error.value == reason

        now[0] += timedelta(seconds=5)
        gui._drain()
        reason = t("error.schedule.past", start="09:00:00", now="10:00:25")
        assert gui.error.value == reason and gui.start_time_error.value == reason

        gui.start_mode.selected = ["now"]
        gui._drain()
        assert not gui.error.visible and not gui.start_time_error.visible

    def test_the_next_day_is_pointed_out_but_starts(self, app: App) -> None:
        """Checks: an end time on the next day.
        Expected: a next day note, with no warning or error, and the run starts.
        """
        gui = app.app
        gui.start_mode.selected, gui.stop_mode.selected = ["time"], ["end"]
        gui.start_time.value = "23:59:59"
        gui._drain()
        assert not gui.next_day_info.visible

        gui.end_time.value = "8:00"
        gui._drain()
        assert gui.next_day_info.visible
        assert not gui.short_warning.visible
        assert not gui.error.visible

        app.press(gui.start_button)
        assert len(app.session.started) == 1

    def test_a_short_recording_is_warned_about_but_starts(self, app: App) -> None:
        """Checks: a duration of 10 seconds, then 5 seconds.
        Expected: a warning only for 5 seconds, and the run still starts.
        """
        gui = app.app
        gui.duration.value = "10s"
        gui._drain()
        assert not gui.short_warning.visible

        gui.duration.value = "5s"
        gui._drain()
        assert gui.short_warning.visible

        app.press(gui.start_button)
        assert len(app.session.started) == 1

    def test_a_field_that_is_not_in_use_does_not_matter(self, app: App) -> None:
        """Checks: wrong start and end times while "now" and a duration are chosen.
        Expected: the run starts.
        """
        gui = app.app
        gui.start_time.value = gui.end_time.value = "24:01"  # "now" and a duration are chosen
        gui.duration.value = "1h"

        app.press(gui.start_button)

        assert len(app.session.started) == 1

    def test_the_selectors_keep_one_width(self, app: App) -> None:
        """Checks: the width of the start and stop selectors.
        Expected: both have SELECTOR_WIDTH.
        Notes: without a width, the check mark makes them change width with the choice.
        """
        # Without a width, the check mark makes them wider or narrower with the choice.
        assert app.app.start_mode.width == app.app.stop_mode.width == SELECTOR_WIDTH


class TestUpdateLink:
    def test_a_newer_release_shows_a_link_to_its_page(self, app: App) -> None:
        """Checks: the update check finding 9.8.7.
        Expected: a link to the release page of v9.8.7, with the version in its tip.
        """
        link = app.app.update_link
        assert not link.visible

        app.app.check_for_update(lambda: "9.8.7").join(60)
        app.app._drain()

        assert link.visible
        assert link.content == t("gui.update.available")
        assert link.url == "https://github.com/7rikazhexde/recslot/releases/tag/v9.8.7"
        assert "9.8.7" in str(link.tooltip)

    def test_nothing_is_shown_without_one(self, app: App) -> None:
        """Checks: the update check finding nothing newer.
        Expected: no link.
        """
        app.app.check_for_update(lambda: None).join(60)
        app.app._drain()
        assert not app.app.update_link.visible

    def test_the_link_is_the_leftmost_of_the_buttons(self, app: App) -> None:
        """Checks: the buttons in the header.
        Expected: the update link is the first.
        """
        header: Any = app.page.controls[0]
        buttons = [c for c in header.controls if isinstance(c, (ft.TextButton, ft.IconButton))]
        assert buttons[0] is app.app.update_link


class TestReservation:
    def test_start_passes_the_form_and_switches_the_buttons(self, app: App) -> None:
        """Checks: Start with a duration and an output folder.
        Expected: the session gets both; Start is disabled and Stop is enabled.
        """
        app.app.duration.value = "30m"
        app.app.output_dir.value = "D:\\out"
        app.press(app.app.start_button)

        assert app.session.started[0].duration == "30m"
        assert app.session.started[0].output_dir == "D:\\out"
        assert app.app.start_button.disabled and not app.app.stop_button.disabled

    def test_a_form_error_is_shown_and_nothing_starts(self, app: App) -> None:
        """Checks: Start when the session refuses the form.
        Expected: the error is shown and Start stays enabled.
        """
        app.session.error = "bad time"
        app.press(app.app.start_button)

        assert app.app.error.visible and app.app.error.value == "bad time"
        assert not app.app.start_button.disabled

    def test_messages_do_not_show_the_home_folder(
        self, app: App, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Checks: an error and a notice with a path in the home folder, which holds the user name.
        Expected: both show the variable instead.
        """
        monkeypatch.setenv("USERPROFILE", str(tmp_path / "user"))
        path = tmp_path / "user" / "config.toml"
        app.app._show_error(f"missing: {path}")
        app.app._announce(f"saved: {path}")

        for text in (app.app.error.value, app.app.notice_text.value):
            assert str(tmp_path) not in text and "config.toml" in text

    @pytest.mark.parametrize(
        ("status", "label"),
        [(Status.WAITING, "gui.status.waiting"), (Status.RECORDING, "gui.status.recording")],
    )
    def test_the_panel_shows_the_state_and_the_time_left(
        self, app: App, status: Status, label: str
    ) -> None:
        """Checks: the panel while waiting and while recording, with 3661 seconds left.
        Expected: the state, 01:01:01, and the start time.
        """
        app.session.running = True
        app.session.shown = Progress(
            status, 3661, datetime(2026, 12, 19, 21), datetime(2026, 12, 19, 22)
        )
        app.app._drain()

        assert app.app.status_label.value == t(label)
        assert app.app.countdown.value == "01:01:01"
        assert "21:00:00" in (app.app.times.value or "")

    @pytest.mark.parametrize(("stop_day", "next_day"), [(19, False), (20, True)])
    def test_the_panel_tells_when_the_stop_is_on_the_next_day(
        self, app: App, stop_day: int, next_day: bool
    ) -> None:
        """Checks: a stop on the same day and on the next day.
        Expected: the stop time, marked as the next day only when it is.
        """
        app.session.running = True
        app.session.shown = Progress(
            Status.RECORDING,
            60,
            datetime(2026, 12, 19, 22, 10),
            datetime(2026, 12, stop_day, 22, 30),
        )
        app.app._drain()

        stop = t("gui.status.next_day", time="22:30:00") if next_day else "22:30:00"
        assert app.app.times.value == t("gui.status.times", start="22:10:00", stop=stop)

    def test_the_panel_does_not_count_after_the_stop(self, app: App) -> None:
        """Checks: the panel while stopping early, the planned stop still ahead.
        Expected: stopping, no countdown, and a note that the file is being saved.
        """
        # Stopped early: the planned stop time is still ahead.
        app.session.running = True
        app.session.shown = Progress(
            Status.STOPPING, 9, datetime(2026, 12, 19, 21), datetime(2026, 12, 19, 22)
        )
        app.app._drain()
        assert app.app.status_label.value == t("gui.status.stopping")
        assert app.app.countdown.value == "--:--:--"
        assert app.app.times.value == t("gui.status.saving_file")

    def test_the_panel_is_idle_without_a_run(self, app: App) -> None:
        """Checks: the panel with no run.
        Expected: idle, with no countdown.
        """
        app.app._drain()
        assert app.app.status_label.value == t("gui.status.idle")
        assert app.app.countdown.value == "--:--:--"

    def test_stop_asks_the_session_once(self, app: App) -> None:
        """Checks: Stop after Start.
        Expected: the session is asked to stop once, and Stop is disabled.
        """
        app.press(app.app.start_button)
        app.press(app.app.stop_button)
        assert app.session.calls == ["stop"]
        assert app.app.stop_button.disabled

    def test_the_end_of_a_run_is_logged_and_enables_start(self, app: App) -> None:
        """Checks: the end of a completed run.
        Expected: the result is in the log; Start is enabled and Stop disabled.
        """
        app.press(app.app.start_button)
        app.app.finished.put((Outcome.COMPLETED, None))
        app.app._drain()
        assert t("gui.outcome.completed") in app.shown_log
        assert not app.app.start_button.disabled and app.app.stop_button.disabled

    def test_a_failed_run_shows_its_error(self, app: App) -> None:
        """Checks: the end of a run with an error.
        Expected: the error is shown, and logged as a warning.
        """
        app.app.finished.put((None, "SendInput failed"))
        app.app._drain()
        assert app.app.error.value == "SendInput failed"
        assert app.app.log_entries[-1][0] == "warn"

    def test_the_error_can_be_closed(self, app: App) -> None:
        """Checks: the close button beside the error of a failed run, then another failure.
        Expected: the error goes away and stays away; the next one is shown again.
        """
        gui = app.app
        gui.finished.put((None, "It could not be recorded"))
        gui._drain()
        assert gui.error_row.visible
        close = gui.error_row.controls[-1]
        assert isinstance(close, ft.IconButton)
        app.press(close)
        gui._drain()
        assert not gui.error_row.visible and not gui.error.visible
        gui.finished.put((None, "again"))
        gui._drain()
        assert gui.error_row.visible and gui.error.value == "again"

    def test_a_recording_that_stopped_early_shows_why_and_the_result(self, app: App) -> None:
        """Checks: the end of a recording that stopped by itself.
        Expected: the reason is shown, and the last result says it ended early.
        """
        app.app.finished.put((Outcome.ENDED_EARLY, "It stopped early"))
        app.app._drain()
        assert app.app.error.value == "It stopped early"
        assert t("gui.outcome.ended_early") in app.app.last_result


class TestRecordingFile:
    def test_it_leads_the_list_and_stays_after_the_recording(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: the recording file in the list while recording, after, after it is deleted, and
            after Clear.
        Expected: first in the list with its size; recorded with a file button afterwards; marked as
            gone with no file button once deleted; removed by Clear, leaving the crop job.
        """
        gui = app.app
        video = tmp_path / "Desktop 2026.12.19 - 21.00.00.01.mp4"
        video.write_bytes(b"x" * 2048)
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.session.running = True
        app.session.recording_file = video
        gui._drain()
        row = gui.queue_view._rows[video]
        assert list(gui.queue_view._rows) == [video, 1]
        assert row.state.value == t("gui.queue.recording", size="2.0 KB")
        assert not row.file_button.visible

        app.session.running = False
        gui._drain()
        assert row.state.value == t("gui.queue.recorded", size="2.0 KB")
        assert row.file_button.visible and gui.queue_view.clear_button.visible

        copy = t("gui.queue.copy_name")
        assert row.state.tooltip is None
        assert row.name_area.tooltip == f"{hide_home(str(video))}\n{copy}"

        video.unlink()  # deleted or moved by the user
        gui._drain()
        assert row.state.value == t("gui.queue.recorded", size="2.0 KB")
        assert not row.file_button.visible
        assert row.state.tooltip == t("gui.queue.file_gone")
        assert row.name_area.tooltip == f"{t('gui.queue.file_gone')}\n{video.name}\n{copy}"

        app.press(gui.queue_view.clear_button)
        assert list(gui.queue_view._rows) == [1]

    def test_a_recording_of_recslot_itself_is_listed(self, app: App, tmp_path: Path) -> None:
        """Checks: a file that recslot itself records into, then the saved recording.
        Expected: listed under the name it is saved with and the size so far; one line, with a file
            button, once it is saved.
        Notes: ffmpeg writes the picture to a file with another ending first.
        """
        gui = app.app
        growing, video = (
            tmp_path / "recslot 21.00.00.recslot-video",
            tmp_path / "recslot 21.00.00.mp4",
        )
        growing.write_bytes(b"x" * 2048)
        app.session.running = True
        app.session.growing = growing
        gui._drain()
        row = gui.queue_view._rows[video]
        assert row.name == video.name
        assert row.state.value == t("gui.queue.recording", size="2.0 KB")
        assert not row.file_button.visible

        growing.rename(video)
        app.session.running, app.session.growing = False, None
        app.session.recording_file = video
        gui._drain()
        assert gui.queue_view._rows == {video: row}
        assert row.state.value == t("gui.queue.recorded", size="2.0 KB")
        assert row.file_button.visible

    def test_earlier_recordings_stay_until_cleared(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: a second reservation while the first recording is in the list.
        Expected: the new recording first, the job, then the earlier one; after the run the job
            leads; Clear removes both recordings.
        """
        gui = app.app
        first, second = tmp_path / "first.mp4", tmp_path / "second.mp4"
        for video in (first, second):
            video.write_bytes(b"x" * 2048)
        app.session.recording_file = first
        gui._drain()
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)

        app.session.running = True  # the next reservation
        app.session.earlier_recordings = [first]
        app.session.recording_file = second
        gui._drain()
        rows = gui.queue_view._rows
        assert list(rows) == [second, 1, first]
        assert rows[second].state.value == t("gui.queue.recording", size="2.0 KB")
        assert rows[first].state.value == t("gui.queue.recorded", size="2.0 KB")

        app.session.running = False
        gui._drain()
        assert list(gui.queue_view._rows) == [1, second, first]

        app.press(gui.queue_view.clear_button)
        assert list(gui.queue_view._rows) == [1]

    @pytest.mark.parametrize(
        ("outcome", "key"),
        [
            (Outcome.COMPLETED, "recorded"),
            (Outcome.STOPPED, "stopped"),
            (Outcome.ENDED_EARLY, "stopped"),
            (Outcome.FAILED, "not_stopped"),
        ],
    )
    def test_it_is_saving_after_the_stop_and_then_says_how_it_ended(
        self, app: App, tmp_path: Path, outcome: Outcome, key: str
    ) -> None:
        """Checks: the recording row after the stop key, then at the end of a run that completed,
            was stopped, ended early, or failed.
        Expected: saving with no file button until the run ends; then recorded, stopped or not
            stopped, with the file button.
        """
        gui = app.app
        video = tmp_path / "a.mp4"
        video.write_bytes(b"x" * 2048)
        app.session.running = True
        app.session.recording_file = video
        app.session.shown = Progress(Status.STOPPING, 0, None, None)
        gui._drain()
        row = gui.queue_view._rows[video]
        assert row.state.value == t("gui.queue.saving", size="2.0 KB")
        app.session.shown = Progress(None, None, None, None)  # the run is ending
        gui._drain()
        assert row.state.value == t("gui.queue.saving", size="2.0 KB")
        assert not row.file_button.visible

        app.session.recording_outcomes[video] = outcome
        app.session.running = False
        gui._drain()
        assert row.state.value == t(f"gui.queue.{key}", size="2.0 KB")
        assert row.file_button.visible

    def test_it_is_recorded_even_if_moved_before_the_run_ends(
        self, app: App, tmp_path: Path
    ) -> None:
        """Checks: a recording moved by --output before the run ends.
        Expected: still recording, not marked as gone; recorded afterwards, with no file button.
        """
        gui = app.app
        video = tmp_path / "Desktop 2026.12.19 - 21.00.00.01.mp4"
        video.write_bytes(b"x" * 2048)
        app.session.running = True
        app.session.recording_file = video
        gui._drain()
        row = gui.queue_view._rows[video]

        video.unlink()  # moved away by --output while the run is still ending
        gui._drain()
        assert row.state.value == t("gui.queue.recording", size="2.0 KB")
        assert row.state.tooltip is None  # recslot itself is moving it

        app.session.running = False
        gui._drain()
        assert row.state.value == t("gui.queue.recorded", size="2.0 KB")
        assert not row.file_button.visible


class TestConfirmation:
    def request(self, app: App) -> tuple[ConfirmRequest, list[bool]]:
        answers: list[bool] = []
        request = SimpleNamespace(message="Continue?", timeout=60.0, answer=answers.append)
        app.app.ask_queue.put(request)  # type: ignore[arg-type]
        app.app._drain()
        return request, answers  # type: ignore[return-value]

    @pytest.mark.parametrize(("label", "answer"), [("go", True), ("cancel", False)])
    def test_the_buttons_answer(self, app: App, label: str, answer: bool) -> None:
        """Checks: the confirm dialog's buttons.
        Expected: Go answers yes, Cancel answers no, and the dialog closes.
        """
        _, answers = self.request(app)
        app.dialog_button(t(f"gui.confirm.{label}"))()
        assert answers == [answer]
        assert app.page.dialogs == []

    def test_it_closes_when_the_question_ends(self, app: App) -> None:
        """Checks: a question that ends by itself (time out or stop).
        Expected: the dialog closes.
        """
        request, _ = self.request(app)
        app.app.dismiss_queue.put(request)
        app.app._drain()
        assert app.page.dialogs == []


class TestProcessing:
    def test_process_passes_the_checked_boxes(self, app: App) -> None:
        """Checks: "process videos" with crop and resize checked.
        Expected: the session gets the target, the first preset and the width; the log says two
            videos were queued.
        """
        app.app.video_target.value = "D:\\videos"
        app.app.crop.value = True
        app.app.resize.value = True
        app.press(app.app.process_button)
        assert app.session.processed == [("D:\\videos", "player", "640")]
        assert t("gui.log.videos_queued", count=2) in app.shown_log

    def test_an_error_is_shown(self, app: App) -> None:
        """Checks: "process videos" when the session refuses.
        Expected: the error is shown.
        """
        app.session.error = "no videos"
        app.press(app.app.process_button)
        assert app.app.error.value == "no videos"

    def test_cancel_is_enabled_only_while_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: the cancel button before and while processing two videos.
        Expected: disabled, then enabled; pressing it cancels both, logs it and disables it again.
        """
        app.app._drain()
        assert app.app.cancel_crops_button.disabled

        ffmpeg.submit(tmp_path, "a.mp4")
        ffmpeg.submit(tmp_path, "b.mp4")
        assert ffmpeg.started.wait(60)
        app.app._drain()
        assert not app.app.cancel_crops_button.disabled

        app.press(app.app.cancel_crops_button)
        assert app.app.cancel_crops_button.disabled
        assert t("gui.log.cancelled", count=2) in app.shown_log
        assert ffmpeg.queue.wait(60)

    def test_a_reservation_can_start_while_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: Start while a video is being processed.
        Expected: the run starts and the processing goes on.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.app._drain()
        app.press(app.app.start_button)
        app.app._drain()
        assert app.session.running
        assert not app.app.cancel_crops_button.disabled


class TestClosing:
    def test_an_idle_window_closes_at_once(self, app: App) -> None:
        """Checks: closing an idle window.
        Expected: it closes.
        """
        app.close_window()
        assert app.page.window.destroyed

    def test_a_recording_is_stopped_first(self, app: App) -> None:
        """Checks: closing while a run is going.
        Expected: the run is stopped and waited for, then the window closes.
        """
        app.session.running = True
        app.close_window()
        assert app.session.calls == ["stop", "wait"]
        assert app.page.window.destroyed

    def test_processing_asks_and_can_be_kept(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: closing while processing, then Cancel.
        Expected: the window stays and the job goes on.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.close_window()
        assert not app.page.window.destroyed
        app.dialog_button(t("gui.button.cancel"))()
        assert not app.page.window.destroyed and not app.app.closing
        assert ffmpeg.queue.pending == 1

    def test_close_now_cancels_the_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: closing while processing, then "close now".
        Expected: the window closes and the job is cancelled.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.close_window()
        app.dialog_button(t("gui.close.now"))()
        assert app.page.window.destroyed
        assert ffmpeg.queue.pending == 0 and not ffmpeg.release.is_set()

    def test_close_when_done_waits(self, app: App, ffmpeg: Ffmpeg, tmp_path: Path) -> None:
        """Checks: closing while processing, then "close when done".
        Expected: the window closes after the job ends.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.close_window()
        threading.Timer(0.3, ffmpeg.release.set).start()
        app.dialog_button(t("gui.close.after"))()
        assert ffmpeg.release.is_set()
        assert app.page.window.destroyed


class TestLog:
    def test_the_filter_hides_lines_without_losing_them(self, app: App) -> None:
        """Checks: the log filter set to warn, then back to info.
        Expected: the info line is hidden, then shown again.
        """
        app.app.lines.put("START hotkey sent (alt+f9)")
        app.app.lines.put("WARN stop hotkey not sent")
        app.app._drain()

        app.app.log_level_select.value = "warn"
        app.app._on_log_level(None)  # type: ignore[arg-type]
        assert "START" not in app.shown_log and "stop hotkey not sent" in app.shown_log

        app.app.log_level_select.value = "info"
        app.app._on_log_level(None)  # type: ignore[arg-type]
        assert "START hotkey sent" in app.shown_log

    def test_copy_takes_what_is_shown(self, app: App) -> None:
        """Checks: Copy after two lines.
        Expected: the clipboard gets both lines with CRLF between them.
        """
        copied: list[str] = []

        async def set_clipboard(text: str) -> None:
            copied.append(text)

        app.app.clipboard = SimpleNamespace(set=set_clipboard)  # type: ignore[assignment]
        app.app._clear_log()
        app.app._log("one")
        app.app._log("two")
        asyncio.run(app.app._copy_log(None))  # type: ignore[arg-type]
        first, second = copied[0].split("\r\n")
        assert first.endswith("one") and second.endswith("two")

    def test_clear_empties_it(self, app: App) -> None:
        """Checks: Clear.
        Expected: nothing is shown or kept.
        """
        app.app._log("one")
        app.app._clear_log()
        assert app.shown_log == "" and app.app.log_entries == []

    def test_an_output_is_a_link_to_its_folder(
        self, app: App, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Checks: a click on the output in a done line.
        Expected: Explorer opens with the file selected.
        """
        commands: list[str] = []
        monkeypatch.setattr("recslot.gui.session.subprocess.Popen", commands.append)
        video = tmp_path / "a_crop.mp4"
        video.write_bytes(b"x")
        app.app._log(f"VIDEO done: {video} (1.0 KB, 1.0 s)")
        link = next(span for span in app.app.log_text.spans or [] if span.on_click)
        link.on_click(None)  # type: ignore[misc, call-arg, operator]
        assert commands == [f'explorer /select,"{video}"']


class TestClosedLog:
    def test_the_log_starts_closed_and_opens(self, app: App) -> None:
        """Checks: the log button.
        Expected: the log starts closed; the button opens it with its filters and buttons, and
            closes it again.
        """
        gui = app.app
        assert not gui.log_box.visible and not gui.log_filters.visible
        app.press(gui.log_toggle)
        assert gui.log_box.visible and gui.log_filters.visible and gui.log_buttons.visible
        assert gui.log_toggle.content == t("gui.log.hide")
        app.press(gui.log_toggle)
        assert not gui.log_box.visible

    def test_lines_are_kept_while_it_is_closed(self, app: App) -> None:
        """Checks: a line logged while the log is closed.
        Expected: it is there when the log opens.
        """
        app.app.lines.put("START hotkey sent (alt+f9)")
        app.app._drain()
        app.press(app.app.log_toggle)
        assert "START hotkey sent" in app.shown_log

    def test_a_warning_is_shown_outside_it(self, app: App) -> None:
        """Checks: warnings while the log is closed, then after opening it.
        Expected: the first warning shows above the log without its time, a second one adds a count;
            opening the log settles them, and later warnings are not shown there.
        """
        gui = app.app
        gui.lines.put("[2026-12-19 21:00:00] START hotkey sent (alt+f9)")
        gui._drain()
        assert not gui.notice.visible
        gui.lines.put("[2026-12-19 21:30:00] WARN stop hotkey not sent")
        gui._drain()
        assert gui.notice.visible and gui.notice_text.value == "WARN stop hotkey not sent"
        gui.lines.put("[2026-12-19 21:30:01] WARN second")
        gui._drain()
        assert gui.notice_text.value == t("gui.notice.more", text="WARN second", count=1)

        app.press(gui.log_toggle)  # reading the log settles it
        assert not gui.notice.visible
        gui.lines.put("WARN third")
        gui._drain()
        assert not gui.notice.visible

    def test_a_message_goes_away_but_does_not_replace_a_warning(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a message such as "saved", and a message after a warning.
        Expected: the message goes away after a while; it does not replace a warning.
        """
        now = 100.0
        monkeypatch.setattr("recslot.gui.app.time.monotonic", lambda: now)
        gui = app.app
        gui._announce("saved")
        gui._drain()
        assert gui.notice.visible and gui.notice_text.value == "saved"
        now += 60
        gui._drain()
        assert not gui.notice.visible

        gui._log("WARN something")
        gui._announce("saved")
        now += 60
        gui._drain()
        assert gui.notice.visible and gui.notice_text.value == "WARN something"

    def test_the_result_of_a_run_is_shown_until_the_next_one(self, app: App) -> None:
        """Checks: the result of a run, then the next run.
        Expected: the result is shown under the panel until the next run starts.
        """
        app.press(app.app.start_button)
        app.session.running = False
        app.app.finished.put((Outcome.COMPLETED, None))
        app.app._drain()
        assert t("gui.outcome.completed") in (app.app.times.value or "")
        app.press(app.app.start_button)
        app.session.running = False
        app.app._drain()
        assert app.app.times.value == ""

    def test_an_error_shown_by_the_form_is_not_repeated(self, app: App) -> None:
        """Checks: a run that ends with an error.
        Expected: the error is shown by the form, not again above the log.
        """
        app.app.finished.put((None, "SendInput failed"))
        app.app._drain()
        assert app.app.error.visible and not app.app.notice.visible

    def test_recording_and_processing_can_be_separated(self, app: App) -> None:
        """Checks: the log source filter set to recording, processing and all.
        Expected: the recording or processing lines, each with the warnings; or every line.
        """
        gui = app.app
        gui._clear_log()
        for line in ("START hotkey sent", "VIDEO done: a", "CROP done: b", "WARN crop failed"):
            gui.lines.put(line)
        gui._drain()

        def shown(source: str) -> list[str]:
            gui.log_source_select.value = source
            gui._on_log_source(None)  # type: ignore[arg-type]
            return [line.split("] ", 1)[1].split(" ")[0] for line in gui._visible_log()]

        assert shown("recording") == ["START", "WARN"]
        assert shown("processing") == ["VIDEO", "CROP", "WARN"]
        assert shown("all") == ["START", "VIDEO", "CROP", "WARN"]


class TestProcessingList:
    def names(self, app: App) -> list[str]:
        view = app.app.queue_view
        return [f"{row.head.value}{row.ending.value}" for row in view._rows.values()]

    def test_it_says_that_nothing_is_processed(self, app: App) -> None:
        """Checks: the processing list with no jobs.
        Expected: an empty note, with no list or Clear button.
        """
        app.app._drain()
        view = app.app.queue_view
        assert view.empty.visible and not view.list.visible and not view.clear_button.visible

    def test_it_follows_the_queue(self, app: App, ffmpeg: Ffmpeg, tmp_path: Path) -> None:
        """Checks: three jobs while the first runs, then after all are done, then Clear.
        Expected: a title with the running and waiting counts, the jobs in order, a moving bar for
            the one with no known length; then the latest first with file buttons; Clear empties it.
        """
        view = app.app.queue_view
        for name in ("a.mp4", "b.mp4", "c.mp4"):
            ffmpeg.submit(tmp_path, name)
        assert ffmpeg.started.wait(60)
        app.app._drain()
        assert view.title.value == t("gui.queue.title_active", running=1, waiting=2)
        assert self.names(app) == ["out_a.mp4", "out_b.mp4", "out_c.mp4"]
        first, second, _ = view._rows.values()
        assert first.bar.visible and first.bar.value is None  # no length known: a moving bar
        assert second.state.value == t("gui.queue.waiting") and not second.bar.visible

        ffmpeg.release.set()
        assert ffmpeg.queue.wait(60)
        for name in ("a.mp4", "b.mp4", "c.mp4"):
            (tmp_path / f"out_{name}").write_bytes(b"x")
        app.app._drain()
        assert view.title.value == t("gui.queue.title")
        assert self.names(app) == ["out_c.mp4", "out_b.mp4", "out_a.mp4"]  # the latest first
        assert all(row.file_button.visible for row in view._rows.values())

        app.press(view.clear_button)
        assert view.empty.visible and self.names(app) == []

    def test_one_video_can_be_cancelled(self, app: App, ffmpeg: Ffmpeg, tmp_path: Path) -> None:
        """Checks: cancelling a waiting job, then the running one.
        Expected: the waiting job is cancelled and logged, the counts change and it moves to the
            end; the next job takes over and finishes with its file button.
        """
        view = app.app.queue_view
        for name in ("a.mp4", "b.mp4", "c.mp4"):
            ffmpeg.submit(tmp_path, name)
        assert ffmpeg.started.wait(60)
        app.app._drain()
        running, waiting, last = view._rows.values()
        assert running.cancel_button.visible and waiting.cancel_button.visible

        app.press(waiting.cancel_button)
        assert waiting.state.value == t("gui.queue.cancelled")
        assert not waiting.cancel_button.visible and not waiting.file_button.visible
        assert t("gui.log.cancelled_one", name="b.mp4") in app.shown_log
        assert view.title.value == t("gui.queue.title_active", running=1, waiting=1)
        assert self.names(app) == ["out_a.mp4", "out_c.mp4", "out_b.mp4"]

        ffmpeg.started.clear()
        app.press(running.cancel_button)
        assert ffmpeg.started.wait(60)  # c.mp4 takes over
        ffmpeg.release.set()
        assert ffmpeg.queue.wait(60)
        (tmp_path / "out_c.mp4").write_bytes(b"x")
        app.app._drain()
        assert running.state.value == t("gui.queue.cancelled")
        assert last.file_button.visible and not last.cancel_button.visible

    def test_a_failed_video_shows_why(self, app: App, ffmpeg: Ffmpeg, tmp_path: Path) -> None:
        """Checks: a job whose ffmpeg fails.
        Expected: failed, with the error, and no file button.
        """
        ffmpeg.code = 1
        ffmpeg.release.set()
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.queue.wait(60)
        app.app._drain()
        (row,) = app.app.queue_view._rows.values()
        assert row.state.value == t("gui.queue.failed")
        assert row.error.visible and row.error.value == "ffmpeg failed"
        assert not row.file_button.visible

    def test_the_percentage_and_the_time_left(self, tmp_path: Path) -> None:
        """Checks: the state text of a running job at 52 percent with 190 seconds left.
        Expected: 52 percent and 3:10 left.
        """
        job = CropJob(tmp_path / "a.mp4", tmp_path / "b.mp4", CropRect(2, 2, 0, 0))
        status = JobStatus(1, job, JobState.RUNNING, 52, 190.0)
        assert state_text(status) == t("gui.queue.progress", percent=52, left="3:10")

    def test_a_finished_video_shows_the_size_of_its_output(self, app: App, tmp_path: Path) -> None:
        """Checks: a finished job whose output is 2 KB.
        Expected: done with 2.0 KB, and a file button that names the file.
        """
        output = tmp_path / "b.mp4"
        output.write_bytes(b"x" * 2048)
        job = CropJob(tmp_path / "a.mp4", output, CropRect(2, 2, 0, 0))
        view = app.app.queue_view
        view.show([JobStatus(1, job, JobState.DONE)])
        assert view._rows[1].state.value == t("gui.queue.done", size="2.0 KB")
        assert view._rows[1].file_button.tooltip == t("gui.queue.show_file", name="b.mp4")

    def test_a_finished_video_that_is_gone_says_so(self, app: App, tmp_path: Path) -> None:
        """Checks: a finished job whose output is deleted, then put back.
        Expected: no file button while running; then it is shown; marked as gone once deleted, and
            shown again once back.
        """
        output = tmp_path / "b.mp4"
        output.write_bytes(b"x" * 2048)
        job = CropJob(tmp_path / "a.mp4", output, CropRect(2, 2, 0, 0))
        view = app.app.queue_view
        view.show([JobStatus(1, job, JobState.RUNNING)])
        row = view._rows[1]
        assert row.state.tooltip is None and not row.file_button.visible
        view.show([JobStatus(1, job, JobState.DONE)])
        assert row.file_button.visible and row.state.tooltip is None

        output.unlink()
        view.show([JobStatus(1, job, JobState.DONE)])
        assert row.state.value == t("gui.queue.done", size="2.0 KB")
        assert not row.file_button.visible
        assert row.state.tooltip == t("gui.queue.file_gone")

        output.write_bytes(b"x" * 2048)  # restored from the recycle bin
        view.show([JobStatus(1, job, JobState.DONE)])
        assert row.file_button.visible and row.state.tooltip is None

    @pytest.mark.parametrize("state", [JobState.WAITING, JobState.RUNNING, JobState.DONE])
    def test_a_click_on_the_name_copies_it(self, app: App, tmp_path: Path, state: JobState) -> None:
        """Checks: a click on the name of a waiting, running and finished job.
        Expected: the output name is copied, with a message that says so.
        """
        copied: list[str] = []

        async def set_clipboard(text: str) -> None:
            copied.append(text)

        app.app.clipboard = SimpleNamespace(set=set_clipboard)  # type: ignore[assignment]
        job = CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", CropRect(2, 2, 0, 0))
        view = app.app.queue_view
        view.show([JobStatus(1, job, state)])  # there or not, the name can be copied
        asyncio.run(view._rows[1].name_area.on_tap(None))  # type: ignore[misc, arg-type]
        assert copied == ["a_crop.mp4"]
        (message,) = app.page.dialogs
        assert message.content.value == t("gui.queue.copied", name="a_crop.mp4")

    def test_the_names_are_those_of_the_saved_files(self, app: App, tmp_path: Path) -> None:
        """Checks: two jobs of one recording, and the recording.
        Expected: the names of the files as saved; only the part before the ending is shortened in a
            narrow window.
        """
        source = tmp_path / "rec.mp4"
        jobs = [
            JobStatus(n, CropJob(source, tmp_path / name, CropRect(2, 2, 0, 0)), JobState.DONE)
            for n, name in enumerate(("rec_crop_resize.mp4", "rec_crop_resize_2.mp4"), 1)
        ]
        view = app.app.queue_view
        view.show(jobs, [Recording(source, RecordingState.RECORDED)])
        assert sorted(self.names(app)) == sorted(
            ["rec.mp4", "rec_crop_resize.mp4", "rec_crop_resize_2.mp4"]
        )
        # Only the part before the ending is shortened in a narrow window.
        head, ending = view._rows[2].head, view._rows[2].ending
        assert (head.value, ending.value) == ("rec", "_crop_resize_2.mp4")
        assert head.overflow is ft.TextOverflow.ELLIPSIS

    def test_two_jobs_never_write_the_same_file(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: a second and a third job with the same output while the first runs.
        Expected: _2 and _3 are added; once the job ends without a file, the name is free again.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        job = CropJob(tmp_path / "a.mp4", tmp_path / "out_a.mp4", CropRect(2, 2, 0, 0))
        second = ffmpeg.queue.with_free_output(job)
        assert second.output.name == "out_a_2.mp4"
        ffmpeg.queue.submit(second, lambda line: None, lambda result: None)
        assert ffmpeg.queue.with_free_output(job).output.name == "out_a_3.mp4"

        ffmpeg.release.set()
        assert ffmpeg.queue.wait(60)
        assert ffmpeg.queue.with_free_output(job) == job  # ended without leaving a file

    def test_the_box_is_as_tall_as_its_rows(self, tmp_path: Path) -> None:
        """Checks: the list's height for one, two and twenty rows.
        Expected: it grows with the rows up to MAX_HEIGHT.
        """
        job = CropJob(tmp_path / "a.mp4", tmp_path / "b.mp4", CropRect(2, 2, 0, 0))
        waiting = [JobStatus(n, job, JobState.WAITING) for n in range(20)]
        assert box_height(waiting[:1], MAX_HEIGHT) < box_height(waiting[:2], MAX_HEIGHT)
        assert box_height(waiting, MAX_HEIGHT) == MAX_HEIGHT

    def test_a_short_window_keeps_the_running_video_visible(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        """Checks: a short window with the log open while a job runs.
        Expected: the list still shows a row with its bar, and the countdown gets smaller.
        """
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(60)
        app.press(app.app.log_toggle)
        view = app.app.queue_view
        app.app._on_resize(SimpleNamespace(width=744, height=561))  # type: ignore[arg-type]
        assert view.box.height is not None and view.box.height >= ROW_HEIGHT + BAR_HEIGHT
        assert app.app.countdown.size == 28


class TestWindow:
    def test_the_theme_button_switches(self, app: App) -> None:
        """Checks: the theme button pressed twice.
        Expected: dark, then light.
        """
        app.app._toggle_theme(None)  # type: ignore[arg-type]
        assert app.page.theme_mode is ft.ThemeMode.DARK
        app.app._toggle_theme(None)  # type: ignore[arg-type]
        assert app.page.theme_mode is ft.ThemeMode.LIGHT

    def test_about_and_settings_open(self, app: App) -> None:
        """Checks: About and Settings.
        Expected: each opens a dialog.
        """
        app.app._open_about(None)  # type: ignore[arg-type]
        app.app._open_settings(None)  # type: ignore[arg-type]
        assert len(app.page.dialogs) == 2

    def test_settings_on_linux(self, app: App, linux: None) -> None:
        """Checks: the settings on Linux with a webhook URL and a bot token set for the user.
        Expected: the fields for them and the boxes to delete them are hidden; the user ID is
            shown.
        Notes: recslot cannot save the variables there, so a field would only end in an error.
        """
        app.app.environment = FakeEnvironment()  # type: ignore[assignment]
        app.app.environment.write(ENV_WEBHOOK_URL, "https://discord.com/api/webhooks/1/x")
        app.app.environment.write(ENV_BOT_TOKEN, BOT_TOKEN)
        app.app._open_settings(None)  # type: ignore[arg-type]
        dialog = app.page.dialogs[-1]
        for name in ("new_url", "remove_url", "new_token", "remove_bot"):
            assert labelled(dialog, t(f"gui.settings.{name}")).visible is False
        assert labelled(dialog, t("gui.settings.bot_user_id")).visible

    @pytest.mark.parametrize("choice", ["", "move", "delete"])
    def test_a_secret_left_in_the_environment_variables(self, app: App, choice: str) -> None:
        """Checks: the settings with a webhook URL still in the environment variables of Windows,
            saved with each choice for it.
        Expected: it stays, is moved, or is deleted; without one, the choice is hidden.
        """
        environment = FakeEnvironment()
        app.app.environment = environment  # type: ignore[assignment]
        app.app._open_settings(None)  # type: ignore[arg-type]
        assert not labelled(app.page.dialogs[-1], t("gui.settings.left")).visible
        url = "https://discord.com/api/webhooks/1/x"
        environment.left[ENV_WEBHOOK_URL] = url
        app.app._open_settings(None)  # type: ignore[arg-type]
        shown = labelled(app.page.dialogs[-1], t("gui.settings.left"))
        assert shown.visible
        shown.value = choice
        app.dialog_button(t("gui.button.save"))()
        assert environment.left == ({} if choice else {ENV_WEBHOOK_URL: url})
        assert environment.values == ({ENV_WEBHOOK_URL: url} if choice == "move" else {})

    def test_settings_on_a_mac(self, app: App, mac: None) -> None:
        """Checks: the rows of the settings on a Mac, by the fields in them.
        Expected: the hotkeys and the folder of NVIDIA App are hidden; the margin is shown.
        """
        app.app._open_settings(None)  # type: ignore[arg-type]
        dialog = app.page.dialogs[-1]
        shown = {
            label: row.visible
            for row in rows(dialog)
            for label in (getattr(control, "label", None) for control in row.controls)
        }
        assert shown[t("gui.settings.hotkey")] is shown[t("gui.form.recording_folder")] is False
        assert shown[t("gui.settings.margin")]

    def test_select_area_without_a_video_asks_for_one(self, app: App) -> None:
        """Checks: "select area" with no video chosen, and the file dialog cancelled.
        Expected: the file dialog asks for a video, and no other dialog opens.
        """
        asked: list[str] = []

        async def pick_files(dialog_title: str, **kwargs: object) -> list[object]:
            asked.append(dialog_title)
            return []

        app.app.picker = SimpleNamespace(pick_files=pick_files)  # type: ignore[assignment]
        asyncio.run(app.app._open_crop_select(None))
        assert asked == [t("gui.dialog.select_video")]
        assert app.page.dialogs == []


# Made up: not a real token or user.
BOT_TOKEN = "AAAA.bbbb.cccc-dddd_secret"
BOT_USER = "123456789012345678"


class FakeEnvironment:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.left: dict[str, str] = {}

    def left_over(self, name: str) -> str | None:
        return self.left.get(name)

    def forget_left_over(self, name: str) -> None:
        self.left.pop(name, None)

    def read(self, name: str) -> str | None:
        return self.values.get(name)

    def write(self, name: str, value: str | None) -> None:
        if value is None:
            self.values.pop(name, None)
        else:
            self.values[name] = value
        self.left.pop(name, None)


class FakeBot:
    made: ClassVar[list["FakeBot"]] = []

    def __init__(self, settings: BotSettings, report: object, on_event: object) -> None:
        self.settings, self.report, self.on_event = settings, report, on_event
        self.state = BotState.OFF
        FakeBot.made.append(self)

    def start(self) -> None:
        self.state = BotState.CONNECTED

    def close(self) -> None:
        self.state = BotState.OFF


def rows(control: object) -> list[ft.Row]:
    """Every row in the control, at any depth."""
    found = [control] if isinstance(control, ft.Row) else []
    inside = [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]
    return found + [row for child in inside if child is not None for row in rows(child)]


def labelled(control: object, label: str) -> Any:
    """The control with ``label`` somewhere below ``control``."""
    if getattr(control, "label", None) == label:
        return control
    below = list(getattr(control, "controls", None) or [])
    below.append(getattr(control, "content", None))
    for child in below:
        found = labelled(child, label) if child is not None else None
        if found is not None:
            return found
    return None


class TestBot:
    @pytest.fixture(autouse=True)
    def _fakes(self, app: App, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeBot.made = []
        app.app.environment = FakeEnvironment()  # type: ignore[assignment]
        start = app.app.start_bot
        monkeypatch.setattr(app.app, "start_bot", lambda: start(FakeBot))  # type: ignore[arg-type]
        monkeypatch.setenv(ENV_BOT_TOKEN, "")  # put back after the test

    def save(self, app: App, token: str = "", user: str = "", remove: bool = False) -> Any:
        app.app._open_settings(None)  # type: ignore[arg-type]
        dialog = app.page.dialogs[-1]
        if token:
            labelled(dialog, t("gui.settings.new_token")).value = token
        if user:
            labelled(dialog, t("gui.settings.bot_user_id")).value = user
        labelled(dialog, t("gui.settings.remove_bot")).value = remove
        app.dialog_button(t("gui.button.save"))()
        return dialog

    def test_a_token_saved_after_the_shell_started(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a bot token saved for the user but not in this process's environment.
        Expected: the bot starts with that token.
        """
        # Saved for the user, but not in this process's environment.
        app.app.environment.write(ENV_BOT_TOKEN, BOT_TOKEN)
        monkeypatch.delenv(ENV_BOT_TOKEN, raising=False)
        app.app.config = parse_config({"discord_bot": {"user_id": BOT_USER}})
        app.app.start_bot()
        assert [bot.settings.token for bot in FakeBot.made] == [BOT_TOKEN]

    def test_a_webhook_saved_after_the_shell_started(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: a webhook URL saved for the user but not in this process's environment.
        Expected: the notifications use it.
        """
        url = "https://discord.com/api/webhooks/1/x"
        app.app.environment.write(ENV_WEBHOOK_URL, url)
        monkeypatch.delenv(ENV_WEBHOOK_URL, raising=False)
        settings, problem = app.app._notify_settings()
        assert problem is None and settings is not None and settings.webhook_url == url

    def test_the_state_has_a_color(self, app: App) -> None:
        """Checks: the bot state's color off, with only a token, connected and connecting.
        Expected: none; red; green; none.
        """
        assert app.app._bot_status_color() is None  # off
        self.save(app, BOT_TOKEN)  # no user ID
        assert app.app._bot_status_color() == ft.Colors.ERROR
        self.save(app, user=BOT_USER)
        assert app.app._bot_status_color() in (ft.Colors.GREEN_300, ft.Colors.GREEN_800)
        FakeBot.made[0].state = BotState.CONNECTING
        assert app.app._bot_status_color() is None

    @pytest.mark.parametrize(("token", "user"), [(BOT_TOKEN, ""), ("", BOT_USER)])
    def test_half_set_up_warns_and_deleting_says_saved(
        self, app: App, token: str, user: str
    ) -> None:
        """Checks: saving only a token or only a user ID, then deleting the bot.
        Expected: a warning and a red state; after deleting, no warning, a saved message, and off.
        """
        self.save(app, token, user)
        app.app._drain()
        assert app.app.notice.visible and app.app.notice_count == 1
        assert app.app._bot_status_color() == ft.Colors.ERROR

        self.save(app, remove=True)
        app.app._drain()
        assert app.app.notice.visible and app.app.notice_count == 0
        assert app.app.notice_text.value == t("gui.log.settings_saved", path=app.app.config_path)
        assert app.app._bot_status() == t("gui.settings.bot_off")

    @pytest.mark.parametrize(
        ("token", "user", "wrong"),
        [
            (BOT_USER, "", "gui.settings.new_token"),  # the ID in the token field
            ("", BOT_TOKEN, "gui.settings.bot_user_id"),  # the token in the ID field
        ],
    )
    def test_a_value_in_the_wrong_field(self, app: App, token: str, user: str, wrong: str) -> None:
        """Checks: the user ID in the token field, and the token in the ID field.
        Expected: the dialog stays open, the wrong field is marked and scrolled to, with a note;
            nothing is saved and no bot starts.
        """
        before = app.app.config_path.read_bytes() if app.app.config_path.exists() else None
        dialog = self.save(app, token, user)
        assert app.page.dialogs[-1] is dialog  # still open
        assert labelled(dialog, t(wrong)).error
        assert app.page.tasks  # scrolls to the field
        shown = [c for c in dialog.content.content.controls if isinstance(c, ft.Text)]
        assert shown and shown[-1].visible and shown[-1].value == t("gui.settings.bot_wrong")
        assert app.app.environment.read(ENV_BOT_TOKEN) is None and FakeBot.made == []
        after = app.app.config_path.read_bytes() if app.app.config_path.exists() else None
        assert after == before

    def test_off_by_default(self, app: App) -> None:
        """Checks: starting with no bot settings.
        Expected: no bot, and the state says off.
        """
        app.app.start_bot()
        assert FakeBot.made == [] and app.app._bot_status() == t("gui.settings.bot_off")

    def test_saving_starts_it_and_keeps_the_token_secret(self, app: App) -> None:
        """Checks: saving a token and a user ID.
        Expected: the bot starts with both; the token is in the environment, not in config.toml;
            neither is in the log.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        (bot,) = FakeBot.made
        assert bot.settings == BotSettings(BOT_TOKEN, BOT_USER)
        assert app.app.environment.read(ENV_BOT_TOKEN) == BOT_TOKEN
        written = app.app.config_path.read_text(encoding="utf-8")
        assert BOT_USER in written and BOT_TOKEN not in written
        assert BOT_TOKEN not in app.shown_log and BOT_USER not in app.shown_log
        assert app.app._bot_status() == t("gui.settings.bot_connected")

    def test_nothing_saved_is_in_the_window(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: the token and ID fields before and after saving, then saving as they are.
        Expected: empty at first; then stand-ins of X that cannot be shown, cleared while typing and
            back after; saving keeps both.
        Notes: nothing saved is ever put in the window.
        """
        monkeypatch.setattr(ft.TextField, "update", lambda self: None)
        labels = [t("gui.settings.new_token"), t("gui.settings.bot_user_id")]
        app.app._open_settings(None)  # type: ignore[arg-type]
        assert [labelled(app.page.dialogs[-1], name).value for name in labels] == ["", ""]
        self.save(app, BOT_TOKEN, BOT_USER)
        app.app._open_settings(None)  # type: ignore[arg-type]
        for name in labels:
            shown = labelled(app.page.dialogs[-1], name)
            stand_in = shown.value
            assert set(stand_in) == {"X"} and shown.obscuring_character == "X"
            assert shown.password and not shown.can_reveal_password
            shown.on_focus(None)
            assert shown.value == ""
            shown.on_blur(None)
            assert shown.value == stand_in

        app.dialog_button(t("gui.button.save"))()  # saved as it is: both stay
        assert app.app.environment.read(ENV_BOT_TOKEN) == BOT_TOKEN
        assert app.app.config.bot.user_id == BOT_USER and len(FakeBot.made) == 1

    def test_deleting_removes_the_user_id_too(self, app: App) -> None:
        """Checks: deleting the bot.
        Expected: the token and the user ID are both removed.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        self.save(app, remove=True)
        assert app.app.environment.read(ENV_BOT_TOKEN) is None
        assert BOT_USER not in app.app.config_path.read_text(encoding="utf-8")

    def test_a_new_token_pasted_beside_the_stand_in(self, app: App) -> None:
        """Checks: a new token pasted after the stand-in.
        Expected: only the new token is saved.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        app.app._open_settings(None)  # type: ignore[arg-type]
        shown = labelled(app.page.dialogs[-1], t("gui.settings.new_token"))
        shown.value += "EEEE.ffff.gggg"
        app.dialog_button(t("gui.button.save"))()
        assert app.app.environment.read(ENV_BOT_TOKEN) == "EEEE.ffff.gggg"

    def test_other_settings_leave_it_connected(self, app: App) -> None:
        """Checks: saving again without changing the bot.
        Expected: the bot is not started again.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        self.save(app, user=BOT_USER)
        assert len(FakeBot.made) == 1

    def test_saving_again_retries_a_refused_one(self, app: App) -> None:
        """Checks: saving after the bot was refused.
        Expected: it starts again.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        FakeBot.made[0].state = BotState.FAILED
        self.save(app, user=BOT_USER)
        assert len(FakeBot.made) == 2

    def test_saving_again_retries_one_still_trying(self, app: App) -> None:
        """Checks: saving while the bot still tries to connect.
        Expected: the old one ends and a new one starts at once.
        Notes: as after the network was back: Save tries without the wait.
        """
        # As after the network was back: Save tries at once, without the wait.
        self.save(app, BOT_TOKEN, BOT_USER)
        FakeBot.made[0].state = BotState.CONNECTING
        self.save(app)
        assert len(FakeBot.made) == 2 and FakeBot.made[0].state is BotState.OFF

    def test_removing_the_token_ends_it(self, app: App) -> None:
        """Checks: deleting the bot while it runs.
        Expected: it ends, and the token is removed.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        self.save(app, user=BOT_USER, remove=True)
        assert FakeBot.made[0].state is BotState.OFF and app.app.bot is None
        assert app.app.environment.read(ENV_BOT_TOKEN) is None

    @pytest.mark.parametrize(("token", "user"), [("client-secret", BOT_USER), (BOT_TOKEN, "me")])
    def test_a_wrong_value_saves_nothing(self, app: App, token: str, user: str) -> None:
        """Checks: a client secret as the token, and "me" as the user ID.
        Expected: the dialog stays open with the reason; nothing is saved and no bot starts.
        """
        before = len(app.page.dialogs)
        self.save(app, token, user)
        assert len(app.page.dialogs) == before + 1  # still open, with the reason
        assert app.app.environment.read(ENV_BOT_TOKEN) is None and FakeBot.made == []
        assert not app.app.config_path.exists()

    def test_a_token_without_a_user_is_reported_once(self, app: App) -> None:
        """Checks: saving a token without a user ID twice.
        Expected: no bot, and the problem is logged once.
        """
        self.save(app, BOT_TOKEN)
        self.save(app)
        assert FakeBot.made == []
        assert app.shown_log.count(t("error.bot.no_user_id")) == 1

    def test_its_events_reach_the_log(self, app: App) -> None:
        """Checks: an event from the bot.
        Expected: it is logged as a warning.
        """
        self.save(app, BOT_TOKEN, BOT_USER)
        FakeBot.made[0].on_event("cannot connect", "warn")  # type: ignore[operator]
        app.app._drain()
        assert app.app.log_entries[-1][0] == "warn" and "cannot connect" in app.shown_log

    def test_its_warning_closes_once_connected(self, app: App) -> None:
        """Checks: the bot's warning, then a user ID, then a lost connection and its return, then a
            warning while connected.
        Expected: the warning closes once connected; the lost connection warns and closes when back;
            a warning while connected stays.
        """
        self.save(app, BOT_TOKEN)  # without a user ID
        app.app._drain()
        assert app.app.notice.visible and t("error.bot.no_user_id") in app.app.notice_text.value
        self.save(app, user=BOT_USER)
        app.app._drain()
        assert app.app.notice_count == 0 and not app.app.notice.visible

        # Lost and back; a warning while connected stays.
        bot = FakeBot.made[0]
        bot.state = BotState.CONNECTING
        bot.on_event("lost", "warn")  # type: ignore[operator]
        app.app._drain()
        assert app.app.notice_count == 1
        bot.state = BotState.CONNECTED
        app.app._drain()
        assert not app.app.notice.visible
        bot.on_event("not answered", "warn")  # type: ignore[operator]
        app.app._drain()
        assert app.app.notice.visible

    def test_another_warning_is_not_closed_with_it(self, app: App) -> None:
        """Checks: another warning while the bot's warning is shown, then connecting.
        Expected: the other warning stays.
        """
        self.save(app, BOT_TOKEN)
        app.app._log("the stop key was not sent", "warn")
        self.save(app, user=BOT_USER)
        app.app._drain()
        assert app.app.notice.visible and app.app.notice_count == 2

    def test_deleting_and_entering_exclude_each_other(self, app: App) -> None:
        """Checks: the delete boxes of the bot and the webhook, checked and unchecked after typing.
        Expected: checked: the field is disabled and empty; unchecked: it is enabled with its value
            back.
        """
        app.app.environment.write(ENV_WEBHOOK_URL, "https://discord.com/api/webhooks/1/x")
        self.save(app, BOT_TOKEN, BOT_USER)
        app.app._open_settings(None)  # type: ignore[arg-type]
        dialog = app.page.dialogs[-1]
        for field, box in (("new_token", "remove_bot"), ("new_url", "remove_url")):
            entry = labelled(dialog, t(f"gui.settings.{field}"))
            delete = labelled(dialog, t(f"gui.settings.{box}"))
            before, entry.value = entry.value, "typed"
            delete.value = True
            delete.on_change(None)
            assert entry.disabled and entry.value == ""
            delete.value = False
            delete.on_change(None)
            assert not entry.disabled and entry.value == before


class TestRecordingFolderLink:
    def test_the_folder_is_a_link_that_opens_it(
        self, app: App, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: NVIDIA App's recording folder in the window.
        Expected: a link with a tip on how to change it; a click opens the folder.
        """
        gui = app.app
        opened: list[str] = []
        monkeypatch.setattr(gui, "_open_folder", opened.append)
        monkeypatch.setattr("recslot.capture.read_gallery_dir", lambda: tmp_path)
        gui._refresh_watch_dir()
        assert gui.watch_dir_text.tooltip == t("gui.watch_dir.change_hint")
        (link,) = gui.watch_dir_text.spans or []
        assert link.text == str(tmp_path) and not gui.watch_dir_text.value
        link.on_click(None)  # type: ignore[misc, call-arg, operator]
        assert opened == [str(tmp_path)]

    def test_an_unknown_folder_is_plain_text(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: no recording folder found.
        Expected: plain text that says it is unknown.
        """
        gui = app.app
        monkeypatch.setattr("recslot.capture.read_gallery_dir", lambda: None)
        gui._refresh_watch_dir()
        assert gui.watch_dir_text.spans == []
        assert gui.watch_dir_text.value == t("gui.watch_dir.unknown")


class TestSettingsFile:
    def line(self, app: App) -> Any:
        app.app._open_settings(None)  # type: ignore[arg-type]
        return app.app._settings_file_line()

    def test_a_link_that_shows_the_file(self, app: App, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the settings file line when config.toml exists.
        Expected: a label and a link; a click shows the file.
        """
        app.app.config_path.write_text("lead = 5\n", encoding="utf-8")
        shown: list[str] = []
        monkeypatch.setattr(app.app, "_reveal", shown.append)
        label, link = self.line(app).spans
        assert label.text == t("gui.settings.file") and link.text.endswith("config.toml")
        link.on_click(None)
        assert shown == [link.text]

    def test_says_when_there_is_no_file_yet(self, app: App) -> None:
        """Checks: the settings file line with no config.toml.
        Expected: a note that there is no file yet.
        """
        app.app.config_path.unlink(missing_ok=True)
        assert self.line(app).spans[-1].text == t("gui.settings.file_not_yet")
