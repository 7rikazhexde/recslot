"""GUI-independent logic of the GUI: form values, the run thread and confirmation.

Nothing here imports Flet, so it can be tested without the GUI package.
"""

import argparse
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from recslot import capture
from recslot import config as config_module
from recslot.cli import (
    USER_ERRORS,
    GalleryReader,
    build_parser,
    build_runner,
    resolve_crop_plan,
    resolve_watch_dir,
)
from recslot.clock import Clock, SystemClock
from recslot.config import DEFAULT_HOTKEY, DEFAULT_LEAD, NVIDIA, Config, default_recorder
from recslot.crop import (
    BATCH_FOLDER,
    RESIZE_FOLDER,
    CropJob,
    CropPlan,
    CropQueue,
    CropResult,
    plan_outputs,
    preset_label,
)
from recslot.detect import NVIDIA_RECORDER, VIDEO_EXTENSIONS, Recorder, is_recslot_output
from recslot.home import expand, hide_home
from recslot.i18n import t
from recslot.notify import Notification, Notifier
from recslot.prompt import Answer
from recslot.report import Report, build_report
from recslot.runner import NOTIFY_FLUSH_TIMEOUT, Outcome, Runner, format_size
from recslot.screens import WindowTarget
from recslot.state import AlreadyRunningError, RunState, StateStore, Status, is_process_alive

# How often, and how many times, the file of a recording is looked for.
FILE_SEARCH_INTERVAL = 1.0
FILE_SEARCHES = 30
# What writes the file of a recording that recslot makes itself.
FFMPEG_RECORDER = Recorder(None, frozenset({"ffmpeg.exe"}))


class FormError(ValueError):
    pass


@dataclass
class FormValues:
    start_now: bool = True
    start_time: str = ""
    use_duration: bool = True
    duration: str = ""
    end_time: str = ""
    margin: str = ""
    hotkey: str = ""
    stop_hotkey: str = ""
    output_dir: str = ""
    assume_yes: bool = False
    dry_run: bool = False
    notify: bool = True
    # Crop preset to apply after recording; "" means do not crop.
    crop_preset: str = ""
    # Width to resize recordings to after recording; "" means do not resize.
    resize_width: str = ""
    recorder: str = field(default_factory=default_recorder)
    # Not for NVIDIA App: a window, or else a display (0 is the main one).
    window: WindowTarget | None = None
    display: int = 0
    sound: bool = True
    mute: bool | None = None  # the speakers of a Mac while it records; None elsewhere
    save_dir: str = ""

    def to_argv(self) -> list[str]:
        """Translate the form into ``recslot run`` arguments (empty fields are omitted)."""
        argv = ["run"]
        if self.start_now:
            argv.append("--now")
        else:
            argv += ["--start", _required(self.start_time, t("gui.form.start_time"))]
        if self.use_duration:
            argv += ["--duration", _required(self.duration, t("gui.form.duration"))]
        else:
            argv += ["--end", _required(self.end_time, t("gui.form.end_time"))]
        records_itself = self.recorder != NVIDIA
        for flag, value in (
            ("--margin", self.margin),
            ("--hotkey", "" if records_itself else self.hotkey),
            ("--stop-hotkey", "" if records_itself else self.stop_hotkey),
            ("--watch-dir", expand(self.save_dir) if records_itself else ""),
            ("--output", typed_path(self.output_dir)),
        ):
            if value.strip():
                argv += [flag, value.strip()]
        if records_itself:
            argv.append("--sound" if self.sound else "--no-sound")
            if self.mute is not None:  # only a Mac has the choice
                argv.append("--mute" if self.mute else "--no-mute")
            if self.window is None and self.display:
                argv += ["--display", str(self.display)]
        if self.assume_yes and not records_itself:
            argv.append("--yes")
        if self.dry_run:
            argv.append("--dry-run")
        if not self.notify:
            argv.append("--no-notify")
        if self.crop_preset.strip():
            argv += ["--crop", self.crop_preset.strip()]
        if self.resize_width.strip():
            argv += ["--resize-width", self.resize_width.strip()]
        return argv

    def to_args(self) -> argparse.Namespace:
        args = build_parser().parse_args(self.to_argv())
        args.recorder = self.recorder  # also over the one in config.toml
        args.window_target = self.window if self.recorder != NVIDIA else None
        return args


def plan_video_jobs(
    target: str, crop_preset: str, resize_width: str, config: Config
) -> list[CropJob]:
    """Jobs for the "process videos" button: crop and/or resize existing videos.

    A file is written next to itself (``name_crop.ext`` / ``name_resize.ext``); a
    folder's videos go to ``<folder>/cropped`` or ``<folder>/resized``. Existing
    files are never overwritten. Raises FormError on bad input.
    """
    if not target.strip():
        raise FormError(t("form.error.no_target"))
    width = None
    if resize_width.strip():
        try:
            width = int(resize_width.strip())
        except ValueError:
            raise FormError(t("settings.error.resize_width")) from None
    if not crop_preset.strip() and width is None:
        raise FormError(t("form.error.no_action"))
    try:
        plan, skipped = resolve_crop_plan(crop_preset.strip() or None, config, width)
        if skipped or plan is None:
            raise FormError(t("form.error.no_presets"))
        folder = BATCH_FOLDER if plan.cropping else RESIZE_FOLDER
        pairs = plan_outputs(
            Path(target.strip()),
            None,
            False,
            plan.suffix,
            folder,
            file_in_folder=not plan.cropping,
        )
    except USER_ERRORS as exc:  # CropError is one of them
        raise FormError(str(exc)) from exc
    return [
        CropJob(source, output, plan.rect, plan.width, plan.crf, plan.nvenc_preset, plan.auto)
        for source, output in pairs
    ]


def checked_crop_preset(checked: bool, preset: str) -> str:
    """The preset for a checked crop box; "" when unchecked. Raises FormError."""
    if not checked:
        return ""
    if not preset.strip():
        raise FormError(t("form.error.no_preset"))
    return preset.strip()


def checked_resize_width(checked: bool, width: str, config: Config) -> str:
    """The width for a checked resize box; "" when unchecked.

    An empty field falls back to [resize] width, so a checked box never resizes
    nothing without saying so. Raises FormError if there is no width at all.
    """
    if not checked:
        return ""
    if width.strip():
        return width.strip()
    if config.resize.width:
        return str(config.resize.width)
    raise FormError(t("form.error.no_width"))


def _required(value: str, name: str) -> str:
    if not value.strip():
        raise FormError(t("form.error.required", name=name))
    return value.strip()


def confirm_body(request: "ConfirmRequest") -> str:
    """The text of the "already recording?" dialog.

    ``request.message`` is the console prompt ("Continue? [y/N]"); the dialog asks the
    same with its buttons, so the prompt is not shown.
    """
    return t("gui.confirm.body", seconds=int(request.timeout))


def defaults_from_config(config: Config) -> FormValues:
    return FormValues(
        margin=_duration_text(config.margin),
        hotkey=config.hotkey or "",
        stop_hotkey=config.stop_hotkey or "",
    )


def _duration_text(value: object) -> str:
    if value is None:
        return ""
    seconds = int(value.total_seconds())  # type: ignore[attr-defined]
    return f"{seconds}s" if seconds else ""


def describe_watch_dir(config: Config, gallery_reader: GalleryReader) -> tuple[str, str]:
    """Return (folder, where it came from) for display; ("", "") if unknown.

    The home folder is shown as %USERPROFILE%, so a screenshot of the window
    does not show the Windows user name (NVIDIA App saves under it by default).
    """
    # The GUI has no folder field: NVIDIA App's setting, else watch_dir in config.toml.
    path, source = resolve_watch_dir(None, config, gallery_reader)
    return (hide_home(str(path)), source) if path is not None else ("", "")


# ----------------------------------------------------------------- output

# Log filter levels, from the fewest lines to the most.
LOG_LEVELS = ("warn", "info", "debug")
DEFAULT_LOG_LEVEL = "info"
_WARN_LINE = re.compile(
    r"^(?:\[[^\]]*\] )?(?:(?:WARN|ERROR|VIDEO failed|VIDEO notification)\b"
    r"|(?:CROP|VIDEO) \[\w+\] slow:)"
)


# Which part of recslot a log line is about; "app" lines (settings, GUI operations)
# belong to neither of the other two.
LOG_SOURCES = ("all", "recording", "processing")
DEFAULT_LOG_SOURCE = "all"
_PROCESSING_LINE = re.compile(r"^(?:\[[^\]]*\] )?(?:CROP|VIDEO)\b")


def line_source(line: str) -> str:
    """ "processing" for a line about crop or resize, "recording" for the run's other lines."""
    return "processing" if _PROCESSING_LINE.match(line) else "recording"


def line_level(line: str) -> str:
    """The level of a run/queue log line: "warn" for warnings and errors, else "info"."""
    return "warn" if _WARN_LINE.match(line) else "info"


# Lines whose path is a result the user may want to open: a processed video and a moved
# recording. Groups: text before the path, the path, text after it.
_LINK_LINES = (
    re.compile(r"^(.*\b(?:CROP|VIDEO) done: )(.+?)( \([^()]*\))$"),
    re.compile(r"^(.*\bMOVE .+ -> )(.+)()$"),
    re.compile(r"^(.*\bSAVED )(.+?)( \([^()]*\))$"),
)


def split_link(line: str) -> tuple[str, str, str] | None:
    """(before, path, after) for a line that names an output file, else None."""
    for pattern in _LINK_LINES:
        match = pattern.match(line)
        if match:
            before, path, after = match.groups()
            return before, path, after
    return None


# macOS: Finder is named, so that a folder like "x.app" is shown and not started.
_FINDER = ("/usr/bin/open", "-a", "Finder")


def reveal_command(shown_path: str) -> str | list[str] | None:
    """The command that shows a path from the log in Explorer, the Finder or the file manager.

    None if there is nothing to show.

    A file that exists is selected in its folder (``explorer /select,``, ``open -R``), so it is
    never opened or run (Linux: only its folder is opened); otherwise its folder is opened if
    that still exists.
    ``%USERPROFILE%`` in the shown path is expanded back.
    """
    path = Path(expand(shown_path))
    if path.is_file():
        if config_module.on_mac():
            return ["/usr/bin/open", "-R", str(path)]
        if config_module.on_linux():
            return ["xdg-open", str(path.parent.absolute())]
        # Windows paths cannot contain '"', so quoting the path is enough.
        return f'explorer /select,"{path}"'
    if path.parent.is_dir():
        if config_module.on_mac():
            return [*_FINDER, str(path.parent)]
        if config_module.on_linux():
            return ["xdg-open", str(path.parent.absolute())]
        return f'explorer "{path.parent}"'
    return None


def _on_wsl() -> bool:
    try:
        release = Path("/proc/sys/kernel/osrelease").read_text(encoding="ascii")
    except (OSError, ValueError):
        return False
    return "microsoft" in release.lower()


# Where WSL finds Explorer when the folders of Windows are not on PATH.
_WSL_EXPLORER = "/mnt/c/Windows/explorer.exe"


def start_file_manager(command: str | list[str]) -> None:
    """Run what ``reveal_command`` or ``open_folder_command`` returned; no shell is involved.

    In WSL the folder opens in Explorer. It is passed as the working directory, so that no name
    has to be written for a Windows command line; WSL translates it. Raises OSError with a text
    for the user if nothing can open the folder.
    """
    if config_module.on_linux() and _on_wsl():
        try:
            explorer = shutil.which("explorer.exe") or _WSL_EXPLORER
            subprocess.Popen([explorer, "."], cwd=command[-1])
            return
        except OSError:  # starting Windows programs is switched off: like any other Linux
            pass
    try:
        subprocess.Popen(command)  # on Windows a string: explorer parses /select, itself
    except FileNotFoundError:
        if config_module.on_linux():
            wsl = "_wsl" if _on_wsl() else ""
            raise OSError(t(f"gui.log.no_file_manager{wsl}")) from None
        raise


def typed_path(text: str) -> str:
    """The path typed into a field. It may begin with $HOME, as the window shows it elsewhere
    than on Windows.
    """
    return expand(text.strip()) if not config_module.with_hotkey() and text.strip() else text


def open_folder_command(shown_path: str) -> str | list[str] | None:
    """The command that opens a folder in the file manager, or None if it does not exist.

    ``%USERPROFILE%`` in the shown path is expanded back.
    """
    path = Path(expand(shown_path))
    if path.is_dir():
        if config_module.on_mac():
            return [*_FINDER, str(path)]
        if config_module.on_linux():
            return ["xdg-open", str(path.absolute())]
        # Windows paths cannot contain '"', so quoting the path is enough.
        return f'explorer "{path}"'
    return None


def shows(level: str, filter_level: str) -> bool:
    """Whether a line of ``level`` is shown when the log filter is ``filter_level``."""
    return LOG_LEVELS.index(level) <= LOG_LEVELS.index(filter_level)


def shows_source(level: str, source: str, filter_source: str) -> bool:
    """Whether a line about ``source`` is shown when the log is limited to ``filter_source``.

    Warnings are always shown: a failed crop is logged as a plain WARN by the run.
    """
    return filter_source in ("all", source) or level == "warn"


def describe_config(config: Config, path: Path, notify: str) -> list[str]:
    """The settings in effect, one line each, for the log ("CONFIG ...").

    ``notify`` describes the Discord target (already masked).
    """
    presets = ", ".join(f"{name} ({rect})" for name, rect in sorted(config.crop.presets.items()))
    margin = f"{config.margin.total_seconds():g} s" if config.margin else "0 s (default)"
    lead = f"{config.lead} s" if config.lead is not None else f"{DEFAULT_LEAD} s (default)"
    hotkeys = (
        f"hotkey {config.hotkey or DEFAULT_HOTKEY + ' (default)'}, "
        f"stop hotkey {config.stop_hotkey or 'same as hotkey'}"
    )
    watch_dir = f"watch_dir {config.watch_dir or 'not set (NVIDIA App gallery location is used)'}"
    hotkey = config_module.with_hotkey()  # only Windows has NVIDIA App
    return [
        f"file {path}" + ("" if path.is_file() else " (not found: defaults are used)"),
        *([hotkeys] if hotkey else []),
        f"margin {margin}, lead {lead}",
        *([watch_dir] if hotkey else []),
        f"recorder {config.recorder.name}, "
        f"{'ffmpeg' if config.recorder.name == NVIDIA else config.recorder.name} saves to "
        f"{config.recorder.save_folder}",
        f"crop presets {presets or 'none'}",
        f"resize width {config.resize.width or 'not set'}",
        f"notify {notify}",
    ]


class LineSink:
    """A text stream that hands complete lines to a callback (the logger writes here)."""

    def __init__(self, on_line: Callable[[str], None]) -> None:
        self._on_line = on_line
        self._buffer = ""

    def write(self, text: str) -> int:
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.replace("\r", "").strip()
            if line:
                self._on_line(line)
        return len(text)

    def flush(self) -> None:
        pass

    def isatty(self) -> bool:
        return False


# ------------------------------------------------------------ confirmation


@dataclass
class ConfirmRequest:
    message: str
    timeout: float
    _answer: "queue.Queue[Answer]"

    def answer(self, yes: bool) -> None:
        self._answer.put(Answer.YES if yes else Answer.NO)


class GuiPrompter:
    """Asks the user through a dialog; the run thread waits for the answer.

    ``ask`` is called on the run thread and must only schedule showing the
    dialog; ``dismiss`` is called if the question ends without an answer.
    """

    POLL_INTERVAL = 0.1

    def __init__(
        self,
        ask: Callable[[ConfirmRequest], None],
        dismiss: Callable[[ConfirmRequest], None],
        monotonic: Callable[[], float] | None = None,
    ) -> None:
        self._ask = ask
        self._dismiss = dismiss
        self._monotonic = monotonic or time.monotonic

    @property
    def interactive(self) -> bool:
        return True

    def confirm(self, message: str, timeout: float, should_abort: Callable[[], bool]) -> Answer:
        answers: queue.Queue[Answer] = queue.Queue()
        request = ConfirmRequest(message, timeout, answers)
        self._ask(request)
        deadline = self._monotonic() + timeout
        while True:
            try:
                return answers.get(timeout=self.POLL_INTERVAL)
            except queue.Empty:
                pass
            if should_abort():
                self._dismiss(request)
                return Answer.ABORTED
            if self._monotonic() >= deadline:
                self._dismiss(request)
                return Answer.TIMEOUT


# ------------------------------------------------------------------ session


@dataclass(frozen=True)
class Progress:
    """What the GUI shows in the countdown panel."""

    status: Status | None
    remaining_seconds: int | None
    start_at: datetime | None
    stop_at: datetime | None


def find_recording_file(watch_dir: Path, started_at: datetime) -> Path | None:
    """The file NVIDIA App made for a recording started at ``started_at``, if it is there yet."""
    newest: tuple[float, Path] | None = None
    # The file can be a little older than the time noted for the start key.
    earliest = started_at.timestamp() - 1.0
    try:
        for path in watch_dir.rglob("*"):
            if path.suffix.lower() not in VIDEO_EXTENSIONS or not NVIDIA_RECORDER.takes_name(path):
                continue
            if is_recslot_output(path, watch_dir):
                continue
            stat = path.stat()
            # Linux does not tell it; the file still grows, so it was changed after the start.
            created = getattr(stat, "st_birthtime", stat.st_mtime)
            if created >= earliest and (newest is None or created > newest[0]):
                newest = (created, path)
    except OSError:
        return None
    return newest[1] if newest else None


class RunSession:
    """Runs one reservation at a time on a background thread."""

    def update_config(self, config: Config) -> None:
        """Use new settings from the next reservation on."""
        self._config = config

    def __init__(
        self,
        config: Config,
        *,
        on_line: Callable[[str], None],
        on_finish: Callable[[Outcome | None, str | None], None],
        prompter: GuiPrompter,
        store: StateStore | None = None,
        clock: Clock | None = None,
        gallery_reader: GalleryReader | None = None,
        crop_queue: CropQueue | None = None,
    ) -> None:
        self._config = config
        self._on_line = on_line
        self._on_finish = on_finish
        self._prompter = prompter
        self._store = store or StateStore()
        self._clock = clock or SystemClock()
        self._gallery_reader = gallery_reader
        self._thread: threading.Thread | None = None
        # The file of the current or last recording, for display only.
        self.recording_file: Path | None = None
        self._growing: Path | None = None
        # Those of the reservations before it, until the list is cleared.
        self.earlier_recordings: list[Path] = []
        # How the reservation of each of these files ended.
        self.recording_outcomes: dict[Path, Outcome] = {}
        self._watch_dir: Path | None = None
        self._finder: threading.Thread | None = None
        self._runner: Runner | None = None  # only while recslot records itself
        # One queue for the whole session: crops continue while the next run waits or records.
        self.crop_queue = crop_queue or CropQueue()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def growing(self) -> Path | None:
        """The file recslot itself records into, until the run has ended; for display only."""
        if not self.running or self._runner is None or self.recording_file is not None:
            return None
        # None again once it is saved, while it is still being moved.
        self._growing = self._runner.writing or self._growing
        return self._growing

    def start(self, form: FormValues) -> None:
        """Validate the form and start the run thread. Raises FormError on bad input."""
        if self.running:
            raise FormError(t("form.error.running"))
        active = self._store.active_state(is_process_alive)
        if active is not None:
            raise FormError(t("form.error.other_running", pid=active.pid, status=active.status))
        try:
            args = form.to_args()
            runner = build_runner(
                args,
                self._config,
                clock=self._clock,
                store=self._store,
                stdout=LineSink(self._on_line),  # type: ignore[arg-type]
                prompter=self._prompter,
                gallery_reader=self._gallery_reader,
                crop_queue=self.crop_queue,
            )
        except SystemExit as exc:  # argparse rejected a value
            raise FormError(t("form.error.invalid")) from exc
        except USER_ERRORS as exc:
            raise FormError(str(exc)) from exc

        if self.recording_file is not None:
            self.earlier_recordings.append(self.recording_file)
        self.recording_file = None
        self._growing = None
        self._finder = None
        self._watch_dir = None if runner.options.dry_run else runner.options.watch_dir
        self._runner = runner if form.recorder != NVIDIA else None

        def work() -> None:
            try:
                outcome = runner.run()
            except AlreadyRunningError as exc:
                self._on_finish(None, str(exc))
            except Exception as exc:
                self._on_finish(None, f"{type(exc).__name__}: {exc}")
            else:
                if runner.recorded is not None:
                    self.recording_file = runner.recorded
                if self.recording_file is not None:
                    path = runner.moved_files.get(self.recording_file, self.recording_file)
                    self.recording_outcomes[path] = outcome
                    self.recording_file = path
                # A hotkey that could not be sent, or a recording that stopped by itself, is
                # shown like an error.
                failed = outcome in (Outcome.FAILED, Outcome.ENDED_EARLY)
                self._on_finish(outcome, runner.failure if failed else None)

        self._thread = threading.Thread(target=work, name="recslot-run", daemon=True)
        self._thread.start()

    def stop(self, acquire_timeout: float = 5.0) -> None:
        """Ask the running reservation to stop (same mechanism as ``recslot stop``).

        The runner clears leftover stop requests right after it takes the state
        file, so a request made before that would be lost: wait for this
        process's state to appear first.
        """
        deadline = time.monotonic() + acquire_timeout
        while self.running and time.monotonic() < deadline:
            state = self._store.active_state(is_process_alive)
            if state is not None and state.pid == os.getpid():
                break
            time.sleep(0.05)
        if self.running:
            self._store.request_stop()

    def process_videos(
        self,
        target: str,
        crop_preset: str,
        resize_width: str,
        notifier: Notifier | None = None,
    ) -> int:
        """Queue crop/resize jobs for existing videos; return how many were queued.

        They share the queue with after-recording jobs, so they run one at a time
        at low priority and can run while a reservation waits or records.
        ``notifier`` gets a start notification now and one per finished video; it
        is closed after the last one.
        """
        jobs = plan_video_jobs(target, crop_preset, resize_width, self._config)
        batch = _VideoBatch(self._on_line, notifier, self._clock, len(jobs), crop_preset.strip())
        batch.notify_start(jobs, Path(target.strip()).name)
        for planned in jobs:
            job = self.crop_queue.with_free_output(planned)
            self._on_line(f"VIDEO queued {job.source.name} -> {job.output} ({job.describe()})")
            self.crop_queue.submit(job, lambda line: self._on_line(f"VIDEO {line}"), batch.report)
        return len(jobs)

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def progress(self) -> Progress:
        state: RunState | None = self._store.active_state(is_process_alive)
        if state is None:
            return Progress(None, None, None, None)
        if state.status is Status.RECORDING and state.recording_started_at and self.running:
            self._look_for_file(state.recording_started_at)
        now = self._clock.now()
        target = state.start_at if state.status is Status.WAITING else state.stop_at
        remaining = max(0, int((target - now).total_seconds() + 0.999))
        # Once recording, show when the start key was actually sent.
        started = state.recording_started_at or state.start_at
        return Progress(state.status, remaining, started, state.stop_at)

    def report(self, last_result: str = "") -> Report:
        """The answer to ``/status``; takes a few seconds while recording, and changes nothing."""
        # A reservation made with ``recslot run`` is in the state file too, but not its folder.
        folder = self._watch_dir if self.running else None
        direct = self._runner if self.running else None
        if folder is None:
            folder, _ = resolve_watch_dir(
                None, self._config, self._gallery_reader or capture.read_gallery_dir
            )
        return build_report(
            self._store.active_state(is_process_alive),
            self._clock.now(),
            recorder=FFMPEG_RECORDER if direct else self._config.detect.recorder(),
            recording_file=direct.writing
            if direct
            else (self.recording_file if self.running else None),
            watch_dir=folder,
            jobs=self.crop_queue.snapshot(),
            last_result=last_result,
        )

    def _look_for_file(self, started_at: datetime) -> None:
        """Find the recording's file once, in the background: a large folder takes a while."""
        watch_dir = self._watch_dir
        if self._finder is not None or watch_dir is None or self._runner is not None:
            return

        def look() -> None:
            for _ in range(FILE_SEARCHES):
                if self._finder is not threading.current_thread():
                    return  # the next reservation has started
                found = find_recording_file(watch_dir, started_at)
                if found is not None:
                    if self._finder is threading.current_thread():
                        self.recording_file = found
                    return
                time.sleep(FILE_SEARCH_INTERVAL)

        self._finder = threading.Thread(target=look, name="recslot-find", daemon=True)
        self._finder.start()


class _VideoBatch:
    """Logs and notifies the videos of one "process videos" press.

    ``report`` runs on the crop thread; the notifier is closed after the last video.
    """

    def __init__(
        self,
        on_line: Callable[[str], None],
        notifier: Notifier | None,
        clock: Clock,
        count: int,
        preset: str,
    ) -> None:
        self._on_line = on_line
        self._notifier = notifier
        self._clock = clock
        self._remaining = count
        self._preset = preset
        self._lock = threading.Lock()

    def notify_start(self, jobs: list[CropJob], target_name: str) -> None:
        if not jobs:
            return
        fields = [
            (t("notify.field.target"), target_name),
            (t("notify.field.count"), t("notify.count", count=len(jobs))),
        ]
        if jobs[0].cropping:
            fields.append((t("notify.field.preset"), preset_label(self._preset)))
        self._notify("start", t("notify.crop.started", action=_action(jobs[0])), tuple(fields))

    def report(self, result: CropResult) -> None:
        job = result.job
        action = _action(job)
        if result.ok:
            self._on_line(
                f"VIDEO done: {job.output} ({format_size(job.output)}, {result.seconds:.1f} s)"
            )
            self._notify(
                "complete",
                t("notify.crop.done", action=action),
                (
                    (t("notify.field.source"), job.source.name),
                    (t("notify.field.output"), f"{job.output.name} ({format_size(job.output)})"),
                    *(
                        ((t("notify.field.preset"), preset_label(self._preset)),)
                        if job.cropping
                        else ()
                    ),
                    *result.detected_fields(),
                    (t("notify.field.time"), t("notify.seconds", seconds=f"{result.seconds:.1f}")),
                ),
            )
        elif result.cancelled:
            self._on_line(f"VIDEO cancelled: {job.source} ({result.error})")
        else:
            self._on_line(f"VIDEO failed: {job.source}: {result.error}")
            self._notify(
                "warn",
                t("notify.crop.failed", action=action),
                description=f"{job.source.name}: {result.error}",
            )
        with self._lock:
            self._remaining -= 1
            last = self._remaining <= 0
        if last and self._notifier is not None:
            self._notifier.close(NOTIFY_FLUSH_TIMEOUT)

    def _notify(
        self,
        kind: str,
        title: str,
        fields: tuple[tuple[str, str], ...] = (),
        description: str = "",
    ) -> None:
        if self._notifier is None:
            return
        try:
            self._notifier.send(
                Notification(kind, title, fields, description, timestamp=self._clock.now())
            )
        except Exception as exc:  # a notification must never stop the processing
            self._on_line(f"VIDEO notification not sent: {type(exc).__name__}: {exc}")


def _action(job: CropJob) -> str:
    return CropPlan(rect=job.rect, width=job.resize_width, auto=job.detect).action
