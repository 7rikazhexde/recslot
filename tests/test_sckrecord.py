"""Recording a Mac with ScreenCaptureKit: what the recorder checks before, and what it makes of
the end of a recording. No Mac is needed and nothing is recorded: a fake screen stands in. Only
the last tests use the framework itself, on a Mac, and they capture nothing either.
"""

import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from recslot.captureerror import CaptureError
from recslot.cli import build_parser, build_runner, resolve_recorder
from recslot.config import Config, ConfigError, parse_config
from recslot.crop import CropRect
from recslot.ffrecord import CaptureOptions
from recslot.gui.session import FormValues
from recslot.sckrecord import ASK_AGAIN, Picture, ScreenCaptureKitRecorder, ask_again
from recslot.screens import Display, Window, WindowTarget
from recslot.state import StateStore
from tests.conftest import T0, FakeClock

BROWSER = Window(10, "demo - Browser", "Browser", 100, 1280, 720)
HIDDEN = Window(20, "notes", "Notes", 200, 900, 600, True)
SIDE = Display(1, 1280, 1024, False, 8)
MAIN = Display(2, 1470, 956, True, 7)
NAME = "recslot 2026-12-11 20.59.00.mp4"


def picture(width: int = 100, height: int = 80, dots: dict[tuple[int, int], int] | None = None):  # type: ignore[no-untyped-def]
    """A black picture, but for ``dots``; 12 bytes at the end of each row belong to no dot."""
    row = width * 4 + 12
    data = bytearray(row * height)
    for y in range(height):
        data[y * row + 3 : y * row + width * 4 : 4] = b"\xff" * width  # opaque
        data[y * row + width * 4 : (y + 1) * row] = b"\xff" * 12
    for (x, y), value in (dots or {}).items():
        data[y * row + x * 4 + 1] = value
    return Picture(width, height, row, bytes(data))


LIGHT = Picture(100, 80, 400, b"\x80" * 400 * 80)


class FakeStream:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.over = False
        self.trouble: str | None = None
        self.complete = True
        self.refuse: str | None = None
        self.stops = 0

    def start(self) -> None:
        self.path.write_bytes(b"video")
        if self.refuse:
            raise CaptureError(self.refuse)

    def ended(self) -> bool:
        return self.over

    def problem(self) -> str | None:
        return self.trouble

    def stop(self) -> bool:
        self.stops += 1
        return self.complete


class FakeScreen:
    def __init__(self) -> None:
        self.macos = 15
        self.permission = True
        self.asked = 0
        self.pictures = [LIGHT]
        self.looked: list[Window | Display] = []
        self.offscreen: set[int] = set()
        self.open_windows = [BROWSER, HIDDEN]
        self.started_by: frozenset[int] = frozenset()
        self.opened: list[tuple[Window | Display, bool]] = []
        self.refuse: str | None = None
        self.silent = False
        self.stream: FakeStream | None = None

    def version(self) -> int:
        return self.macos

    def allowed(self) -> bool:
        return self.permission

    def ask(self) -> None:
        self.asked += 1

    def displays(self) -> list[Display]:
        return [SIDE, MAIN]

    def windows(self) -> list[Window]:
        return self.open_windows

    def launchers(self) -> frozenset[int]:
        return self.started_by

    def hidden(self, handle: int) -> bool:
        return handle in self.offscreen

    def picture(self, source: Window | Display) -> Picture:
        self.looked.append(source)
        if self.silent:
            raise CaptureError("no_answer")
        return self.pictures.pop(0) if len(self.pictures) > 1 else self.pictures[0]

    def open(self, source: Window | Display, path: Path, sound: bool) -> FakeStream:
        self.opened.append((source, sound))
        self.stream = FakeStream(path)
        self.stream.refuse = self.refuse
        return self.stream


def make(
    folder: Path, options: CaptureOptions | None = None
) -> tuple[ScreenCaptureKitRecorder, FakeScreen]:
    screen = FakeScreen()
    recorder = ScreenCaptureKitRecorder(
        options or CaptureOptions(), folder, screen=lambda: screen, sleep=lambda seconds: None
    )
    return recorder, screen


class TestPicture:
    def test_black_but_for_the_edge(self) -> None:
        """Checks: a black picture, also with bright dots at its very edge, and one dot inside.
        Expected: black, black, and not black; the bytes after each row and the opacity do not
            count.
        """
        assert picture().is_black()
        assert picture(dots={(2, 2): 255, (97, 78): 255}).is_black()
        assert not picture(dots={(50, 40): 255}).is_black()

    def test_only_the_region_counts(self) -> None:
        """Checks: a bright dot outside the crop region, and a region larger than the picture.
        Expected: black inside the region; a region that does not fit is not used.
        """
        dotted = picture(dots={(90, 40): 255 - 1, (85, 40): 255})
        assert dotted.is_black(CropRect(40, 40, 10, 10))
        assert not dotted.is_black(CropRect(400, 400, 0, 0))


class TestBefore:
    def test_ready(self, tmp_path: Path) -> None:
        """Checks: prepare on macOS 15 with the permission, for a folder that does not exist.
        Expected: the folder is made and macOS is not asked again.
        """
        recorder, screen = make(tmp_path / "Movies" / "recslot")
        recorder.prepare()
        assert recorder.folder.is_dir() and not screen.asked

    def test_without_the_permission(self, tmp_path: Path) -> None:
        """Checks: prepare while screen recording is not allowed.
        Expected: macOS is asked once, and an error tells how to allow it.
        """
        recorder, screen = make(tmp_path)
        screen.permission = False
        with pytest.raises(CaptureError) as info:
            recorder.prepare()
        assert info.value.key == "no_permission" and screen.asked == 1

    def test_an_old_macos(self, tmp_path: Path) -> None:
        """Checks: prepare on macOS 14.
        Expected: an error that names the version that is needed.
        """
        recorder, screen = make(tmp_path)
        screen.macos = 14
        with pytest.raises(CaptureError) as info:
            recorder.prepare()
        assert info.value.key == "old_macos" and "15" in info.value.reason()

    @pytest.mark.parametrize(("number", "expected"), [(0, MAIN), (1, SIDE), (2, MAIN)])
    def test_which_display(self, tmp_path: Path, number: int, expected: Display) -> None:
        """Checks: no number, and the number of each display.
        Expected: the main display without a number, else the one with that number.
        """
        recorder, screen = make(tmp_path, CaptureOptions(display=number))
        recorder.check()
        assert screen.looked == [expected]

    def test_nothing_to_record(self, tmp_path: Path) -> None:
        """Checks: a display and a window that do not exist.
        Expected: an error for each.
        """
        for options, key in (
            (CaptureOptions(display=5), "display_missing"),
            (CaptureOptions(WindowTarget("other")), "window_missing"),
        ):
            recorder, _ = make(tmp_path, options)
            with pytest.raises(CaptureError) as info:
                recorder.check()
            assert info.value.key == key

    def test_a_black_picture(self, tmp_path: Path) -> None:
        """Checks: a picture that is black at first, and one that stays black.
        Expected: the first is good; the second is an error after looking several times.
        """
        recorder, screen = make(tmp_path)
        screen.pictures = [picture(), picture(), LIGHT]
        recorder.check()
        assert len(screen.looked) == 3
        screen.looked.clear()
        screen.pictures = [picture()]
        with pytest.raises(CaptureError) as info:
            recorder.check()
        assert info.value.key == "black" and len(screen.looked) > 3

    def test_a_black_part(self, tmp_path: Path) -> None:
        """Checks: a picture with a light dot that is black elsewhere, and one that turns light.
        Expected: the first can be recorded and tells how much is black; the second does not.
        """
        recorder, screen = make(tmp_path)
        screen.pictures = [picture(dots={(50, 40): 200})]
        recorder.check()
        assert recorder.black_part is not None and len(screen.looked) == 3
        recorder, screen = make(tmp_path)
        screen.pictures = [picture(dots={(50, 40): 200}), LIGHT]
        recorder.check()
        assert recorder.black_part is None and len(screen.looked) == 2

    def test_macos_does_not_answer(self, tmp_path: Path) -> None:
        """Checks: no picture because macOS stays silent, then one because it answers again.
        Expected: no error, but the recorder tells that nobody looked; then it looked.
        """
        recorder, screen = make(tmp_path)
        screen.silent = True
        recorder.check()
        assert recorder.unchecked
        screen.silent = False
        recorder.check()
        assert recorder.unchecked is None

    def test_a_window_that_is_not_on_the_screen(self, tmp_path: Path) -> None:
        """Checks: a window that is minimized or on another desktop, with and without a picture.
        Expected: it is recorded if it has a picture; if not, the error says why.
        """
        recorder, screen = make(tmp_path, CaptureOptions(WindowTarget("notes")))
        recorder.check()
        screen.pictures = [picture()]
        with pytest.raises(CaptureError) as info:
            recorder.check()
        assert info.value.key == "window_hidden"


class TestAskAgain:
    @pytest.mark.parametrize(
        ("answers", "asked", "came"), [(1, 1, True), (3, 3, True), (99, 4, False)]
    )
    def test_lost_answers(self, answers: int, asked: int, came: bool) -> None:
        """Checks: macOS answers the first question, only the third one, and none at all.
        Expected: asked until it answers, and no longer than the time allows.
        """
        requests: list[int] = []
        result = ask_again(
            lambda: requests.append(1), lambda seconds: len(requests) >= answers, 4 * ASK_AGAIN
        )
        assert (len(requests), result) == (asked, came)


class TestWhichWindow:
    TERMINAL = Window(30, "recslot run --window demo", "Terminal", 300, 860, 500)

    def look(self, folder: Path, target: WindowTarget, *windows: Window) -> Window | Display:
        recorder, screen = make(folder, CaptureOptions(target))
        screen.open_windows = list(windows)
        screen.started_by = frozenset({self.TERMINAL.pid})
        recorder.check()
        return screen.looked[0]

    def test_not_the_terminal_with_the_command(self, tmp_path: Path) -> None:
        """Checks: a terminal in front whose title shows the command, and so the wanted title;
            with and without the wanted window.
        Expected: the wanted window; without it an error, not a recording of the terminal.
        Notes: a real recording on a Mac showed the terminal.
        """
        target = WindowTarget("demo")
        assert self.look(tmp_path, target, self.TERMINAL, BROWSER) == BROWSER
        with pytest.raises(CaptureError) as info:
            self.look(tmp_path, target, self.TERMINAL)
        assert info.value.key == "window_missing"

    def test_the_terminal_when_it_is_meant(self, tmp_path: Path) -> None:
        """Checks: the whole title of the terminal, and the terminal chosen from a list.
        Expected: the terminal.
        """
        whole = WindowTarget(self.TERMINAL.title)
        listed = WindowTarget("old title", "Terminal", self.TERMINAL.handle)
        for target in (whole, listed):
            assert self.look(tmp_path, target, BROWSER, self.TERMINAL) == self.TERMINAL

    def test_a_window_on_the_screen_comes_first(self, tmp_path: Path) -> None:
        """Checks: a minimized window and one on the screen that both have the title.
        Expected: the one on the screen.
        """
        away = Window(40, "demo - old", "Browser", 100, 800, 600, True)
        assert self.look(tmp_path, WindowTarget("demo"), away, BROWSER) == BROWSER


class TestRecording:
    def test_a_window(self, tmp_path: Path) -> None:
        """Checks: a window without sound, recorded and stopped.
        Expected: the file grows under its final name, and that name is returned.
        """
        recorder, screen = make(tmp_path, CaptureOptions(WindowTarget("demo"), sound=False))
        recorder.start(T0)
        assert screen.opened == [(BROWSER, False)]
        assert (recorder.source, recorder.sound) == ("window", False)
        assert recorder.chosen == "Browser, 1280 x 720 points"  # not the title
        assert recorder.writing == tmp_path / NAME
        assert not recorder.ended() and not recorder.paused()
        screen.offscreen = {BROWSER.handle}
        assert recorder.paused()
        assert recorder.stop() == tmp_path / NAME
        assert recorder.writing is None

    def test_silent_speakers(self, tmp_path: Path) -> None:
        """Checks: a recording that mutes the Mac, one that macOS refuses, and one without it.
        Expected: muted once it records and back after the stop; never touched otherwise.
        """
        calls: list[str] = []

        class Speakers:
            def start(self) -> bool:
                calls.append("mute")
                return True

            def stop(self) -> bool:
                calls.append("back")
                return False

        def recorder(refuse: str | None = None, mute: bool = True) -> ScreenCaptureKitRecorder:
            screen = FakeScreen()
            screen.refuse = refuse
            return ScreenCaptureKitRecorder(
                CaptureOptions(mute=mute), tmp_path, screen=lambda: screen, mute=Speakers
            )

        muted = recorder()
        muted.start(T0)
        assert calls == ["mute"] and muted.speaker_problem is None
        muted.stop()
        assert calls == ["mute", "back"]
        assert "may still be muted" in (muted.speaker_problem or "")
        with pytest.raises(CaptureError):
            recorder(refuse="black").start(T0)
        plain = recorder(mute=False)
        plain.start(T0)
        plain.stop()
        assert calls == ["mute", "back"]

    def test_an_old_file_is_kept(self, tmp_path: Path) -> None:
        """Checks: a file that already has the name of the recording.
        Expected: the recording gets another name and the old file is unchanged.
        """
        (tmp_path / NAME).write_bytes(b"old")
        recorder, _ = make(tmp_path)
        recorder.start(T0)
        assert recorder.stop() == tmp_path / NAME.replace(".mp4", " (1).mp4")
        assert (tmp_path / NAME).read_bytes() == b"old"

    def test_the_window_is_closed(self, tmp_path: Path) -> None:
        """Checks: macOS ends the recording because the window is gone.
        Expected: it has ended, and what was recorded is saved without an error.
        """
        recorder, screen = make(tmp_path, CaptureOptions(WindowTarget("demo")))
        recorder.start(T0)
        assert screen.stream is not None
        screen.stream.over = True
        assert recorder.ended()
        assert recorder.stop() == tmp_path / NAME

    def test_failures_at_the_end(self, tmp_path: Path) -> None:
        """Checks: a recording that failed, and one that macOS did not complete.
        Expected: an error that names the file, which is kept.
        """
        for trouble, complete, key in (
            ("disk full", True, "sck_ended"),
            (None, False, "not_finished"),
        ):
            recorder, screen = make(tmp_path)
            recorder.start(T0)
            assert screen.stream is not None
            screen.stream.trouble, screen.stream.complete = trouble, complete
            with pytest.raises(CaptureError) as info:
                recorder.stop()
            assert info.value.key == key and str(screen.stream.path) in info.value.reason()
            assert screen.stream.path.is_file()

    def test_a_start_that_fails(self, tmp_path: Path) -> None:
        """Checks: macOS refuses to start.
        Expected: the error is passed on, the stream is ended and no file is left.
        """
        recorder, screen = make(tmp_path)
        screen.refuse = "no_picture"
        with pytest.raises(CaptureError):
            recorder.start(T0)
        assert screen.stream is not None and screen.stream.stops == 1
        assert list(tmp_path.iterdir()) == []
        assert recorder.writing is None


def parse(*argv: str) -> Namespace:
    return build_parser().parse_args(["run", "--now", "--duration", "10s", *argv])


@pytest.mark.usefixtures("mac")
class TestChoice:
    def test_the_only_recorder(self) -> None:
        """Checks: no option, a window and a display on a Mac, and the form of the GUI.
        Expected: ScreenCaptureKit each time, and recordings go to Movies.
        """
        for argv in ([], ["--window", "demo"], ["--display", "1"]):
            assert resolve_recorder(parse(*argv), Config()) == "screencapturekit"
        assert FormValues(duration="10s").recorder == "screencapturekit"
        assert Config().recorder.save_folder == Path.home() / "Movies" / "recslot"

    @pytest.mark.parametrize("name", ["nvidia", "ffmpeg"])
    def test_the_recorders_of_windows_are_refused(self, name: str) -> None:
        """Checks: the recorders of Windows in config.toml and as an option on a Mac.
        Expected: an error that names ScreenCaptureKit, and no other recorder instead.
        """
        with pytest.raises(ConfigError, match="screencapturekit"):
            parse_config({"recorder": {"name": name}})
        with pytest.raises(SystemExit):
            parse("--recorder", name)

    def test_muting(self, tmp_path: Path) -> None:
        """Checks: no choice, [recorder] mute, --no-mute over it, a wrong value, and the form.
        Expected: off, on, off, an error, and the option that the form was given.
        """

        def mutes(config: Config, *argv: str) -> bool:
            args = parse("--watch-dir", str(tmp_path), *argv)
            store = StateStore(tmp_path / "state.json")
            runner = build_runner(args, config, store=store, clock=FakeClock(T0))
            recorder = runner._direct
            assert isinstance(recorder, ScreenCaptureKitRecorder)
            return recorder.options.mute

        on = parse_config({"recorder": {"mute": True}})
        assert not mutes(Config()) and mutes(on) and not mutes(on, "--no-mute")
        assert mutes(Config(), "--mute")
        with pytest.raises(ConfigError, match="mute"):
            parse_config({"recorder": {"mute": "yes"}})
        assert "--mute" in FormValues(duration="10s", mute=True).to_argv()
        assert "--no-mute" in FormValues(duration="10s", mute=False).to_argv()
        assert not any("mute" in part for part in FormValues(duration="10s").to_argv())

    def test_the_runner(self, tmp_path: Path) -> None:
        """Checks: build_runner for a window on a Mac, without --dry-run.
        Expected: the recorder for a Mac with these options; no hotkey sender is needed.
        """
        runner = build_runner(
            parse("--window", "demo", "--no-sound", "--watch-dir", str(tmp_path)),
            Config(),
            clock=FakeClock(),
            store=StateStore(tmp_path / "state"),
            environ={},
        )
        recorder = runner._direct
        assert isinstance(recorder, ScreenCaptureKitRecorder)
        assert recorder.folder == tmp_path
        assert recorder.options == CaptureOptions(WindowTarget("demo"), sound=False)


def test_not_offered_on_windows() -> None:
    """Checks: ScreenCaptureKit in config.toml on Windows.
    Expected: an error that names the recorders of Windows.
    """
    with pytest.raises(ConfigError, match="nvidia, ffmpeg"):
        parse_config({"recorder": {"name": "screencapturekit"}})


@pytest.mark.skipif(sys.platform != "darwin", reason="ScreenCaptureKit is macOS only")
class TestFramework:
    def test_the_calls_exist(self) -> None:
        """Checks: every method of the framework that the recorder calls by name.
        Expected: this macOS knows them all.
        Notes: captures nothing and needs no permission.
        """
        import ScreenCaptureKit as SCK  # pyright: ignore[reportMissingImports]

        for owner, names in {
            SCK.SCScreenshotManager: ["captureImageWithFilter:configuration:completionHandler:"],
            SCK.SCShareableContent: [
                "getShareableContentExcludingDesktopWindows:onScreenWindowsOnly:completionHandler:"
            ],
        }.items():
            assert all(owner.respondsToSelector_(name) for name in names)
        for owner, names in {
            SCK.SCStream: [
                "initWithFilter:configuration:delegate:",
                "addRecordingOutput:error:",
                "startCaptureWithCompletionHandler:",
                "stopCaptureWithCompletionHandler:",
            ],
            SCK.SCContentFilter: [
                "initWithDesktopIndependentWindow:",
                "initWithDisplay:excludingWindows:",
                "contentRect",
                "pointPixelScale",
            ],
            SCK.SCStreamConfiguration: ["setPixelFormat:", "setShowsCursor:", "setCapturesAudio:"],
            SCK.SCRecordingOutputConfiguration: ["setOutputURL:", "setVideoCodecType:"],
            SCK.SCRecordingOutput: ["initWithConfiguration:delegate:"],
        }.items():
            assert all(owner.instancesRespondToSelector_(name) for name in names)

    def test_the_lists_do_not_need_the_framework(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: the displays and windows of this Mac while ScreenCaptureKit never answers.
        Expected: both are listed at once, with one main display. The titles need a permission,
            so there may be no window.
        """
        from recslot import sck

        def lost() -> None:
            raise AssertionError("ScreenCaptureKit was asked")

        monkeypatch.setattr(sck, "_shareable", lost)
        screen = sck.MacScreen()
        assert [display.primary for display in screen.displays()].count(True) <= 1
        assert all(window.title and window.pid for window in screen.windows())

    def test_a_closed_window_is_no_failure(self) -> None:
        """Checks: the watcher told that the window is gone, and that the disk is full.
        Expected: both end the recording; only the full disk is a problem.
        """
        import Foundation  # pyright: ignore[reportMissingImports]
        import ScreenCaptureKit as SCK  # pyright: ignore[reportMissingImports]

        from recslot.sck import StreamWatcher

        for code, failed in (
            (SCK.SCStreamErrorNoCaptureSource, False),
            (SCK.SCStreamErrorInsufficientStorage, True),
        ):
            error = Foundation.NSError.errorWithDomain_code_userInfo_(
                SCK.SCStreamErrorDomain, code, None
            )
            watcher = StreamWatcher.alloc().init()
            assert not watcher.ended.is_set()
            watcher.stream_didStopWithError_(None, error)
            assert watcher.ended.is_set() and bool(watcher.problem) is failed

    def test_a_file_that_was_finished_from_outside_is_noticed(self) -> None:
        """Checks: macOS reports the file as finished although nobody stopped the recording, as
        it does when another program of the same executable ends its own.
        Expected: the recording has ended, without a problem; ``stop`` still stops the stream and
        says that the file is complete.
        """
        from recslot.sck import MacStream, StreamWatcher

        class Stream:
            stops = 0

            def stopCaptureWithCompletionHandler_(self, done: Any) -> None:
                self.stops += 1
                done(None)

        recording = object.__new__(MacStream)
        recording._watcher, recording._stream = StreamWatcher.alloc().init(), Stream()
        recording._watcher.recordingOutputDidStartRecording_(None)
        assert not recording.ended()
        recording._watcher.recordingOutputDidFinishRecording_(None)
        assert recording.ended() and recording.problem() is None
        assert recording.stop() and recording._stream.stops == 1
