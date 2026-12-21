from datetime import timedelta
from pathlib import Path

from recslot.mover import list_videos, move_new_recordings, unique_destination
from tests.conftest import FakeClock


def make_dirs(tmp_path: Path) -> tuple[Path, Path]:
    watch = tmp_path / "Videos"
    (watch / "Desktop").mkdir(parents=True)
    return watch, tmp_path / "out"


def test_moves_only_new_finished_recordings(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    old = watch / "Desktop" / "old.mp4"
    old.write_bytes(b"x" * 10)
    before = list_videos(watch)
    new = watch / "Desktop" / "Desktop 2026.12.12 - 01.00.00.01.mp4"
    new.write_bytes(b"x" * 100)
    (watch / "Desktop" / "notes.txt").write_text("not a video")

    result = move_new_recordings(watch, before, out, FakeClock())

    assert result.moved == [(new, out / new.name)]
    assert (out / new.name).read_bytes() == b"x" * 100
    assert not new.exists()
    assert old.exists()
    assert result.pending == []


def test_waits_until_the_file_stops_growing(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    video = watch / "Desktop" / "rec.mp4"
    video.write_bytes(b"x")
    clock = FakeClock()
    start = clock.now()
    # The recorder keeps writing for 5 more seconds.
    for second in range(1, 6):
        clock.at(start + timedelta(seconds=second), lambda: _append(video))

    result = move_new_recordings(watch, set(), out, clock)

    assert result.moved == [(video, out / "rec.mp4")]
    assert (out / "rec.mp4").stat().st_size == 6
    assert clock.now() - start >= timedelta(seconds=7)  # 5 s of growth + 2 s settle


def test_file_still_growing_at_timeout_is_reported(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    video = watch / "Desktop" / "rec.mp4"
    video.write_bytes(b"x")
    clock = FakeClock()
    original_sleep = clock.sleep

    def growing_sleep(seconds: float) -> None:
        original_sleep(seconds)
        _append(video)

    clock.sleep = growing_sleep  # type: ignore[method-assign]
    result = move_new_recordings(watch, set(), out, clock, timeout=timedelta(seconds=10))

    assert result.moved == []
    assert result.pending == [video]
    assert video.exists()


def test_locked_file_is_moved_after_release(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    video = watch / "Desktop" / "rec.mp4"
    video.write_bytes(b"x" * 10)
    handle = video.open("rb")  # Python opens files without delete sharing on Windows
    clock = FakeClock()
    clock.at(clock.now() + timedelta(seconds=5), handle.close)
    try:
        result = move_new_recordings(watch, set(), out, clock)
    finally:
        handle.close()
    assert result.moved == [(video, out / "rec.mp4")]


def test_nothing_new(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    result = move_new_recordings(watch, set(), out, FakeClock(), timeout=timedelta(seconds=3))
    assert result.moved == [] and result.pending == []


def test_unique_destination(tmp_path: Path) -> None:
    (tmp_path / "a.mp4").write_bytes(b"")
    (tmp_path / "a (1).mp4").write_bytes(b"")
    assert unique_destination(tmp_path, "a.mp4") == tmp_path / "a (2).mp4"
    assert unique_destination(tmp_path, "b.mp4") == tmp_path / "b.mp4"


def test_existing_name_in_output_is_not_overwritten(tmp_path: Path) -> None:
    watch, out = make_dirs(tmp_path)
    out.mkdir()
    (out / "rec.mp4").write_bytes(b"keep")
    (watch / "Desktop" / "rec.mp4").write_bytes(b"new")
    result = move_new_recordings(watch, set(), out, FakeClock())
    assert result.moved[0][1] == out / "rec (1).mp4"
    assert (out / "rec.mp4").read_bytes() == b"keep"


def _append(path: Path) -> None:
    with path.open("ab") as file:
        file.write(b"x")


def test_output_inside_the_recording_folder_is_moved_once(tmp_path: Path) -> None:
    # Issue #5: --output inside watch_dir found the moved file again and "moved" it
    # onto itself, so it was also processed twice.
    watch, _ = make_dirs(tmp_path)
    out = watch / "kept"
    out.mkdir()
    (out / "older.mp4").write_bytes(b"old")
    before = list_videos(watch)
    new = watch / "Desktop" / "rec.mp4"
    new.write_bytes(b"x" * 100)

    result = move_new_recordings(watch, before, out, FakeClock())

    assert result.moved == [(new, out / "rec.mp4")]
    assert (out / "rec.mp4").read_bytes() == b"x" * 100
    assert not (out / "rec (1).mp4").exists()
    assert result.pending == []


def test_output_same_as_the_recording_folder_is_moved_once(tmp_path: Path) -> None:
    watch, _ = make_dirs(tmp_path)
    before = list_videos(watch)
    new = watch / "Desktop" / "rec.mp4"
    new.write_bytes(b"x" * 100)

    result = move_new_recordings(watch, before, watch, FakeClock())

    assert result.moved == [(new, watch / "rec.mp4")]


def test_output_is_the_folder_the_recorder_saves_in(tmp_path: Path) -> None:
    # Issue #28: --output Videos\\Desktop, where NVIDIA App saves, was left out of the
    # search, so the new recording was "not found" and nothing was moved or processed.
    watch, _ = make_dirs(tmp_path)
    out = watch / "Desktop"
    (out / "older.mp4").write_bytes(b"old")
    before = list_videos(watch)
    new = out / "rec.mp4"
    new.write_bytes(b"x" * 100)

    result = move_new_recordings(watch, before, out, FakeClock())

    assert result.moved == [(new, new)]
    assert new.read_bytes() == b"x" * 100
    assert sorted(p.name for p in out.iterdir()) == ["older.mp4", "rec.mp4"]
    assert result.pending == []


def test_a_crop_output_written_meanwhile_is_not_a_recording(tmp_path: Path) -> None:
    # Issue #6: an output an earlier run's ffmpeg starts writing is not a new recording.
    watch, out = make_dirs(tmp_path)
    before = list_videos(watch)
    new = watch / "Desktop" / "rec.mp4"
    new.write_bytes(b"x" * 100)
    (watch / "Desktop" / "older_crop_resize.mp4").write_bytes(b"x" * 100)

    result = move_new_recordings(watch, before, out, FakeClock())

    assert result.moved == [(new, out / "rec.mp4")]
    assert (watch / "Desktop" / "older_crop_resize.mp4").exists()
