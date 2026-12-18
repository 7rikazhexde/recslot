"""The window's behavior, on a fake page (no Flet client is started)."""

import asyncio
import threading
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("flet")

import flet as ft

from recslot.config import Config, parse_config
from recslot.crop import Cropper, CropQueue, CropRect, Printer
from recslot.gui.app import BUTTON_LABELS_MIN_WIDTH, RecslotApp
from recslot.gui.session import ConfirmRequest, FormError, FormValues, Progress
from recslot.i18n import t
from recslot.runner import Outcome
from recslot.state import Status

CONFIG = parse_config(
    {"crop": {"presets": {"player": "640:360:100:50"}}, "resize": {"width": 640}},
    Path("config.toml"),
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
        self.controls: list[ft.Control] = []
        self.dialogs: list[Any] = []
        self.platform_brightness = ft.Brightness.LIGHT
        self.theme_mode: ft.ThemeMode | None = None

    def add(self, *controls: ft.Control) -> None:
        self.controls += controls

    def update(self) -> None:
        pass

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
        from recslot.crop import CropJob

        job = CropJob(folder / name, folder / f"out_{name}", CropRect(640, 360, 0, 0))
        self.queue.submit(job, log, lambda result: None)


@pytest.fixture
def ffmpeg() -> Iterator[Ffmpeg]:
    fake = Ffmpeg()
    yield fake
    fake.release.set()
    assert fake.queue.wait(10)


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


class TestReservation:
    def test_start_passes_the_form_and_switches_the_buttons(self, app: App) -> None:
        app.app.duration.value = "30m"
        app.app.output_dir.value = "D:\\out"
        app.press(app.app.start_button)

        assert app.session.started[0].duration == "30m"
        assert app.session.started[0].output_dir == "D:\\out"
        assert app.app.start_button.disabled and not app.app.stop_button.disabled

    def test_a_form_error_is_shown_and_nothing_starts(self, app: App) -> None:
        app.session.error = "bad time"
        app.press(app.app.start_button)

        assert app.app.error.visible and app.app.error.value == "bad time"
        assert not app.app.start_button.disabled

    @pytest.mark.parametrize(
        ("status", "label"),
        [(Status.WAITING, "gui.status.waiting"), (Status.RECORDING, "gui.status.recording")],
    )
    def test_the_panel_shows_the_state_and_the_time_left(
        self, app: App, status: Status, label: str
    ) -> None:
        app.session.running = True
        app.session.shown = Progress(
            status, 3661, datetime(2026, 12, 19, 21), datetime(2026, 12, 19, 22)
        )
        app.app._drain()

        assert app.app.status_label.value == t(label)
        assert app.app.countdown.value == "01:01:01"
        assert "21:00:00" in (app.app.times.value or "")

    def test_the_panel_is_idle_without_a_run(self, app: App) -> None:
        app.app._drain()
        assert app.app.status_label.value == t("gui.status.idle")
        assert app.app.countdown.value == "--:--:--"

    def test_stop_asks_the_session_once(self, app: App) -> None:
        app.press(app.app.start_button)
        app.press(app.app.stop_button)
        assert app.session.calls == ["stop"]
        assert app.app.stop_button.disabled

    def test_the_end_of_a_run_is_logged_and_enables_start(self, app: App) -> None:
        app.press(app.app.start_button)
        app.app.finished.put((Outcome.COMPLETED, None))
        app.app._drain()
        assert t("gui.outcome.completed") in app.shown_log
        assert not app.app.start_button.disabled and app.app.stop_button.disabled

    def test_a_failed_run_shows_its_error(self, app: App) -> None:
        app.app.finished.put((None, "SendInput failed"))
        app.app._drain()
        assert app.app.error.value == "SendInput failed"
        assert app.app.log_entries[-1][0] == "warn"


class TestConfirmation:
    def request(self, app: App) -> tuple[ConfirmRequest, list[bool]]:
        answers: list[bool] = []
        request = SimpleNamespace(message="Continue?", timeout=60.0, answer=answers.append)
        app.app.ask_queue.put(request)  # type: ignore[arg-type]
        app.app._drain()
        return request, answers  # type: ignore[return-value]

    @pytest.mark.parametrize(("label", "answer"), [("go", True), ("cancel", False)])
    def test_the_buttons_answer(self, app: App, label: str, answer: bool) -> None:
        _, answers = self.request(app)
        app.dialog_button(t(f"gui.confirm.{label}"))()
        assert answers == [answer]
        assert app.page.dialogs == []

    def test_it_closes_when_the_question_ends(self, app: App) -> None:
        request, _ = self.request(app)
        app.app.dismiss_queue.put(request)
        app.app._drain()
        assert app.page.dialogs == []


class TestProcessing:
    def test_process_passes_the_checked_boxes(self, app: App) -> None:
        app.app.video_target.value = "D:\\videos"
        app.app.crop.value = True
        app.app.resize.value = True
        app.press(app.app.process_button)
        assert app.session.processed == [("D:\\videos", "player", "640")]
        assert t("gui.log.videos_queued", count=2) in app.shown_log

    def test_an_error_is_shown(self, app: App) -> None:
        app.session.error = "no videos"
        app.press(app.app.process_button)
        assert app.app.error.value == "no videos"

    def test_cancel_is_enabled_only_while_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        app.app._drain()
        assert app.app.cancel_crops_button.disabled

        ffmpeg.submit(tmp_path, "a.mp4")
        ffmpeg.submit(tmp_path, "b.mp4")
        assert ffmpeg.started.wait(5)
        app.app._drain()
        assert not app.app.cancel_crops_button.disabled

        app.press(app.app.cancel_crops_button)
        assert app.app.cancel_crops_button.disabled
        assert t("gui.log.cancelled", count=2) in app.shown_log
        assert ffmpeg.queue.wait(5)

    def test_a_reservation_can_start_while_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(5)
        app.app._drain()
        app.press(app.app.start_button)
        app.app._drain()
        assert app.session.running
        assert not app.app.cancel_crops_button.disabled


class TestClosing:
    def test_an_idle_window_closes_at_once(self, app: App) -> None:
        app.close_window()
        assert app.page.window.destroyed

    def test_a_recording_is_stopped_first(self, app: App) -> None:
        app.session.running = True
        app.close_window()
        assert app.session.calls == ["stop", "wait"]
        assert app.page.window.destroyed

    def test_processing_asks_and_can_be_kept(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(5)
        app.close_window()
        assert not app.page.window.destroyed
        app.dialog_button(t("gui.button.cancel"))()
        assert not app.page.window.destroyed and not app.app.closing
        assert ffmpeg.queue.pending == 1

    def test_close_now_cancels_the_processing(
        self, app: App, ffmpeg: Ffmpeg, tmp_path: Path
    ) -> None:
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(5)
        app.close_window()
        app.dialog_button(t("gui.close.now"))()
        assert app.page.window.destroyed
        assert ffmpeg.queue.pending == 0 and not ffmpeg.release.is_set()

    def test_close_when_done_waits(self, app: App, ffmpeg: Ffmpeg, tmp_path: Path) -> None:
        ffmpeg.submit(tmp_path, "a.mp4")
        assert ffmpeg.started.wait(5)
        app.close_window()
        threading.Timer(0.3, ffmpeg.release.set).start()
        app.dialog_button(t("gui.close.after"))()
        assert ffmpeg.release.is_set()
        assert app.page.window.destroyed


class TestLog:
    def test_the_filter_hides_lines_without_losing_them(self, app: App) -> None:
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
        app.app._log("one")
        app.app._clear_log()
        assert app.shown_log == "" and app.app.log_entries == []

    def test_an_output_is_a_link_to_its_folder(
        self, app: App, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        commands: list[str] = []
        monkeypatch.setattr("recslot.gui.app.subprocess.Popen", commands.append)
        video = tmp_path / "a_crop.mp4"
        video.write_bytes(b"x")
        app.app._log(f"VIDEO done: {video} (1.0 KB, 1.0 s)")
        link = next(span for span in app.app.log_text.spans or [] if span.on_click)
        link.on_click(None)  # type: ignore[misc, call-arg, operator]
        assert commands == [f'explorer /select,"{video}"']


class TestWindow:
    def test_narrow_windows_get_icon_buttons(self, app: App) -> None:
        gui = app.app
        pairs = (
            (gui.copy_button, gui.copy_icon_button),
            (gui.clear_button, gui.clear_icon_button),
            (gui.crop_select_button, gui.crop_select_icon_button),
        )
        gui._fit_to_width(BUTTON_LABELS_MIN_WIDTH - 1)
        assert all(not labelled.visible and icon.visible for labelled, icon in pairs)
        gui._fit_to_width(BUTTON_LABELS_MIN_WIDTH)
        assert all(labelled.visible and not icon.visible for labelled, icon in pairs)

    def test_the_theme_button_switches(self, app: App) -> None:
        app.app._toggle_theme(None)  # type: ignore[arg-type]
        assert app.page.theme_mode is ft.ThemeMode.DARK
        app.app._toggle_theme(None)  # type: ignore[arg-type]
        assert app.page.theme_mode is ft.ThemeMode.LIGHT

    def test_about_and_settings_open(self, app: App) -> None:
        app.app._open_about(None)  # type: ignore[arg-type]
        app.app._open_settings(None)  # type: ignore[arg-type]
        assert len(app.page.dialogs) == 2

    def test_select_area_without_a_video_asks_for_one(self, app: App) -> None:
        asked: list[str] = []

        async def pick_files(dialog_title: str, **kwargs: object) -> list[object]:
            asked.append(dialog_title)
            return []

        app.app.picker = SimpleNamespace(pick_files=pick_files)  # type: ignore[assignment]
        asyncio.run(app.app._open_crop_select(None))
        assert asked == [t("gui.dialog.select_video")]
        assert app.page.dialogs == []
