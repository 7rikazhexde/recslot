"""A recording that stops before recslot stops it (by hand, or because NVIDIA App stopped). A fake
recorder writes the file and says which program holds it.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from recslot.detect import ANY_RECORDER
from recslot.notify import Notification
from recslot.runner import Outcome
from recslot.schedule import Schedule
from recslot.state import Status
from recslot.watch import RecordingWatch, Watched
from tests.conftest import Harness

NAME = "Desktop 2026.12.20 - 06.48.35.03.mp4"


class Recorder:
    """Stands in for the recorder: the file it writes and whether it has it open."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / NAME
        self.writers: list[str] | None = ["nvcontainer.exe"]

    def start(self) -> None:
        self.path.write_bytes(b"x" * 10)

    def grow(self) -> None:
        with self.path.open("ab") as file:
            file.write(b"x" * 10)

    def stop(self) -> None:
        self.writers = []

    def holders(self, path: Path) -> list[str] | None:
        return self.writers


@pytest.fixture
def recorder(tmp_path: Path) -> Recorder:
    folder = tmp_path / "videos"
    folder.mkdir()
    return Recorder(folder)


class TestCheck:
    def watch(self, recorder: Recorder, before: set[Path] | None = None) -> RecordingWatch:
        return RecordingWatch(recorder.path.parent, before or set(), holders=recorder.holders)

    def test_ongoing_while_the_recorder_has_the_file_open(self, recorder: Recorder) -> None:
        """Checks: two checks while NVIDIA App holds the recording open but adds nothing to it.
        Expected: ongoing both times.
        Notes: a still screen may add nothing for a moment, so an open file is enough.
        """
        recorder.start()
        watch = self.watch(recorder)
        # A still screen may add nothing for a moment: an open file is enough.
        assert [watch.check(), watch.check()] == [Watched.ONGOING, Watched.ONGOING]

    def test_stopped_when_the_recorder_lets_go(self, recorder: Recorder) -> None:
        """Checks: a check after the recorder closed the file.
        Expected: stopped.
        """
        recorder.start()
        recorder.stop()
        assert self.watch(recorder).check() is Watched.STOPPED

    def test_a_player_that_has_the_file_open_is_not_the_recorder(self, recorder: Recorder) -> None:
        """Checks: a check while only a video player (vlc.exe) holds the file.
        Expected: stopped.
        """
        recorder.start()
        recorder.writers = ["vlc.exe"]
        assert self.watch(recorder).check() is Watched.STOPPED

    def test_growing_without_the_expected_program_is_not_stopped(self, recorder: Recorder) -> None:
        """Checks: a file that grows while held by a program that is not the known recorder.
        Expected: changed, not stopped.
        """
        recorder.start()
        recorder.writers = ["nvrecorder.exe"]
        watch = self.watch(recorder)
        watch.check()
        recorder.grow()
        assert watch.check() is Watched.CHANGED

    def test_unknown_when_the_programs_cannot_be_read(self, recorder: Recorder) -> None:
        """Checks: two checks when the file's holders cannot be read.
        Expected: unknown both times.
        """
        recorder.start()
        recorder.writers = None
        watch = self.watch(recorder)
        assert [watch.check(), watch.check()] == [Watched.UNKNOWN, Watched.UNKNOWN]

    def test_ignores_earlier_videos_outputs_and_other_names(self, recorder: Recorder) -> None:
        """Checks: a folder with a video from before the start, a crop output and a video of another
            name.
        Expected: missing: none of them is the recording.
        """
        recorder.start()
        (recorder.path.parent / "holiday.mp4").write_bytes(b"x")
        (recorder.path.parent / f"{recorder.path.stem}_crop.mp4").write_bytes(b"x")
        assert self.watch(recorder, {recorder.path}).check() is Watched.MISSING

    def test_a_second_recording_started_by_hand_counts(self, recorder: Recorder) -> None:
        """Checks: a closed first recording and a second one that NVIDIA App holds.
        Expected: ongoing.
        """
        recorder.start()
        second = recorder.path.with_name("Desktop 2026.12.20 - 07.00.00.04.mp4")
        second.write_bytes(b"x")
        holders = {recorder.path: [], second: ["NVContainer.exe"]}
        watch = RecordingWatch(recorder.path.parent, set(), holders=lambda path: holders[path])
        assert watch.check() is Watched.ONGOING

    def test_any_recorder_takes_any_program(self, recorder: Recorder) -> None:
        """Checks: ANY_RECORDER with a file held by OBS.
        Expected: ongoing.
        """
        recorder.start()
        recorder.writers = ["obs64.exe"]
        watch = RecordingWatch(
            recorder.path.parent, set(), recorder=ANY_RECORDER, holders=recorder.holders
        )
        assert watch.check() is Watched.ONGOING

    def test_unknown_without_the_folder(self, tmp_path: Path) -> None:
        """Checks: a recording folder that does not exist.
        Expected: unknown.
        """
        assert RecordingWatch(tmp_path / "gone", set()).check() is Watched.UNKNOWN

    def test_stopped_at_is_the_last_write(self, recorder: Recorder) -> None:
        """Checks: stopped_at before and after a check.
        Expected: None, then the time the file was last written.
        """
        recorder.start()
        os.utime(recorder.path, (1_700_000_000, 1_700_000_000))
        watch = self.watch(recorder)
        assert watch.stopped_at is None
        watch.check()
        assert watch.stopped_at == datetime.fromtimestamp(1_700_000_000).astimezone()


class Notes:
    def __init__(self) -> None:
        self.sent: list[Notification] = []

    def send(self, notification: Notification) -> None:
        self.sent.append(notification)

    def close(self, timeout: float) -> None:
        pass


class TestRun:
    """Reservations of one hour; the recorder's file appears a second after the start key."""

    LENGTH = timedelta(hours=1)

    def run(self, harness: Harness, recorder: Recorder, **options: object) -> Outcome:
        self.notes = Notes()
        start = harness.clock.now() + timedelta(minutes=1)
        self.start = start
        if options.pop("appears", True):
            harness.clock.at(start + timedelta(seconds=1), recorder.start)
        stops = options.pop("stops", None)
        if isinstance(stops, timedelta):

            def stop() -> None:
                # The last part is written after recslot last looked, as in a real recording.
                recorder.grow()
                recorder.stop()
                stamp = harness.clock.now().timestamp()
                os.utime(recorder.path, (stamp, stamp))

            harness.clock.at(start + stops, stop)
        self.runner = harness.runner(
            Schedule(start_at=start, duration=self.LENGTH),
            watch_dir=recorder.path.parent,
            notifier=self.notes,
            watcher=lambda folder, before: RecordingWatch(folder, before, holders=recorder.holders),
            **options,  # type: ignore[arg-type]
        )
        return self.runner.run()

    def test_a_normal_recording_is_stopped_on_time(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a one hour reservation in which the recording goes on.
        Expected: completed: the start and stop keys are sent on time, with start and complete
            notices.
        """
        assert self.run(harness, recorder) is Outcome.COMPLETED
        times = [time for time, _ in harness.sender.sent]
        assert times == [self.start, self.start + self.LENGTH]
        assert [note.kind for note in self.notes.sent] == ["start", "complete"]

    def test_ends_without_a_stop_key_soon_after_the_recording_stopped(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a recording that stops after 20 minutes.
        Expected: ended early (exit code 4) within 45 seconds; only the start key was sent, the
            state file is removed and the log says when it stopped.
        Notes: a stop key now would start a new recording, as the key is a toggle.
        """
        outcome = self.run(harness, recorder, stops=timedelta(minutes=20))
        assert outcome is Outcome.ENDED_EARLY
        assert outcome.exit_code == 4
        assert harness.sent_keys() == ["alt+f9"]  # only the start
        assert harness.clock.now() < self.start + timedelta(minutes=20, seconds=45)
        assert harness.store.read() is None
        assert "already stopped at" in harness.log
        assert self.runner.failure is not None

    def test_tells_when_it_stopped(self, harness: Harness, recorder: Recorder) -> None:
        """Checks: the notice after the recording stopped at 20 minutes.
        Expected: one warning, also sent for "complete", titled that the recording stopped part way,
            with the stop time and the planned stop.
        """
        self.run(harness, recorder, stops=timedelta(minutes=20))
        note = self.notes.sent[-1]
        assert (note.kind, note.also_for) == ("warn", frozenset({"complete"}))
        assert note.title == "録画が途中で止まりました"
        values = dict(note.fields)
        assert values["停止"] == f"{self.start + timedelta(minutes=20):%Y-%m-%d %H:%M:%S}"
        assert values["停止予定"] == f"{self.start + self.LENGTH:%Y-%m-%d %H:%M:%S}"
        assert len(self.notes.sent) == 2  # the start and this one

    def test_notices_a_recording_that_stops_after_a_second(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a recording that stops 2 seconds after it started.
        Expected: ended early within 30 seconds, with only the start key sent.
        """
        assert self.run(harness, recorder, stops=timedelta(seconds=2)) is Outcome.ENDED_EARLY
        assert harness.clock.now() < self.start + timedelta(seconds=30)
        assert len(harness.sender.sent) == 1

    def test_no_stop_key_when_it_stopped_right_before_the_end(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a recording that stops 4 seconds before the planned stop.
        Expected: ended early; no stop key is sent.
        """
        stops = self.LENGTH - timedelta(seconds=4)
        assert self.run(harness, recorder, stops=stops) is Outcome.ENDED_EARLY
        assert len(harness.sender.sent) == 1

    def test_a_file_that_keeps_growing_gets_the_stop_key(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a file that keeps growing, written by a program recslot does not know.
        Expected: completed with the stop key sent.
        """

        # Written by a program that recslot does not know as the recorder.
        def holders(path: Path) -> list[str]:
            recorder.grow()
            return ["nvrecorder.exe"]

        recorder.holders = holders  # type: ignore[method-assign]
        assert self.run(harness, recorder) is Outcome.COMPLETED
        assert len(harness.sender.sent) == 2

    def test_no_stop_key_for_a_stop_request_after_it_stopped(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a stop request that arrives after the recording stopped by itself.
        Expected: ended early; no stop key is sent.
        """
        harness.store.directory.mkdir(parents=True, exist_ok=True)
        harness.clock.at(
            harness.clock.now() + timedelta(minutes=1, seconds=5), harness.store.request_stop
        )
        assert self.run(harness, recorder, stops=timedelta(seconds=2)) is Outcome.ENDED_EARLY
        assert len(harness.sender.sent) == 1

    def test_a_stop_request_stops_a_recording_that_goes_on(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: a stop request 10 minutes into a recording that goes on.
        Expected: stopped, with the stop key sent.
        """
        harness.clock.at(harness.clock.now() + timedelta(minutes=11), harness.store.request_stop)
        assert self.run(harness, recorder) is Outcome.STOPPED
        assert len(harness.sender.sent) == 2

    def test_sends_the_key_when_it_cannot_tell(self, harness: Harness, recorder: Recorder) -> None:
        """Checks: a run in which the file's holders cannot be read.
        Expected: completed with the stop key sent, as before this check existed.
        """
        recorder.writers = None
        assert self.run(harness, recorder) is Outcome.COMPLETED
        assert len(harness.sender.sent) == 2

    def test_one_closed_look_is_not_enough(self, harness: Harness, recorder: Recorder) -> None:
        """Checks: holders that are empty and full by turns.
        Expected: completed with the stop key: one look with the file closed does not end the run.
        """
        looks = iter([[], ["nvcontainer.exe"]] * 1000)
        recorder.holders = lambda path: next(looks)  # type: ignore[method-assign]
        assert self.run(harness, recorder) is Outcome.COMPLETED
        assert len(harness.sender.sent) == 2

    def test_warns_once_when_no_file_appears(self, harness: Harness, recorder: Recorder) -> None:
        """Checks: a run in which no recording file appears.
        Expected: completed with both keys, and one "recording file not found" warning, sent with
            the start events too.
        Notes: the folder may be the wrong one, so the stop key is still sent.
        """
        assert self.run(harness, recorder, appears=False) is Outcome.COMPLETED
        titles = [note.title for note in self.notes.sent]
        assert titles.count("録画ファイルが見つかりません") == 1
        assert self.notes.sent[1].also_for == {"start"}  # sent with the default events too
        assert len(harness.sender.sent) == 2  # as before: the folder may be the wrong one

    def test_the_recording_is_still_moved(
        self, harness: Harness, recorder: Recorder, tmp_path: Path
    ) -> None:
        """Checks: a recording that stopped early, with an output folder.
        Expected: the recording is moved to the output folder.
        """
        output = tmp_path / "done"
        self.run(harness, recorder, stops=timedelta(minutes=20), output_dir=output)
        assert (output / NAME).is_file()

    def test_a_dry_run_is_not_watched(self, harness: Harness, recorder: Recorder) -> None:
        """Checks: a dry run in which no file appears.
        Expected: completed, without a warning about a missing recording.
        """
        assert self.run(harness, recorder, appears=False, dry_run=True) is Outcome.COMPLETED
        assert "no new recording" not in harness.log

    def test_ctrl_c_after_it_stopped_sends_nothing(
        self, harness: Harness, recorder: Recorder
    ) -> None:
        """Checks: Ctrl+C after the recording stopped by itself.
        Expected: interrupted, with only the start key sent.
        """

        def interrupt() -> None:
            raise KeyboardInterrupt

        harness.clock.at(harness.clock.now() + timedelta(minutes=1, seconds=6), interrupt)
        assert self.run(harness, recorder, stops=timedelta(seconds=2)) is Outcome.INTERRUPTED
        assert len(harness.sender.sent) == 1

    def test_the_state_is_stopping_while_the_file_is_handled(
        self, harness: Harness, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Checks: the state file while the recording is moved and processed after an early stop.
        Expected: the status is stopping.
        """
        seen: list[Status] = []

        def after_stop() -> None:
            state = harness.store.read()
            assert state is not None
            seen.append(state.status)

        monkeypatch.setattr("recslot.runner.Runner._after_stop", lambda self: after_stop())
        self.run(harness, recorder, stops=timedelta(minutes=20))
        assert seen == [Status.STOPPING]
