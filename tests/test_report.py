"""What the Discord /status command reports: the run's state, the recording file, free space and the
processing queue. Every check is faked, and the text is checked in Japanese unless noted.
"""

from datetime import timedelta
from pathlib import Path

import pytest

from recslot.crop import CropJob, CropRect, JobState, JobStatus
from recslot.detect import NVIDIA_RECORDER, Detection
from recslot.i18n import t
from recslot.report import Report, build_report, recording_file_state
from recslot.state import RunState, Status
from tests.conftest import T0

NOW = T0 + timedelta(minutes=30)
GB = 1024**3


def state(status: Status) -> RunState:
    started = None if status is Status.WAITING else T0
    start = T0 + timedelta(hours=1) if status is Status.WAITING else T0
    return RunState(1, status, start, T0 + timedelta(hours=8), started, "alt+f9", "alt+f9", T0)


def report(status: Status | None, **options: object) -> dict[str, str]:
    result = build(status, **options)
    return {"title": result.title, "kind": result.kind, **dict(result.fields)}


def build(status: Status | None, **options: object) -> Report:
    values: dict[str, object] = {
        "recorder": NVIDIA_RECORDER,
        "free_space": lambda path: 500 * GB,
        "file_state": lambda path, recorder: (Detection.RECORDING_LIKELY, 12 * GB),
        "detector": lambda path, recorder: Detection.UNKNOWN,
        **options,
    }
    return build_report(state(status) if status else None, NOW, **values)  # type: ignore[arg-type]


class TestBuildReport:
    def test_recording(self, tmp_path: Path) -> None:
        """Checks: a report while recording, with a file that is growing and 500 GB free.
        Expected: the title "recording" as a start report, with the start, the planned stop, the
            time left, the file state with its size, and the free space.
        """
        shown = report(Status.RECORDING, recording_file=tmp_path / "secret name.mp4")
        assert shown["title"] == "録画中" and shown["kind"] == "start"
        assert shown["録画ソフト"] == "NVIDIA App"
        assert shown["開始"] == "12/11 20:59:00"
        assert shown["停止予定"] == "12/12 04:59:00"
        assert shown["残り時間"] == "7:30:00"
        assert shown["録画ファイル"] == "書き込み中（12.0 GB）"
        assert shown["空き容量"] == "500.0 GB"

    def test_no_file_and_no_folder_is_named(self, tmp_path: Path) -> None:
        """Checks: a report while recording and processing a video, with "secret" in the file names.
        Expected: no file name or folder name appears in the report.
        Notes: Discord messages leave the PC, so they never hold paths.
        """
        job = CropJob(tmp_path / "secret.mp4", tmp_path / "secret_crop.mp4", CropRect(2, 2, 0, 0))
        result = build(
            Status.RECORDING,
            recording_file=tmp_path / "secret name.mp4",
            jobs=[JobStatus(1, job, JobState.RUNNING, 52, 190.0)],
        )
        assert "secret" not in repr(result) and tmp_path.name not in repr(result)

    def test_a_recording_that_stopped_is_a_warning(self, tmp_path: Path) -> None:
        """Checks: a report while recording when the file no longer grows and no recorder holds it.
        Expected: a warning report saying the recording may have stopped, with its size.
        """
        shown = report(
            Status.RECORDING,
            recording_file=tmp_path / "a.mp4",
            file_state=lambda path, recorder: (Detection.NOT_DETECTED, 3 * GB),
        )
        assert shown["kind"] == "warn"
        assert "止まった可能性" in shown["録画ファイル"] and "3.0 GB" in shown["録画ファイル"]

    def test_without_a_known_file_the_folder_is_watched(self, tmp_path: Path) -> None:
        """Checks: a report while recording when the recording file is not known yet.
        Expected: the recording folder is checked instead, and the report says the file is being
            written.
        """
        seen: list[Path] = []

        def detector(path: Path, recorder: object) -> Detection:
            seen.append(path)
            return Detection.RECORDING_LIKELY

        shown = report(Status.RECORDING, watch_dir=tmp_path, detector=detector)
        assert seen == [tmp_path] and shown["録画ファイル"] == "書き込み中"

    def test_waiting(self) -> None:
        """Checks: a report while waiting for the start.
        Expected: the title "waiting for the start" with the time until the start; no file or free
            space fields.
        """
        shown = report(Status.WAITING)
        assert shown["title"] == "録画の開始待ち" and shown["開始まで"] == "0:30:00"
        assert "録画ファイル" not in shown and "空き容量" not in shown

    def test_stopping_has_no_time_left(self) -> None:
        """Checks: a report while the recording is being saved.
        Expected: the title "saving the recording" and no time left.
        """
        shown = report(Status.STOPPING)
        assert shown["title"] == "録画を保存中" and "残り時間" not in shown

    def test_idle_shows_the_last_result_and_the_processing(self, tmp_path: Path) -> None:
        """Checks: a report with no reservation, a last result and three processing jobs (done,
            running, waiting).
        Expected: the title "no reservation", the last result, and the counts of running and waiting
            jobs with the running job's progress.
        """
        job = CropJob(tmp_path / "a.mp4", tmp_path / "b.mp4", CropRect(2, 2, 0, 0))
        jobs = [
            JobStatus(1, job, JobState.DONE),
            JobStatus(2, job, JobState.RUNNING, 52, 190.0),
            JobStatus(3, job, JobState.WAITING),
        ]
        shown = report(None, jobs=jobs, last_result="01:35:30 途中で止まりました")
        assert shown["title"] == "予約はありません"
        assert shown["前回の結果"] == "01:35:30 途中で止まりました"
        assert shown["動画処理"].startswith("処理中 1、待機 1")
        assert t("gui.queue.progress", percent=52, left="3:10") in shown["動画処理"]

    def test_finished_videos_are_not_processing(self, tmp_path: Path) -> None:
        """Checks: a report whose only job is done.
        Expected: no processing field.
        """
        job = CropJob(tmp_path / "a.mp4", tmp_path / "b.mp4", CropRect(2, 2, 0, 0))
        assert "動画処理" not in report(None, jobs=[JobStatus(1, job, JobState.DONE)])

    def test_a_missing_drive_leaves_the_rest(self, tmp_path: Path) -> None:
        """Checks: a report when reading the free space fails.
        Expected: the rest of the report, without the free space field.
        """

        def away(path: Path) -> int:
            raise OSError("gone")

        shown = report(Status.RECORDING, recording_file=tmp_path / "a.mp4", free_space=away)
        assert shown["title"] == "録画中" and "空き容量" not in shown

    def test_with_ffmpeg(self) -> None:
        """Checks: a report on a reservation that records a window with ffmpeg.
        Expected: the recorder, that it is a window, and the sound.
        """
        waiting = state(Status.WAITING).with_changes(hotkey="", source="window")
        result = build_report(waiting, T0, recorder=NVIDIA_RECORDER)
        assert dict(result.fields)["録画ソフト"] == "ffmpeg（ウインドウ、アプリの音）"

    @pytest.mark.lang("en")
    def test_english(self, tmp_path: Path) -> None:
        """Checks: a report while recording, in English.
        Expected: title "Recording" and "being written (12.0 GB)".
        """
        shown = report(Status.RECORDING, recording_file=tmp_path / "a.mp4")
        assert (
            shown["title"] == "Recording" and shown["Recording file"] == "being written (12.0 GB)"
        )


class TestRecordingFileState:
    def check(
        self, path: Path, grow: bool, holders: list[str] | None
    ) -> tuple[Detection, int | None]:
        def sleep(seconds: float) -> None:
            if grow:
                path.write_bytes(path.read_bytes() + b"x")

        return recording_file_state(
            path, NVIDIA_RECORDER, sleep=sleep, holders=lambda path: holders
        )

    @pytest.mark.parametrize(
        ("grow", "holders", "expected"),
        [
            (True, [], Detection.RECORDING_LIKELY),
            (False, ["NVContainer.exe"], Detection.RECORDING_LIKELY),
            (False, [], Detection.NOT_DETECTED),
            (False, ["vlc.exe"], Detection.NOT_DETECTED),
            (False, None, Detection.UNKNOWN),
        ],
    )
    def test_growing_or_open(
        self, tmp_path: Path, grow: bool, holders: list[str] | None, expected: Detection
    ) -> None:
        """Checks: a file that grows, one held open by NVIDIA App's process, one that neither grows
            nor is held, one held by another program, and one whose holders cannot be read.
        Expected: recording likely for the first two, not detected for the next two, unknown for the
            last; with the file size each time.
        """
        path = tmp_path / "a.mp4"
        path.write_bytes(b"xx")
        assert self.check(path, grow, holders) == (expected, 3 if grow else 2)

    def test_a_file_that_is_gone(self, tmp_path: Path) -> None:
        """Checks: a recording file that does not exist.
        Expected: unknown, with no size.
        """
        assert self.check(tmp_path / "a.mp4", False, []) == (Detection.UNKNOWN, None)
