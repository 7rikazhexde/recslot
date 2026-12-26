"""The ``run`` workflow: wait, check, send the start hotkey, record, send the stop hotkey."""

import contextlib
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Protocol

from recslot import space
from recslot.captureerror import CaptureError
from recslot.clock import Clock
from recslot.crop import CropPlan, CropQueue, CropResult, preset_label
from recslot.detect import Detection
from recslot.home import hide_home
from recslot.hotkey import Hotkey
from recslot.i18n import t
from recslot.log import EventLogger
from recslot.mover import find_new_recordings, list_videos, move_new_recordings
from recslot.notify import Notification, Notifier
from recslot.prompt import Answer, Prompter
from recslot.schedule import Schedule, format_timedelta
from recslot.sender import HotkeyBlockedError, KeySender
from recslot.state import ProcessChecker, RunState, StateStore, Status
from recslot.watch import RecordingWatch, Watched

Detector = Callable[[Path | None], Detection]
# Makes the watch from the recording folder and the videos already in it.
Watcher = Callable[[Path, set[Path]], RecordingWatch]

DEFAULT_POLL_INTERVAL = 1.0
DEFAULT_CONFIRM_TIMEOUT = 60.0
# The pre-start check samples file sizes 3 s apart and scans the folder twice,
# which took about 3.5 s on a folder with ~1200 videos. It begins this much
# before the start key so that the key still goes out on time.
DEFAULT_DETECT_LEAD = 5.0
# After the stop hotkey, wait this long before checking that recording really
# stopped, so that the recorder can finish writing its file.
DEFAULT_POST_STOP_DELAY = 2.0
# While recording, look at the recording's file this often. The first look comes earlier, as a
# recorder that cannot record gives up within seconds.
WATCH_INTERVAL = timedelta(seconds=30)
FIRST_WATCH = timedelta(seconds=10)
# A recording that seems to have stopped is looked at again after this time to be sure.
WATCH_CONFIRM = timedelta(seconds=5)
# The same right before the stop hotkey, where a recording that goes on must not wait long.
STOP_CONFIRM_SECONDS = 2.0
# While recording, compare the free space with what the rest of the recording needs this often.
SPACE_INTERVAL = timedelta(seconds=30)
# How long to wait for notifications still being sent when the run ends.
# Long enough for a notification that is sent again after network errors.
NOTIFY_FLUSH_TIMEOUT = 30.0
# Extra time allowed on top of a measured check duration.
DETECT_LEAD_SLACK = timedelta(seconds=1)

# Before the start, look whether the picture can be recorded. A black one takes about 4 s to
# judge, on top of the time ffmpeg needs to start.
DEFAULT_CHECK_LEAD = 10.0

ALREADY_RECORDING_WARNING = (
    "A recording may already be in progress. "
    "Sending the start hotkey now would STOP that recording."
)


class DirectRecorder(Protocol):
    """A recorder that recslot starts and stops itself, instead of with a hotkey.

    ``prepare``, ``check``, ``start`` and ``stop`` raise CaptureError.
    """

    sound_problem: str | None
    unchecked: str | None  # why ``check`` could not look at the picture
    speaker_problem: str | None  # why they were not muted, or may still be
    black_part: int | None  # percent of the picture that stays black; also set while recording

    @property
    def name(self) -> str: ...  # for the log
    @property
    def chosen(self) -> str: ...  # the program and size it found, for the log; may be empty
    @property
    def source(self) -> str: ...  # "window" or "display"
    @property
    def sound(self) -> bool: ...
    @property
    def writing(self) -> Path | None: ...

    def prepare(self) -> None: ...
    def check(self) -> None: ...
    def start(self, now: datetime) -> None: ...
    def ended(self) -> bool: ...
    def paused(self) -> bool: ...
    def stop(self) -> Path: ...
    def release(self) -> None: ...  # always the last call, also when nothing was recorded


def _found(recorder: DirectRecorder) -> str:
    return f": {recorder.chosen}" if recorder.chosen else ""


class Outcome(Enum):
    COMPLETED = "completed"  # recorded until the scheduled stop time
    STOPPED = "stopped"  # recording stopped early by `recslot stop`
    CANCELLED = (
        "cancelled"  # nothing was sent (stop request, declined confirmation, end time passed)
    )
    INTERRUPTED = "interrupted"  # Ctrl+C
    # The recorder stopped by itself (or by hand) before recslot stopped it. No stop hotkey
    # is sent, as it would start a new recording; what was recorded is moved and processed.
    ENDED_EARLY = "ended_early"
    # A hotkey could not be sent. Nothing is retried: before the recording the
    # reservation is cancelled; during it the recording is left as it is and
    # is neither moved nor processed.
    FAILED = "failed"

    @property
    def exit_code(self) -> int:
        return {
            Outcome.COMPLETED: 0,
            Outcome.STOPPED: 0,
            Outcome.CANCELLED: 3,
            Outcome.INTERRUPTED: 130,
            Outcome.ENDED_EARLY: 4,
            Outcome.FAILED: 1,
        }[self]


@dataclass(frozen=True)
class RunOptions:
    schedule: Schedule
    hotkey: Hotkey
    stop_hotkey: Hotkey
    watch_dir: Path | None = None
    assume_yes: bool = False
    dry_run: bool = False
    lead: int = 10
    # Where watch_dir came from, for the log (e.g. "NVIDIA App gallery location").
    watch_dir_source: str = ""
    output_dir: Path | None = None
    # Masked description of the notification target, for the log.
    notify_target: str = ""
    # Crop each finished recording with this preset (in the background, after the run).
    crop: CropPlan | None = None
    # Why cropping was asked for but will not happen (e.g. no presets registered).
    crop_skipped: str = ""
    # What is recorded, for the log, when recslot records itself.
    capture: str = ""
    show: bool = False  # the finished video is shown in its folder afterwards


class Runner:
    def __init__(
        self,
        options: RunOptions,
        *,
        sender: KeySender,
        clock: Clock,
        store: StateStore,
        logger: EventLogger,
        prompter: Prompter,
        detector: Detector,
        is_alive: ProcessChecker,
        pid: int,
        keep_awake: Callable[[], AbstractContextManager[None]] = contextlib.nullcontext,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        confirm_timeout: float = DEFAULT_CONFIRM_TIMEOUT,
        detect_lead: float = DEFAULT_DETECT_LEAD,
        post_stop_delay: float = DEFAULT_POST_STOP_DELAY,
        notifier: Notifier | None = None,
        notify_flush_timeout: float = NOTIFY_FLUSH_TIMEOUT,
        crop_queue: CropQueue | None = None,
        watcher: Watcher | None = None,
        direct: DirectRecorder | None = None,
        check_lead: float = DEFAULT_CHECK_LEAD,
    ) -> None:
        self.options = options
        self._sender = sender
        self._clock = clock
        self._store = store
        self._log = logger
        self._prompter = prompter
        self._detector = detector
        self._is_alive = is_alive
        self._pid = pid
        self._keep_awake = keep_awake
        self._poll_interval = poll_interval
        self._confirm_timeout = confirm_timeout
        self._detect_lead = timedelta(seconds=detect_lead)
        self._post_stop_delay = post_stop_delay
        self._videos_before: set[Path] = set()
        self._notifier = notifier
        self._notify_flush_timeout = notify_flush_timeout
        self._started_at: datetime | None = None
        self._stopped_at: datetime | None = None
        self._moved: list[Path] = []
        self.crop_queue = crop_queue
        self._crop_sources: list[Path] = []
        self._watcher = watcher
        self._watch: RecordingWatch | None = None
        self._next_watch: datetime | None = None
        self._last_watched: Watched | None = None
        self._missing_reported = False
        self._next_space: datetime | None = None
        self._space_reported = False
        self._ended_early = False
        self._direct = direct
        self._check_lead = timedelta(seconds=check_lead)
        self._pause_reported = False
        self._black_reported = False
        # The file made by the direct recorder (before it is moved).
        self.recorded: Path | None = None

        self._state: RunState | None = None
        self._last_detect_duration: timedelta | None = None
        self._recording = False
        self._stop_sent = False
        self._unknown_reported = False
        # Where --output moved each recording, for the GUI's list.
        self.moved_files: dict[Path, Path] = {}
        # The last video that was saved, moved or processed, for --show.
        self.finished: Path | None = None
        # What went wrong when the outcome is FAILED or ENDED_EARLY, for the GUI to show.
        self.failure: str | None = None

    # ----------------------------------------------------------------- public

    def run(self) -> Outcome:
        """Execute the reservation. Raises AlreadyRunningError if another run is active."""
        schedule = self.options.schedule
        now = self._clock.now()
        self._state = RunState(
            pid=self._pid,
            status=Status.WAITING,
            start_at=max(schedule.start_key_at, now),
            stop_at=schedule.stop_at_for(max(schedule.start_key_at, now)),
            recording_started_at=None,
            hotkey=self.options.hotkey.text if self._direct is None else "",
            stop_hotkey=self.options.stop_hotkey.text if self._direct is None else "",
            updated_at=now,
            source=self._direct.source if self._direct is not None else "",
            sound=self._direct is None or self._direct.sound,
            recorder=self._direct.name if self._direct is not None else "",
        )
        warning = self._store.acquire(self._state, self._is_alive)
        try:
            # Clear only after acquiring: a leftover request may belong to a live run.
            self._store.clear_stop_request()
            if warning:
                self._log.event("WARN", warning)
            with self._keep_awake():
                return self._run_locked()
        except KeyboardInterrupt:
            self._log.clear_status()
            if self._recording and not self._stop_sent:
                self._log.event("INTERRUPT", "Ctrl+C received while recording")
                try:
                    self._send_stop()
                except HotkeyBlockedError as exc:
                    return self._stop_blocked(exc)
                except CaptureError as exc:
                    return self._not_saved(exc)
                self._notify_complete(Outcome.INTERRUPTED)
            else:
                self._log.event("CANCEL", f"Ctrl+C received before recording; {self._nothing_done}")
            return Outcome.INTERRUPTED
        except Exception as exc:
            self._log.clear_status()
            self._log.event("ERROR", f"{type(exc).__name__}: {exc}")
            if self._recording and not self._stop_sent:
                # Leaving the recorder running unattended is worse than a
                # possibly redundant stop attempt.
                try:
                    self._send_stop()
                except HotkeyBlockedError as blocked:
                    self._stop_blocked(blocked)
                except Exception:
                    pass
            self._notify(
                "error",
                t("notify.error.title"),
                ((t("notify.field.error"), f"{type(exc).__name__}: {exc}"),),
            )
            raise
        finally:
            self._log.clear_status()
            if self._notifier is not None:
                self._notifier.close(self._notify_flush_timeout)
            self._store.remove()
            self._store.clear_stop_request()

    # ---------------------------------------------------------------- phases

    def _run_locked(self) -> Outcome:
        opts = self.options
        schedule = opts.schedule
        stop_text = (
            f"stop at {_fmt(schedule.end_at)}"
            if schedule.end_at is not None
            else f"stop after {format_timedelta(schedule.duration or timedelta())} "
            f"(planned {_fmt(schedule.start_at + (schedule.duration or timedelta()))})"
        )
        if schedule.margin:
            stop_text += (
                f", margin {format_timedelta(schedule.margin)} "
                f"(start key at {_fmt(max(schedule.start_key_at, self._clock.now()))}, "
                f"stop key at {_fmt(schedule.planned_stop_at)})"
            )
        self._log.event(
            "SCHEDULED",
            f"start at {_fmt(schedule.start_at)}, {stop_text}, "
            + (
                f"hotkey {opts.hotkey.text}, stop hotkey {opts.stop_hotkey.text}"
                if self._direct is None
                else f"recorder {self._direct.name}"
            )
            + (" [dry-run]" if opts.dry_run else ""),
        )
        if opts.capture:
            self._log.event("CAPTURE", opts.capture)

        if opts.watch_dir is not None:
            source = f" ({opts.watch_dir_source})" if opts.watch_dir_source else ""
            self._log.event("WATCH", f"recording folder {opts.watch_dir}{source}", opts.watch_dir)
        if opts.output_dir is not None:
            self._log.event(
                "OUTPUT",
                f"finished recordings will be moved to {opts.output_dir}",
                opts.output_dir,
            )
        if opts.notify_target:
            self._log.event("NOTIFY", opts.notify_target)
        if opts.crop is not None:
            self._log.event(
                "CROP", f"finished recordings will be processed: {opts.crop.describe()}"
            )
        elif opts.crop_skipped:
            self._log.event("CROP", opts.crop_skipped)
        self._check_space()

        if self._direct is not None:
            try:
                return self._run_direct(self._direct)
            finally:
                self._direct.release()

        self._initial_check()

        detect_at = schedule.start_key_at - self._effective_detect_lead()
        if opts.watch_dir is not None and not self._wait_until(detect_at, self._countdown):
            return self._cancel_waiting()

        if not self._pre_start_check():
            return Outcome.CANCELLED

        if opts.watch_dir is not None:
            # Remember what already exists so that only this recording is handled later.
            # Done before the last wait: listing a large folder takes long enough to
            # make the start key late.
            self._videos_before = list_videos(opts.watch_dir)
            if self._watcher is not None and not opts.dry_run:
                self._watch = self._watcher(opts.watch_dir, self._videos_before)

        if not self._wait_until(schedule.start_key_at, self._countdown):
            return self._cancel_waiting()

        started_at = self._clock.now()
        if schedule.end_at is not None and started_at >= schedule.end_at:
            return self._cancel_end_passed(schedule.end_at)
        try:
            self._send(self.options.hotkey, "START")
        except HotkeyBlockedError as exc:
            return self._start_blocked(exc)
        self._recording = True
        self._started_at = started_at
        stop_at = schedule.stop_at_for(started_at)
        self._update_state(
            status=Status.RECORDING, recording_started_at=started_at, stop_at=stop_at
        )
        self._notify_start(started_at, stop_at)

        self._next_watch = started_at + FIRST_WATCH

        def tick(remaining: float) -> None:
            self._recording_status(stop_at)
            self._watch_recording(remaining)
            self._watch_space(remaining)

        reached = self._wait_until(stop_at, tick, lambda: self._ended_early)
        self._update_state(status=Status.STOPPING)
        if not self._ended_early:
            if not reached:
                self._log.event("STOP_REQUEST", "stop requested while recording")
            try:
                self._send_stop()
            except HotkeyBlockedError as exc:
                return self._stop_blocked(exc)
        self._after_stop()
        if self._ended_early:
            outcome = Outcome.ENDED_EARLY
        else:
            outcome = Outcome.COMPLETED if reached else Outcome.STOPPED
        self._notify_complete(outcome)
        # Queued only now so that the crop report always comes after the complete notice.
        self._queue_crops()
        return outcome

    @property
    def writing(self) -> Path | None:
        """The file recslot itself records into now, or None."""
        return self._direct.writing if self._direct is not None else None

    def _run_direct(self, recorder: DirectRecorder) -> Outcome:
        """Like the rest of ``_run_locked``, for a recorder that needs no hotkey."""
        opts = self.options
        schedule = opts.schedule
        try:
            if not opts.dry_run:
                recorder.prepare()
            if not self._wait_until(schedule.start_key_at - self._check_lead, self._countdown):
                return self._cancel_waiting()
            if not opts.dry_run:
                recorder.check()
                if recorder.unchecked:
                    self._log.event(
                        "WARN",
                        f"the picture was not checked: {recorder.unchecked}; recording anyway",
                    )
                else:
                    self._log.event("CHECK", "the picture can be recorded" + _found(recorder))
                self._report_black_part(recorder)
        except CaptureError as exc:
            return self._not_recorded(exc)
        if opts.watch_dir is not None:
            self._videos_before = list_videos(opts.watch_dir)
        if not self._wait_until(schedule.start_key_at, self._countdown):
            return self._cancel_waiting()
        started_at = self._clock.now()
        if schedule.end_at is not None and started_at >= schedule.end_at:
            return self._cancel_end_passed(schedule.end_at)
        self._log.clear_status()
        if opts.dry_run:
            self._log.event("START", "recording not started (dry-run)")
        else:
            try:
                recorder.start(started_at)
            except CaptureError as exc:
                return self._not_recorded(exc)
            # The first picture is there only now: a duration counts from here.
            started_at = self._clock.now()
            self._log.event("START", f"recording started ({recorder.name})" + _found(recorder))
            if recorder.sound_problem:
                self._warn(
                    f"recording without sound: {recorder.sound_problem}",
                    t("notify.no_sound.title"),
                    recorder.sound_problem,
                )
                self._update_state(sound=False)
            if recorder.speaker_problem:
                self._log.event("WARN", recorder.speaker_problem)
        self._recording = True
        self._started_at = started_at
        stop_at = schedule.stop_at_for(started_at)
        self._update_state(
            status=Status.RECORDING, recording_started_at=started_at, stop_at=stop_at
        )
        self._notify_start(started_at, stop_at)

        def tick(remaining: float) -> None:
            self._recording_status(stop_at)
            if not opts.dry_run:
                self._watch_direct(recorder)
                self._watch_space(remaining)

        reached = self._wait_until(stop_at, tick, lambda: self._ended_early)
        self._update_state(status=Status.STOPPING)
        if not reached and not self._ended_early:
            self._log.event("STOP_REQUEST", "stop requested while recording")
        try:
            self._stop_direct(recorder)
        except CaptureError as exc:
            return self._not_saved(exc)
        self._after_stop()
        if self._ended_early:
            outcome = Outcome.ENDED_EARLY
        else:
            outcome = Outcome.COMPLETED if reached else Outcome.STOPPED
        self._notify_complete(outcome)
        self._queue_crops()
        return outcome

    def _report_black_part(self, recorder: DirectRecorder) -> None:
        """Warn once: a protected video may be missing, but it may as well be a dark scene."""
        if recorder.black_part is None or self._black_reported:
            return
        self._black_reported = True
        self._log.clear_status()
        self._log.event(
            "WARN",
            f"about {recorder.black_part}% of the picture is black in one place: a protected video "
            "is recorded as black, but it can also be a dark scene or background; recording anyway",
        )
        # Also for those who chose no warnings: the recording may be worthless.
        self._notify(
            "warn",
            t("notify.black_part.title"),
            description=t("notify.black_part.body", percent=recorder.black_part),
            also_for=frozenset({"start", "complete"}),
        )

    def _watch_direct(self, recorder: DirectRecorder) -> None:
        self._report_black_part(recorder)
        if recorder.ended():
            self._ended_early = True
            self._stopped_at = self._clock.now()
            self._log.clear_status()
            self._log.event(
                "WARN",
                f"the recording already ended at {_fmt(self._stopped_at)}: "
                f"the window was closed, or {recorder.name} stopped",
            )
            self.failure = t("notify.ended_early.direct", time=_hms(self._stopped_at))
        elif recorder.paused():
            if not self._pause_reported:
                self._pause_reported = True
                self._log.clear_status()
                if recorder.name == "screencapturekit":  # macOS does not tell which it is
                    kind = "hidden"
                    line = (
                        "the window is not on the screen (minimized or on another desktop): "
                        "its picture may stand still until it is shown again"
                    )
                else:
                    kind = "minimized"
                    line = "the window is minimized: its picture stands still until it is restored"
                self._warn(line, t(f"notify.{kind}.title"), t(f"notify.{kind}.body"))
        else:
            self._pause_reported = False

    def _stop_direct(self, recorder: DirectRecorder) -> None:
        self._stop_sent = True  # first: a second Ctrl+C must not stop it twice
        self._log.clear_status()
        self._stopped_at = self._stopped_at or self._clock.now()
        self._recording = False
        if self.options.dry_run:
            self._log.event("STOP", "recording not stopped (dry-run)")
            return
        self._log.event("STOP", "recording stopped; saving")
        before = recorder.speaker_problem
        try:
            self.recorded = recorder.stop()
        finally:
            if recorder.speaker_problem != before:
                self._log.event("WARN", recorder.speaker_problem or "")
        self.finished = self.recorded
        self._log.event("SAVED", f"{self.recorded} ({format_size(self.recorded)})", self.recorded)

    def _not_recorded(self, exc: CaptureError) -> Outcome:
        self._log.clear_status()
        self._log.event("ERROR", f"{exc.reason_en()}; nothing was recorded")
        return self._capture_failed(t("notify.not_recorded.title"), exc, "start")

    def _not_saved(self, exc: CaptureError) -> Outcome:
        self._log.event("ERROR", exc.reason_en())
        return self._capture_failed(t("notify.not_saved.title"), exc, "complete")

    def _capture_failed(self, title: str, exc: CaptureError, also_for: str) -> Outcome:
        reason = hide_home(exc.reason())
        self.failure = t("notify.not_recorded.summary", title=title, reason=reason)
        self._notify("error", title, description=reason, also_for=frozenset({also_for}))
        return Outcome.FAILED

    def _after_stop(self) -> None:
        opts = self.options
        if opts.watch_dir is None:
            return
        if opts.dry_run:
            if opts.output_dir is not None:
                self._log.event(
                    "MOVE", f"dry-run: new recordings would be moved to {opts.output_dir}"
                )
            if opts.crop is not None:
                self._log.event(
                    "CROP", f"dry-run: new recordings would be processed ({opts.crop.describe()})"
                )
            return
        self._clock.sleep(self._post_stop_delay)
        if (
            self._direct is None
            and not self._ended_early
            and self._detector(opts.watch_dir) is Detection.RECORDING_LIKELY
        ):
            # The hotkey only toggles, so a recording that was already running
            # (or a missed key) leaves the recorder in the opposite state.
            self._warn(
                "a recording still seems to be in progress after the stop hotkey; "
                "the recorder may be out of sync. Check it and stop it manually if needed "
                "(recslot stop --force sends the stop hotkey once).",
                t("notify.still_recording.title"),
                t("notify.still_recording.body"),
            )
        if opts.output_dir is not None:
            self._move_recordings(opts.watch_dir, opts.output_dir)
            if opts.crop is not None:
                self._crop_sources = _unique(self._moved)
        elif opts.crop is not None:
            self._crop_sources = _unique(self._find_recordings(opts.watch_dir))
            self.finished = next(reversed(self._crop_sources), self.finished)
        elif opts.show and self._direct is None:
            # Only the recorder knows the name of its file.
            found = find_new_recordings(opts.watch_dir, self._videos_before, self._clock)
            self.finished = next((path for path, _ in reversed(found.moved)), None)

    def _find_recordings(self, watch_dir: Path) -> list[Path]:
        result = find_new_recordings(watch_dir, self._videos_before, self._clock)
        plan = self.options.crop
        action = plan.action if plan is not None else t("crop.action.process")
        for path in result.pending:
            self._warn(
                f"not processed (still being written or locked): {path}",
                t("notify.crop.pending", action=action),
                t("notify.locked", name=path.name),
            )
        if not result.moved and not result.pending:
            self._warn(
                f"no new recording found in {watch_dir}; nothing processed",
                t("notify.crop.none", action=action),
                t("notify.not_started"),
            )
        return [path for path, _ in result.moved]

    def _queue_crops(self) -> None:
        plan = self.options.crop
        if plan is None or self.crop_queue is None:
            return
        for source in self._crop_sources:
            job = self.crop_queue.with_free_output(plan.job_for(source))
            self._log.event("CROP", f"queued {source.name} -> {job.output.name}")
            self.crop_queue.submit(
                job, lambda line: self._log.event("CROP", line), self._report_crop
            )

    def _report_crop(self, result: CropResult) -> None:
        """Called on the crop thread when one job ends (possibly after run() returned)."""
        job = result.job
        plan = self.options.crop
        action = plan.action if plan is not None else t("crop.action.process")
        if result.ok:
            self.finished = job.output
            self._log.event(
                "CROP",
                f"done: {job.output} ({format_size(job.output)}, {result.seconds:.1f} s)",
                job.output,
            )
            self._notify(
                "complete",
                t("notify.crop.done", action=action),
                (
                    (t("notify.field.source"), job.source.name),
                    (t("notify.field.output"), f"{job.output.name} ({format_size(job.output)})"),
                    *(
                        ((t("notify.field.preset"), preset_label(plan.preset)),)
                        if plan is not None and plan.cropping
                        else ()
                    ),
                    *result.detected_fields(),
                    (t("notify.field.time"), t("notify.seconds", seconds=f"{result.seconds:.1f}")),
                ),
            )
        elif result.cancelled:
            # Asked for by the user (cancel, Ctrl+C, or ending ffmpeg): no warning.
            self._log.event("CROP", f"cancelled: {job.source} ({result.error})")
        else:
            self._warn(
                f"{job.describe()} failed for {job.source}: {result.error}",
                t("notify.crop.failed", action=action),
                f"{job.source.name}: {result.error}",
            )

    def close_notifications(self) -> None:
        """Send what is still queued (for notifications sent after run() returned)."""
        if self._notifier is not None:
            self._notifier.close(self._notify_flush_timeout)

    def _move_recordings(self, watch_dir: Path, output_dir: Path) -> None:
        result = move_new_recordings(watch_dir, self._videos_before, output_dir, self._clock)
        for source, destination in result.moved:
            if destination == source:
                self._log.event(
                    "MOVE", f"{source} is already in the output folder; left in place", source
                )
            else:
                self._log.event("MOVE", f"{source} -> {destination}", destination)
            self._moved.append(destination)
            self.finished = destination
            self.moved_files[source] = destination
        for path in result.pending:
            self._warn(
                f"not moved (still being written or locked): {path}",
                t("notify.move.pending"),
                t("notify.locked", name=path.name),
            )
        if not result.moved and not result.pending:
            self._warn(
                f"no new recording found in {watch_dir}; nothing moved",
                t("notify.move.none"),
                t("notify.not_started"),
            )

    def _initial_check(self) -> None:
        if self.options.watch_dir is None:
            self._log.event(
                "DETECT",
                "recording folder unknown (not found in NVIDIA App settings, --watch-dir or "
                "config.toml); recordings started manually cannot be detected",
            )
            self._unknown_reported = True
            return
        # Skip when the pre-start check would follow almost immediately anyway.
        time_left = self.options.schedule.start_key_at - self._clock.now()
        if time_left <= self._detect_lead * 2:
            return
        result = self._detect()
        if result is Detection.RECORDING_LIKELY:
            self._log.event(
                "WARN",
                "a recording may already be in progress; it will be checked again "
                "right before the start time",
            )

    def _pre_start_check(self) -> bool:
        """Return False if the reservation was cancelled."""
        result = self._detect()
        if result is not Detection.RECORDING_LIKELY:
            return True
        self._log.event("WARN", ALREADY_RECORDING_WARNING)
        if self.options.assume_yes:
            self._log.event("CONFIRM", "continuing without confirmation (--yes)")
            return True
        if not self._prompter.interactive:
            self._log.event("CANCEL", "stdin is not interactive and --yes was not given")
            self._notify_already_recording(t("notify.already.not_confirmed"))
            return False
        answer = self._prompter.confirm(
            "Continue? [y/N] ", self._confirm_timeout, self._store.stop_requested
        )
        if answer is Answer.YES:
            self._log.event("CONFIRM", "continuing at user's request")
            return True
        if answer is Answer.ABORTED:
            self._store.consume_stop_request()
            self._log.event("STOP_REQUEST", "stop requested while waiting for confirmation")
        reason = {
            Answer.NO: "declined by user",
            Answer.TIMEOUT: f"no answer within {int(self._confirm_timeout)} seconds",
            Answer.ABORTED: "stop requested",
        }[answer]
        self._log.event("CANCEL", f"reservation cancelled ({reason}); no hotkey sent")
        if answer is not Answer.ABORTED:
            self._notify_already_recording(t("notify.already.cancelled"))
        return False

    def _cancel_waiting(self) -> Outcome:
        self._log.event("STOP_REQUEST", "stop requested while waiting")
        self._log.event("CANCEL", f"reservation cancelled; {self._nothing_done}")
        return Outcome.CANCELLED

    def _cancel_end_passed(self, end_at: datetime) -> Outcome:
        """The check or the confirmation took until the end time.

        Starting now would send the stop key right after the start key, and a recorder
        that is still starting may ignore it and go on recording.
        """
        self._log.event("WARN", f"the end time {_fmt(end_at)} passed before the recording started")
        self._log.event("CANCEL", f"reservation cancelled; {self._nothing_done}")
        self._notify(
            "warn",
            t("notify.already.cancelled"),
            description=t("notify.end_passed.body", time=_hms(end_at)),
        )
        return Outcome.CANCELLED

    # --------------------------------------------------------------- helpers

    @property
    def _nothing_done(self) -> str:
        return "no hotkey sent" if self._direct is None else "nothing recorded"

    def _effective_detect_lead(self) -> timedelta:
        # A large watch folder can make the check slower than the default lead;
        # the startup check tells how long it really takes on this folder.
        if self._last_detect_duration is None:
            return self._detect_lead
        return max(self._detect_lead, self._last_detect_duration + DETECT_LEAD_SLACK)

    def _detect(self) -> Detection:
        began = self._clock.now()
        result = self._detector(self.options.watch_dir)
        self._last_detect_duration = self._clock.now() - began
        if result is Detection.UNKNOWN:
            if not self._unknown_reported:
                self._log.event(
                    "DETECT", f"unknown (cannot access watch_dir {self.options.watch_dir})"
                )
                self._unknown_reported = True
        else:
            self._log.event("DETECT", str(result))
        return result

    def _wait_until(
        self,
        target: datetime,
        on_tick: Callable[[float], None],
        ended: Callable[[], bool] = lambda: False,
    ) -> bool:
        """Wait until ``target``; return False if a stop was requested, or ``ended``, first.

        Polls the wall clock instead of sleeping once, so that resuming from
        sleep or a clock adjustment cannot make the wait overshoot.
        """
        while True:
            if self._store.consume_stop_request():
                return False
            remaining = (target - self._clock.now()).total_seconds()
            if remaining <= 0:
                return True
            on_tick(remaining)
            if ended():
                return False
            self._clock.sleep(min(self._poll_interval, remaining))

    def _countdown(self, remaining: float) -> None:
        if remaining <= self.options.lead:
            self._log.status(f"Starting in {int(remaining + 0.999)}s ...")
        else:
            delta = timedelta(seconds=remaining)
            self._log.status(
                f"Waiting: start key at {_fmt(self.options.schedule.start_key_at)} "
                f"(in {format_timedelta(delta)})"
            )

    def _recording_status(self, stop_at: datetime) -> None:
        remaining = stop_at - self._clock.now()
        self._log.status(
            f"Recording: {format_timedelta(remaining)} remaining (stops at {_fmt(stop_at)})"
        )

    def _watch_recording(self, remaining: float) -> None:
        """Look now and then whether the recorder is still recording."""
        now = self._clock.now()
        if self._watch is None or self._next_watch is None or now < self._next_watch:
            return
        if remaining <= FIRST_WATCH.total_seconds():
            return  # the check before the stop hotkey follows, and must not be late
        earlier, seen = self._last_watched, self._watch.check()
        self._last_watched = seen
        self._next_watch = now + WATCH_INTERVAL
        if seen is Watched.STOPPED and earlier is Watched.STOPPED:
            self._end_early()
        elif seen in (Watched.STOPPED, Watched.CHANGED):
            self._next_watch = now + WATCH_CONFIRM
        elif seen is Watched.MISSING and earlier is Watched.MISSING and not self._missing_reported:
            self._missing_reported = True
            self._log.clear_status()
            self._log.event(
                "WARN",
                f"no new recording found in {self.options.watch_dir}; "
                "the recorder may not be recording. Check it",
            )
            self._notify(
                "warn",
                t("notify.no_recording.title"),
                description=t("notify.no_recording.body"),
                also_for=frozenset({"start"}),
            )

    @property
    def _joined(self) -> bool:
        """Whether the recording needs its space twice when it is saved."""
        return self._direct is not None and self._direct.name == "ffmpeg"

    def _check_space(self) -> None:
        """Warn when the reservation is made. Only an estimate, so it is not cancelled."""
        folder, schedule = self.options.watch_dir, self.options.schedule
        free = space.free_space(folder) if folder is not None else None
        if free is None:
            return
        begin = max(schedule.start_key_at, self._clock.now())
        length = schedule.stop_at_for(begin) - begin
        need = space.space_needed(length, joined=self._joined)
        if free >= need:
            return
        self._warn(
            f"the disk may be too small for this recording: {format_bytes(free)} free in the "
            f"recording folder, roughly {format_bytes(need)} needed for "
            f"{format_timedelta(length)}; the reservation goes on",
            t("notify.space.before_title"),
            t(
                "notify.space.before_body",
                free=format_bytes(free),
                need=format_bytes(need),
                length=format_timedelta(length),
            ),
        )

    def _watch_space(self, remaining: float) -> None:
        """Warn once while recording if the disk will be full before the planned stop."""
        folder, now = self.options.watch_dir, self._clock.now()
        if folder is None or self._started_at is None:
            return
        if self._space_reported or self._ended_early:
            return
        if self._next_space is None:
            self._next_space = self._started_at + space.MEASURE_AFTER
        if now < self._next_space or remaining <= FIRST_WATCH.total_seconds():
            return  # too early to tell, or the stop must not be late
        self._next_space = now + SPACE_INTERVAL
        free = space.free_space(folder)
        if free is None:
            return
        written = self._written()
        need = space.space_needed(
            timedelta(seconds=remaining),
            joined=self._joined,
            rate=space.rate_of(written, now - self._started_at),
            written=written,
        )
        if free >= need:
            return
        self._space_reported = True
        self._log.clear_status()
        self._log.event(
            "WARN",
            f"the disk may be full before the recording ends: {format_bytes(free)} free in the "
            f"recording folder, about {format_bytes(need)} needed until the planned stop; "
            "free some space or stop earlier. The recording goes on",
        )
        # Also for those who chose no warnings: the recording may be lost.
        self._notify(
            "warn",
            t("notify.space.title"),
            description=t("notify.space.body", free=format_bytes(free), need=format_bytes(need)),
            also_for=frozenset({"start", "complete"}),
        )

    def _written(self) -> int:
        """The size of the recording so far, or 0 if it is not known."""
        if self._direct is None:
            return self._watch.written if self._watch is not None else 0
        try:
            return self._direct.writing.stat().st_size if self._direct.writing else 0
        except OSError:
            return 0

    def _already_stopped(self) -> bool:
        """Whether the recording is surely over, so that the stop hotkey would start a new one."""
        if self._watch is None or self._watch.check() not in (Watched.STOPPED, Watched.CHANGED):
            return False
        self._clock.sleep(STOP_CONFIRM_SECONDS)
        return self._watch.check() is Watched.STOPPED

    def _end_early(self) -> None:
        assert self._watch is not None
        self._ended_early = True
        self._recording = False
        now = self._clock.now()
        self._stopped_at = min((self._watch.stopped_at or now).astimezone(now.tzinfo), now)
        if self._started_at is not None:
            self._stopped_at = max(self._stopped_at, self._started_at)
        self._log.clear_status()
        self._log.event(
            "WARN",
            f"the recording already stopped at {_fmt(self._stopped_at)}, before recslot stopped "
            "it; no stop hotkey sent, as it would start a new recording",
        )
        self.failure = t("notify.ended_early.summary", time=_hms(self._stopped_at))

    def _send(self, hotkey: Hotkey, kind: str) -> None:
        self._log.clear_status()
        self._sender.send(hotkey)
        if self.options.dry_run:
            self._log.event(kind, f"hotkey not sent (dry-run: {hotkey.text})")
        else:
            self._log.event(kind, f"hotkey sent ({hotkey.text})")

    def _start_blocked(self, exc: HotkeyBlockedError) -> Outcome:
        if exc.key_reached:
            detail = (
                "part of the hotkey went out: check whether the recorder started recording, "
                "and stop it by hand if it did"
            )
            body = t("notify.blocked.start_partly")
        else:
            detail = "nothing was recorded, and the reservation is cancelled"
            body = t("notify.blocked.start_body")
        self._log.event("ERROR", f"start hotkey not sent: {exc.reason_en()}; {detail}")
        self._report_blocked(t("notify.blocked.start_title"), body, exc, "start")
        return Outcome.FAILED

    def _stop_blocked(self, exc: HotkeyBlockedError) -> Outcome:
        # Sending again could toggle the recorder the wrong way, so leave it as
        # it is; a recording that may still be written is not moved or processed.
        if exc.key_reached:
            detail = "part of the hotkey went out: check whether the recorder stopped"
            body = t("notify.blocked.stop_partly")
        else:
            detail = (
                f"the recording is still running: stop it in the recorder "
                f"({self.options.stop_hotkey.text}), or run `recslot stop --force` "
                "once no administrator window is in front"
            )
            body = t("notify.blocked.stop_body")
        self._log.event(
            "ERROR",
            f"stop hotkey not sent: {exc.reason_en()}; {detail}. "
            "Recordings are not moved or processed.",
        )
        self._report_blocked(t("notify.blocked.stop_title"), body, exc, "complete")
        return Outcome.FAILED

    def _report_blocked(
        self, title: str, body: str, exc: HotkeyBlockedError, also_for: str
    ) -> None:
        self.failure = t("notify.blocked.summary", title=title, reason=exc.reason(), body=body)
        self._notify(
            "error",
            title,
            ((t("notify.blocked.reason"), exc.reason()),),
            description=body,
            also_for=frozenset({also_for}),
        )

    def _send_stop(self) -> None:
        if self._direct is not None:
            self._stop_direct(self._direct)
            return
        if self._already_stopped():
            self._end_early()
            return
        # Mark first: a second Ctrl+C during sending must not toggle recording again.
        self._stop_sent = True
        # Taken before sending, like the start time, so both measure the same point.
        self._stopped_at = self._clock.now()
        self._send(self.options.stop_hotkey, "STOP")
        self._recording = False

    # ---------------------------------------------------------- notifications

    def _notify(
        self,
        kind: str,
        title: str,
        fields: tuple[tuple[str, str], ...] = (),
        description: str = "",
        also_for: frozenset[str] = frozenset(),
    ) -> None:
        if self._notifier is None:
            return
        try:
            self._notifier.send(
                Notification(
                    kind,
                    title,
                    fields,
                    description,
                    timestamp=self._clock.now(),
                    also_for=also_for,
                )
            )
        except Exception as exc:  # a notification must never break the recording
            self._log.event("WARN", f"notification not sent: {type(exc).__name__}: {exc}")

    def _warn(self, message: str, title: str, description: str = "") -> None:
        self._log.event("WARN", message)
        self._notify("warn", title, description=description)

    def _notify_start(self, started_at: datetime, stop_at: datetime) -> None:
        schedule = self.options.schedule
        if schedule.end_at is not None:
            length = t("notify.until", time=_hms(schedule.end_at))
        else:
            length = format_timedelta(schedule.duration or timedelta())
        fields = [
            (t("notify.field.start"), _hms(started_at)),
            (t("notify.field.stop_at"), _hms(stop_at)),
            (t("notify.field.length"), length),
        ]
        if schedule.margin:
            fields.append((t("notify.field.margin"), format_timedelta(schedule.margin)))
        self._notify("start", t("notify.recording.started"), tuple(fields))

    def _notify_complete(self, outcome: "Outcome") -> None:
        if self._started_at is None:
            return
        stopped = self._stopped_at or self._clock.now()
        fields = [
            (t("notify.field.start"), _hms(self._started_at)),
            (t("notify.field.stop"), _hms(stopped)),
            (t("notify.field.length"), format_length(stopped - self._started_at)),
            (t("notify.field.result"), outcome_text(outcome)),
        ]
        for path in self._moved:
            fields.append((t("notify.field.moved"), f"{path.name} ({format_size(path)})"))
        if self._crop_sources and self.options.crop is not None:
            count = len(self._crop_sources)
            action = self.options.crop.action
            fields.append((action, t("notify.processing", count=count)))
        if self._ended_early:
            if self._state is not None:
                fields.insert(2, (t("notify.field.stop_at"), _hms(self._state.stop_at)))
            self._notify(
                "warn",
                t("notify.ended_early.title"),
                tuple(fields),
                description=t(
                    "notify.ended_early.body"
                    if self._direct is None
                    else "notify.ended_early.direct_body"
                ),
                also_for=frozenset({"complete"}),
            )
            return
        title = t(
            "notify.recording.completed"
            if outcome is Outcome.COMPLETED
            else "notify.recording.stopped"
        )
        self._notify("complete", title, tuple(fields))

    def _notify_already_recording(self, title: str) -> None:
        self._notify(
            "warn",
            title,
            description=t("notify.already.body"),
        )

    def _update_state(self, **changes: object) -> None:
        assert self._state is not None
        self._state = self._state.with_changes(updated_at=self._clock.now(), **changes)
        self._store.write(self._state)


OUTCOME_KEYS = {
    Outcome.COMPLETED: "notify.outcome.completed",
    Outcome.STOPPED: "notify.outcome.stopped",
    Outcome.INTERRUPTED: "notify.outcome.interrupted",
    Outcome.ENDED_EARLY: "notify.outcome.ended_early",
    Outcome.FAILED: "notify.outcome.failed",
}


def outcome_text(outcome: Outcome) -> str:
    """How the result of a recording is shown in the completion notification."""
    key = OUTCOME_KEYS.get(outcome)
    return t(key) if key else outcome.value


def _unique(paths: list[Path]) -> list[Path]:
    """``paths`` in order, each once: a recording is never queued for processing twice."""
    return list(dict.fromkeys(paths))


def format_length(delta: timedelta) -> str:
    """Format an elapsed time rounded to the nearest second (format_timedelta rounds up)."""
    return format_timedelta(timedelta(seconds=round(max(0.0, delta.total_seconds()))))


def _hms(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def format_size(path: Path) -> str:
    try:
        return format_bytes(path.stat().st_size)
    except OSError:
        return "?"


def format_bytes(count: int) -> str:
    size = float(count)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return "?"


def _fmt(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else "-"
