"""Warnings about a disk that is too small for the recording: the estimate itself, and reservations
with a made-up amount of free space. They start at 21:00:00 and last 30 minutes.
"""

import shutil
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from recslot import space
from recslot.notify import Notification
from recslot.runner import Outcome
from recslot.schedule import Schedule
from recslot.watch import RecordingWatch, Watched
from tests.conftest import Harness
from tests.test_runner_direct import START, Direct

GB = 1024**3
MINUTE = timedelta(minutes=1)
BEFORE = "the disk may be too small for this recording"
DURING = "the disk may be full before the recording ends"
# The function itself, before conftest replaces it.
real_free_space = space.free_space


@pytest.fixture
def disk(monkeypatch: pytest.MonkeyPatch) -> Callable[[int | None], None]:
    """Sets the free space."""

    def set_free(count: int | None) -> None:
        monkeypatch.setattr("recslot.space.free_space", lambda folder: count)

    return set_free


@pytest.fixture
def direct(harness: Harness, tmp_path: Path) -> Direct:
    folder = tmp_path / "videos"
    folder.mkdir()
    return Direct(harness, folder)


class Growing:
    """Stands in for the path of a file that grows by ``rate`` bytes a second from the start.

    Not a real file: on Windows even an empty one of this size takes the room on the disk.
    """

    def __init__(self, harness: Harness, rate: int) -> None:
        self.harness = harness
        self.rate = rate

    @property
    def size(self) -> int:
        return round((self.harness.clock.now() - START).total_seconds() * self.rate)

    def stat(self) -> SimpleNamespace:
        return SimpleNamespace(st_size=self.size)


def record(direct: Direct, rate: int) -> None:
    direct.recorder.writing = Growing(direct.harness, rate)  # type: ignore[assignment]


def warnings(direct: Direct) -> list[Notification]:
    return [notice for notice in direct.notices.sent if notice.kind == "warn"]


def test_estimate() -> None:
    """Checks: what 8 hours need, with and without a second copy at the end.
    Expected: about 100 GB as measured on a Mac, twice that with the copy, and 1 GB to spare.
    """
    hours = timedelta(hours=8)
    once = space.space_needed(hours, joined=False) - space.RESERVE
    assert once == pytest.approx(100e9, rel=0.02)
    assert space.space_needed(hours, joined=True) == 2 * once + space.RESERVE


def test_the_second_copy_holds_what_is_already_written() -> None:
    """Checks: 10 GB are written and nothing more will come, with and without a second copy.
    Expected: only the copy still needs them.
    """
    zero = timedelta(0)
    assert space.space_needed(zero, joined=False, written=10 * GB) == space.RESERVE
    assert space.space_needed(zero, joined=True, written=10 * GB) == 10 * GB + space.RESERVE


def test_rate() -> None:
    """Checks: 120 MB after a minute, after 10 seconds, and an unknown size.
    Expected: measured only in the first case, else the typical rate.
    """
    assert space.rate_of(120_000_000, MINUTE) == 2_000_000
    assert space.rate_of(120_000_000, timedelta(seconds=10)) == space.TYPICAL_RATE
    assert space.rate_of(0, MINUTE) == space.TYPICAL_RATE


def test_free_space(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: a folder that is not made yet, and a disk that gives no answer.
    Expected: the folder it will be in is asked; no answer is None, not an error.
    """
    asked: list[Path] = []
    usage = shutil.disk_usage(tmp_path)

    def answer(path: Path) -> object:
        asked.append(path)
        return usage

    monkeypatch.setattr(space.shutil, "disk_usage", answer)
    assert real_free_space(tmp_path / "new" / "folder") == usage.free
    assert asked == [tmp_path]

    def fail(path: Path) -> object:
        raise OSError

    monkeypatch.setattr(space.shutil, "disk_usage", fail)
    assert real_free_space(tmp_path) is None


def test_enough_space(direct: Direct) -> None:
    """Checks: a large disk.
    Expected: no warning.
    """
    record(direct, 3_500_000)
    assert direct.runner().run() is Outcome.COMPLETED
    assert warnings(direct) == []
    assert "disk" not in direct.harness.log


@pytest.mark.parametrize(("name", "warned"), [("ffmpeg", True), ("screencapturekit", False)])
def test_reservation(
    direct: Direct, disk: Callable[[int | None], None], name: str, warned: bool
) -> None:
    """Checks: 10 GB free for 30 minutes (about 6 GB) with each recorder.
    Expected: ffmpeg, which needs the space twice, gives a warning before the start; the
        reservation goes on.
    """
    disk(10 * GB)
    direct.recorder.name = name
    runner = direct.runner(dry_run=True)
    assert runner.run() is Outcome.COMPLETED
    assert (BEFORE in direct.harness.log) is warned
    if warned:
        assert direct.harness.log.index(BEFORE) < direct.harness.log.index("START")
        assert "10.0 GB" in warnings(direct)[0].description


def test_unknown_space(direct: Direct, disk: Callable[[int | None], None]) -> None:
    """Checks: the free space cannot be told.
    Expected: recorded without a warning.
    """
    disk(None)
    assert direct.runner().run() is Outcome.COMPLETED
    assert warnings(direct) == []


def test_the_disk_fills_up_while_recording(
    direct: Direct, disk: Callable[[int | None], None]
) -> None:
    """Checks: something else takes the space 10 minutes after the start.
    Expected: one warning soon after, also for those who chose only start or complete, and the
        recording goes on to its end.
    """
    record(direct, 3_500_000)
    direct.at(10, lambda: disk(3 * GB))
    assert direct.runner().run() is Outcome.COMPLETED
    assert direct.harness.log.count(DURING) == 1
    (notice,) = warnings(direct)
    assert notice.wanted(frozenset({"start"})) and notice.wanted(frozenset({"complete"}))
    assert notice.timestamp is not None
    assert timedelta(0) <= notice.timestamp - START - 10 * MINUTE <= MINUTE
    assert dict(direct.recorder.calls)["stop"] == START + 30 * MINUTE


@pytest.mark.parametrize(("rate", "warned"), [(500_000, False), (12_000_000, True)])
def test_the_real_size_counts(
    direct: Direct, disk: Callable[[int | None], None], rate: int, warned: bool
) -> None:
    """Checks: 16 GB free, enough by the estimate, for a much smaller or larger recording.
    Expected: a warning only for the larger one.
    """
    disk(16 * GB)
    record(direct, rate)
    assert direct.runner().run() is Outcome.COMPLETED
    assert BEFORE not in direct.harness.log
    assert (DURING in direct.harness.log) is warned


def test_nvidia_app(harness: Harness, tmp_path: Path, disk: Callable[[int | None], None]) -> None:
    """Checks: NVIDIA App writes 12 MB a second, more than the estimate, with 12 GB free.
    Expected: no warning before the start, one while recording.
    """
    disk(12 * GB)
    file = Growing(harness, 12_000_000)

    class Watch:
        @property
        def written(self) -> int:
            return file.size

        def check(self) -> Watched:
            return Watched.ONGOING

    runner = harness.runner(
        Schedule(start_at=START, duration=30 * MINUTE),
        watch_dir=tmp_path,
        watcher=lambda folder, before: Watch(),
    )
    assert runner.run() is Outcome.COMPLETED
    assert BEFORE not in harness.log
    assert harness.log.count(DURING) == 1


def test_size_seen_by_the_watch(tmp_path: Path) -> None:
    """Checks: the size that the watch reports, before and after it looked at a new video.
    Expected: 0, then the size of the video.
    """
    watch = RecordingWatch(tmp_path, set(), holders=lambda path: ["nvcontainer.exe"])
    assert watch.written == 0
    (tmp_path / "Desktop 2026.12.11 - 21.00.00.01.mp4").write_bytes(b"x" * 10)
    assert watch.check() is Watched.ONGOING
    assert watch.written == 10
