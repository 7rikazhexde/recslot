"""Background crop jobs: progress lines, telling an ffmpeg that was ended from one that failed,
cancelling jobs in the queue, and the snapshot the GUI and /status show (issues 7, 9, 10 and 11).
ffmpeg is faked, or replaced by a small Python script for the real process tests.
"""

import sys
import threading
from collections.abc import Sequence
from pathlib import Path

import pytest

from recslot import crop
from recslot.crop import (
    CropJob,
    Cropper,
    CropQueue,
    CropRect,
    CropResult,
    JobControl,
    JobState,
    JobStopped,
    VideoInfo,
    _duration,
    _read_progress,
    background_runner,
    format_duration,
)
from recslot.gui.session import line_level

RECT = CropRect(912, 506, 44, 316)
FHD = VideoInfo("av1", 1920, 1080, 3840.0)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeProcess:
    def __init__(self) -> None:
        self.killed = threading.Event()

    def kill(self) -> None:
        self.killed.set()


# ------------------------------------------------------------------ progress


@pytest.mark.parametrize(
    ("seconds", "text"), [(0, "0:00"), (59.9, "0:59"), (754, "12:34"), (3841.7, "1:04:01")]
)
def test_format_duration(seconds: float, text: str) -> None:
    """Checks: format_duration for 0, 59.9, 754 and 3841.7 seconds.
    Expected: m:ss below an hour and h:mm:ss above; fractions are dropped.
    """
    assert format_duration(seconds) == text


def test_progress_is_logged_at_intervals() -> None:
    """Checks: progress reports at 10, 30 and 40 seconds with a 30 second interval.
    Expected: one line, at 30 seconds or later, with the position, the length, the percent, the
        speed and the time left.
    """
    lines: list[str] = []
    clock = Clock()
    control = JobControl(lines.append, clock, interval=30)
    control.begin("gpu", 3840.0)
    clock.now = 10
    control.progress(130, 13.0)
    assert lines == []  # not 30 s yet
    clock.now = 30
    control.progress(390, 13.0)
    clock.now = 40
    control.progress(520, 13.0)
    assert lines == ["[gpu] progress 6:30 / 1:04:00 (10 %, 13x, about 4:25 left)"]


def test_progress_without_a_length() -> None:
    """Checks: progress for a video whose length is not known.
    Expected: the position only, with "speed unknown".
    """
    lines: list[str] = []
    clock = Clock()
    control = JobControl(lines.append, clock, interval=0)
    control.begin("legacy", None)
    control.progress(65, None)
    assert lines == ["[legacy] progress 1:05 (speed unknown)"]


def test_a_slow_job_is_warned_about_once() -> None:
    """Checks: a job running at 0.04x, checked at 30, 60 and 90 seconds.
    Expected: nothing at first; then one "slow" line with the time left, shown as a warning in the
        GUI log.
    Notes: issue 7: a job at about 0.04x looked like any other.
    """
    # Issue #7 ran at about 0.04x and looked like any other job.
    lines: list[str] = []
    clock = Clock()
    control = JobControl(lines.append, clock, interval=3600)
    control.begin("gpu", 3840.0)
    clock.now = 30
    control.progress(1, 0.04)
    assert lines == []  # too early to tell
    clock.now = 60
    control.progress(2, 0.04)
    clock.now = 90
    control.progress(3, 0.04)
    assert lines == ["[gpu] slow: 0.04x, slower than real time, about 26:39:10 left"]
    assert line_level(f"CROP {lines[0]}") == "warn"
    assert line_level("VIDEO [gpu] progress 1:00 (2x)") == "info"


def test_read_progress_blocks() -> None:
    """Checks: ffmpeg's -progress output with a block without a time, a normal block, and a negative
        time.
    Expected: one report per block that has a time; a negative time counts as 0.
    """
    seen: list[tuple[float, float | None]] = []

    class Recorder(JobControl):
        def progress(self, done: float, speed: float | None) -> None:
            seen.append((done, speed))

    text = [
        "frame=1\n",
        "out_time_us=N/A\n",
        "speed=N/A\n",
        "progress=continue\n",  # no time yet: nothing to report
        "out_time_us=2500000\n",
        "speed=12.5x\n",
        "progress=continue\n",
        "out_time_us=-5\n",
        "speed= 1.0x\n",
        "progress=end\n",
    ]
    _read_progress(text, Recorder(lambda line: None))
    assert seen == [(2.5, 12.5), (0.0, 1.0)]


@pytest.mark.parametrize(
    ("value", "seconds"), [("3841.72", 3841.72), ("N/A", None), (None, None), ("0", None)]
)
def test_probe_duration(value: object, seconds: float | None) -> None:
    """Checks: the duration from ffprobe: a number, N/A, missing and 0.
    Expected: the seconds, or None.
    """
    assert _duration(value) == seconds


# ------------------------------------------------------------------ stopped runs


@pytest.mark.parametrize(
    ("code", "had_errors", "stopped"),
    [
        (1, False, True),  # Task Manager's "End task", Python's kill()
        (0xFFFFFFFF, False, True),  # Stop-Process
        (1, True, False),  # a real ffmpeg error says why
        (0xC0000005, False, False),  # a crash is a failure: try the legacy method
        (0, False, False),
    ],
)
def test_finish_tells_a_stopped_ffmpeg_from_a_failed_one(
    code: int, had_errors: bool, stopped: bool
) -> None:
    """Checks: exit codes 1 and 0xFFFFFFFF with no error lines, 1 with error lines, a crash code,
        and 0.
    Expected: stopped only for the codes of End task, kill() and Stop-Process without errors.
    Notes: a real error or a crash is a failure, so the legacy method may still be tried.
    """
    control = JobControl(lambda line: None)
    control.begin("gpu", None)
    control.finish(code, had_errors)
    assert control.stopped is stopped


def make_cropper(control: JobControl, finish: tuple[int, bool]) -> tuple[Cropper, list[list[str]]]:
    commands: list[list[str]] = []

    def run(command: Sequence[str]) -> int:
        commands.append(list(command))
        control.finish(*finish)
        return finish[0]

    cropper = Cropper(
        ffmpeg="ffmpeg",
        prober=lambda path: FHD,
        runner=run,
        echo=lambda line: None,
        control=control,
    )
    return cropper, commands


def test_an_ffmpeg_ended_from_outside_does_not_fall_back(tmp_path: Path) -> None:
    """Checks: the GPU ffmpeg ended from outside.
    Expected: JobStopped "ended from outside", not cancelled, and only one ffmpeg run.
    Notes: issue 10: ending the GPU ffmpeg started the legacy method on the same file.
    """
    # Issue #10: ending the GPU ffmpeg started the legacy method on the same file.
    control = JobControl(lambda line: None)
    cropper, commands = make_cropper(control, (1, False))
    with pytest.raises(JobStopped, match="ended from outside") as stopped:
        cropper.run(CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", RECT))
    assert not stopped.value.cancelled
    assert len(commands) == 1


def test_a_failed_gpu_run_still_falls_back(tmp_path: Path) -> None:
    """Checks: the GPU ffmpeg failing with error lines.
    Expected: the legacy method runs as the second command.
    """
    control = JobControl(lambda line: None)
    cropper, commands = make_cropper(control, (1, True))
    assert not cropper.run(CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", RECT))
    assert len(commands) == 2


def test_a_cancelled_job_does_not_start_ffmpeg(tmp_path: Path) -> None:
    """Checks: running a job that was cancelled before it started.
    Expected: JobStopped "cancelled", with no ffmpeg run.
    """
    control = JobControl(lambda line: None)
    control.cancel()
    cropper, commands = make_cropper(control, (0, False))
    with pytest.raises(JobStopped, match="cancelled"):
        cropper.run(CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", RECT))
    assert commands == []


# ------------------------------------------------------------------ the queue


def test_cancel_all_stops_the_running_job_and_the_queued_ones(tmp_path: Path) -> None:
    """Checks: cancel_all while the first of three jobs runs, then a job queued after it.
    Expected: all three are cancelled, the unfinished output is removed and logged, the queued ones
        are logged as not started; the later job runs normally.
    """
    started = threading.Event()

    def factory(log):  # type: ignore[no-untyped-def]
        cropper = Cropper(ffmpeg="ffmpeg", prober=lambda path: FHD, echo=log)

        def run(command: Sequence[str]) -> int:
            output = Path(command[-1])
            if output.stem != "a_crop":
                return 0  # jobs after the cancel run normally
            output.write_bytes(b"half")  # an unfinished MP4
            process = FakeProcess()
            assert cropper.control is not None
            cropper.control.attach(process)  # type: ignore[arg-type]
            started.set()
            assert process.killed.wait(60)
            cropper.control.finish(1, False)
            return 1

        cropper.runner = run
        return cropper

    queue = CropQueue(factory)
    results: list[CropResult] = []
    lines: list[str] = []
    for name in ("a", "b", "c"):
        job = CropJob(tmp_path / f"{name}.mp4", tmp_path / f"{name}_crop.mp4", RECT)
        queue.submit(job, lines.append, results.append)
    assert started.wait(60)
    assert queue.cancel_all() == 3
    assert queue.wait(timeout=60)

    assert [(r.job.source.name, r.cancelled, r.error) for r in results] == [
        ("a.mp4", True, "cancelled"),
        ("b.mp4", True, "cancelled"),
        ("c.mp4", True, "cancelled"),
    ]
    assert not (tmp_path / "a_crop.mp4").exists()
    assert "removed the unfinished a_crop.mp4" in lines
    assert "cancelled b.mp4 (not started)" in lines

    # A job queued after the cancel runs.
    queue.submit(
        CropJob(tmp_path / "d.mp4", tmp_path / "d_crop.mp4", RECT), lines.append, results.append
    )
    assert queue.wait(timeout=60)
    assert results[-1].ok and not results[-1].cancelled
    assert queue.cancel_all() == 0


def test_cancel_one_job_leaves_the_others(tmp_path: Path) -> None:
    """Checks: cancelling two waiting jobs, then the running one, out of four.
    Expected: the waiting ones show as cancelled at once and can be cleared; the running one stops
        and the next waiting job takes over; only that job's output is left.
    """
    started = {name: threading.Event() for name in "abcd"}
    release = threading.Event()

    def factory(log):  # type: ignore[no-untyped-def]
        cropper = Cropper(ffmpeg="ffmpeg", prober=lambda path: FHD, echo=log)

        def run(command: Sequence[str]) -> int:
            output = Path(command[-1])
            output.write_bytes(b"half")
            process = FakeProcess()
            assert cropper.control is not None
            cropper.control.attach(process)  # type: ignore[arg-type]
            started[output.stem[0]].set()
            while not process.killed.wait(0.01):
                if release.is_set():
                    cropper.control.finish(0, False)
                    return 0
            cropper.control.finish(1, False)
            return 1

        cropper.runner = run
        return cropper

    queue = CropQueue(factory)
    results: list[CropResult] = []
    for name in "abcd":
        job = CropJob(tmp_path / f"{name}.mp4", tmp_path / f"{name}_crop.mp4", RECT)
        queue.submit(job, lambda line: None, results.append)
    assert started["a"].wait(60)

    # A waiting job shows as cancelled at once, and can be cleared before its turn.
    assert queue.cancel(2) and queue.cancel(4)
    assert queue.pending == 2
    states = [status.state for status in queue.snapshot()]
    assert states == [
        JobState.RUNNING,
        JobState.CANCELLED,
        JobState.WAITING,
        JobState.CANCELLED,
    ]
    assert not queue.cancel(2)  # ended already
    queue.forget_finished()

    # The running job: the next waiting one takes over.
    assert queue.cancel(1)
    assert started["c"].wait(60)
    release.set()
    assert queue.wait(timeout=60)

    assert [(r.job.source.name, r.ok, r.cancelled) for r in results] == [
        ("a.mp4", False, True),
        ("b.mp4", False, True),
        ("c.mp4", True, False),
        ("d.mp4", False, True),
    ]
    assert not started["b"].is_set() and not started["d"].is_set()
    assert not (tmp_path / "a_crop.mp4").exists() and (tmp_path / "c_crop.mp4").exists()
    final = [(s.number, s.state) for s in queue.snapshot()]
    assert final == [(1, JobState.CANCELLED), (3, JobState.DONE)]
    assert queue.pending == 0
    assert not queue.cancel(3) and not queue.cancel(99)


# ------------------------------------------------------------------ a real process

FAKE_FFMPEG = """
import sys, time
print("out_time_us=1000000", flush=True)
print("speed=2.0x", flush=True)
print("progress=continue", flush=True)
mode = sys.argv[-1]
if mode == "fail":
    print("Error: no such codec", file=sys.stderr, flush=True)
    sys.exit(1)
if mode == "hang":
    time.sleep(60)
print("progress=end", flush=True)
"""


@pytest.fixture
def fake_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    script = tmp_path / "ffmpeg.py"
    script.write_text(FAKE_FFMPEG, encoding="utf-8")
    # The runner puts ffmpeg's own options right after the program; Python would
    # take them as its own.
    monkeypatch.setattr(crop, "BACKGROUND_OPTIONS", ())
    return [sys.executable, str(script)]


def test_background_options_ask_for_progress() -> None:
    """Checks: the options added to ffmpeg for background jobs.
    Expected: errors only, no stats, and progress on standard output.
    """
    assert crop.BACKGROUND_OPTIONS == ("-loglevel", "error", "-nostats", "-progress", "pipe:1")


def test_background_runner_reads_progress(fake_ffmpeg: list[str]) -> None:
    """Checks: the background runner with a script that reports one progress block and ends.
    Expected: exit code 0 and one progress line; not stopped.
    """
    lines: list[str] = []
    control = JobControl(lines.append, interval=0)
    control.begin("gpu", 4.0)
    assert background_runner(lines.append, control)([*fake_ffmpeg, "ok"]) == 0
    assert lines[0] == "[gpu] progress 0:01 / 0:04 (25 %, 2x, about 0:01 left)"
    assert not control.stopped


def test_background_runner_shows_errors_of_a_failed_run(fake_ffmpeg: list[str]) -> None:
    """Checks: the background runner with a script that writes an error and exits 1.
    Expected: exit code 1, the error line, and not stopped.
    Notes: a failure lets the legacy method still be tried.
    """
    lines: list[str] = []
    control = JobControl(lambda line: None)
    control.begin("gpu", None)
    assert background_runner(lines.append, control)([*fake_ffmpeg, "fail"]) == 1
    assert lines == ["ffmpeg: Error: no such codec"]
    assert not control.stopped  # a failure: the legacy method may still work


def test_background_runner_is_ended_by_cancel(fake_ffmpeg: list[str]) -> None:
    """Checks: cancel 0.5 seconds into a script that hangs.
    Expected: a nonzero exit code, stopped and cancelled.
    Notes: runs a real process with real time.
    """
    control = JobControl(lambda line: None, interval=3600)
    control.begin("gpu", None)
    timer = threading.Timer(0.5, control.cancel)
    timer.start()
    try:
        code = background_runner(lambda line: None, control)([*fake_ffmpeg, "hang"])
    finally:
        timer.cancel()
    assert code != 0
    assert control.stopped and control.cancelled


# ------------------------------------------------------------------ snapshot


def test_the_position_is_kept_between_progress_lines() -> None:
    """Checks: the position after a progress report, and after the second method starts.
    Expected: the percent and seconds left from the report; reset to none for the new method.
    """
    control = JobControl(lambda line: None, Clock(), interval=3600)
    control.begin("gpu", 200.0)
    assert control.position == (None, None)
    control.progress(50, 10.0)
    assert control.position == (25, 15.0)
    control.begin("legacy", 200.0)  # the second method starts over
    assert control.position == (None, None)


def test_the_position_of_a_video_of_unknown_length() -> None:
    """Checks: the position for a video of unknown length.
    Expected: none.
    """
    control = JobControl(lambda line: None, Clock())
    control.begin("gpu", None)
    control.progress(50, 10.0)
    assert control.position == (None, None)


def test_snapshot_follows_the_jobs(tmp_path: Path) -> None:
    """Checks: the snapshot while one job runs and one waits, then after one succeeds and one fails.
    Expected: running with its percent and time left, and waiting; then done, and failed with its
        error; forget_finished clears only finished jobs.
    """
    started, release = threading.Event(), threading.Event()
    codes = {"good.mp4": 0, "bad.mp4": 1}

    def cropper(echo: crop.Printer) -> Cropper:
        made = Cropper(ffmpeg="ffmpeg", prober=lambda path: None, echo=echo, show_commands=False)

        def run(command: Sequence[str]) -> int:
            assert made.control is not None
            made.control.begin("gpu", 100.0)
            made.control.progress(40, 2.0)
            started.set()
            assert release.wait(60)
            return next(code for name, code in codes.items() if any(name in c for c in command))

        made.runner = run
        return made

    jobs = CropQueue(cropper)
    assert jobs.snapshot() == []
    for name in codes:
        jobs.submit(
            CropJob(tmp_path / name, tmp_path / f"out_{name}", RECT),
            lambda line: None,
            lambda result: None,
        )
    assert started.wait(60)
    running, waiting = jobs.snapshot()
    assert (running.state, running.percent, running.seconds_left) == (JobState.RUNNING, 40, 30.0)
    assert (waiting.state, waiting.percent) == (JobState.WAITING, None)

    jobs.forget_finished()  # nothing has ended yet
    assert len(jobs.snapshot()) == 2

    release.set()
    assert jobs.wait(60)
    good, bad = jobs.snapshot()
    assert (good.state, good.percent) == (JobState.DONE, None)
    assert bad.state is JobState.FAILED
    assert bad.result is not None and bad.result.error == "ffmpeg failed"

    jobs.forget_finished()
    assert jobs.snapshot() == []


def test_snapshot_of_cancelled_jobs(tmp_path: Path) -> None:
    """Checks: the snapshot after cancelling a running and a waiting job.
    Expected: both are cancelled.
    """
    started = threading.Event()

    def cropper(echo: crop.Printer) -> Cropper:
        made = Cropper(ffmpeg="ffmpeg", prober=lambda path: None, echo=echo, show_commands=False)

        def run(command: Sequence[str]) -> int:
            started.set()
            while made.control is not None and not made.control.cancelled:
                threading.Event().wait(0.01)
            assert made.control is not None
            made.control.finish(1, False)
            return 1

        made.runner = run
        return made

    jobs = CropQueue(cropper)
    for name in ("a.mp4", "b.mp4"):
        jobs.submit(
            CropJob(tmp_path / name, tmp_path / f"out_{name}", RECT),
            lambda line: None,
            lambda result: None,
        )
    assert started.wait(60)
    assert jobs.cancel_all() == 2
    assert jobs.wait(60)
    assert [status.state for status in jobs.snapshot()] == [JobState.CANCELLED] * 2
