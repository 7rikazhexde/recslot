"""Processing recordings after recslot run, and videos chosen in the GUI: the runner hands the new
recording to a queue, the CLI options, the GUI form, the crop settings, and "process videos". The
queue is faked so that no ffmpeg runs.
"""

import io
from datetime import timedelta
from pathlib import Path

import pytest

from recslot.cli import build_parser, build_runner, cmd_run, resolve_crop_plan
from recslot.config import ConfigError, parse_config
from recslot.crop import (
    CropJob,
    Cropper,
    CropPlan,
    CropQueue,
    CropRect,
    CropResult,
    DetectedCrop,
)
from recslot.gui.session import (
    FormError,
    FormValues,
    RunSession,
    checked_crop_preset,
    checked_resize_width,
    plan_video_jobs,
)
from recslot.hotkey import Hotkey
from recslot.notify import Notification
from recslot.runner import Outcome
from recslot.schedule import Schedule
from recslot.settings import SettingsForm, apply_form, form_from_raw
from recslot.state import StateStore
from tests.conftest import T0, FakeClock, Harness

PLAN = CropPlan("ip", CropRect(912, 509, 44, 314), 640)
CONFIG = {"crop": {"presets": {"ip": "912:509:44:314"}}, "resize": {"width": 640}}


def schedule() -> Schedule:
    return Schedule(start_at=T0 + timedelta(minutes=1), duration=timedelta(minutes=30))


class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[Notification] = []
        self.closed = 0

    def send(self, notification: Notification) -> None:
        self.sent.append(notification)

    def close(self, timeout: float) -> None:
        self.closed += 1


class FakeQueue:
    """Runs each job at once with a fixed outcome instead of calling ffmpeg."""

    def __init__(
        self, ok: bool = True, detected: DetectedCrop | None = None, cancelled: bool = False
    ) -> None:
        self.ok = ok
        self.detected = detected
        self.cancelled = cancelled
        self.jobs: list[CropJob] = []

    @property
    def pending(self) -> int:
        return 0

    def with_free_output(self, job: CropJob) -> CropJob:
        return job

    def submit(self, job: CropJob, log, on_result) -> None:  # type: ignore[no-untyped-def]
        self.jobs.append(job)
        if self.ok:
            # Like Cropper.run, which creates the output folder (e.g. resized/) first.
            job.output.parent.mkdir(parents=True, exist_ok=True)
            job.output.write_bytes(b"cropped")
        error = "cancelled" if self.cancelled else "" if self.ok else "ffmpeg failed"
        on_result(CropResult(job, self.ok, 4.6, error, self.detected, self.cancelled))


def record_on_start(harness: Harness, recording: Path) -> None:
    original_send = harness.sender.send

    def recorder(hotkey: Hotkey) -> None:
        original_send(hotkey)
        if len(harness.sender.sent) == 1:
            recording.write_bytes(b"video")

    harness.sender.send = recorder  # type: ignore[method-assign]


@pytest.fixture
def watch(tmp_path: Path) -> Path:
    folder = tmp_path / "Videos" / "Desktop"
    folder.mkdir(parents=True)
    (folder / "older.mp4").write_bytes(b"old")
    return folder.parent


# ------------------------------------------------------------------ runner


class TestRunnerCrop:
    def test_crops_the_new_recording_in_place(self, harness: Harness, watch: Path) -> None:
        """Checks: a reservation with a crop preset and a width, and a recording made at the start
            key.
        Expected: one job for the recording, written next to it as rec_crop_resize.mp4 with the
            original kept; log lines for the plan and the job; start, complete (with one video in
            progress) and done notices; no rectangle in the done notice for a preset.
        """
        recording = watch / "Desktop" / "rec.mp4"
        record_on_start(harness, recording)
        queue, notifier = FakeQueue(), RecordingNotifier()
        runner = harness.runner(
            schedule(), watch_dir=watch, crop=PLAN, crop_queue=queue, notifier=notifier
        )
        assert runner.run() is Outcome.COMPLETED

        assert [job.source for job in queue.jobs] == [recording]
        # Both crop and resize: the name says so.
        assert queue.jobs[0].output == watch / "Desktop" / "rec_crop_resize.mp4"
        assert queue.jobs[0].resize_width == 640
        assert recording.exists()  # the original is kept
        assert "CROP finished recordings will be processed: crop preset ip" in harness.log
        assert "CROP queued rec.mp4 -> rec_crop_resize.mp4" in harness.log
        titles = [n.title for n in notifier.sent]
        assert titles == [
            "録画を開始しました",
            "録画が完了しました",
            "クロップとリサイズが完了しました",
        ]
        complete = dict(notifier.sent[1].fields)
        assert complete["クロップとリサイズ"] == "1 本を処理中"
        done = dict(notifier.sent[2].fields)
        assert done["出力"].startswith("rec_crop_resize.mp4") and done["処理時間"] == "4.6 秒"
        assert "範囲" not in done  # a preset: the rectangle is known already

    def test_auto_crop_names_the_detected_rectangle(self, harness: Harness, watch: Path) -> None:
        """Checks: automatic crop after a recording.
        Expected: the done notice names the auto preset, then the rectangle found and the method.
        """
        record_on_start(harness, watch / "Desktop" / "rec.mp4")
        detected = DetectedCrop(CropRect(917, 516, 42, 311), "interval")
        queue, notifier = FakeQueue(detected=detected), RecordingNotifier()
        plan = CropPlan("auto", None, 640, auto=True)
        harness.runner(
            schedule(), watch_dir=watch, crop=plan, crop_queue=queue, notifier=notifier
        ).run()
        done = dict(notifier.sent[-1].fields)
        assert done["プリセット"] == "自動解析"
        assert done["範囲"] == "crop=917:516:42:311 (interval)"
        assert list(done).index("範囲") == list(done).index("プリセット") + 1

    def test_crops_the_moved_recording(self, harness: Harness, watch: Path, tmp_path: Path) -> None:
        """Checks: a crop with an output folder.
        Expected: the job works on the moved recording and writes into the output folder.
        """
        recording = watch / "Desktop" / "rec.mp4"
        record_on_start(harness, recording)
        queue = FakeQueue()
        output = tmp_path / "out"
        harness.runner(
            schedule(), watch_dir=watch, output_dir=output, crop=PLAN, crop_queue=queue
        ).run()
        assert [job.source for job in queue.jobs] == [output / "rec.mp4"]
        assert queue.jobs[0].output == output / "rec_crop_resize.mp4"

    def test_output_inside_the_recording_folder_is_processed_once(
        self, harness: Harness, watch: Path
    ) -> None:
        """Checks: an output folder inside the recording folder.
        Expected: one job and one move.
        Notes: issue 5: the moved file was found again, moved onto itself and queued twice.
        """
        # Issue #5: the moved file was found again, moved onto itself and queued twice.
        recording = watch / "Desktop" / "rec.mp4"
        record_on_start(harness, recording)
        queue = FakeQueue()
        output = watch / "kept"
        harness.runner(
            schedule(), watch_dir=watch, output_dir=output, crop=PLAN, crop_queue=queue
        ).run()
        assert [job.source for job in queue.jobs] == [output / "rec.mp4"]
        assert harness.log.count("MOVE ") == 1

    def test_crop_only_keeps_the_crop_name(self, harness: Harness, watch: Path) -> None:
        """Checks: a crop with no width.
        Expected: the output is rec_crop.mp4.
        """
        record_on_start(harness, watch / "Desktop" / "rec.mp4")
        queue = FakeQueue()
        plan = CropPlan("ip", PLAN.rect)
        harness.runner(schedule(), watch_dir=watch, crop=plan, crop_queue=queue).run()
        assert queue.jobs[0].output == watch / "Desktop" / "rec_crop.mp4"

    def test_failed_crop_is_a_warning(self, harness: Harness, watch: Path) -> None:
        """Checks: a job that fails.
        Expected: a "failed for" log line and a warning notice that the crop and resize could not be
            done.
        """
        record_on_start(harness, watch / "Desktop" / "rec.mp4")
        notifier = RecordingNotifier()
        harness.runner(
            schedule(),
            watch_dir=watch,
            crop=PLAN,
            crop_queue=FakeQueue(ok=False),
            notifier=notifier,
        ).run()
        assert "failed for" in harness.log
        assert notifier.sent[-1].kind == "warn"
        assert notifier.sent[-1].title == "クロップとリサイズできませんでした"

    def test_cancelled_crop_is_not_a_warning(self, harness: Harness, watch: Path) -> None:
        """Checks: a job that is cancelled.
        Expected: a cancel line, no failure line, and only the start and complete notices.
        """
        record_on_start(harness, watch / "Desktop" / "rec.mp4")
        notifier = RecordingNotifier()
        harness.runner(
            schedule(),
            watch_dir=watch,
            crop=PLAN,
            crop_queue=FakeQueue(ok=False, cancelled=True),
            notifier=notifier,
        ).run()
        assert "CROP cancelled: " in harness.log and "failed for" not in harness.log
        assert [n.kind for n in notifier.sent] == ["start", "complete"]

    def test_no_new_recording(self, harness: Harness, watch: Path) -> None:
        """Checks: a reservation in which no recording appears.
        Expected: no job, and the log says nothing was processed.
        """
        queue = FakeQueue()
        harness.runner(schedule(), watch_dir=watch, crop=PLAN, crop_queue=queue).run()
        assert queue.jobs == []
        assert "no new recording found" in harness.log and "nothing processed" in harness.log

    def test_resize_only(self, harness: Harness, watch: Path) -> None:
        """Checks: a width with no crop.
        Expected: a resize job into resized/rec_resize.mp4, and a resize notice with no preset.
        """
        recording = watch / "Desktop" / "rec.mp4"
        record_on_start(harness, recording)
        queue, notifier = FakeQueue(), RecordingNotifier()
        plan = CropPlan(width=640)
        harness.runner(
            schedule(), watch_dir=watch, crop=plan, crop_queue=queue, notifier=notifier
        ).run()
        job = queue.jobs[0]
        assert job.rect is None and job.resize_width == 640
        assert job.output == watch / "Desktop" / "resized" / "rec_resize.mp4"
        assert notifier.sent[-1].title == "リサイズが完了しました"
        assert "プリセット" not in dict(notifier.sent[-1].fields)

    def test_dry_run_crops_nothing(self, harness: Harness, watch: Path) -> None:
        """Checks: a dry run with a crop.
        Expected: no job, and a line about what would be processed.
        """
        queue = FakeQueue()
        harness.runner(schedule(), watch_dir=watch, crop=PLAN, crop_queue=queue, dry_run=True).run()
        assert queue.jobs == []
        assert "dry-run: new recordings would be processed" in harness.log

    def test_skipped_crop_is_logged_and_recording_runs(self, harness: Harness) -> None:
        """Checks: a crop that was skipped before the run (no presets).
        Expected: the reason is logged, and the recording runs with both keys.
        """
        outcome = harness.runner(schedule(), crop_skipped="no presets; recording only").run()
        assert outcome is Outcome.COMPLETED
        assert "CROP no presets; recording only" in harness.log
        assert harness.sent_keys() == ["alt+f9", "alt+f9"]


# ------------------------------------------------------------------- queue


class TestCropQueue:
    def test_runs_jobs_in_order_and_reports(self, tmp_path: Path) -> None:
        """Checks: two jobs in the real queue with a fake ffmpeg.
        Expected: they run in order, both succeed, and a processing line is logged.
        """
        order: list[str] = []

        def factory(log):  # type: ignore[no-untyped-def]
            def run(command):  # type: ignore[no-untyped-def]
                order.append(command[-1])
                return 0

            return Cropper(ffmpeg="ffmpeg", prober=lambda p: None, runner=run, echo=log)

        queue = CropQueue(factory)
        results: list[CropResult] = []
        lines: list[str] = []
        for name in ("a", "b"):
            job = CropJob(tmp_path / f"{name}.mp4", tmp_path / f"{name}_crop.mp4", PLAN.rect)
            queue.submit(job, lines.append, results.append)
        assert queue.wait(timeout=60)
        assert queue.pending == 0
        assert order == [str(tmp_path / "a_crop.mp4"), str(tmp_path / "b_crop.mp4")]
        assert [r.ok for r in results] == [True, True]
        assert "processing a.mp4 -> a_crop.mp4 (crop=912:509:44:314)" in lines

    def test_an_error_becomes_a_failed_result(self, tmp_path: Path) -> None:
        """Checks: a job whose ffmpeg cannot start.
        Expected: a failed result with the error, not an exception.
        """

        def boom(command):  # type: ignore[no-untyped-def]
            raise OSError("ffmpeg could not start")

        def factory(log):  # type: ignore[no-untyped-def]
            return Cropper(ffmpeg="ffmpeg", prober=lambda p: None, runner=boom, echo=log)

        queue = CropQueue(factory)
        results: list[CropResult] = []
        job = CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", PLAN.rect)
        queue.submit(job, lambda line: None, results.append)
        assert queue.wait(timeout=60)
        assert not results[0].ok and "ffmpeg could not start" in results[0].error

    def test_auto_job_reports_the_detected_rectangle(self, tmp_path: Path) -> None:
        """Checks: an auto job in the real queue.
        Expected: the result holds the rectangle found, and its fields show it with the method.
        """
        detected = DetectedCrop(CropRect(917, 516, 42, 311), "frames")

        def factory(log):  # type: ignore[no-untyped-def]
            return Cropper(
                ffmpeg="ffmpeg",
                prober=lambda p: None,
                runner=lambda command: 0,
                echo=log,
                detector=lambda source, echo: detected,
            )

        queue = CropQueue(factory)
        results: list[CropResult] = []
        job = CropJob(tmp_path / "a.mp4", tmp_path / "a_crop.mp4", None, detect=True)
        queue.submit(job, lambda line: None, results.append)
        assert queue.wait(timeout=60)
        assert results[0].ok and results[0].detected == detected
        assert results[0].detected_fields() == (("範囲", "crop=917:516:42:311 (frames)"),)

    def test_plan_output_does_not_overwrite(self, tmp_path: Path) -> None:
        """Checks: the output name when rec_crop_resize.mp4 exists.
        Expected: rec_crop_resize_2.mp4.
        """
        source = tmp_path / "rec.mp4"
        (tmp_path / "rec_crop_resize.mp4").write_bytes(b"x")
        assert PLAN.job_for(source).output == tmp_path / "rec_crop_resize_2.mp4"


# --------------------------------------------------------------------- CLI


@pytest.mark.lang("en")  # checks the English CLI messages
class TestCliCrop:
    def test_preset_becomes_a_plan(self) -> None:
        """Checks: --crop with a preset and a width, and without a width.
        Expected: the plan with that width; without one, no width, as [resize] width is only the
            GUI's starting value.
        """
        plan, skipped = resolve_crop_plan("ip", parse_config(CONFIG), 640)
        assert plan == PLAN and skipped == ""
        # The width in [crop] is only the GUI's starting value, not a default for run.
        plan, _ = resolve_crop_plan("ip", parse_config(CONFIG))
        assert plan is not None and plan.width is None

    def test_no_presets_means_record_only(self) -> None:
        """Checks: --crop when no presets exist, alone and with a width.
        Expected: no plan and a note that it is not cropping; with a width, a resize plan into
            resized/.
        """
        plan, skipped = resolve_crop_plan("ip", parse_config({}))
        assert plan is None
        assert "no presets are registered" in skipped and "not cropping" in skipped
        # A resize asked for alongside still runs.
        plan, skipped = resolve_crop_plan("ip", parse_config({}), 640)
        assert plan is not None
        assert plan == CropPlan(width=640) and "not cropping" in skipped
        assert plan.action == "Resize"
        assert plan.job_for(Path("a.mp4")).output == Path("resized", "a_resize.mp4")

    def test_unknown_preset_is_an_error(self) -> None:
        """Checks: --crop with an unknown preset.
        Expected: ValueError naming it.
        """
        with pytest.raises(ValueError, match="unknown crop preset 'pd'"):
            resolve_crop_plan("pd", parse_config(CONFIG))

    def test_resize_width_overrides_config(self) -> None:
        """Checks: --resize-width with and without --crop.
        Expected: that width; alone, a resize plan described as "resize to width 480".
        """
        plan, _ = resolve_crop_plan("ip", parse_config(CONFIG), 480)
        assert plan is not None and plan.width == 480
        plan, _ = resolve_crop_plan(None, parse_config(CONFIG), 480)
        assert plan is not None
        assert plan == CropPlan(width=480)
        assert plan.describe() == "resize to width 480"

    def test_resize_width_must_be_sensible(self) -> None:
        """Checks: --resize-width 1.
        Expected: ValueError saying it must be 2 or more.
        """
        with pytest.raises(ValueError, match="--resize-width must be 2 or more"):
            resolve_crop_plan("ip", parse_config(CONFIG), 1)

    def test_no_crop_requested(self) -> None:
        """Checks: no --crop and no width.
        Expected: no plan and no note.
        """
        assert resolve_crop_plan(None, parse_config(CONFIG)) == (None, "")

    def test_crop_needs_the_recording_folder(self, tmp_path: Path) -> None:
        """Checks: --crop when no recording folder is known.
        Expected: ValueError saying --crop and --resize-width need the folder.
        """
        args = build_parser().parse_args(["run", "--now", "--duration", "1m", "--crop", "ip"])
        with pytest.raises(ValueError, match="--crop and --resize-width need the folder"):
            build_runner(
                args,
                parse_config(CONFIG),
                clock=FakeClock(),
                store=StateStore(tmp_path / "state"),
                gallery_reader=lambda: None,
            )

    def test_runner_gets_a_queue_only_when_cropping(self, tmp_path: Path) -> None:
        """Checks: build_runner with and without --crop.
        Expected: a queue only with --crop.
        """

        def make(argv: list[str]):  # type: ignore[no-untyped-def]
            return build_runner(
                build_parser().parse_args(argv),
                parse_config(CONFIG),
                clock=FakeClock(),
                store=StateStore(tmp_path / "state"),
                gallery_reader=lambda: tmp_path,
                environ={},
            )

        base = ["run", "--now", "--duration", "1m", "--dry-run"]
        assert make(base).crop_queue is None
        assert isinstance(make([*base, "--crop", "ip"]).crop_queue, CropQueue)

    def test_cmd_run_waits_for_crops(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks: run with a job still in the queue at the end.
        Expected: it waits for the queue, exits with 0 and says it is processing in the background.
        """
        waited: list[bool] = []

        class Pending(CropQueue):
            @property
            def pending(self) -> int:
                return 0 if waited else 1

            def wait(self, timeout=None, poll=0.2):  # type: ignore[no-untyped-def]
                waited.append(True)
                return True

        monkeypatch.setattr("recslot.cli.CropQueue", Pending)
        out = io.StringIO()
        args = build_parser().parse_args(
            ["run", "--now", "--duration", "1s", "--crop", "ip", "--dry-run"]
        )
        code = cmd_run(
            args,
            parse_config(CONFIG),
            clock=FakeClock(),
            store=StateStore(tmp_path / "state"),
            stdout=out,
            gallery_reader=lambda: tmp_path,
        )
        assert code == 0 and waited == [True]
        assert "Processing 1 recording(s) in the background" in out.getvalue()


# ---------------------------------------------------------------- GUI form


def test_form_adds_crop_flag() -> None:
    """Checks: the GUI form with a preset, without, with a width, and with a width alone.
    Expected: --crop and --resize-width are set only when given, each on its own.
    """
    args = FormValues(duration="1m", crop_preset="ip").to_args()
    assert args.crop == "ip"
    assert FormValues(duration="1m").to_args().crop is None
    args = FormValues(duration="1m", crop_preset="ip", resize_width="640").to_args()
    assert args.resize_width == 640
    # Each works on its own.
    args = FormValues(duration="1m", resize_width="640").to_args()
    assert args.crop is None and args.resize_width == 640


# ---------------------------------------------------------------- settings


class TestSettingsCrop:
    def test_form_round_trip(self) -> None:
        """Checks: the settings form for a config with a preset and a width.
        Expected: the width and the preset are shown, and writing them back gives the same config.
        """
        form = form_from_raw(CONFIG)
        assert form.resize_width == "640"
        assert form.crop_presets == [("ip", "912:509:44:314")]
        assert apply_form(CONFIG, form) == CONFIG

    def test_add_rename_and_remove(self) -> None:
        """Checks: preset rows with spaces, an empty row, and a new one.
        Expected: the presets trimmed, the empty row dropped, and a config that loads.
        """
        form = SettingsForm(
            resize_width="",
            crop_presets=[("sample", " 912:509:44:314 "), ("", ""), ("pd", "1255:708:2:670")],
        )
        data = apply_form(CONFIG, form)
        assert data["crop"] == {"presets": {"sample": "912:509:44:314", "pd": "1255:708:2:670"}}
        parse_config(data)  # what the screen writes must load

    def test_clearing_everything_removes_the_table(self) -> None:
        """Checks: an empty form.
        Expected: no [crop] and no [resize].
        """
        data = apply_form(CONFIG, SettingsForm())
        assert "crop" not in data and "resize" not in data

    def test_old_crop_width_moves_to_resize(self) -> None:
        """Checks: an old config with the width under [crop].
        Expected: the width is shown, and written back under [resize].
        """
        old = {"crop": {"width": 480, "presets": {"ip": "912:509:44:314"}}}
        form = form_from_raw(old)
        assert form.resize_width == "480"
        assert apply_form(old, form) == {
            "crop": {"presets": {"ip": "912:509:44:314"}},
            "resize": {"width": 480},
        }

    @pytest.mark.parametrize(
        ("width", "presets", "message"),
        [
            ("abc", [], "整数"),
            ("", [("ip", "")], "両方"),
            ("", [("", "1:1:0:0")], "両方"),
            ("", [("ip", "1:1:0:0"), ("ip", "2:2:0:0")], "重複"),
        ],
    )
    def test_errors(self, width: str, presets: list[tuple[str, str]], message: str) -> None:
        """Checks: a width that is not a number, a row with only a name or only a value, and a name
            used twice.
        Expected: ConfigError with the reason (in Japanese).
        """
        with pytest.raises(ConfigError, match=message):
            apply_form({}, SettingsForm(resize_width=width, crop_presets=presets))


# ------------------------------------------------------ "動画処理を開始" (GUI)


class TestProcessVideos:
    def config(self) -> object:
        return parse_config(CONFIG)

    def test_file_crop_and_resize(self, tmp_path: Path) -> None:
        """Checks: one file with a preset and a width.
        Expected: one job with the rectangle and the width, into a_crop_resize.mp4.
        """
        video = tmp_path / "a.mp4"
        video.write_bytes(b"v")
        [job] = plan_video_jobs(str(video), "ip", "640", self.config())  # type: ignore[arg-type]
        assert job.rect == PLAN.rect and job.resize_width == 640
        assert job.output == tmp_path / "a_crop_resize.mp4"

    def test_folder_resize_only(self, tmp_path: Path) -> None:
        """Checks: a folder with an mp4 and a mov, resize only.
        Expected: one job each into resized/, with no rectangle.
        """
        for name in ("a.mp4", "b.mov"):
            (tmp_path / name).write_bytes(b"v")
        jobs = plan_video_jobs(str(tmp_path), "", "480", self.config())  # type: ignore[arg-type]
        assert [job.output for job in jobs] == [
            tmp_path / "resized" / "a_resize.mp4",
            tmp_path / "resized" / "b_resize.mov",
        ]
        assert all(job.rect is None for job in jobs)

    @pytest.mark.parametrize(
        ("target", "preset", "width", "message"),
        [
            ("", "ip", "", "選んでください"),
            ("a.mp4", "", "", "crop処理か resize処理を選んでください"),
            ("a.mp4", "", "x", "整数"),
            ("missing.mp4", "ip", "", "入力が見つかりません"),
        ],
    )
    def test_bad_input(
        self, tmp_path: Path, target: str, preset: str, width: str, message: str
    ) -> None:
        """Checks: no target, no preset and no width, a width that is not a number, and a missing
            file.
        Expected: FormError with the reason (in Japanese).
        """
        path = str(tmp_path / target) if target else ""
        with pytest.raises(FormError, match=message):
            plan_video_jobs(path, preset, width, self.config())  # type: ignore[arg-type]

    def test_checked_boxes(self) -> None:
        """Checks: the crop and resize check boxes with and without values.
        Expected: unchecked gives empty; checked gives the value, an error when the preset is empty,
            and [resize] width when the width field is empty.
        """
        config = parse_config(CONFIG)
        assert checked_crop_preset(False, "") == ""
        assert checked_crop_preset(True, " ip ") == "ip"
        with pytest.raises(FormError, match="プリセットを選んでください"):
            checked_crop_preset(True, "")
        assert checked_resize_width(False, "480", config) == ""
        assert checked_resize_width(True, "480", config) == "480"
        # An empty field uses [resize] width instead of silently not resizing.
        assert checked_resize_width(True, "", config) == "640"
        with pytest.raises(FormError, match="幅（px）を入力してください"):
            checked_resize_width(True, " ", parse_config({}))

    def test_auto_crop_needs_no_presets(self, tmp_path: Path) -> None:
        """Checks: automatic crop with no presets.
        Expected: an auto job into a_crop.mp4.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        [job] = plan_video_jobs(str(tmp_path / "a.mp4"), "auto", "", parse_config({}))
        assert job.detect and job.rect is None
        assert job.output == tmp_path / "a_crop.mp4"

    def test_crop_without_presets_is_an_error(self, tmp_path: Path) -> None:
        """Checks: a preset name when none is registered.
        Expected: FormError saying no presets are registered.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        with pytest.raises(FormError, match="プリセットが登録されていません"):
            plan_video_jobs(str(tmp_path / "a.mp4"), "ip", "", parse_config({}))

    def session(self, tmp_path: Path, lines: list[str], queue: FakeQueue) -> RunSession:
        return RunSession(
            parse_config(CONFIG),
            on_line=lines.append,
            on_finish=lambda outcome, error: None,
            prompter=None,  # type: ignore[arg-type]
            store=StateStore(tmp_path / "state"),
            crop_queue=queue,  # type: ignore[arg-type]
        )

    def test_session_queues_and_reports(self, tmp_path: Path) -> None:
        """Checks: process_videos on one file, resize only.
        Expected: one job into resized/, and queued and done lines.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        lines: list[str] = []
        queue = FakeQueue()
        session = self.session(tmp_path, lines, queue)
        assert session.process_videos(str(tmp_path / "a.mp4"), "", "640") == 1
        assert queue.jobs[0].output == tmp_path / "resized" / "a_resize.mp4"
        assert any(line.startswith("VIDEO queued a.mp4") for line in lines)
        assert any(line.startswith("VIDEO done:") for line in lines)

    def test_session_auto_crop_names_the_rectangle(self, tmp_path: Path) -> None:
        """Checks: process_videos with automatic crop.
        Expected: the done notice names the auto preset and the rectangle found.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        notifier = RecordingNotifier()
        detected = DetectedCrop(CropRect(917, 516, 42, 311), "interval")
        session = self.session(tmp_path, [], FakeQueue(detected=detected))
        session.process_videos(str(tmp_path / "a.mp4"), "auto", "", notifier)
        done = dict(notifier.sent[-1].fields)
        assert done["プリセット"] == "自動解析"
        assert done["範囲"] == "crop=917:516:42:311 (interval)"

    def test_session_notifies_start_and_each_video(self, tmp_path: Path) -> None:
        """Checks: process_videos on a folder of two videos.
        Expected: one start notice with the count and the preset, one done notice per video with its
            name; the notifier is closed once.
        """
        for name in ("a.mp4", "b.mp4"):
            (tmp_path / name).write_bytes(b"v")
        notifier = RecordingNotifier()
        session = self.session(tmp_path, [], FakeQueue())
        assert session.process_videos(str(tmp_path), "ip", "640", notifier) == 2
        start, first, second = notifier.sent
        assert (start.kind, start.title) == ("start", "クロップとリサイズを開始しました")
        assert ("本数", "2 本") in start.fields and ("プリセット", "ip") in start.fields
        assert (first.kind, first.title) == ("complete", "クロップとリサイズが完了しました")
        assert ("元のファイル", "a.mp4") in first.fields
        assert ("プリセット", "ip") in first.fields
        assert ("元のファイル", "b.mp4") in second.fields
        # Closed once, after the last video.
        assert notifier.closed == 1

    def test_session_notifies_a_failure(self, tmp_path: Path) -> None:
        """Checks: process_videos when the job fails.
        Expected: a resize start notice without a preset, and a warning with the file and the error;
            a failed line; closed once.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        notifier = RecordingNotifier()
        lines: list[str] = []
        session = self.session(tmp_path, lines, FakeQueue(ok=False))
        session.process_videos(str(tmp_path / "a.mp4"), "", "640", notifier)
        start, failed = notifier.sent
        assert start.title == "リサイズを開始しました"
        assert all(name != "プリセット" for name, _ in start.fields)
        assert (failed.kind, failed.title) == ("warn", "リサイズできませんでした")
        assert failed.description == "a.mp4: ffmpeg failed"
        assert any(line.startswith("VIDEO failed:") for line in lines)
        assert notifier.closed == 1

    def test_session_logs_a_cancelled_video_without_a_warning(self, tmp_path: Path) -> None:
        """Checks: process_videos when the job is cancelled.
        Expected: only the start notice, and a cancelled line.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")
        notifier = RecordingNotifier()
        lines: list[str] = []
        session = self.session(tmp_path, lines, FakeQueue(ok=False, cancelled=True))
        session.process_videos(str(tmp_path / "a.mp4"), "", "640", notifier)
        assert [n.kind for n in notifier.sent] == ["start"]
        assert any(line.startswith("VIDEO cancelled: ") for line in lines)
        assert notifier.closed == 1

    def test_session_survives_a_broken_notifier(self, tmp_path: Path) -> None:
        """Checks: process_videos with a notifier that raises.
        Expected: the job still runs, and the log says the notice was not sent.
        """
        (tmp_path / "a.mp4").write_bytes(b"v")

        class Broken(RecordingNotifier):
            def send(self, notification: Notification) -> None:
                raise RuntimeError("boom")

        lines: list[str] = []
        queue = FakeQueue()
        session = self.session(tmp_path, lines, queue)
        session.process_videos(str(tmp_path / "a.mp4"), "", "640", Broken())
        assert len(queue.jobs) == 1
        assert any("notification not sent: RuntimeError: boom" in line for line in lines)
