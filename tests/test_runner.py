from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from recslot.detect import Detection
from recslot.hotkey import Hotkey
from recslot.notify import Notification
from recslot.prompt import Answer
from recslot.runner import ALREADY_RECORDING_WARNING, Outcome
from recslot.schedule import Schedule
from recslot.sender import HotkeyBlockedError
from recslot.state import AlreadyRunningError, RunState, Status
from tests.conftest import T0, Harness

START = T0 + timedelta(minutes=1)  # 21:00:00
STOP = START + timedelta(minutes=30)
WATCH = Path("C:/videos")


def schedule(duration: timedelta = timedelta(minutes=30)) -> Schedule:
    return Schedule(start_at=START, duration=duration)


class TestNormalFlow:
    def test_sends_start_then_stop_at_scheduled_times(self, harness: Harness) -> None:
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.COMPLETED
        assert harness.sender.sent == [(START, "alt+f9"), (STOP, "alt+f9")]
        assert "START hotkey sent (alt+f9)" in harness.log
        assert "STOP hotkey sent (alt+f9)" in harness.log

    def test_uses_separate_stop_hotkey(self, harness: Harness) -> None:
        harness.runner(schedule(), hotkey="ctrl+shift+f9", stop_hotkey="alt+f10").run()
        assert harness.sent_keys() == ["ctrl+shift+f9", "alt+f10"]

    def test_a_slow_folder_listing_does_not_delay_the_start_key(
        self, harness: Harness, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        listed_at: list[datetime] = []

        def slow_listing(directory: Path) -> set[Path]:
            harness.clock.sleep(0.5)
            listed_at.append(harness.clock.now())
            return set()

        monkeypatch.setattr("recslot.runner.list_videos", slow_listing)
        harness.runner(
            schedule(), watch_dir=tmp_path, output_dir=tmp_path / "out", dry_run=True
        ).run()

        assert len(listed_at) == 1
        assert START - timedelta(seconds=6) < listed_at[0] < START
        assert harness.sender.sent[0][0] == START

    def test_fixed_end_time(self, harness: Harness) -> None:
        harness.runner(Schedule(start_at=START, end_at=STOP)).run()
        assert harness.sender.sent[-1][0] == STOP

    def test_wait_polls_at_most_every_second(self, harness: Harness) -> None:
        sleeps: list[float] = []
        original = harness.clock.sleep

        def recording_sleep(seconds: float) -> None:
            sleeps.append(seconds)
            original(seconds)

        harness.clock.sleep = recording_sleep  # type: ignore[method-assign]
        harness.runner(schedule()).run()
        assert sleeps and max(sleeps) <= 1.0

    def test_state_transitions_and_cleanup(self, harness: Harness) -> None:
        seen: list[RunState | None] = []
        harness.clock.at(START - timedelta(seconds=30), lambda: seen.append(harness.store.read()))
        harness.clock.at(START + timedelta(minutes=5), lambda: seen.append(harness.store.read()))

        harness.runner(schedule()).run()

        waiting, recording = seen
        assert waiting is not None and waiting.status is Status.WAITING
        assert waiting.pid == 1000
        assert waiting.stop_at == STOP
        assert recording is not None and recording.status is Status.RECORDING
        assert recording.recording_started_at == START
        assert harness.store.read() is None

    def test_state_file_removed_after_error(self, harness: Harness) -> None:
        def broken_send(hotkey: object) -> None:
            raise OSError("SendInput failed")

        harness.sender.send = broken_send  # type: ignore[method-assign]
        with pytest.raises(OSError):
            harness.runner(schedule()).run()
        assert harness.store.read() is None
        assert "ERROR" in harness.log

    def test_old_stop_request_is_cleared_at_startup(self, harness: Harness) -> None:
        harness.store.request_stop()
        outcome = harness.runner(schedule()).run()
        assert outcome is Outcome.COMPLETED
        assert len(harness.sender.sent) == 2

    def test_keep_awake_is_entered_and_exited(self, harness: Harness) -> None:
        events: list[str] = []

        class KeepAwake:
            def __enter__(self) -> None:
                events.append("enter")

            def __exit__(self, *args: object) -> None:
                events.append("exit")

        runner = harness.runner(schedule())
        runner._keep_awake = KeepAwake  # type: ignore[assignment]
        runner.run()
        assert events == ["enter", "exit"]


class TestInterrupt:
    def test_ctrl_c_before_start_sends_nothing(self, harness: Harness) -> None:
        harness.clock.at(START - timedelta(seconds=10), _raise_keyboard_interrupt)
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.INTERRUPTED
        assert harness.sender.sent == []
        assert harness.store.read() is None

    def test_ctrl_c_while_recording_sends_stop_once(self, harness: Harness) -> None:
        interrupt_at = START + timedelta(minutes=10)
        harness.clock.at(interrupt_at, _raise_keyboard_interrupt)
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.INTERRUPTED
        assert harness.sender.sent == [(START, "alt+f9"), (interrupt_at, "alt+f9")]
        assert harness.store.read() is None


class TestStopRequest:
    def test_while_waiting_cancels_without_keys(self, harness: Harness) -> None:
        harness.clock.at(START - timedelta(seconds=20), harness.store.request_stop)
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.CANCELLED
        assert harness.sender.sent == []
        assert "CANCEL" in harness.log
        assert harness.store.read() is None
        assert not harness.store.stop_requested()

    def test_while_recording_sends_stop_once(self, harness: Harness) -> None:
        request_at = START + timedelta(minutes=10)
        harness.clock.at(request_at, harness.store.request_stop)
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.STOPPED
        assert harness.sent_keys() == ["alt+f9", "alt+f9"]
        stop_time = harness.sender.sent[1][0]
        assert request_at <= stop_time <= request_at + timedelta(seconds=1)
        assert "STOP_REQUEST" in harness.log
        assert harness.store.read() is None


class TestMultipleInstances:
    def test_rejects_when_live_run_exists(self, harness: Harness) -> None:
        other = _state(pid=2000)
        harness.store.write(other)
        harness.alive_pids.add(2000)

        with pytest.raises(AlreadyRunningError) as info:
            harness.runner(schedule()).run()
        assert info.value.state.pid == 2000
        assert harness.sender.sent == []
        # The other run's state file must be left untouched.
        assert harness.store.read() == other

    def test_rejects_when_live_run_is_recording(self, harness: Harness) -> None:
        harness.store.write(_state(pid=2000, status=Status.RECORDING))
        harness.alive_pids.add(2000)
        with pytest.raises(AlreadyRunningError):
            harness.runner(schedule()).run()

    def test_stale_state_file_is_replaced_with_warning(self, harness: Harness) -> None:
        harness.store.write(_state(pid=2000))  # 2000 is not alive
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.COMPLETED
        assert "WARN removed stale state file left by PID 2000" in harness.log

    def test_corrupt_state_file_is_replaced_with_warning(self, harness: Harness) -> None:
        harness.store.directory.mkdir(parents=True)
        harness.store.state_path.write_text("{not json", encoding="utf-8")
        outcome = harness.runner(schedule()).run()

        assert outcome is Outcome.COMPLETED
        assert "removed unreadable state file" in harness.log


class TestRecordingDetection:
    def test_unknown_without_watch_dir_reported_once(self, harness: Harness) -> None:
        harness.runner(schedule()).run()
        assert harness.log.count("recording folder unknown") == 1
        assert harness.prompter.asked == 0

    def test_inaccessible_watch_dir_reported_once(self, harness: Harness) -> None:
        harness.detector.results = [Detection.UNKNOWN]
        harness.runner(schedule(), watch_dir=WATCH).run()
        assert harness.log.count("DETECT unknown") == 1
        assert len(harness.sender.sent) == 2

    def test_checks_at_startup_and_right_before_start(self, harness: Harness) -> None:
        harness.runner(schedule(), watch_dir=WATCH).run()
        assert harness.detector.calls == [WATCH, WATCH, WATCH]  # startup, pre-start, after stop
        assert harness.log.count("DETECT not_detected") == 2

    def test_startup_warning_does_not_cancel(self, harness: Harness) -> None:
        harness.detector.results = [Detection.RECORDING_LIKELY, Detection.NOT_DETECTED]
        outcome = harness.runner(schedule(), watch_dir=WATCH).run()

        assert outcome is Outcome.COMPLETED
        assert "a recording may already be in progress" in harness.log
        assert harness.prompter.asked == 0

    def test_immediate_start_checks_only_once(self, harness: Harness) -> None:
        now_schedule = Schedule(start_at=harness.clock.now(), duration=timedelta(seconds=10))
        harness.runner(now_schedule, watch_dir=WATCH).run()
        assert harness.detector.calls == [WATCH, WATCH]  # pre-start, after stop


class TestConfirmation:
    def _run_likely(self, harness: Harness, **kwargs: object) -> Outcome:
        harness.detector.results = [Detection.NOT_DETECTED, Detection.RECORDING_LIKELY]
        return harness.runner(schedule(), watch_dir=WATCH, **kwargs).run()  # type: ignore[arg-type]

    def test_yes_continues(self, harness: Harness) -> None:
        harness.prompter.answer = Answer.YES
        outcome = self._run_likely(harness)

        assert outcome is Outcome.COMPLETED
        assert harness.prompter.asked == 1
        assert ALREADY_RECORDING_WARNING in harness.log
        assert harness.sender.sent[0] == (START, "alt+f9")

    def test_no_cancels(self, harness: Harness) -> None:
        harness.prompter.answer = Answer.NO
        outcome = self._run_likely(harness)

        assert outcome is Outcome.CANCELLED
        assert harness.sender.sent == []
        assert "declined by user" in harness.log
        assert harness.store.read() is None

    def test_timeout_cancels(self, harness: Harness) -> None:
        harness.prompter.answer = Answer.TIMEOUT
        outcome = self._run_likely(harness)

        assert outcome is Outcome.CANCELLED
        assert harness.sender.sent == []
        assert "no answer within 60 seconds" in harness.log

    def test_stop_request_during_prompt_cancels(self, harness: Harness) -> None:
        harness.prompter.answer = Answer.ABORTED
        harness.store.directory.mkdir(parents=True, exist_ok=True)
        outcome = self._run_likely(harness)

        assert outcome is Outcome.CANCELLED
        assert harness.sender.sent == []

    def test_assume_yes_skips_prompt(self, harness: Harness) -> None:
        harness.prompter.answer = Answer.NO
        outcome = self._run_likely(harness, assume_yes=True)

        assert outcome is Outcome.COMPLETED
        assert harness.prompter.asked == 0
        assert len(harness.sender.sent) == 2

    def test_non_interactive_cancels(self, harness: Harness) -> None:
        harness.prompter._interactive = False
        outcome = self._run_likely(harness)

        assert outcome is Outcome.CANCELLED
        assert harness.prompter.asked == 0
        assert harness.sender.sent == []
        assert "not interactive" in harness.log

    def test_non_interactive_with_yes_continues(self, harness: Harness) -> None:
        harness.prompter._interactive = False
        outcome = self._run_likely(harness, assume_yes=True)
        assert outcome is Outcome.COMPLETED

    def test_pre_start_check_happens_before_start_time(self, harness: Harness) -> None:
        check_times = []
        original = harness.detector.__call__

        def detector(watch_dir: Path | None) -> Detection:
            check_times.append(harness.clock.now())
            return original(watch_dir)

        runner = harness.runner(schedule(), watch_dir=WATCH)
        runner._detector = detector
        runner.run()
        assert check_times[-2]  # [-1] is the check after stopping == START - timedelta(seconds=5)


class TestEndPassedBeforeStart:
    def _run(self, harness: Harness, answer_after: float, margin: float = 0) -> Outcome:
        harness.detector.results = [Detection.RECORDING_LIKELY]
        now = harness.clock.now()
        confirm = harness.prompter.confirm

        def slow_confirm(*args: object) -> Answer:
            harness.clock.sleep(answer_after)
            return confirm(*args)  # type: ignore[arg-type]

        harness.prompter.confirm = slow_confirm  # type: ignore[method-assign]
        planned = Schedule(
            start_at=now, end_at=now + timedelta(seconds=20), margin=timedelta(seconds=margin)
        )
        self.notifier = RecordingNotifier()
        return harness.runner(planned, watch_dir=WATCH, notifier=self.notifier).run()

    @pytest.mark.parametrize(("seconds", "margin"), [(20, 0), (30, 0), (21, 5)])
    def test_no_key_is_sent(self, harness: Harness, seconds: float, margin: float) -> None:
        assert self._run(harness, seconds, margin) is Outcome.CANCELLED
        assert harness.sender.sent == []
        assert "passed before the recording started" in harness.log
        assert [sent.kind for sent in self.notifier.sent] == ["warn"]
        assert harness.store.read() is None

    def test_an_answer_in_time_records_until_the_end(self, harness: Harness) -> None:
        end = harness.clock.now() + timedelta(seconds=20)
        assert self._run(harness, 15) is Outcome.COMPLETED
        assert len(harness.sender.sent) == 2
        assert harness.sender.sent[1][0] == end


def _raise_keyboard_interrupt() -> None:
    raise KeyboardInterrupt


def _state(pid: int, status: Status = Status.WAITING) -> RunState:
    return RunState(
        pid=pid,
        status=status,
        start_at=START,
        stop_at=STOP,
        recording_started_at=None,
        hotkey="alt+f9",
        stop_hotkey="alt+f9",
        updated_at=T0,
    )


class TestMargin:
    MARGIN = timedelta(seconds=2)

    def test_keys_are_sent_with_margin(self, harness: Harness) -> None:
        margin_schedule = Schedule(
            start_at=START, duration=timedelta(minutes=30), margin=self.MARGIN
        )
        harness.runner(margin_schedule).run()
        assert harness.sender.sent == [
            (START - self.MARGIN, "alt+f9"),
            (STOP + self.MARGIN, "alt+f9"),
        ]
        assert "margin 0:00:02" in harness.log

    def test_state_file_shows_key_times(self, harness: Harness) -> None:
        seen: list[RunState | None] = []
        harness.clock.at(START - timedelta(seconds=30), lambda: seen.append(harness.store.read()))
        margin_schedule = Schedule(start_at=START, end_at=STOP, margin=self.MARGIN)
        harness.runner(margin_schedule).run()
        state = seen[0]
        assert state is not None
        assert state.start_at == START - self.MARGIN
        assert state.stop_at == STOP + self.MARGIN

    def test_pre_start_check_happens_before_start_key(self, harness: Harness) -> None:
        check_times = []

        def detector(watch_dir: Path | None) -> Detection:
            check_times.append(harness.clock.now())
            return Detection.NOT_DETECTED

        margin_schedule = Schedule(
            start_at=START, duration=timedelta(minutes=1), margin=self.MARGIN
        )
        runner = harness.runner(margin_schedule, watch_dir=WATCH)
        runner._detector = detector
        runner.run()
        assert check_times[-2] == START - self.MARGIN - timedelta(seconds=5)


class TestSlowDetection:
    """Regression: a check slower than its lead time delayed the start hotkey."""

    def _slow_detector(
        self, harness: Harness, seconds: float
    ) -> Callable[[Path | None], Detection]:
        def detector(watch_dir: Path | None) -> Detection:
            harness.clock.current += timedelta(seconds=seconds)
            return Detection.NOT_DETECTED

        return detector

    def test_typical_check_duration_keeps_start_on_time(self, harness: Harness) -> None:
        # Measured on a real folder with ~1200 videos: about 3.55 s.
        runner = harness.runner(schedule(), watch_dir=WATCH)
        runner._detector = self._slow_detector(harness, 3.55)
        runner.run()
        assert harness.sender.sent[0] == (START, "alt+f9")

    def test_lead_adapts_to_measured_check_duration(self, harness: Harness) -> None:
        runner = harness.runner(schedule(), watch_dir=WATCH)
        runner._detector = self._slow_detector(harness, 7.0)
        runner.run()
        assert harness.sender.sent[0] == (START, "alt+f9")
        assert harness.sender.sent[1] == (STOP, "alt+f9")


class TestAfterStop:
    def test_warns_when_recording_continues_after_stop(self, harness: Harness) -> None:
        # Startup and pre-start checks see nothing; after the stop key a file still grows,
        # which is what happens when a manual recording put the toggle out of sync.
        harness.detector.results = [
            Detection.NOT_DETECTED,
            Detection.NOT_DETECTED,
            Detection.RECORDING_LIKELY,
        ]
        harness.runner(schedule(), watch_dir=WATCH).run()
        assert "recorder may be out of sync" in harness.log

    def test_no_warning_when_recording_stopped(self, harness: Harness) -> None:
        harness.runner(schedule(), watch_dir=WATCH).run()
        assert "out of sync" not in harness.log

    def test_moves_the_new_recording_to_output(self, harness: Harness, tmp_path: Path) -> None:
        watch = tmp_path / "Videos"
        (watch / "Desktop").mkdir(parents=True)
        (watch / "Desktop" / "older.mp4").write_bytes(b"old")
        output = tmp_path / "out"
        recording = watch / "Desktop" / "Desktop 2026.12.11 - 21.00.00.01.mp4"
        original_send = harness.sender.send

        def recorder(hotkey: Hotkey) -> None:
            # Simulate the recorder: the start key creates the file.
            original_send(hotkey)
            if len(harness.sender.sent) == 1:
                recording.write_bytes(b"video")

        harness.sender.send = recorder  # type: ignore[method-assign]
        outcome = harness.runner(schedule(), watch_dir=watch, output_dir=output).run()

        assert outcome is Outcome.COMPLETED
        assert (output / recording.name).read_bytes() == b"video"
        assert not recording.exists()
        assert (watch / "Desktop" / "older.mp4").exists()
        assert f"MOVE {recording} -> {output / recording.name}" in harness.log

    def test_output_where_the_recorder_saves_keeps_the_recording(
        self, harness: Harness, tmp_path: Path
    ) -> None:
        # Issue #28: --output Videos\\Desktop said "no new recording found".
        watch = tmp_path / "Videos"
        output = watch / "Desktop"
        output.mkdir(parents=True)
        recording = output / "Desktop 2026.12.11 - 21.00.00.01.mp4"
        original_send = harness.sender.send

        def recorder(hotkey: Hotkey) -> None:
            original_send(hotkey)
            if len(harness.sender.sent) == 1:
                recording.write_bytes(b"video")

        harness.sender.send = recorder  # type: ignore[method-assign]
        outcome = harness.runner(schedule(), watch_dir=watch, output_dir=output).run()

        assert outcome is Outcome.COMPLETED
        assert recording.read_bytes() == b"video"
        assert f"MOVE {recording} is already in the output folder; left in place" in harness.log
        assert "no new recording found" not in harness.log

    def test_warns_when_no_recording_appeared(self, harness: Harness, tmp_path: Path) -> None:
        watch = tmp_path / "Videos"
        watch.mkdir()
        harness.runner(schedule(), watch_dir=watch, output_dir=tmp_path / "out").run()
        assert "no new recording found" in harness.log

    def test_dry_run_moves_nothing(self, harness: Harness, tmp_path: Path) -> None:
        watch = tmp_path / "Videos"
        watch.mkdir()
        (watch / "x.mp4").write_bytes(b"x")
        output = tmp_path / "out"
        harness.runner(schedule(), watch_dir=watch, output_dir=output, dry_run=True).run()
        assert "dry-run: new recordings would be moved" in harness.log
        assert not output.exists()


class BlockingSender:
    """Sends like the harness sender, but refuses the hotkey numbered ``block_at``."""

    def __init__(self, harness: Harness, block_at: int, *, key_reached: bool = False) -> None:
        self.harness = harness
        self.block_at = block_at
        self.key_reached = key_reached
        self.calls = 0

    def __call__(self, hotkey: Hotkey) -> None:
        index = self.calls
        self.calls += 1
        if index == self.block_at:
            if self.key_reached:
                raise HotkeyBlockedError(hotkey, error="[WinError 5]", key_reached=True)
            raise HotkeyBlockedError(hotkey, program="Taskmgr.exe")
        self.harness.sender.sent.append((self.harness.clock.now(), hotkey.text))


class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[Notification] = []

    def send(self, notification: Notification) -> None:
        self.sent.append(notification)

    def close(self, timeout: float) -> None:
        pass


class TestBlockedHotkey:
    def test_blocked_start_cancels_and_records_nothing(self, harness: Harness) -> None:
        harness.sender.send = BlockingSender(harness, 0)  # type: ignore[method-assign]
        notifier = RecordingNotifier()
        runner = harness.runner(schedule(), watch_dir=WATCH, notifier=notifier)

        outcome = runner.run()

        assert outcome is Outcome.FAILED
        assert outcome.exit_code == 1
        assert harness.sender.sent == []  # no stop hotkey to "undo" anything
        assert "start hotkey not sent: Taskmgr.exe is in front" in harness.log
        assert "nothing was recorded" in harness.log
        assert harness.store.read() is None
        (sent,) = notifier.sent
        assert sent.kind == "error" and sent.also_for == frozenset({"start"})
        assert sent.title == "録画を開始できませんでした"
        assert runner.failure is not None and "管理者権限" in runner.failure

    def test_partly_sent_start_says_to_check_the_recorder(self, harness: Harness) -> None:
        harness.sender.send = BlockingSender(harness, 0, key_reached=True)  # type: ignore[method-assign]
        outcome = harness.runner(schedule()).run()
        assert outcome is Outcome.FAILED
        assert "check whether the recorder started recording" in harness.log
        assert harness.sender.sent == []

    def test_blocked_stop_leaves_the_recording_and_skips_move(
        self, harness: Harness, tmp_path: Path
    ) -> None:
        harness.sender.send = BlockingSender(harness, 1)  # type: ignore[method-assign]
        notifier = RecordingNotifier()
        output = tmp_path / "out"
        runner = harness.runner(schedule(), watch_dir=WATCH, output_dir=output, notifier=notifier)

        outcome = runner.run()

        assert outcome is Outcome.FAILED
        assert harness.sender.sent == [(START, "alt+f9")]  # tried once, not retried
        assert "stop hotkey not sent" in harness.log
        assert "the recording is still running" in harness.log
        assert "recslot stop --force" in harness.log
        assert "MOVE" not in harness.log
        assert not output.exists()
        assert harness.store.read() is None
        kinds = [(n.kind, n.also_for) for n in notifier.sent]
        assert kinds == [("start", frozenset()), ("error", frozenset({"complete"}))]
        assert notifier.sent[-1].title == "録画を停止できませんでした"

    def test_partly_sent_stop_does_not_suggest_sending_again(self, harness: Harness) -> None:
        harness.sender.send = BlockingSender(harness, 1, key_reached=True)  # type: ignore[method-assign]
        outcome = harness.runner(schedule()).run()
        assert outcome is Outcome.FAILED
        assert "check whether the recorder stopped" in harness.log
        assert "stop --force" not in harness.log

    def test_blocked_stop_after_ctrl_c(self, harness: Harness) -> None:
        sender = BlockingSender(harness, 1)
        harness.sender.send = sender  # type: ignore[method-assign]

        def interrupt() -> None:
            raise KeyboardInterrupt

        harness.clock.at(START + timedelta(minutes=5), interrupt)
        outcome = harness.runner(schedule()).run()
        assert outcome is Outcome.FAILED
        assert sender.calls == 2
        assert "stop hotkey not sent" in harness.log
