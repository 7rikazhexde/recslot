"""Command-line entry point: ``recslot run``, ``recslot stop`` and ``recslot status``."""

import argparse
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from typing import TextIO

from recslot import __version__, nvidia
from recslot.clock import Clock, SystemClock
from recslot.config import (
    DEFAULT_HOTKEY,
    DEFAULT_LEAD,
    Config,
    ConfigError,
    default_config_path,
    load_config,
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
from recslot.detect import Detection, detect_recording
from recslot.home import hide_home
from recslot.hotkey import Hotkey, HotkeyError, parse_hotkey
from recslot.log import EventLogger
from recslot.notify import (
    DiscordNotifier,
    DryRunNotifier,
    Notification,
    Notifier,
    NotifyError,
    Poster,
    resolve_settings,
    urllib_post,
)
from recslot.power import prevent_sleep
from recslot.prompt import ConsolePrompter, Prompter
from recslot.runner import Runner, RunOptions
from recslot.schedule import (
    ScheduleError,
    format_timedelta,
    parse_duration,
    parse_margin,
    parse_time_of_day,
    resolve_schedule,
)
from recslot.sender import KeySender, UnsupportedPlatformError, create_sender
from recslot.settings import save_crop_preset
from recslot.state import (
    AlreadyRunningError,
    ProcessChecker,
    RunState,
    StateError,
    StateStore,
    Status,
    is_process_alive,
)

EXIT_ERROR = 1
STOP_CONFIRM_TIMEOUT = 5.0
STOP_POLL_INTERVAL = 0.1


class UsageError(ValueError):
    pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recslot",
        description="Schedule screen recordings by sending start/stop hotkeys at given times.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config", type=Path, help="config file (default: %%APPDATA%%\\recslot\\config.toml)"
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    run = sub.add_parser("run", help="schedule a recording and wait for it")
    start = run.add_mutually_exclusive_group(required=True)
    start.add_argument("--start", metavar="HH:MM[:SS]", help="start time (local time)")
    start.add_argument("--now", action="store_true", help="start recording immediately")
    stop = run.add_mutually_exclusive_group(required=True)
    stop.add_argument(
        "--end", metavar="HH:MM[:SS]", help="stop time (taken as next day if not after start)"
    )
    stop.add_argument("--duration", metavar="DURATION", help="recording length: 90m, 1h30m, 45s")
    run.add_argument("--hotkey", help=f"hotkey for start/stop (default: {DEFAULT_HOTKEY})")
    run.add_argument("--stop-hotkey", help="hotkey for stop (default: same as --hotkey)")
    run.add_argument(
        "--watch-dir",
        type=Path,
        metavar="PATH",
        help="folder the recorder saves to (default: NVIDIA App gallery location, "
        "then watch_dir in config.toml)",
    )
    run.add_argument(
        "--output",
        type=Path,
        metavar="DIR",
        help="move the finished recording from the recorder's folder to DIR",
    )
    run.add_argument(
        "--yes", action="store_true", help="continue without asking if already recording"
    )
    run.add_argument("--dry-run", action="store_true", help="log instead of sending hotkeys")
    run.add_argument(
        "--lead", type=int, metavar="SECONDS", help=f"countdown length (default: {DEFAULT_LEAD})"
    )
    run.add_argument(
        "--margin",
        metavar="DURATION",
        help="send the start key this much earlier and the stop key this much later "
        "(seconds such as 2 or 1.5, or a duration such as 2s; default 0)",
    )
    run.add_argument("--log-file", type=Path, metavar="PATH", help="also append log to a file")
    run.add_argument(
        "--no-notify", action="store_true", help="do not send Discord notifications for this run"
    )
    run.add_argument(
        "--crop",
        metavar="PRESET|auto",
        help="after recording, crop the new recordings with this preset from [crop.presets] "
        "in config.toml (in the background; with no presets registered, no crop is done), "
        "or 'auto' to detect the rectangle in each recording (see detect-crop)",
    )
    run.add_argument(
        "--resize-width",
        type=int,
        metavar="PIXELS",
        help="after recording, resize the new recordings to this width, keeping the aspect "
        "ratio (alone or together with --crop, in one pass)",
    )

    stop_cmd = sub.add_parser("stop", help="stop the running reservation or recording")
    stop_cmd.add_argument(
        "--force",
        action="store_true",
        help="send the stop hotkey directly if no recslot run is active",
    )

    sub.add_parser("gui", help="open the GUI (needs the optional 'gui' dependencies)")

    notify = sub.add_parser("notify", help="Discord notifications")
    notify_sub = notify.add_subparsers(dest="notify_command", required=True, metavar="ACTION")
    notify_sub.add_parser("test", help="send a test notification to the configured webhook")

    crop = sub.add_parser(
        "crop",
        help="crop videos with ffmpeg on an NVIDIA GPU",
        description="Crop videos with ffmpeg. By default decoding, cropping and encoding all "
        "run on the GPU (NVDEC/NVENC); if that is not possible the legacy method (CPU crop) "
        "is used. Add -w to resize in the same pass.",
    )
    crop.add_argument(
        "input", type=Path, help="a video, or a folder (its mp4/mov files, not subfolders)"
    )
    crop.add_argument(
        "-c",
        "--crop",
        required=True,
        metavar="W:H:X:Y|PRESET|auto",
        help="crop rectangle such as 912:509:44:314 (or crop=W:H:X:Y), a preset name "
        "from [crop.presets] in config.toml, or 'auto' to detect it in each video "
        "(see detect-crop)",
    )
    crop.add_argument(
        "-w",
        "--resize-width",
        type=int,
        metavar="PIXELS",
        help="also resize to this width in the same pass, keeping the aspect ratio",
    )
    _add_encode_arguments(crop, BATCH_FOLDER)

    resize = sub.add_parser(
        "resize",
        help="resize videos with ffmpeg on an NVIDIA GPU",
        description="Resize videos to a width, keeping the aspect ratio, with ffmpeg on the "
        "GPU (NVDEC/NVENC); if that is not possible the legacy method (CPU scale) is used.",
    )
    resize.add_argument(
        "input", type=Path, help="a video, or a folder (its mp4/mov files, not subfolders)"
    )
    resize.add_argument(
        "-w",
        "--resize-width",
        type=int,
        metavar="PIXELS",
        help="width to resize to (default: width in [resize] in config.toml)",
    )
    _add_encode_arguments(resize, RESIZE_FOLDER)

    detect = sub.add_parser(
        "detect-crop",
        help="find the crop rectangle of a recording (the area that changes)",
        description="Find the area of the screen that changes, assuming one video window on "
        "an otherwise still screen. Methods are tried in order: 'frames' (three frames far "
        "apart), 'interval' (nearby frames across an interval) and 'motion' (motion vectors). "
        "The result may not be the area you want; check the preview image.",
    )
    detect.add_argument("input", type=Path, help="a video")
    detect.add_argument(
        "--method",
        action="append",
        choices=DETECT_METHODS,
        help="use only this method (repeat for several; default: all, in order)",
    )
    detect.add_argument("--start", type=float, metavar="SECONDS", help="interval start")
    detect.add_argument("--end", type=float, metavar="SECONDS", help="interval end")
    detect.add_argument(
        "--preview",
        type=Path,
        metavar="PNG",
        help="write a frame with the rectangle drawn on it (default: NAME_detect.png "
        "next to the video)",
    )
    detect.add_argument("--no-preview", action="store_true", help="do not write the preview")
    detect.add_argument(
        "--save-masks",
        action="store_true",
        help="also write what each method saw as changed (white), as NAME_mask_METHOD.png",
    )
    detect.add_argument(
        "--save-preset",
        metavar="NAME",
        help="save the result as a crop preset in config.toml",
    )

    status = sub.add_parser("status", help="show the running reservation")
    status.add_argument(
        "--watch-dir", type=Path, metavar="PATH", help="recording output folder to inspect"
    )
    return parser


def _add_encode_arguments(parser: argparse.ArgumentParser, folder: str) -> None:
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        metavar="PATH",
        help=f"output file (for a file input) or folder (for a folder input; "
        f"default <folder>/{folder})",
    )
    parser.add_argument(
        "--crf", type=int, default=DEFAULT_CRF, help=f"NVENC quality (default: {DEFAULT_CRF})"
    )
    parser.add_argument(
        "--nvenc-preset",
        default=DEFAULT_NVENC_PRESET,
        metavar="p1-p7",
        help=f"NVENC preset (default: {DEFAULT_NVENC_PRESET})",
    )
    parser.add_argument(
        "--method",
        choices=METHODS,
        default="auto",
        help="auto: GPU, falling back to legacy (default); gpu: GPU only; legacy: CPU filters",
    )
    parser.add_argument(
        "-y", "--overwrite", action="store_true", help="overwrite existing output files"
    )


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


def _fmt(value: object) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else "-"  # type: ignore[attr-defined]


# -------------------------------------------------------------------- commands


USER_ERRORS = (
    CropError,
    DetectError,
    NotifyError,
    ConfigError,
    HotkeyError,
    ScheduleError,
    StateError,
    UnsupportedPlatformError,
    UsageError,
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
        raise UsageError("--lead must not be negative")
    watch_dir, watch_dir_source = resolve_watch_dir(
        args.watch_dir, config, gallery_reader or nvidia.read_gallery_dir
    )
    if args.output is not None and watch_dir is None:
        raise UsageError(
            "--output needs the folder the recorder saves to; it could not be read from "
            "NVIDIA App, so set watch_dir in config.toml or pass --watch-dir"
        )

    crop_plan, crop_skipped = resolve_crop_plan(args.crop, config, args.resize_width)
    if crop_plan is not None and watch_dir is None:
        raise UsageError(
            "--crop and --resize-width need the folder the recorder saves to; it could not be "
            "read from "
            "NVIDIA App, so set watch_dir in config.toml or pass --watch-dir"
        )

    logger = EventLogger(clock, stdout, args.log_file)
    settings = (
        None
        if args.no_notify
        else resolve_settings(config.discord, os.environ if environ is None else environ)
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

    sender = create_sender(args.dry_run)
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
        detector=detect_recording,
        is_alive=is_process_alive,
        pid=os.getpid(),
        keep_awake=prevent_sleep,
        notifier=notifier,
        crop_queue=crop_queue,
    )


def resolve_crop_plan(
    preset: str | None, config: Config, width: int | None = None
) -> tuple[CropPlan | None, str]:
    """Return (plan, why the crop is skipped) for ``--crop`` and ``--resize-width``.

    Each works alone or together. A crop with no presets registered is skipped (the
    recording, and a resize if asked for, still run).
    """
    if width is not None and width < 2:
        raise UsageError("--resize-width must be 2 or more")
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
            raise UsageError(f"unknown crop preset {preset!r} (presets: {known})")
        else:
            rect = presets[preset]
    if rect is None and not width:
        return None, skipped
    return CropPlan(preset or "", rect, width), skipped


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
    runner = build_runner(
        args, config, clock=clock, store=store, stdout=stdout, gallery_reader=gallery_reader
    )
    try:
        outcome = runner.run()
    except AlreadyRunningError as exc:
        _print_err(f"error: {exc}")
        _print_err(_describe_state(exc.state, clock))
        return EXIT_ERROR
    queue = runner.crop_queue
    if queue is not None and queue.pending:
        # The run is over (another one may start); stay only for the crops.
        _echo(
            f"Cropping {queue.pending} recording(s) in the background; "
            "press Ctrl+C to quit without waiting.",
            file=stdout or sys.stdout,
        )
        try:
            queue.wait()
        except KeyboardInterrupt:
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
        _echo("No recslot run is active.")
        if not args.force:
            _echo("Use --force to send the stop hotkey anyway.")
            return EXIT_ERROR
        _, stop_hotkey = resolve_hotkeys(None, None, config)
        sender = sender_factory() if sender_factory else create_sender(dry_run=False)
        sender.send(stop_hotkey)
        _echo(f"Stop hotkey sent ({stop_hotkey.text}).")
        return 0

    store.request_stop()
    _echo(f"Stop requested (PID {state.pid}, status {state.status}). Waiting for it to finish...")
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if store.active_state(is_alive) is None or not is_alive(state.pid):
            # Report based on the state at the time of the request: that is what
            # decided whether a hotkey had to be sent.
            if state.status is Status.WAITING:
                _echo("Reservation cancelled before recording; no hotkey was sent.")
            else:
                _echo(f"Recording stopped; stop hotkey sent ({state.stop_hotkey}).")
            return 0
        sleep(STOP_POLL_INTERVAL)
    _echo(
        f"recslot (PID {state.pid}) did not finish within {timeout:g} seconds. "
        "It may still be busy; check with `recslot status`.",
        file=sys.stderr,
    )
    return EXIT_ERROR


def cmd_status(
    args: argparse.Namespace,
    config: Config,
    *,
    clock: Clock | None = None,
    store: StateStore | None = None,
    is_alive: ProcessChecker = is_process_alive,
    detector: Callable[[Path | None], Detection] = detect_recording,
    gallery_reader: GalleryReader | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    clock = clock or SystemClock()
    store = store or StateStore()
    try:
        raw = store.read()
    except StateError as exc:
        raw = None
        _echo(f"Warning: {exc}")
    state = raw if raw is not None and is_alive(raw.pid) else None
    if state is None:
        _echo("No recslot run is active.")
        if raw is not None:
            _echo(f"(A stale state file from PID {raw.pid} exists; the next run will remove it.)")
    else:
        _echo(_describe_state(state, clock))

    watch_dir, source = resolve_watch_dir(
        args.watch_dir, config, gallery_reader or nvidia.read_gallery_dir
    )
    if watch_dir is not None:
        _echo(f"Recording (estimated from {watch_dir}, {source}): {detector(watch_dir)}")
    _echo(f"Notifications: {describe_notifications(config, environ)}")
    return 0


def describe_notifications(config: Config, environ: Mapping[str, str] | None = None) -> str:
    try:
        settings = resolve_settings(config.discord, os.environ if environ is None else environ)
    except NotifyError as exc:
        return f"error: {exc}"
    if settings is None:
        return "off (set RECSLOT_DISCORD_WEBHOOK_URL or [notify.discord] in config.toml)"
    return settings.describe()


def cmd_notify(
    args: argparse.Namespace,
    config: Config,
    *,
    environ: Mapping[str, str] | None = None,
    post: Poster | None = None,
) -> int:
    settings = resolve_settings(config.discord, os.environ if environ is None else environ)
    if settings is None:
        _print_err(
            "error: no Discord webhook URL; set RECSLOT_DISCORD_WEBHOOK_URL or "
            "webhook_url under [notify.discord] in config.toml"
        )
        return EXIT_ERROR
    notifier = DiscordNotifier(settings, post=post or urllib_post)
    notifier.deliver(
        Notification(
            "complete",
            "recslot のテスト通知です",
            # Code formatting keeps Discord from turning the masked URL into a link.
            (("送信先", f"`{settings.masked_url}`"), ("通知するイベント", settings.event_list)),
            "この通知が届いていれば、Discord への通知は正しく設定されています。",
            timestamp=SystemClock().now(),
        )
    )
    _echo(f"Sent a test notification to {settings.masked_url}")
    return 0


def cmd_crop(args: argparse.Namespace, config: Config, *, cropper: Cropper | None = None) -> int:
    """Crop only, unless -w asks for a resize in the same pass."""
    detect = args.crop == AUTO_CROP
    rect = None if detect else resolve_crop(args.crop, config.crop.presets)
    width = args.resize_width
    if width is not None and width < 2:
        raise UsageError("--resize-width must be 2 or more")
    suffix = output_suffix(True, width)
    pairs = plan_outputs(args.input, args.output, args.overwrite, suffix, BATCH_FOLDER)
    shown = "auto (detected in each video)" if detect else str(rect)
    _echo(f"Crop:   {shown}" + (f", resize to width {width}" if width else ""))
    return _process(args, pairs, rect, width, cropper or Cropper(), detect)


def cmd_resize(args: argparse.Namespace, config: Config, *, cropper: Cropper | None = None) -> int:
    width = args.resize_width if args.resize_width is not None else config.resize.width
    if width is None:
        raise UsageError("give the width with -w (or set width under [resize] in config.toml)")
    if width < 2:
        raise UsageError("--resize-width must be 2 or more")
    pairs = plan_outputs(
        args.input, args.output, args.overwrite, RESIZE_SUFFIX, RESIZE_FOLDER, file_in_folder=True
    )
    _echo(f"Resize: to width {width}")
    return _process(args, pairs, None, width, cropper or Cropper())


DETECT_PREVIEW_SUFFIX = "_detect"


def cmd_detect_crop(
    args: argparse.Namespace, config: Config, *, detector: CropDetector | None = None
) -> int:
    """Print the detected rectangle, how it was found, and write a preview image."""
    if not args.input.is_file():
        raise UsageError(f"not a file: {args.input}")
    if args.save_preset is not None:
        check_preset_name(args.save_preset)
    detector = detector or CropDetector()
    _echo(f"Detect: {args.input}")
    found = detector.detect(args.input, args.method or DETECT_METHODS, args.start, args.end)
    _echo(f"Video:  {found.size.width}x{found.size.height}, {found.size.duration:.1f} s")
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
        _print_err("error: no crop rectangle found; use a preset or choose it by hand")
        return EXIT_ERROR
    _echo(f"Result: {rect} (method: {found.method})")
    if not args.no_preview:
        preview = args.preview or args.input.with_name(
            args.input.stem + DETECT_PREVIEW_SUFFIX + ".png"
        )
        if detector.preview(args.input, rect, preview, found.size):
            _echo(f"Preview: {preview}")
        else:
            _print_err(f"warning: could not write the preview {preview}")
    if args.save_preset is not None:
        path = args.config or default_config_path()
        save_crop_preset(path, args.save_preset, f"{rect.width}:{rect.height}:{rect.x}:{rect.y}")
        _echo(f"Saved preset {args.save_preset!r} to {path}")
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
            _print_err(f"error: {exc}")
            ok = False
        if not ok:
            failed += 1
            _print_err(f"error: could not process {source}")
    if len(pairs) > 1:
        _echo(f"Finished: {len(pairs) - failed} done, {failed} failed")
    return EXIT_ERROR if failed else 0


def _describe_state(state: RunState, clock: Clock) -> str:
    now = clock.now()
    if state.status is Status.WAITING:
        remaining = f"starts in {format_timedelta(state.start_at - now)}"
    else:
        remaining = f"stops in {format_timedelta(state.stop_at - now)}"
    lines = [
        f"Status:     {state.status}",
        f"PID:        {state.pid}",
        f"Start at:   {_fmt(state.start_at)}",
    ]
    if state.recording_started_at is not None:
        lines.append(f"Started:    {_fmt(state.recording_started_at)}")
    lines += [
        f"Stop at:    {_fmt(state.stop_at)}",
        f"Remaining:  {remaining}",
        f"Hotkey:     {state.hotkey} (stop: {state.stop_hotkey})",
    ]
    return "\n".join(lines)


def _echo(message: str, file: TextIO | None = None) -> None:
    """``print`` with the home folder shown as %USERPROFILE% (paths are common here)."""
    print(hide_home(message), file=file)


def _print_err(message: str) -> None:
    _echo(message, file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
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
        if args.command == "gui":
            from recslot.gui import main as gui_main

            return gui_main(args.config)
        return cmd_status(args, config)
    except USER_ERRORS as exc:
        _print_err(f"error: {exc}")
        return EXIT_ERROR
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        _print_err(f"error: {exc}")
        return EXIT_ERROR
