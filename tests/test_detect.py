import os
import threading
import time
from pathlib import Path

from recslot.detect import Detection, detect_recording

INTERVAL = 0.3


def _append_while_running(path: Path, stop: threading.Event) -> None:
    with path.open("ab") as file:
        while not stop.is_set():
            file.write(b"\0" * 4096)
            file.flush()
            time.sleep(0.02)


def test_growing_file_is_recording_likely(tmp_path: Path) -> None:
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
    def create_file(seconds: float) -> None:
        (tmp_path / "new.MKV").write_bytes(b"\0" * 10)

    assert detect_recording(tmp_path, interval=0, sleep=create_file) is Detection.RECORDING_LIKELY


def test_static_files_are_not_detected(tmp_path: Path) -> None:
    for name in ("a.mp4", "b.mov", "c.flv"):
        (tmp_path / name).write_bytes(b"\0" * 100)
    assert detect_recording(tmp_path, interval=INTERVAL) is Detection.NOT_DETECTED


def test_non_video_growth_is_ignored(tmp_path: Path) -> None:
    log = tmp_path / "recorder.log"
    log.write_text("x")

    def grow(seconds: float) -> None:
        log.write_text("xxxx")

    assert detect_recording(tmp_path, interval=0, sleep=grow) is Detection.NOT_DETECTED


def test_older_file_entering_top_candidates_is_not_growth(tmp_path: Path) -> None:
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
    assert detect_recording(tmp_path, interval=0) is Detection.NOT_DETECTED


def test_unset_folder_is_unknown() -> None:
    assert detect_recording(None, interval=0) is Detection.UNKNOWN


def test_missing_folder_is_unknown(tmp_path: Path) -> None:
    assert detect_recording(tmp_path / "missing", interval=0) is Detection.UNKNOWN


def test_file_instead_of_folder_is_unknown(tmp_path: Path) -> None:
    path = tmp_path / "file.mp4"
    path.write_bytes(b"")
    assert detect_recording(path, interval=0) is Detection.UNKNOWN
