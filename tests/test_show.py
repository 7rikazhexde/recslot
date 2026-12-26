"""Tests for ``recslot show``, which opens the folder of the last finished video, and for what is
remembered as that video.
"""

from pathlib import Path
from typing import Any

import pytest

from recslot import cli
from recslot.config import Config
from recslot.gui import session
from recslot.state import StateStore
from tests.conftest import Harness
from tests.test_crop_after_recording import PLAN, FakeQueue, record_on_start, schedule
from tests.test_runner_direct import Direct


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """What would be opened, on Windows."""
    calls: list[Any] = []
    monkeypatch.setattr(cli, "select_in_explorer", lambda path: False)
    monkeypatch.setattr(session, "start_file_manager", calls.append)
    return calls


@pytest.mark.parametrize(
    ("moved", "cropped", "expected"),
    [
        (False, False, "Videos/rec.mp4"),
        (True, False, "out/rec.mp4"),
        (False, True, "Videos/rec_crop_resize.mp4"),
        (True, True, "out/rec_crop_resize.mp4"),
    ],
)
def test_what_a_run_remembers(
    harness: Harness, tmp_path: Path, moved: bool, cropped: bool, expected: str
) -> None:
    """Checks: a recording of NVIDIA App that stays where it is, is moved, processed, and both.
    Expected: the last file made, not one that was there before.
    """
    videos = tmp_path / "Videos"
    videos.mkdir()
    (videos / "older.mp4").touch()
    record_on_start(harness, videos / "rec.mp4")
    options: dict[str, Any] = {"crop": PLAN, "crop_queue": FakeQueue()} if cropped else {}
    output = tmp_path / "out" if moved else None
    harness.runner(schedule(), watch_dir=videos, output_dir=output, **options).run()
    assert harness.store.last_video() == tmp_path / expected


def test_no_new_recording(harness: Harness, tmp_path: Path) -> None:
    """Checks: a reservation after which there is no new file.
    Expected: the video remembered before stays.
    """
    (tmp_path / "older.mp4").touch()
    harness.store.remember_video(tmp_path / "before.mp4")
    harness.runner(schedule(), watch_dir=tmp_path).run()
    assert harness.store.last_video() == tmp_path / "before.mp4"


def test_a_recording_of_recslot(harness: Harness, tmp_path: Path) -> None:
    """Checks: a recording that recslot makes itself.
    Expected: its file is remembered.
    """
    runner = Direct(harness, tmp_path).runner()
    runner.run()
    assert harness.store.last_video() == runner.recorded


def test_resize_and_show(tmp_path: Path, opened: list[Any]) -> None:
    """Checks: resize of two videos, where the second one fails, and then show.
    Expected: Explorer selects the video that was made.
    """

    class Cropper:
        def run(self, job: Any, method: str) -> bool:
            job.output.parent.mkdir(exist_ok=True)
            job.output.touch()
            return job.source.name == "a.mp4"

    videos = tmp_path / "videos"
    videos.mkdir()
    for name in ("a.mp4", "b.mp4"):
        (videos / name).touch()
    args = cli.build_parser().parse_args(["resize", str(videos), "-w", "640"])
    cli.cmd_resize(args, Config(), cropper=Cropper())  # type: ignore[arg-type]
    assert opened == []
    assert cli.main(["show"]) == 0
    assert opened == [f'explorer /select,"{videos / "resized" / "a_resize.mp4"}"']


def test_explorer_selects_by_itself(
    tmp_path: Path, opened: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks: show on Windows, where recslot asks Explorer to select the video.
    Expected: the video is asked for, and nothing else is started.
    """
    asked: list[str] = []
    monkeypatch.setattr(cli, "select_in_explorer", lambda path: asked.append(path) or True)
    video, store = tmp_path / "a.mp4", StateStore(tmp_path / "state")
    video.touch()
    store.remember_video(video)
    assert cli.cmd_show(store=store) == 0
    assert (asked, opened) == ([str(video)], [])


@pytest.mark.lang("en")
def test_nothing_to_select(
    tmp_path: Path, opened: list[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks: show before any video was made, for a deleted video, and for a deleted folder.
    Expected: an error each time; only the deleted video has a folder to open.
    """
    store = StateStore(tmp_path / "state")
    assert cli.cmd_show(store=store) == cli.EXIT_ERROR
    assert "No video to show yet" in capsys.readouterr().err
    store.remember_video(tmp_path / "a.mp4")
    assert cli.cmd_show(store=store) == cli.EXIT_ERROR
    assert "The video is gone" in capsys.readouterr().err
    store.remember_video(tmp_path / "missing" / "a.mp4")
    assert cli.cmd_show(store=store) == cli.EXIT_ERROR
    assert "The folder of the last video is gone" in capsys.readouterr().err
    assert opened == [f'explorer "{tmp_path}"']


def test_a_place_that_cannot_be_written(tmp_path: Path) -> None:
    """Checks: remembering a video where the folder for it is a file.
    Expected: no error, and nothing remembered: the recording goes on.
    """
    (tmp_path / "file").touch()
    store = StateStore(tmp_path / "file")
    store.remember_video(tmp_path / "a.mp4")
    assert store.last_video() is None
