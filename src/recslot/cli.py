"""Command-line entry point: ``recslot run``, ``recslot stop`` and ``recslot status``."""

import argparse
import functools
import os
import shutil
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from typing import TextIO

from recslot import __version__, capture, picker, x11
from recslot.captureerror import CaptureError
from recslot.clock import Clock, SystemClock
from recslot.config import (
    DEFAULT_HOTKEY,
    DEFAULT_LEAD,
    FFMPEG,
    NVIDIA,
    SCREENCAPTUREKIT,
    Config,
    ConfigError,
    RecorderConfig,
    default_config_path,
    load_config,
    recorders,
)
from recslot.crop import (
    AUTO_CROP,
    BATCH_FOLDER,
    DEFAULT_CRF,
    DEFAULT_NVENC_PRESET,
    METHODS,
    RESIZE_FOLDER,
    RESIZE_SUFFIX,
    CropError,
    CropJob,
    Cropper,
    CropPlan,
    CropQueue,
    CropRect,
    NoCropFoundError,
    OutsideVideoError,
    check_preset_name,
    output_suffix,
    plan_outputs,
    resolve_crop,
)
from recslot.cropdetect import METHODS as DETECT_METHODS
from recslot.cropdetect import CropDetector, DetectError
from recslot.detect import Detection, IgnoreReporter, detect_recording
from recslot.ffrecord import CaptureOptions, FfmpegRecorder
from recslot.helptext import Parser
from recslot.home import hide_home
from recslot.hotkey import Hotkey, HotkeyError, parse_hotkey
from recslot.i18n import (
    LANGUAGES,
    LanguageError,
    catalog,
    choose_language,
    peek_language,
    set_language,
    system_language,
    t,
)
from recslot.links import with_link
from recslot.log import EventLogger
from recslot.notify import (
    ENV_WEBHOOK_URL,
    DiscordNotifier,
    DryRunNotifier,
    Notification,
    Notifier,
    NotifyError,
    Poster,
    resolve_settings,
    urllib_post,
)
from recslot.portal import TokenStore, on_wayland
from recslot.power import prevent_sleep
from recslot.processes import launchers
from recslot.prompt import ConsolePrompter, Prompter
from recslot.reveal import select_in_explorer
from recslot.runner import DirectRecorder, Outcome, Runner, RunOptions
from recslot.schedule import (
    ScheduleError,
    format_timedelta,
    parse_duration,
    parse_margin,
    parse_time_of_day,
    resolve_schedule,
)
from recslot.sckrecord import ScreenCaptureKitRecorder, check_allowed, mac_screen
from recslot.screens import Display, Window, WindowTarget, list_displays, list_windows
from recslot.sender import (
    HotkeyBlockedError,
    KeySender,
    UnsupportedPlatformError,
    create_sender,
)
from recslot.settings import save_crop_preset, with_saved
from recslot.state import (
    AlreadyRunningError,
    ProcessChecker,
    RunState,
    StateError,
    StateStore,
    Status,
    is_process_alive,
)
from recslot.watch import RecordingWatch
from recslot.waylandrecord import WaylandRecorder
from recslot.windowchoice import choose, matching, renew, table, target_of
from recslot.x11record import X11Recorder

EXIT_ERROR = 1
STOP_CONFIRM_TIMEOUT = 5.0
STOP_POLL_INTERVAL = 0.1
CANCEL_WAIT_SECONDS = 10.0  # for the cancelled crop jobs to end their ffmpeg


class UsageError(ValueError):
    pass


def _on_a_mac() -> bool:
    return recorders() == (SCREENCAPTUREKIT,)


def _on_linux() -> bool:
    return recorders() == (FFMPEG,)


def _with_hotkey() -> bool:
    return NVIDIA in recorders()


def _help(name: str, **values: object) -> str:
    """The help for an option, in the words for a Mac or Linux if there are any."""
    key = f"cli.help_{'mac' if _on_a_mac() else 'linux'}.{name}"
    if _with_hotkey() or key not in catalog("en"):
        return t(f"cli.help.{name}", **values)
    paths = {"config": default_config_path, "watch_dir": lambda: RecorderConfig().save_folder}
    if name in paths:
        values["path"] = hide_home(str(paths[name]())).replace("%", "%%")
    return t(key, **values)


def _help_windows(name: str, **values: object) -> str:
    """The help for an option that only Windows needs: other systems do not show it."""
    return _help(name, **values) if _with_hotkey() else argparse.SUPPRESS


def _help_mac(name: str) -> str:
    """The help for an option that only a Mac has."""
    return _help(name) if _on_a_mac() else argparse.SUPPRESS


def _help_linux(name: str) -> str:
    """The help for an option that only Linux has."""
    return _help(name) if _on_linux() else argparse.SUPPRESS


def build_parser() -> argparse.ArgumentParser:
    description = t("cli.description") if _with_hotkey() else _help("description")
    parser = Parser(prog="recslot", description=description)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--config", type=Path, help=_help("config"))
    parser.add_argument("--lang", choices=LANGUAGES, help=_help("lang"))
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    run = sub.add_parser("run", help=_help("run"))
    start = run.add_mutually_exclusive_group(required=True)
    start.add_argument("--start", metavar="HH:MM[:SS]", help=_help("start"))
    start.add_argument("--now", action="store_true", help=_help("now"))
    stop = run.add_mutually_exclusive_group(required=True)
    stop.add_argument("--end", metavar="HH:MM[:SS]", help=_help("end"))
    stop.add_argument("--duration", metavar="DURATION", help=_help("duration"))
    run.add_argument("--hotkey", help=_help_windows("hotkey", default=DEFAULT_HOTKEY))
    run.add_argument("--stop-hotkey", help=_help_windows("stop_hotkey"))
    run.add_argument("--recorder", choices=recorders(), help=_help("recorder"))
    what = run.add_mutually_exclusive_group()
    # Without a title the window is chosen from a list.
    what.add_argument("--window", metavar="TITLE", nargs="?", const="", help=_help("window"))
    what.add_argument("--display", type=int, metavar="NUMBER", help=_help("display"))
    run.add_argument("--sound", action=argparse.BooleanOptionalAction, help=_help("sound"))
    run.add_argument("--mute", action=argparse.BooleanOptionalAction, help=_help_mac("mute"))
    run.add_argument("--choose-screen", action="store_true", help=_help_linux("choose_screen"))
    # The GUI sets it to the window chosen from its list, which a title may not tell apart.
    run.set_defaults(window_target=None)
    run.add_argument("--watch-dir", type=Path, metavar="PATH", help=_help("watch_dir"))
    run.add_argument("--output", type=Path, metavar="DIR", help=_help("output"))
    run.add_argument("--yes", action="store_true", help=_help_windows("yes"))
    run.add_argument("--dry-run", action="store_true", help=_help("dry_run"))
    run.add_argument(
        "--lead", type=int, metavar="SECONDS", help=_help("lead", default=DEFAULT_LEAD)
    )
    run.add_argument("--margin", metavar="DURATION", help=_help("margin"))
    run.add_argument("--log-file", type=Path, metavar="PATH", help=_help("log_file"))
    run.add_argument("--no-notify", action="store_true", help=_help("no_notify"))
    run.add_argument("--crop", metavar="PRESET|auto", help=_help("run_crop"))
    run.add_argument("--resize-width", type=int, metavar="PIXELS", help=_help("run_resize_width"))

    stop_cmd = sub.add_parser("stop", help=_help("stop"))
    stop_cmd.add_argument("--force", action="store_true", help=_help_windows("force"))

    sub.add_parser("gui", help=_help("gui"))

    notify = sub.add_parser("notify", help=_help("notify"))
    notify_sub = notify.add_subparsers(dest="notify_command", required=True, metavar="ACTION")
    notify_sub.add_parser("test", help=_help("notify_test"))

    crop = sub.add_parser("crop", help=_help("crop"), description=_help("crop_description"))
    crop.add_argument("input", type=Path, help=_help("input"))
    crop.add_argument(
        "-c",
        "--crop",
        required=True,
        metavar="W:H:X:Y|PRESET|auto",
        help=_help("crop_rect"),
    )
    crop.add_argument(
        "-w", "--resize-width", type=int, metavar="PIXELS", help=_help("crop_resize_width")
    )
    _add_encode_arguments(crop, BATCH_FOLDER)

    resize = sub.add_parser("resize", help=_help("resize"), description=_help("resize_description"))
    resize.add_argument("input", type=Path, help=_help("input"))
    resize.add_argument(
        "-w", "--resize-width", type=int, metavar="PIXELS", help=_help("resize_width")
    )
    _add_encode_arguments(resize, RESIZE_FOLDER)

    detect = sub.add_parser(
        "detect-crop", help=_help("detect"), description=_help("detect_description")
    )
    detect.add_argument("input", type=Path, help=_help("detect_input"))
    detect.add_argument(
        "--method", action="append", choices=DETECT_METHODS, help=_help("detect_method")
    )
    detect.add_argument("--start", type=float, metavar="SECONDS", help=_help("detect_start"))
    detect.add_argument("--end", type=float, metavar="SECONDS", help=_help("detect_end"))
    detect.add_argument("--preview", type=Path, metavar="PNG", help=_help("preview"))
    detect.add_argument("--no-preview", action="store_true", help=_help("no_preview"))
    detect.add_argument("--save-masks", action="store_true", help=_help("save_masks"))
    detect.add_argument("--save-preset", metavar="NAME", help=_help("save_preset"))

    sub.add_parser("windows", help=_help("windows"))

    sub.add_parser("show", help=_help("show"))

    status = sub.add_parser("status", help=_help("status"))
    status.add_argument("--watch-dir", type=Path, metavar="PATH", help=_help("status_watch_dir"))
    return parser


def _add_encode_arguments(parser: argparse.ArgumentParser, folder: str) -> None:
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        metavar="PATH",
        help=_help("encode_output", folder=folder),
    )
    parser.add_argument(
        "--crf", type=int, default=DEFAULT_CRF, help=_help("crf", default=DEFAULT_CRF)
    )
    parser.add_argument(
        "--nvenc-preset",
        default=DEFAULT_NVENC_PRESET,
        metavar="p1-p7",
        help=_help_windows("nvenc_preset", default=DEFAULT_NVENC_PRESET),
    )
    parser.add_argument("--method", choices=METHODS, default="auto", help=_help("encode_method"))
    parser.add_argument("-y", "--overwrite", action="store_true", help=_help("overwrite"))


# --------------------------------------------------------------------- helpers


def resolve_hotkeys(
    cli_hotkey: str | None, cli_stop_hotkey: str | None, config: Config
) -> tuple[Hotkey, Hotkey]:
    """Apply precedence: CLI over config; the stop key follows the start key unless set."""
    hotkey_text = cli_hotkey or config.hotkey or DEFAULT_HOTKEY
    if cli_stop_hotkey:
        stop_text = cli_stop_hotkey
    elif cli_hotkey:
        stop_text = cli_hotkey
    else:
        stop_text = config.stop_hotkey or hotkey_text
    return parse_hotkey(hotkey_text), parse_hotkey(stop_text)


GalleryReader = Callable[[], Path | None]


def resolve_watch_dir(
    cli_watch_dir: Path | None, config: Config, gallery_reader: GalleryReader
) -> tuple[Path | None, str]:
    """Pick the recorder's folder: --watch-dir, then NVIDIA App's setting, then config.toml."""
    if cli_watch_dir is not None:
        return cli_watch_dir, "--watch-dir"
    gallery = gallery_reader()
    if gallery is not None:
        return gallery, "NVIDIA App gallery location"
    if config.watch_dir is not None:
        return config.watch_dir, "config.toml"
    return None, ""


def resolve_recorder(args: argparse.Namespace, config: Config) -> str:
    """Pick the recorder: --recorder, what only ffmpeg can do, then config.toml.

    A Mac and Linux have one recorder, which can record windows and displays.
    """
    only_ffmpeg = (
        args.window is not None or args.window_target is not None or args.display is not None
    )
    if only_ffmpeg and args.recorder == NVIDIA:
        raise UsageError(t("cli.error.needs_ffmpeg"))
    if args.display is not None and args.display < 1:
        raise UsageError(t("cli.error.display"))
    if args.choose_screen and not on_wayland():
        raise UsageError(t("cli.error.choose_screen"))
    if _on_a_mac():
        return SCREENCAPTUREKIT
    if args.mute:
        raise UsageError(t("cli.error.mute"))
    if on_wayland() and (args.window or args.display is not None):
        raise UsageError(t("cli.error.wayland"))
    return args.recorder or (FFMPEG if only_ffmpeg else config.recorder.name)


def resolve_save_folder(cli_watch_dir: Path | None, config: Config) -> tuple[Path, str]:
    """Where recslot saves what it records itself: --watch-dir, config.toml, then the default."""
    if cli_watch_dir is not None:
        return cli_watch_dir, "--watch-dir"
    return config.recorder.save_folder, "config.toml" if config.recorder.folder else "default"


def _no_gallery() -> Path | None:
    return None


def _fmt(value: object) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else "-"  # type: ignore[attr-defined]


# -------------------------------------------------------------------- commands


USER_ERRORS = (
    CaptureError,
    CropError,
    DetectError,
    NotifyError,
    ConfigError,
    HotkeyError,
    ScheduleError,
    StateError,
    UnsupportedPlatformError,
    UsageError,
    LanguageError,
)


def recording_detector(
    config: Config, on_ignore: IgnoreReporter | None = None
) -> Callable[[Path | None], Detection]:
    """The recording check with the ``[detect]`` settings (NVIDIA App by default)."""
    return functools.partial(
        detect_recording, recorder=config.detect.recorder(), on_ignore=on_ignore
    )


def build_runner(
    args: argparse.Namespace,
    config: Config,
    *,
    clock: Clock,
    store: StateStore,
    stdout: TextIO | None = None,
    prompter: Prompter | None = None,
    gallery_reader: GalleryReader | None = None,
    environ: Mapping[str, str] | None = None,
    crop_queue: CropQueue | None = None,
) -> Runner:
    """Validate ``run`` arguments and build the Runner (shared by the CLI and the GUI).

    The GUI passes its own long-lived ``crop_queue``; otherwise one is made when
    cropping is asked for, and the caller waits for it (``runner.crop_queue``).
    """
    duration = parse_duration(args.duration) if args.duration else None
    if args.margin is not None:
        margin = parse_margin(args.margin)
    else:
        margin = config.margin if config.margin is not None else timedelta(0)
    schedule = resolve_schedule(
        clock.now(),
        start=parse_time_of_day(args.start) if args.start else None,
        start_now=args.now,
        end=parse_time_of_day(args.end) if args.end else None,
        duration=duration,
        margin=margin,
    )
    hotkey, stop_hotkey = resolve_hotkeys(args.hotkey, args.stop_hotkey, config)
    lead = args.lead if args.lead is not None else config.lead
    lead = DEFAULT_LEAD if lead is None else lead
    if lead < 0:
        raise UsageError(t("cli.error.lead"))
    read_gallery = gallery_reader or capture.read_gallery_dir
    recorder = resolve_recorder(args, config)
    records_itself = recorder != NVIDIA
    if records_itself:
        watch_dir, watch_dir_source = resolve_save_folder(args.watch_dir, config)
        read_gallery = _no_gallery
    else:
        watch_dir, watch_dir_source = resolve_watch_dir(args.watch_dir, config, read_gallery)
    # --watch-dir only tells recslot where the recorder saves; it cannot change that.
    cli_watch_dir: Path | None = args.watch_dir
    gallery = read_gallery() if cli_watch_dir is not None else None
    mismatch = (
        cli_watch_dir is not None and gallery is not None and not _is_inside(gallery, cli_watch_dir)
    )
    if args.output is not None and watch_dir is None:
        raise UsageError(t("cli.error.output_needs_watch_dir"))

    crop_plan, crop_skipped = resolve_crop_plan(args.crop, config, args.resize_width)
    if crop_plan is not None and watch_dir is None:
        raise UsageError(t("cli.error.crop_needs_watch_dir"))

    logger = EventLogger(clock, stdout, args.log_file)
    if mismatch:
        logger.event(
            "WARN",
            f"--watch-dir {hide_home(str(args.watch_dir))} does not hold the folder NVIDIA App "
            f"saves to ({hide_home(str(gallery))}); recordings will not be found there. "
            "recslot cannot change where NVIDIA App saves: change it in NVIDIA App (Alt+Z), "
            "or use --output to move recordings",
        )
    settings = (
        None
        if args.no_notify
        else resolve_settings(config.discord, _notify_environ() if environ is None else environ)
    )
    notifier: Notifier | None = None
    if settings is not None and args.dry_run:
        notifier = DryRunNotifier(settings, lambda message: logger.event("NOTIFY", message))
    elif settings is not None:
        notifier = DiscordNotifier(
            settings,
            on_error=lambda message: logger.event(
                "WARN", f"Discord notification failed: {message}"
            ),
        )

    # Without NVIDIA App recslot starts the recording itself: no hotkey is ever sent then.
    sender = create_sender(args.dry_run or records_itself)
    direct: DirectRecorder | None = None
    capture_text = ""
    if records_itself:
        assert watch_dir is not None
        wanted = CaptureOptions(
            window=args.window_target or (WindowTarget(args.window) if args.window else None),
            display=args.display or 0,
            sound=config.recorder.sound if args.sound is None else args.sound,
            mute=config.recorder.mute if args.mute is None else args.mute,
            region=crop_plan.rect if crop_plan is not None else None,
        )
        if recorder == SCREENCAPTUREKIT:
            direct = ScreenCaptureKitRecorder(wanted, watch_dir)
        elif on_wayland():
            if args.choose_screen:
                TokenStore().forget()
            direct = WaylandRecorder(wanted, watch_dir)
        elif _on_linux():
            direct = X11Recorder(wanted, watch_dir)
        else:
            direct = FfmpegRecorder(wanted, watch_dir)
        capture_text = wanted.describe()
    options = RunOptions(
        schedule=schedule,
        hotkey=hotkey,
        stop_hotkey=stop_hotkey,
        watch_dir=watch_dir,
        assume_yes=args.yes,
        dry_run=args.dry_run,
        lead=lead,
        watch_dir_source=watch_dir_source,
        output_dir=args.output,
        notify_target=settings.describe() if settings is not None else "",
        crop=crop_plan,
        crop_skipped=crop_skipped,
        capture=capture_text,
    )
    if crop_plan is not None and crop_queue is None:
        crop_queue = CropQueue()
    return Runner(
        options,
        sender=sender,
        clock=clock,
        store=store,
        logger=logger,
        prompter=prompter if prompter is not None else ConsolePrompter(stream=stdout),
        detector=recording_detector(
            config,
            lambda path, writers: logger.event(
                "DETECT",
                f"ignored {path.name}: it grows, but {', '.join(writers) or 'no program'}"
                " writes it, not the recorder",
            ),
        ),
        is_alive=is_process_alive,
        pid=os.getpid(),
        keep_awake=prevent_sleep,
        notifier=notifier,
        crop_queue=crop_queue,
        watcher=functools.partial(RecordingWatch, recorder=config.detect.recorder()),
        direct=direct,
    )


def resolve_crop_plan(
    preset: str | None, config: Config, width: int | None = None
) -> tuple[CropPlan | None, str]:
    """Return (plan, why the crop is skipped) for ``--crop`` and ``--resize-width``.

    Each works alone or together. A crop with no presets registered is skipped (the
    recording, and a resize if asked for, still run).
    """
    if width is not None and width < 2:
        raise UsageError(t("cli.error.resize_width"))
    rect = None
    skipped = ""
    if preset == AUTO_CROP:
        return CropPlan(AUTO_CROP, None, width, auto=True), skipped
    if preset:
        presets = config.crop.presets
        if not presets:
            skipped = (
                f"crop preset {preset!r} requested but no presets are registered in "
                "config.toml [crop.presets]; not cropping"
            )
            preset = ""
        elif preset not in presets:
            known = ", ".join(sorted(presets))
            raise UsageError(t("cli.error.unknown_preset", preset=repr(preset), known=known))
        else:
            rect = presets[preset]
    if rect is None and not width:
        return None, skipped
    return CropPlan(preset or "", rect, width), skipped


def open_windows() -> tuple[list[Window], frozenset[int]]:
    """The windows that can be recorded, and the programs that started recslot."""
    if _on_a_mac():
        screen = mac_screen()
        check_allowed(screen)
        return screen.windows(), screen.launchers()
    return (x11.list_windows() if _on_linux() else list_windows()), launchers()


def open_displays() -> list[Display]:
    if _on_a_mac():
        return mac_screen().displays()
    return x11.list_displays() if _on_linux() else list_displays()


def choose_window(
    args: argparse.Namespace,
    *,
    stdout: TextIO | None = None,
    look: Callable[[], tuple[list[Window], frozenset[int]]] = open_windows,
    interactive: bool | None = None,
    ask: Callable[[str], str] = input,
) -> bool:
    """Settle which window ``--window`` means; False if the user chose none."""
    words: str = args.window
    if on_wayland():
        args.window_target = WindowTarget("")  # the dialog of the desktop asks which one
        return True
    if words and args.dry_run:
        return True
    windows, started_by = look()
    found = matching(windows, words, started_by)
    if words and not found:
        return True  # it may be opened until the recording starts, and is looked for then

    def renewed(shown: Sequence[Window]) -> list[Window]:
        now, _ = look()
        return renew(shown, now, words, started_by)

    chosen = choose(
        found,
        words,
        interactive=ConsolePrompter().interactive if interactive is None else interactive,
        ask=ask,
        echo=functools.partial(_echo, file=stdout or sys.stdout),
        pick=functools.partial(picker.pick, renew=renewed)
        if interactive is None and picker.available()
        else None,
    )
    if chosen is None:
        return False
    args.window_target = target_of(chosen, words)
    return True


def cmd_run(
    args: argparse.Namespace,
    config: Config,
    *,
    clock: Clock | None = None,
    store: StateStore | None = None,
    stdout: TextIO | None = None,
    gallery_reader: GalleryReader | None = None,
) -> int:
    clock = clock or SystemClock()
    store = store or StateStore()
    resolve_recorder(args, config)  # a wrong choice of recorder is reported before the list
    by_words = args.window is not None and args.window_target is None
    if by_words and not choose_window(args, stdout=stdout):
        _echo(t("cli.choose.cancelled"), file=stdout or sys.stdout)
        return Outcome.CANCELLED.exit_code
    runner = build_runner(
        args, config, clock=clock, store=store, stdout=stdout, gallery_reader=gallery_reader
    )
    try:
        outcome = runner.run()
    except AlreadyRunningError as exc:
        _print_err(t("cli.error.prefix", error=exc))
        _print_err(_describe_state(exc.state, clock))
        return EXIT_ERROR
    queue = runner.crop_queue
    if queue is not None and queue.pending:
        # The run is over (another one may start); stay only for the crops.
        _echo(t("cli.crop_waiting", count=queue.pending), file=stdout or sys.stdout)
        try:
            queue.wait()
        except KeyboardInterrupt:
            # Without this the ffmpeg of the running job outlives recslot.
            queue.cancel_all()
            queue.wait(timeout=CANCEL_WAIT_SECONDS)
            return 130
        runner.close_notifications()
    return outcome.exit_code


def cmd_stop(
    args: argparse.Namespace,
    config: Config,
    *,
    store: StateStore | None = None,
    is_alive: ProcessChecker = is_process_alive,
    sender_factory: Callable[[], KeySender] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
    timeout: float = STOP_CONFIRM_TIMEOUT,
) -> int:
    store = store or StateStore()
    state = store.active_state(is_alive)
    if state is None:
        _echo(t("cli.no_run"))
        if not args.force or not _with_hotkey():
            if _with_hotkey():
                _echo(t("cli.stop.use_force"))
            return EXIT_ERROR
        _, stop_hotkey = resolve_hotkeys(None, None, config)
        sender = sender_factory() if sender_factory else create_sender(dry_run=False)
        try:
            sender.send(stop_hotkey)
        except HotkeyBlockedError as exc:
            # Not retried: a second toggle could start the recording again.
            _print_err(t("cli.stop.blocked", reason=exc.reason()))
            _print_err(t("cli.stop.partly_sent" if exc.key_reached else "cli.stop.blocked_hint"))
            return EXIT_ERROR
        _echo(t("cli.stop.sent", hotkey=stop_hotkey.text))
        return 0

    store.request_stop()
    _echo(t("cli.stop.requested", pid=state.pid, status=state.status))
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if store.active_state(is_alive) is None or not is_alive(state.pid):
            # Report based on the state at the time of the request: that is what
            # decided whether a hotkey had to be sent.
            if state.status is Status.WAITING:
                _echo(t("cli.stop.cancelled"))
            else:
                key = "stopped" if state.stop_hotkey else "stopped_ffmpeg"
                _echo(t(f"cli.stop.{key}", hotkey=state.stop_hotkey))
            return 0
        sleep(STOP_POLL_INTERVAL)
    _echo(t("cli.stop.timeout", pid=state.pid, seconds=f"{timeout:g}"), file=sys.stderr)
    return EXIT_ERROR


def cmd_windows() -> int:
    """List what ``--window`` and ``--display`` can choose."""
    if on_wayland():
        _echo(t("cli.windows.wayland"))
        return 0
    windows, _ = open_windows()
    displays = open_displays()
    _echo(t("cli.windows.displays"))
    for display in displays:
        key = "cli.windows.main_display" if display.primary else "cli.windows.display"
        _echo("  " + t(key, number=display.number, width=display.width, height=display.height))
    _echo(t("cli.windows.windows"))
    columns = shutil.get_terminal_size().columns if picker.positions_work() else 0
    for line in table(matching(windows, ""), columns):
        _echo(line)
    return 0


def cmd_status(
    args: argparse.Namespace,
    config: Config,
    *,
    clock: Clock | None = None,
    store: StateStore | None = None,
    is_alive: ProcessChecker = is_process_alive,
    detector: Callable[[Path | None], Detection] | None = None,
    gallery_reader: GalleryReader | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    clock = clock or SystemClock()
    detector = detector or recording_detector(config)
    store = store or StateStore()
    try:
        raw = store.read()
    except StateError as exc:
        raw = None
        _echo(t("cli.warning", error=exc))
    state = raw if raw is not None and is_alive(raw.pid) else None
    if state is None:
        _echo(t("cli.no_run"))
        if raw is not None:
            _echo(t("cli.status.stale", pid=raw.pid))
    else:
        _echo(_describe_state(state, clock))

    watch_dir, source = resolve_watch_dir(
        args.watch_dir, config, gallery_reader or capture.read_gallery_dir
    )
    # A run without a hotkey records by itself: the check looks for NVIDIA App.
    records_itself = not _with_hotkey() or (state is not None and state.records_itself)
    if watch_dir is not None and not records_itself:
        detection = detector(watch_dir)
        _echo(t("cli.status.recording", path=watch_dir, source=source, state=detection))
        recording = state is not None and state.status is Status.RECORDING
        if recording and detection is Detection.NOT_DETECTED:
            _echo(t("cli.status.not_recording"))
    _echo(t("cli.status.notifications", value=describe_notifications(config, environ)))
    return 0


def _notify_environ() -> Mapping[str, str]:
    """The environment; on a Mac with the webhook URL from the keychain, if it has none."""
    return with_saved([ENV_WEBHOOK_URL]) if _on_a_mac() else os.environ


def describe_notifications(config: Config, environ: Mapping[str, str] | None = None) -> str:
    try:
        settings = resolve_settings(
            config.discord, _notify_environ() if environ is None else environ
        )
    except NotifyError as exc:
        return t("cli.error.prefix", error=exc)
    if settings is None:
        return t("cli.status.notify_off")
    return settings.describe()


def cmd_notify(
    args: argparse.Namespace,
    config: Config,
    *,
    environ: Mapping[str, str] | None = None,
    post: Poster | None = None,
) -> int:
    settings = resolve_settings(config.discord, _notify_environ() if environ is None else environ)
    if settings is None:
        _print_err(t("cli.error.no_webhook"))
        return EXIT_ERROR
    notifier = DiscordNotifier(settings, post=post or urllib_post)
    notifier.deliver(
        Notification(
            "complete",
            t("notify.test.title"),
            # Code formatting keeps Discord from turning the masked URL into a link.
            (
                (t("notify.field.destination"), f"`{settings.masked_url}`"),
                (t("notify.field.events"), settings.event_list),
            ),
            t("notify.test.body"),
            timestamp=SystemClock().now(),
        )
    )
    _echo(t("cli.notify.sent", url=settings.masked_url))
    return 0


def cmd_crop(args: argparse.Namespace, config: Config, *, cropper: Cropper | None = None) -> int:
    """Crop only, unless -w asks for a resize in the same pass."""
    detect = args.crop == AUTO_CROP
    rect = None if detect else resolve_crop(args.crop, config.crop.presets)
    width = args.resize_width
    if width is not None and width < 2:
        raise UsageError(t("cli.error.resize_width"))
    suffix = output_suffix(True, width)
    pairs = plan_outputs(args.input, args.output, args.overwrite, suffix, BATCH_FOLDER)
    shown = t("cli.crop.auto") if detect else str(rect)
    resize = t("cli.crop.and_resize", width=width) if width else ""
    _echo(t("cli.crop.plan", rect=shown, resize=resize))
    return _process(args, pairs, rect, width, cropper or Cropper(), detect)


def cmd_resize(args: argparse.Namespace, config: Config, *, cropper: Cropper | None = None) -> int:
    width = args.resize_width if args.resize_width is not None else config.resize.width
    if width is None:
        raise UsageError(t("cli.error.no_width"))
    if width < 2:
        raise UsageError(t("cli.error.resize_width"))
    pairs = plan_outputs(
        args.input, args.output, args.overwrite, RESIZE_SUFFIX, RESIZE_FOLDER, file_in_folder=True
    )
    _echo(t("cli.resize.plan", width=width))
    return _process(args, pairs, None, width, cropper or Cropper())


DETECT_PREVIEW_SUFFIX = "_detect"


def cmd_detect_crop(
    args: argparse.Namespace, config: Config, *, detector: CropDetector | None = None
) -> int:
    """Print the detected rectangle, how it was found, and write a preview image."""
    if not args.input.is_file():
        raise UsageError(t("cli.error.not_a_file", path=args.input))
    if args.save_preset is not None:
        check_preset_name(args.save_preset)
    detector = detector or CropDetector()
    _echo(t("cli.detect.input", path=args.input))
    found = detector.detect(args.input, args.method or DETECT_METHODS, args.start, args.end)
    _echo(
        t(
            "cli.detect.video",
            width=found.size.width,
            height=found.size.height,
            seconds=f"{found.size.duration:.1f}",
        )
    )
    for attempt in found.attempts:
        mark = "ok" if attempt.accepted else "--"
        rect = str(attempt.rect) if attempt.rect else "none"
        _echo(f"  [{mark}] {attempt.method:<8} {rect}: {attempt.reason}")
        if args.save_masks and attempt.mask is not None:
            mask_path = args.input.with_name(f"{args.input.stem}_mask_{attempt.method}.png")
            mask_path.write_bytes(attempt.mask.png())
            _echo(f"           mask: {mask_path}")
    rect = found.rect
    if rect is None:
        _print_err(t("cli.error.no_rect"))
        return EXIT_ERROR
    _echo(t("cli.detect.result", rect=rect, method=found.method))
    if not args.no_preview:
        preview = args.preview or args.input.with_name(
            args.input.stem + DETECT_PREVIEW_SUFFIX + ".png"
        )
        if detector.preview(args.input, rect, preview, found.size):
            _echo(t("cli.detect.preview", path=preview), link=preview)
        else:
            _print_err(t("cli.detect.preview_failed", path=preview))
    if args.save_preset is not None:
        path = args.config or default_config_path()
        save_crop_preset(path, args.save_preset, f"{rect.width}:{rect.height}:{rect.x}:{rect.y}")
        _echo(t("cli.detect.saved", name=repr(args.save_preset), path=path))
    return 0


def _process(
    args: argparse.Namespace,
    pairs: list[tuple[Path, Path]],
    rect: CropRect | None,
    width: int | None,
    cropper: Cropper,
    detect: bool = False,
) -> int:
    failed = 0
    for index, (source, output) in enumerate(pairs, start=1):
        prefix = f"[{index}/{len(pairs)}] " if len(pairs) > 1 else ""
        _echo(f"{prefix}{source} -> {output}")
        job = CropJob(source, output, rect, width, args.crf, args.nvenc_preset, detect)
        try:
            ok = cropper.run(job, args.method)
        except (OutsideVideoError, NoCropFoundError) as exc:  # this file only
            _print_err(t("cli.error.prefix", error=exc))
            ok = False
        if not ok:
            failed += 1
            _print_err(t("cli.error.not_processed", path=source))
        else:
            StateStore().remember_video(output)
            _echo(t("cli.saved", path=output), link=output)
    if len(pairs) > 1:
        _echo(t("cli.finished", done=len(pairs) - failed, failed=failed))
    return EXIT_ERROR if failed else 0


def cmd_show(*, store: StateStore | None = None) -> int:
    """Open the folder of the last finished video with the video selected, as the GUI does.

    On Linux only the folder is opened. The video itself is never opened.
    """
    from recslot.gui.session import reveal_command, start_file_manager  # needs no Flet

    video = (store or StateStore()).last_video()
    if video is None:
        _print_err(t("cli.show.none"))
        return EXIT_ERROR
    command = reveal_command(str(video))
    if command is None:
        _print_err(t("cli.show.no_folder", path=video))
        return EXIT_ERROR
    if not (video.is_file() and select_in_explorer(str(video))):  # Explorer: Windows only
        start_file_manager(command)
    if video.is_file():
        _echo(str(video))
        return 0
    _print_err(t("cli.show.gone", path=video))
    return EXIT_ERROR


def _describe_state(state: RunState, clock: Clock) -> str:
    now = clock.now()
    if state.status is Status.WAITING:
        remaining = t("cli.state.starts_in", time=format_timedelta(state.start_at - now))
    else:
        remaining = t("cli.state.stops_in", time=format_timedelta(state.stop_at - now))
    lines = [
        t("cli.state.status", value=state.status),
        t("cli.state.recorder", value=state.describe_recorder()),
        t("cli.state.pid", value=state.pid),
        t("cli.state.start_at", value=_fmt(state.start_at)),
    ]
    if state.recording_started_at is not None:
        lines.append(t("cli.state.started", value=_fmt(state.recording_started_at)))
    lines += [
        t("cli.state.stop_at", value=_fmt(state.stop_at)),
        t("cli.state.remaining", value=remaining),
    ]
    if state.hotkey:  # none with ffmpeg
        lines.append(t("cli.state.hotkey", value=state.hotkey, stop=state.stop_hotkey))
    return "\n".join(lines)


def _echo(message: str, file: TextIO | None = None, link: Path | None = None) -> None:
    """``print`` with the home folder shown as %USERPROFILE% (paths are common here).

    ``link`` is a path in ``message`` that a click in the terminal shows in its folder.
    """
    print(with_link(hide_home(message), link, file or sys.stdout), file=file)


def _is_inside(folder: Path, parent: Path) -> bool:
    """Whether ``folder`` is ``parent`` or inside it."""
    try:
        return folder.resolve().is_relative_to(parent.resolve())
    except OSError:
        return True  # cannot tell: do not warn


def _print_err(message: str) -> None:
    _echo(message, file=sys.stderr)


def _startup_language(argv: list[str]) -> str:
    """The language for this run, chosen before the parser is built (its help is translated).

    A bad value falls back to the Windows language here; argparse (``--lang``) or
    the config check reports it properly afterwards.
    """
    config_path = None
    for index, arg in enumerate(argv):
        if arg == "--config" and index + 1 < len(argv):
            config_path = Path(argv[index + 1])
        elif arg.startswith("--config="):
            config_path = Path(arg.split("=", 1)[1])
    try:
        config_language = load_config(config_path).language
    except (ConfigError, OSError):
        config_language = None
    try:
        return choose_language(peek_language(argv), os.environ, config_language)
    except LanguageError:
        return system_language()


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    set_language(_startup_language(argv))
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        # Checked again so that a bad RECSLOT_LANG is reported instead of ignored.
        choose_language(args.lang, os.environ, config.language)
        if args.command == "run":
            return cmd_run(args, config)
        if args.command == "stop":
            return cmd_stop(args, config)
        if args.command == "notify":
            return cmd_notify(args, config)
        if args.command == "crop":
            return cmd_crop(args, config)
        if args.command == "resize":
            return cmd_resize(args, config)
        if args.command == "detect-crop":
            return cmd_detect_crop(args, config)
        if args.command == "windows":
            return cmd_windows()
        if args.command == "show":
            return cmd_show()
        if args.command == "gui":
            from recslot.gui import main as gui_main

            return gui_main(args.config, args.lang)
        return cmd_status(args, config)
    except USER_ERRORS as exc:
        _print_err(t("cli.error.prefix", error=exc))
        return EXIT_ERROR
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        _print_err(t("cli.error.prefix", error=exc))
        return EXIT_ERROR
