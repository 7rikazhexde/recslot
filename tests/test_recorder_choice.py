"""Choosing the recorder: the options of ``recslot run``, and the part of the form that offers
NVIDIA App or ffmpeg, a display or one of the open windows (made up ones here).
"""

from argparse import Namespace
from pathlib import Path

import pytest

from recslot.cli import UsageError, build_parser, build_runner, resolve_recorder
from recslot.config import Config, RecorderConfig, parse_config
from recslot.ffrecord import FfmpegRecorder
from recslot.gui.session import FormError, FormValues
from recslot.i18n import t
from recslot.screens import Display, Window, WindowTarget
from recslot.state import StateStore
from tests.conftest import FakeClock

PLAYER = Window(10, "demo.mp4", "player.exe", 100, 1280, 720)
NOTES = Window(20, "notes", "notes.exe", 200, 900, 600)
HIDDEN = Window(30, "paint", "paint.exe", 300, 0, 0, True)
WITH_FFMPEG = Config(recorder=RecorderConfig("ffmpeg", Path("D:\\rec")))


def parse(*argv: str) -> Namespace:
    return build_parser().parse_args(["run", "--now", "--duration", "10s", *argv])


class TestCommandLine:
    @pytest.mark.parametrize(
        ("argv", "config", "expected"),
        [
            ([], Config(recorder=RecorderConfig("nvidia")), "nvidia"),
            ([], WITH_FFMPEG, "ffmpeg"),
            (["--recorder", "nvidia"], WITH_FFMPEG, "nvidia"),
            (["--window", "demo"], Config(), "ffmpeg"),
            (["--display", "1"], Config(), "ffmpeg"),
        ],
    )
    def test_which_recorder(self, argv: list[str], config: Config, expected: str) -> None:
        """Checks: no option, config.toml, --recorder, and options only ffmpeg has.
        Expected: --recorder wins, then what needs ffmpeg, then config.toml, then NVIDIA App.
        """
        assert resolve_recorder(parse(*argv), config) == expected

    @pytest.mark.parametrize(
        "argv", [["--recorder", "nvidia", "--window", "demo"], ["--display", "0"]]
    )
    def test_refused(self, argv: list[str]) -> None:
        """Checks: a window for NVIDIA App, and display 0.
        Expected: an error instead of a recording of something else.
        """
        with pytest.raises(UsageError):
            resolve_recorder(parse(*argv), Config())

    def test_runner_for_ffmpeg(self, tmp_path: Path) -> None:
        """Checks: a window, no sound and a crop preset, with and without --watch-dir.
        Expected: a recorder with these options; it saves to --watch-dir, else to the folder in
            config.toml, and never asks NVIDIA App for its folder.
        """
        config = parse_config(
            {
                "recorder": {"name": "ffmpeg", "folder": "D:\\rec"},
                "crop": {"presets": {"player": "640:360:10:20"}},
            }
        )

        def no_gallery() -> Path | None:
            raise AssertionError("NVIDIA App was asked")

        for extra, folder in ([], Path("D:\\rec")), (["--watch-dir", str(tmp_path)], tmp_path):
            runner = build_runner(
                parse("--window", "demo", "--no-sound", "--crop", "player", *extra),
                config,
                clock=FakeClock(),
                store=StateStore(tmp_path / "state"),
                gallery_reader=no_gallery,
                environ={},
            )
            recorder = runner._direct
            assert isinstance(recorder, FfmpegRecorder)
            assert recorder.folder == folder == runner.options.watch_dir
            assert recorder.options.window == WindowTarget("demo")
            assert not recorder.options.sound
            assert str(recorder.options.region) == "crop=640:360:10:20"


class TestFormValues:
    def test_ffmpeg_window(self) -> None:
        """Checks: a form with ffmpeg, a window, a hotkey and --yes left from NVIDIA App.
        Expected: the very window is passed on, and neither the hotkey nor --yes.
        """
        target = WindowTarget("demo.mp4", "player.exe", 10)
        form = FormValues(
            duration="10s",
            recorder="ffmpeg",
            window=target,
            hotkey="alt+f9",
            assume_yes=True,
            save_dir="D:\\rec",
        )
        args = form.to_args()
        assert (args.recorder, args.window_target) == ("ffmpeg", target)
        assert (args.hotkey, args.yes, args.sound) == (None, False, True)
        assert args.watch_dir == Path("D:\\rec")

    def test_nvidia_wins_over_the_config(self) -> None:
        """Checks: NVIDIA App chosen in the form, with ffmpeg in config.toml.
        Expected: NVIDIA App.
        """
        assert resolve_recorder(FormValues(duration="10s").to_args(), WITH_FFMPEG) == "nvidia"


pytest.importorskip("flet")

from recslot.gui.recorder_view import RecorderPanel, window_text  # noqa: E402


class Panel:
    def __init__(self, config: RecorderConfig | None = None) -> None:
        self.windows = [PLAYER, NOTES, HIDDEN]
        self.now = 0.0
        self.changes = 0
        self.panel = RecorderPanel(
            config or RecorderConfig(),
            selector_width=244,
            on_event=lambda text: None,
            on_change=self._changed,
            on_pick_folder=lambda e: None,
            windows=lambda: list(self.windows),
            displays=lambda: [Display(1, 1280, 1024), Display(2, 1920, 1080, True)],
            monotonic=lambda: self.now,
        )

    def _changed(self) -> None:
        self.changes += 1

    def choose_ffmpeg(self, window: Window | None = None) -> RecorderPanel:
        panel = self.panel
        panel.recorder.value = "ffmpeg"
        panel._select_recorder(None)  # type: ignore[arg-type]
        if window is not None:
            panel.kind.selected = ["window"]
            panel._select_kind(None)  # type: ignore[arg-type]
            panel.window.value = str(window.handle)
            panel._select_window(None)  # type: ignore[arg-type]
        return panel


class TestPanel:
    def test_nvidia_shows_nothing_of_ffmpeg(self) -> None:
        """Checks: the form as it opens.
        Expected: NVIDIA App, without the fields for ffmpeg, and the values stay as they were.
        """
        panel = Panel().panel
        assert not panel.source.visible
        assert not panel.folder_row.visible
        assert panel.fill(FormValues()) == FormValues()

    def test_display(self) -> None:
        """Checks: ffmpeg with the whole screen.
        Expected: the main display is chosen, and its number is passed on.
        """
        panel = Panel().choose_ffmpeg()
        assert panel.source.visible and panel.display.visible and not panel.window.visible
        values = panel.fill(FormValues())
        assert (values.recorder, values.display, values.window) == ("ffmpeg", 2, None)

    def test_window(self) -> None:
        """Checks: ffmpeg with a window.
        Expected: the list is sorted by program, a minimized window cannot be chosen, and the
            chosen one is passed on with its handle.
        """
        panel = Panel().choose_ffmpeg(PLAYER)
        options = panel.window.options or []
        assert [(o.key, bool(o.disabled)) for o in options] == [
            ("20", False),
            ("30", True),
            ("10", False),
        ]
        assert panel.fill(FormValues()).window == WindowTarget("demo.mp4", "player.exe", 10)

    def test_the_note_on_sound_is_for_a_window_only(self) -> None:
        """Checks: the note that one program's windows cannot be recorded with separate sound.
        Expected: shown over the sound field for a window, not for the whole screen.
        """
        assert Panel().choose_ffmpeg().sound.tooltip is None
        sound = Panel().choose_ffmpeg(PLAYER).sound
        assert sound.tooltip == t("gui.recorder.sound_hint")

    def test_the_note_on_the_sound_of_a_mac(self, mac: None) -> None:
        """Checks: the whole screen of a Mac with sound, without sound, and then a window.
        Expected: a note that every source is recorded, none, and the note for a window.
        """
        panel = Panel(RecorderConfig("screencapturekit")).panel
        assert panel.sound.tooltip == t("gui.recorder.sound_all_hint")
        panel.sound.value = "off"
        panel._select_sound(None)  # type: ignore[arg-type]
        assert panel.sound.tooltip is None
        panel.kind.selected = ["window"]
        panel._select_kind(None)  # type: ignore[arg-type]
        assert panel.sound.tooltip == t("gui.recorder.sound_hint")

    def test_the_choice_to_mute_a_mac(self, mac: None) -> None:
        """Checks: the choice to mute, as the settings have it, switched off, and new settings.
        Expected: shown and handed over; a choice made in the form stays.
        """
        muted = RecorderConfig("screencapturekit", mute=True)
        panel = Panel(muted).panel
        assert panel.mute.visible and panel.fill(FormValues()).mute is True
        panel.mute.value = False
        assert panel.fill(FormValues()).mute is False
        panel.apply_config(muted, muted)
        assert panel.mute.value is False

    def test_no_choice_to_mute_elsewhere(self) -> None:
        """Checks: the choice to mute on Windows, in the form and as an option.
        Expected: not shown, not handed over, and refused with a reason.
        """
        panel = Panel().choose_ffmpeg()
        assert not panel.mute.visible and panel.fill(FormValues()).mute is None
        with pytest.raises(UsageError, match="Mac"):
            resolve_recorder(parse("--mute"), Config())

    def test_no_window_chosen(self) -> None:
        """Checks: the start button with no window chosen.
        Expected: an error that asks for one.
        """
        made = Panel()
        panel = made.choose_ffmpeg()
        panel.kind.selected = ["window"]
        with pytest.raises(FormError, match=t("form.error.no_window")):
            panel.fill(FormValues())

    def test_the_list_follows_windows(self) -> None:
        """Checks: a window opened, looked for within a second and after it.
        Expected: it appears after the second, and nothing changes while the list is the same.
        """
        made = Panel()
        panel = made.choose_ffmpeg(PLAYER)
        made.windows.append(Window(40, "new", "zoo.exe", 1, 10, 10))
        assert not panel.refresh()
        made.now += 1.5
        assert panel.refresh()
        assert "40" in [o.key for o in panel.window.options or []]
        made.now += 1.5
        assert not panel.refresh()

    def test_the_chosen_window_is_closed(self) -> None:
        """Checks: the chosen window is closed, then another one is chosen.
        Expected: it stays in the field with an error, and nothing starts; the error goes with
            the new choice.
        """
        made = Panel()
        panel = made.choose_ffmpeg(PLAYER)
        made.windows.remove(PLAYER)
        with pytest.raises(FormError, match=t("gui.recorder.closed")):
            panel.fill(FormValues())
        assert panel.window_error.visible
        assert panel.window.value == "10"
        panel.window.value = "20"
        panel._select_window(None)  # type: ignore[arg-type]
        assert not panel.window_error.visible
        assert "10" not in [o.key for o in panel.window.options or []]

    def test_settings_change(self) -> None:
        """Checks: other settings while the form shows the old ones, and after the folder was
            typed by hand.
        Expected: the form follows, but what was typed stays.
        """
        panel = Panel().panel
        after = RecorderConfig("ffmpeg", Path("D:\\rec"), False)
        panel.folder.value = "E:\\mine"
        panel.apply_config(RecorderConfig(), after)
        assert (panel.recorder.value, panel.sound.value) == ("ffmpeg", "off")
        assert panel.folder.value == "E:\\mine"

    def test_long_titles_are_cut(self) -> None:
        """Checks: a title of 200 letters.
        Expected: cut with an ellipsis, with the size still shown.
        """
        text = window_text(Window(1, "a" * 200, "player.exe", 1, 640, 360))
        assert "…" in text and "640" in text and len(text) < 100


class NoScreen:
    """A Mac that does not let recslot look at the screen."""

    asked = 0

    def version(self) -> int:
        return 26

    def allowed(self) -> bool:
        return False

    def ask(self) -> None:
        self.asked += 1


class TestPanelOnAMac:
    def test_a_window_that_is_not_on_the_screen(self, mac: None) -> None:
        """Checks: a window on another desktop is chosen, then it is shown.
        Expected: it can be chosen, with a note to have it on the screen; the note goes.
        """
        made = Panel(RecorderConfig("screencapturekit"))
        panel = made.choose_ffmpeg(HIDDEN)
        options = {o.key: o for o in panel.window.options or []}
        assert not options["30"].disabled
        assert options["30"].text == t("gui.recorder.hidden", name="paint: paint")
        assert panel.window_error.value == t("gui.recorder.show_it")
        window = panel.fill(FormValues()).window
        assert window is not None and window.handle == 30
        made.windows[2] = Window(30, "paint", "paint.exe", 300, 800, 600)
        assert panel.refresh(force=True) and not panel.window_error.visible

    def test_no_permission(self, mac: None, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: macOS does not allow recslot to look at the screen, for both kinds of choice.
        Expected: the form says what to allow and nothing starts; macOS asks the user only once.
        """
        screen = NoScreen()
        monkeypatch.setattr("recslot.gui.recorder_view.mac_screen", lambda: screen)
        panel = RecorderPanel(
            RecorderConfig("screencapturekit"),
            selector_width=244,
            on_event=lambda text: None,
            on_change=lambda: None,
            on_pick_folder=lambda e: None,
        )
        reason = t("error.capture.no_permission")
        assert panel.window_error.visible and panel.window_error.value == reason
        with pytest.raises(FormError) as display:
            panel.fill(FormValues())
        panel.kind.selected = ["window"]
        panel._select_kind(None)  # type: ignore[arg-type]
        with pytest.raises(FormError) as window:
            panel.fill(FormValues())
        assert str(display.value) == str(window.value) == reason
        assert screen.asked == 1

    def test_names(self, mac: None) -> None:
        """Checks: the sound of everything, and a program with a dot in its name.
        Expected: it is called the Mac, not the PC; the name is not cut.
        """
        panel = Panel(RecorderConfig("screencapturekit")).panel
        assert (panel.sound.options or [])[0].text == "Mac 全体の音"
        assert window_text(Window(1, "a", "Tool 2.0", 1, 9, 8)).startswith("Tool 2.0: a")
