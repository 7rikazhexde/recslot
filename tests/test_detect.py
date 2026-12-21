"""Telling whether a recording is already running, by watching the videos in the recording folder
grow, and which program writes them.
"""

import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from recslot.detect import (
    NVIDIA_RECORDER,
    Detection,
    Recorder,
    detect_recording,
    is_recslot_output,
)
from recslot.holders import file_holders

INTERVAL = 0.3


def _append_while_running(path: Path, stop: threading.Event) -> None:
    with path.open("ab") as file:
        while not stop.is_set():
            file.write(b"\0" * 4096)
            file.flush()
            time.sleep(0.02)


def test_growing_file_is_recording_likely(tmp_path: Path) -> None:
    """Checks: a video in a subfolder that a thread keeps appending to, checked over 0.3 seconds.
    Expected: recording likely.
    Notes: runs with real time.
    """
    sub = tmp_path / "Game"
    sub.mkdir()
    video = sub / "clip.mp4"  # inside a subfolder on purpose
    video.write_bytes(b"\0" * 1024)
    stop = threading.Event()
    writer = threading.Thread(target=_append_while_running, args=(video, stop))
    writer.start()
    try:
        result = detect_recording(tmp_path, interval=INTERVAL)
    finally:
        stop.set()
        writer.join()
    assert result is Detection.RECORDING_LIKELY


def test_new_file_during_interval_is_recording_likely(tmp_path: Path) -> None:
    """Checks: a video (with a capital extension) that appears during the check.
    Expected: recording likely.
    """

    def create_file(seconds: float) -> None:
        (tmp_path / "new.MKV").write_bytes(b"\0" * 10)

    assert detect_recording(tmp_path, interval=0, sleep=create_file) is Detection.RECORDING_LIKELY


def test_static_files_are_not_detected(tmp_path: Path) -> None:
    """Checks: videos that do not change.
    Expected: not detected.
    """
    for name in ("a.mp4", "b.mov", "c.flv"):
        (tmp_path / name).write_bytes(b"\0" * 100)
    assert detect_recording(tmp_path, interval=INTERVAL) is Detection.NOT_DETECTED


def test_non_video_growth_is_ignored(tmp_path: Path) -> None:
    """Checks: a log file that grows.
    Expected: not detected: only videos count.
    """
    log = tmp_path / "recorder.log"
    log.write_text("x")

    def grow(seconds: float) -> None:
        log.write_text("xxxx")

    assert detect_recording(tmp_path, interval=0, sleep=grow) is Detection.NOT_DETECTED


def test_older_file_entering_top_candidates_is_not_growth(tmp_path: Path) -> None:
    """Checks: the three newest videos deleted during the check, so that an older one becomes a
        candidate.
    Expected: not detected: a file that newly appears among the candidates is not counted as new.
    """
    old = tmp_path / "old.mp4"
    old.write_bytes(b"\0" * 100)
    os.utime(old, (1_000_000, 1_000_000))
    newest = []
    for index in range(3):
        path = tmp_path / f"new{index}.mp4"
        path.write_bytes(b"\0" * 100)
        newest.append(path)

    def delete_newest(seconds: float) -> None:
        for path in newest:
            path.unlink()

    assert detect_recording(tmp_path, interval=0, sleep=delete_newest) is Detection.NOT_DETECTED


def test_empty_folder_is_not_detected(tmp_path: Path) -> None:
    """Checks: an empty folder.
    Expected: not detected.
    """
    assert detect_recording(tmp_path, interval=0) is Detection.NOT_DETECTED


def test_unset_folder_is_unknown() -> None:
    """Checks: no recording folder.
    Expected: unknown.
    """
    assert detect_recording(None, interval=0) is Detection.UNKNOWN


def test_missing_folder_is_unknown(tmp_path: Path) -> None:
    """Checks: a folder that does not exist.
    Expected: unknown.
    """
    assert detect_recording(tmp_path / "missing", interval=0) is Detection.UNKNOWN


def test_file_instead_of_folder_is_unknown(tmp_path: Path) -> None:
    """Checks: a file given as the folder.
    Expected: unknown.
    """
    path = tmp_path / "file.mp4"
    path.write_bytes(b"")
    assert detect_recording(path, interval=0) is Detection.UNKNOWN


@pytest.mark.parametrize(
    "name",
    [
        "rec_crop.mp4",
        "rec_resize.mp4",
        "rec_crop_resize.mp4",
        "rec_crop_resize_2.mp4",
        "cropped/rec.mp4",
        "resized/rec_resize.mp4",
    ],
)
def test_growing_recslot_output_is_not_a_recording(tmp_path: Path, name: str) -> None:
    """Checks: a growing crop or resize output of recslot, by file name or by output subfolder.
    Expected: not detected.
    Notes: issue 6: an ffmpeg left by a closed GUI made the next reservation think a recording was
        running.
    """
    # Issue #6: an ffmpeg writing a crop/resize output (maybe left by a closed GUI)
    # made the next reservation think a recording was already running.
    output = tmp_path / "kept" / name
    output.parent.mkdir(parents=True)
    output.write_bytes(b"\0" * 1024)

    def grow(seconds: float) -> None:
        output.write_bytes(b"\0" * 4096)

    assert detect_recording(tmp_path, interval=0, sleep=grow) is Detection.NOT_DETECTED


def test_growing_recording_next_to_an_output_is_detected(tmp_path: Path) -> None:
    """Checks: a growing recording next to a crop output that does not change.
    Expected: recording likely.
    """
    (tmp_path / "rec_crop.mp4").write_bytes(b"\0" * 1024)
    recording = tmp_path / "Desktop 2026.01.01 - 12.00.00.01.mp4"
    recording.write_bytes(b"\0" * 1024)

    def grow(seconds: float) -> None:
        recording.write_bytes(b"\0" * 4096)

    assert detect_recording(tmp_path, interval=0, sleep=grow) is Detection.RECORDING_LIKELY


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Desktop/rec.mp4", False),
        ("Desktop/rec_crop.mp4", True),
        ("Desktop/rec_crop_resize_3.mp4", True),
        ("Desktop/my_cropper.mp4", False),
        ("Desktop/rec_crop2.mp4", False),
        ("Desktop/cropped/rec.mp4", True),
        ("Resized/rec.mp4", True),
    ],
)
def test_is_recslot_output(tmp_path: Path, name: str, expected: bool) -> None:
    """Checks: file names and folders: a recording, crop outputs with and without a number, names
        that only contain "crop", and the cropped and Resized folders.
    Expected: only recslot's own outputs are recognized; the folder names compare without letter
        case.
    """
    assert is_recslot_output(tmp_path / name, tmp_path) is expected


# The recorder filter: which growing videos count as the recorder's.

NVIDIA_NAME = "Desktop 2026.12.17 - 22.11.46.01.mp4"


def _grow(path: Path) -> Callable[[float], None]:
    def sleep(seconds: float) -> None:
        with path.open("ab") as file:
            file.write(b"\0" * 100)

    return sleep


def test_nvidia_recorder_ignores_other_file_names(tmp_path: Path) -> None:
    """Checks: NVIDIA App as the recorder, with a growing video whose name NVIDIA App does not use.
    Expected: not detected.
    """
    other = tmp_path / "export.mp4"
    other.write_bytes(b"\0")
    result = detect_recording(
        tmp_path, interval=0, sleep=_grow(other), recorder=NVIDIA_RECORDER, holders=lambda p: []
    )
    assert result is Detection.NOT_DETECTED


def test_nvidia_recorder_counts_a_file_nvcontainer_writes(tmp_path: Path) -> None:
    """Checks: NVIDIA App as the recorder, with a growing video of its name held by NVContainer.exe.
    Expected: recording likely; process names compare without letter case.
    """
    video = tmp_path / "Desktop" / NVIDIA_NAME
    video.parent.mkdir()
    video.write_bytes(b"\0")
    result = detect_recording(
        tmp_path,
        interval=0,
        sleep=_grow(video),
        recorder=NVIDIA_RECORDER,
        holders=lambda p: ["NVContainer.exe"],  # names compare case-insensitively
    )
    assert result is Detection.RECORDING_LIKELY


def test_nvidia_recorder_ignores_a_file_another_program_writes(tmp_path: Path) -> None:
    """Checks: a growing video of NVIDIA App's name held by ffmpeg.exe.
    Expected: not detected, and on_ignore is told the file and its writer.
    """
    video = tmp_path / NVIDIA_NAME
    video.write_bytes(b"\0")
    ignored: list[tuple[str, list[str]]] = []
    result = detect_recording(
        tmp_path,
        interval=0,
        sleep=_grow(video),
        recorder=NVIDIA_RECORDER,
        holders=lambda p: ["ffmpeg.exe"],
        on_ignore=lambda path, writers: ignored.append((path.name, writers)),
    )
    assert result is Detection.NOT_DETECTED
    assert ignored == [(NVIDIA_NAME, ["ffmpeg.exe"])]


def test_unknown_writers_still_count(tmp_path: Path) -> None:
    """Checks: a growing video of NVIDIA App's name whose holders cannot be read.
    Expected: recording likely.
    Notes: when Windows cannot say who holds the file, it is safer to count it.
    """
    video = tmp_path / NVIDIA_NAME
    video.write_bytes(b"\0")
    result = detect_recording(
        tmp_path, interval=0, sleep=_grow(video), recorder=NVIDIA_RECORDER, holders=lambda p: None
    )
    assert result is Detection.RECORDING_LIKELY


def test_recorder_without_processes_skips_the_lookup(tmp_path: Path) -> None:
    """Checks: a recorder with a name pattern but no processes.
    Expected: the holders are never looked up, and the growing video counts.
    """
    video = tmp_path / "clip.mkv"
    video.write_bytes(b"\0")

    def holders(path: Path) -> list[str] | None:
        raise AssertionError("no lookup without processes")

    recorder = Recorder(re.compile("clip"))
    result = detect_recording(
        tmp_path, interval=0, sleep=_grow(video), recorder=recorder, holders=holders
    )
    assert result is Detection.RECORDING_LIKELY


def test_instant_replay_name_matches() -> None:
    """Checks: NVIDIA App's name for an instant replay file, and another program's name.
    Expected: the replay name matches; the other does not.
    """
    assert NVIDIA_RECORDER.takes_name(Path("Game 2026.12.17 - 22.11.46.01.DVR.mp4"))
    assert not NVIDIA_RECORDER.takes_name(Path("2026-12-17 22-11-46.mkv"))


@pytest.mark.skipif(os.name != "nt", reason="Restart Manager is Windows only")
def test_file_holders_finds_this_process(tmp_path: Path) -> None:
    """Checks: file_holders while this process has the file open, and after it is closed.
    Expected: a Python process, then an empty list.
    Notes: Windows only (Restart Manager).
    """
    path = tmp_path / "open.bin"
    with path.open("wb") as file:
        file.write(b"x")
        holders = file_holders(path)
    assert holders is not None
    assert any(name.lower().startswith("python") for name in holders)
    assert file_holders(path) == []
