"""Tests for --show, which opens the folder of the finished video with the video selected."""

import io
from pathlib import Path
from typing import Any

import pytest

from recslot import cli
from recslot.config import Config
from recslot.gui import session
from recslot.runner import Runner
from recslot.state import StateStore
from tests.conftest import FakeClock, Harness
from tests.test_crop_after_recording import PLAN, FakeQueue, record_on_start, schedule


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """What would be opened, on Windows."""
    calls: list[Any] = []
    monkeypatch.setattr(session, "start_file_manager", calls.append)
    return calls


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"show": True}, "Videos/rec.mp4"),
        ({}, None),
        ({"output_dir": True}, "out/rec.mp4"),
        ({"crop": True}, "Videos/rec_crop_resize.mp4"),
        ({"output_dir": True, "crop": True}, "out/rec_crop_resize.mp4"),
    ],
)
def test_the_finished_video(
    harness: Harness, tmp_path: Path, options: dict[str, Any], expected: str | None
) -> None:
    """Checks: a recording of NVIDIA App with --show, without, moved, processed, and both.
    Expected: the last file made. Without an option recslot does not look for the file.
    """
    videos = tmp_path / "Videos"
    videos.mkdir()
    (videos / "older.mp4").touch()
    record_on_start(harness, videos / "rec.mp4")
    if "output_dir" in options:
        options = {**options, "output_dir": tmp_path / "out"}
    if "crop" in options:
        options = {**options, "crop": PLAN, "crop_queue": FakeQueue()}
    runner = harness.runner(schedule(), watch_dir=videos, **options)
    runner.run()
    assert runner.finished == (tmp_path / expected if expected else None)


@pytest.mark.parametrize("option", [["--show"], []])
def test_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened: list[Any], option: list[str]
) -> None:
    """Checks: run with and without --show, when a video was made.
    Expected: Explorer selects the video; nothing is opened.
    """
    video = tmp_path / "a.mp4"
    video.touch()
    original = Runner.run

    def run(self: Runner) -> Any:
        outcome = original(self)
        self.finished = video
        return outcome

    monkeypatch.setattr(Runner, "run", run)
    args = cli.build_parser().parse_args(["run", "--now", "--duration", "1s", "--dry-run", *option])
    store = StateStore(tmp_path / "state")
    assert cli.cmd_run(args, Config(), clock=FakeClock(), store=store, stdout=io.StringIO()) == 0
    assert opened == ([f'explorer /select,"{video}"'] if option else [])


def test_no_file_manager(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: showing a video where no file manager can be started.
    Expected: a warning, and no error: the video is there all the same.
    """

    def start(command: Any) -> None:
        raise OSError("no file manager")

    monkeypatch.setattr(session, "start_file_manager", start)
    cli._show(tmp_path / "a.mp4")
    assert "no file manager" in capsys.readouterr().err


def test_resize(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened: list[Any]) -> None:
    """Checks: resize of a folder with two videos, where the second one fails, with --show.
    Expected: the video that was made is selected.
    """

    class Cropper:
        def run(self, job: Any, method: str) -> bool:
            job.output.parent.mkdir(exist_ok=True)
            job.output.touch()
            return job.source.name == "a.mp4"

    for name in ("a.mp4", "b.mp4"):
        (tmp_path / name).touch()
    args = cli.build_parser().parse_args(["resize", str(tmp_path), "-w", "640", "--show"])
    assert cli.cmd_resize(args, Config(), cropper=Cropper()) == cli.EXIT_ERROR  # type: ignore[arg-type]
    assert opened == [f'explorer /select,"{tmp_path / "resized" / "a_resize.mp4"}"']
