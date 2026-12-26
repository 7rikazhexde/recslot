"""A reservation that recslot records itself (ffmpeg), with the Harness from conftest and a fake
recorder. The reservation starts at 21:00:00, a minute after the clock's start, for 30 minutes.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from recslot.captureerror import CaptureError
from recslot.config import ConfigError, parse_config
from recslot.notify import Notification
from recslot.runner import Outcome, Runner
from recslot.schedule import Schedule
from tests.conftest import T0, Harness

START = T0 + timedelta(minutes=1)
STOP = START + timedelta(minutes=30)


class FakeRecorder:
    name = "ffmpeg"
    chosen = ""
    source = "window"
    sound = True

    def __init__(self, harness: Harness, folder: Path) -> None:
        self.harness = harness
        self.folder = folder
        self.sound_problem: str | None = None
        self.unchecked: str | None = None
        self.speaker_problem: str | None = None
        self.black_part: int | None = None
        self.calls: list[tuple[str, datetime]] = []
        self.fail: dict[str, str] = {}
        self.released = 0
        self.over = False
        self.minimized = False
        self.writing: Path | None = None

    def _call(self, name: str) -> None:
        self.calls.append((name, self.harness.clock.now()))
        if name in self.fail:
            raise CaptureError(self.fail[name])

    def prepare(self) -> None:
        self._call("prepare")

    def release(self) -> None:
        self.released += 1  # apart from the calls: it comes last in every test

    def check(self) -> None:
        self._call("check")

    def start(self, now: datetime) -> None:
        self._call("start")

    def ended(self) -> bool:
        return self.over

    def paused(self) -> bool:
        return self.minimized

    def stop(self) -> Path:
        self._call("stop")
        path = self.folder / "recslot 2026-12-11 21.00.00.mp4"
        path.write_bytes(b"video")
        return path

    @property
    def names(self) -> list[str]:
        return [name for name, _ in self.calls]


class Notices:
    def __init__(self) -> None:
        self.sent: list[Notification] = []

    def send(self, notification: Notification) -> None:
        self.sent.append(notification)

    def close(self, timeout: float) -> None:
        pass


class Direct:
    def __init__(self, harness: Harness, folder: Path) -> None:
        self.harness = harness
        self.folder = folder
        self.recorder = FakeRecorder(harness, folder)
        self.notices = Notices()

    def runner(self, **options: object) -> Runner:
        runner = self.harness.runner(
            Schedule(start_at=START, duration=timedelta(minutes=30)),
            watch_dir=self.folder,
            notifier=self.notices,
            **options,  # type: ignore[arg-type]
        )
        runner._direct = self.recorder
        return runner

    def at(self, minutes: float, action: Callable[[], None]) -> None:
        self.harness.clock.at(START + timedelta(minutes=minutes), action)


@pytest.fixture
def direct(harness: Harness, tmp_path: Path) -> Direct:
    folder = tmp_path / "videos"
    folder.mkdir()
    return Direct(harness, folder)


def test_records_without_any_hotkey(direct: Direct) -> None:
    """Checks: a normal reservation.
    Expected: the picture is looked at before the start, the recording runs from 21:00 to
        21:30, and neither a key nor the check for NVIDIA App is used.
    """
    runner = direct.runner()
    assert runner.run() is Outcome.COMPLETED
    times = dict(direct.recorder.calls)
    assert direct.recorder.names == ["prepare", "check", "start", "stop"]
    assert direct.recorder.released == 1
    assert times["prepare"] == T0
    assert times["check"] < START
    assert (times["start"], times["stop"]) == (START, STOP)
    assert direct.harness.sent_keys() == []
    assert direct.harness.detector.calls == []
    assert runner.recorded is not None and runner.recorded.is_file()


def test_moves_the_recording(direct: Direct, tmp_path: Path) -> None:
    """Checks: a reservation with --output.
    Expected: the finished file is there and not in the recording folder.
    """
    assert direct.runner(output_dir=tmp_path / "out").run() is Outcome.COMPLETED
    assert [path.name for path in (tmp_path / "out").iterdir()] == [
        "recslot 2026-12-11 21.00.00.mp4"
    ]
    assert list(direct.folder.iterdir()) == []


@pytest.mark.parametrize("step", ["prepare", "check", "start"])
def test_what_cannot_be_recorded_is_not_recorded(direct: Direct, step: str) -> None:
    """Checks: a problem at each step before the recording (here: a black picture).
    Expected: failed, with the reason for the GUI and in an error notification, no file, and
        nothing to stop.
    """
    direct.recorder.fail[step] = "black"
    runner = direct.runner()
    assert runner.run() is Outcome.FAILED
    assert direct.recorder.names[-1] == step
    assert direct.recorder.released == 1
    assert "真っ黒" in (runner.failure or "")
    assert [notice.kind for notice in direct.notices.sent] == ["error"]
    assert list(direct.folder.iterdir()) == []


def test_a_closed_window_ends_the_recording(direct: Direct) -> None:
    """Checks: the window is closed after 10 minutes.
    Expected: ended early then, with what was recorded saved and a warning.
    """
    direct.at(10, lambda: setattr(direct.recorder, "over", True))
    runner = direct.runner()
    assert runner.run() is Outcome.ENDED_EARLY
    assert dict(direct.recorder.calls)["stop"] < START + timedelta(minutes=11)
    assert runner.recorded is not None and runner.recorded.is_file()
    assert direct.notices.sent[-1].kind == "warn"


def test_a_minimized_window_is_reported_once_and_goes_on(direct: Direct) -> None:
    """Checks: the window is minimized, restored, and minimized again.
    Expected: one warning each time, and the recording goes on to its end.
    """
    for minutes, value in ((5, True), (10, False), (15, True)):
        direct.at(minutes, lambda value=value: setattr(direct.recorder, "minimized", value))
    assert direct.runner().run() is Outcome.COMPLETED
    assert direct.harness.log.count("the window is minimized") == 2


@pytest.mark.parametrize("minutes", [None, 5])
def test_a_black_part_is_reported_once_and_goes_on(direct: Direct, minutes: int | None) -> None:
    """Checks: a part of the picture is black before the start, or turns black while recording.
    Expected: one warning in the log and one for Discord, which those who chose only the start or
        the end get too; the recording goes on to its end.
    """
    if minutes is None:
        direct.recorder.black_part = 25
    else:
        direct.at(minutes, lambda: setattr(direct.recorder, "black_part", 25))
    assert direct.runner().run() is Outcome.COMPLETED
    assert direct.harness.log.count("about 25% of the picture is black") == 1
    sent = [n for n in direct.notices.sent if n.kind == "warn"]
    assert len(sent) == 1 and "25%" in sent[0].description
    assert sent[0].wanted(frozenset({"start"})) and sent[0].wanted(frozenset({"complete"}))


def test_a_picture_nobody_looked_at(direct: Direct) -> None:
    """Checks: macOS does not answer when recslot wants to look at the picture.
    Expected: recorded all the same, with a warning instead of the word that it is fine.
    """
    direct.recorder.unchecked = "no answer"
    assert direct.runner().run() is Outcome.COMPLETED
    assert "the picture was not checked: no answer; recording anyway" in direct.harness.log
    assert "the picture can be recorded" not in direct.harness.log


def test_speakers_that_stay_as_they_are(direct: Direct) -> None:
    """Checks: the speakers cannot be muted at the start, and may stay muted at the end.
    Expected: recorded all the same, with a warning for each.
    """
    direct.recorder.speaker_problem = "not muted"
    direct.at(5, lambda: setattr(direct.recorder, "speaker_problem", "still muted"))
    stop = direct.recorder.stop

    def stop_late() -> Path:
        direct.recorder.speaker_problem = "muted for good"
        return stop()

    direct.recorder.stop = stop_late  # type: ignore[method-assign]
    assert direct.runner().run() is Outcome.COMPLETED
    assert direct.harness.log.count("not muted") == 1
    assert direct.harness.log.count("muted for good") == 1


def test_a_window_on_another_desktop(direct: Direct) -> None:
    """Checks: on a Mac the window goes off the screen, which may be another desktop.
    Expected: the warning does not claim that it is minimized.
    """
    direct.recorder.name = "screencapturekit"
    direct.at(5, lambda: setattr(direct.recorder, "minimized", True))
    assert direct.runner().run() is Outcome.COMPLETED
    assert "not on the screen (minimized or on another desktop)" in direct.harness.log
    assert "the window is minimized" not in direct.harness.log


def test_no_sound_is_reported(direct: Direct) -> None:
    """Checks: Windows does not give the sound.
    Expected: the recording is made, with a warning.
    """
    direct.recorder.sound_problem = "refused"
    seen: list[str] = []
    direct.at(1, lambda: seen.append(described(direct)))
    assert direct.runner().run() is Outcome.COMPLETED
    assert "recording without sound: refused" in direct.harness.log
    assert seen == ["ffmpeg（ウインドウ、音なし）"]


def described(direct: Direct) -> str:
    state = direct.harness.store.read()
    assert state is not None
    return state.describe_recorder()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("window", "ffmpeg（ウインドウ、アプリの音）"),
        ("display", "ffmpeg（全画面、PC 全体の音）"),
    ],
)
def test_the_state_says_what_is_recorded(direct: Direct, source: str, expected: str) -> None:
    """Checks: the state file while waiting and while recording.
    Expected: the recorder and what it records, for ``recslot status`` and ``/status``.
    """
    direct.recorder.source = source
    seen: list[str] = []
    for minutes in (-0.5, 1):
        direct.at(minutes, lambda: seen.append(described(direct)))
    assert direct.runner().run() is Outcome.COMPLETED
    assert seen == [expected, expected]


def test_not_saved(direct: Direct) -> None:
    """Checks: the parts cannot be made into an MP4.
    Expected: failed, and it is not said to be complete.
    """
    direct.recorder.fail["stop"] = "no_picture"
    assert direct.runner().run() is Outcome.FAILED
    assert "complete" not in [notice.kind for notice in direct.notices.sent]


def test_stop_request_and_ctrl_c(direct: Direct) -> None:
    """Checks: Ctrl+C during the recording.
    Expected: interrupted, with the recording stopped once and saved.
    """

    def interrupt() -> None:
        raise KeyboardInterrupt

    direct.at(5, interrupt)
    assert direct.runner().run() is Outcome.INTERRUPTED
    assert direct.recorder.names.count("stop") == 1


def test_dry_run_records_nothing(direct: Direct) -> None:
    """Checks: --dry-run.
    Expected: completed without using the recorder.
    """
    assert direct.runner(dry_run=True).run() is Outcome.COMPLETED
    assert direct.recorder.calls == []


def test_the_log_names_what_was_found(direct: Direct) -> None:
    """Checks: a recorder that tells which program it found.
    Expected: the check and the start name it, so that a wrong window is noticed.
    """
    direct.recorder.chosen = "Browser, 1280 x 720 points"
    direct.runner().run()
    for text in ("the picture can be recorded", "recording started (ffmpeg)"):
        assert f"{text}: Browser, 1280 x 720 points" in direct.harness.log


class TestConfig:
    def test_defaults_and_values(self) -> None:
        """Checks: no [recorder] table, and one with every key.
        Expected: NVIDIA App with sound, then the given values.
        """
        assert parse_config({}).recorder.name == "nvidia"
        table = {"name": "ffmpeg", "folder": "D:\\rec", "sound": False}
        recorder = parse_config({"recorder": table}).recorder
        assert (recorder.name, recorder.save_folder, recorder.sound) == (
            "ffmpeg",
            Path("D:\\rec"),
            False,
        )

    @pytest.mark.parametrize(
        "table", [{"name": "obs"}, {"sound": "yes"}, {"folder": 1}, {"other": 1}, "ffmpeg"]
    )
    def test_bad_values(self, table: object) -> None:
        """Checks: an unknown recorder, values of the wrong type and an unknown key.
        Expected: an error that names the table.
        """
        with pytest.raises(ConfigError, match="recorder"):
            parse_config({"recorder": table})
