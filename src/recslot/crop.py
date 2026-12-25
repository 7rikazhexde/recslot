"""Crop and/or resize recordings with ffmpeg on an NVIDIA GPU, or with a Mac's media engine.

The default ("auto") method keeps every frame on the GPU: NVDEC decodes and
crops/resizes (the cuvid decoder's ``-crop`` / ``-resize`` options), NVENC
encodes, and the audio is copied. If the input cannot be probed, its codec has
no cuvid decoder, or that ffmpeg run fails, the legacy method is used instead:
GPU decode, CPU ``crop``/``scale``, upload, NVENC, AAC audio.

On a Mac VideoToolbox decodes and encodes, and the CPU crops and resizes in between, as
ffmpeg has no crop for frames that stay on the GPU there. The legacy method then uses the
CPU alone.
"""

import atexit
import contextlib
import json
import queue
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable, Container, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

from recslot.home import show
from recslot.i18n import t

VIDEO_EXTENSIONS = (".mp4", ".mov")
METHODS = ("auto", "gpu", "legacy")
DEFAULT_CRF = 23
DEFAULT_NVENC_PRESET = "p4"
CROP_SUFFIX = "_crop"
BATCH_FOLDER = "cropped"
RESIZE_SUFFIX = "_resize"
CROP_RESIZE_SUFFIX = "_crop_resize"
RESIZE_FOLDER = "resized"


def output_suffix(cropping: bool, resize_width: int | None) -> str:
    """What the output name says was done: _crop, _resize or _crop_resize."""
    if cropping:
        return CROP_RESIZE_SUFFIX if resize_width else CROP_SUFFIX
    return RESIZE_SUFFIX


# ffprobe codec_name -> NVDEC (cuvid) decoder
CUVID_DECODERS = {
    "h264": "h264_cuvid",
    "hevc": "hevc_cuvid",
    "av1": "av1_cuvid",
    "vp9": "vp9_cuvid",
}

# NVDEC floors the left/top of -crop to a multiple of 4 (measured with ffmpeg
# 7.0.2: top 314 -> 312, left 46 -> 44); right/bottom must be even for 4:2:0.
NVDEC_ORIGIN_ALIGN = 4
NVDEC_EDGE_ALIGN = 2

# The H.264 encoder of a Mac takes pictures up to this wide (measured on an M5).
MAC_H264_MAX_WIDTH = 4096
# Each frame at its own time (see _encode_args), in the time base of the input: the
# usual one has the length of a frame, and moved the frames of real recordings by up to 9 ms.
_FRAME_TIMES = ("-fps_mode", "passthrough", "-enc_time_base", "demux")

PRESET_NAME = re.compile(r"^[A-Za-z0-9_-]+$")
# The crop "preset" that detects the rectangle from the video itself.
AUTO_CROP = "auto"

Runner = Callable[[Sequence[str]], int]
Printer = Callable[[str], None]


class CropError(ValueError):
    pass


@dataclass(frozen=True)
class CropRect:
    width: int
    height: int
    x: int
    y: int

    def __str__(self) -> str:
        return f"crop={self.width}:{self.height}:{self.x}:{self.y}"


@dataclass(frozen=True)
class VideoInfo:
    codec: str
    width: int
    height: int
    duration: float | None = None  # seconds, for progress; None if ffprobe did not say


@dataclass(frozen=True)
class CropJob:
    source: Path
    output: Path
    # None: resize only, or detect the rectangle when ``detect`` is set.
    rect: CropRect | None
    resize_width: int | None = None
    crf: int = DEFAULT_CRF
    nvenc_preset: str = DEFAULT_NVENC_PRESET
    # Find the crop rectangle in the video itself before cropping.
    detect: bool = False

    @property
    def cropping(self) -> bool:
        return self.rect is not None or self.detect

    def describe(self) -> str:
        parts = [str(self.rect)] if self.rect is not None else []
        if self.rect is None and self.detect:
            parts.append("crop auto")
        if self.resize_width:
            parts.append(f"width {self.resize_width}")
        return ", ".join(parts) or "no change"


def parse_crop(text: str) -> CropRect:
    """Parse ``W:H:X:Y`` or ``crop=W:H:X:Y`` (the form ffmpeg's crop filter uses)."""
    parts = text.strip().removeprefix("crop=").split(":")
    if len(parts) != 4:
        raise CropError(t("error.crop.format", value=repr(text)))
    try:
        width, height, x, y = (int(part) for part in parts)
    except ValueError as exc:
        raise CropError(t("error.crop.not_integers", value=repr(text))) from exc
    if width <= 0 or height <= 0 or x < 0 or y < 0:
        raise CropError(t("error.crop.not_positive", value=repr(text)))
    return CropRect(width, height, x, y)


def preset_label(name: str) -> str:
    """How a preset is shown to the user: ``auto`` is 自動解析 / Auto detect."""
    return t("crop.auto_label") if name == AUTO_CROP else name


def check_preset_name(name: str) -> None:
    """Raise CropError unless ``name`` can be a preset name."""
    if not PRESET_NAME.match(name):
        raise CropError(t("error.crop.preset_name", name=repr(name)))
    if name == AUTO_CROP:
        raise CropError(t("error.crop.reserved", name=repr(AUTO_CROP)))


def resolve_crop(text: str, presets: dict[str, CropRect]) -> CropRect:
    """Accept a preset name from config.toml or a literal ``W:H:X:Y``."""
    if text in presets:
        return presets[text]
    if PRESET_NAME.match(text) and ":" not in text:
        known = ", ".join(sorted(presets)) or t("error.crop.no_presets")
        raise CropError(t("error.crop.unknown_preset", name=repr(text), known=known))
    return parse_crop(text)


class OutsideVideoError(CropError):
    """The crop rectangle does not fit the video: no method can crop it."""


class NoCropFoundError(CropError):
    """Automatic detection found no crop rectangle in this video."""


@dataclass(frozen=True)
class DetectedCrop:
    """A rectangle found by automatic detection, and the method that found it."""

    rect: CropRect
    method: str

    def __str__(self) -> str:
        return f"{self.rect} ({self.method})"


# (video, log) -> the detected rectangle; raises NoCropFoundError.
Detector = Callable[[Path, Printer], DetectedCrop]


def detect_rect(source: Path, echo: Printer) -> DetectedCrop:
    """Find the crop rectangle with recslot.cropdetect (all methods, in order)."""
    from recslot.cropdetect import CropDetector, DetectError  # cropdetect imports this module

    try:
        found = CropDetector().detect(source)
    except DetectError as exc:
        raise NoCropFoundError(f"auto crop: {exc}") from None
    for attempt in found.attempts:
        mark = "ok" if attempt.accepted else "--"
        echo(f"auto crop [{mark}] {attempt.method}: {attempt.rect or 'none'}: {attempt.reason}")
    if found.rect is None or found.method is None:
        raise NoCropFoundError(t("error.crop.not_found"))
    return DetectedCrop(found.rect, found.method)


def check_inside(rect: CropRect, info: VideoInfo) -> None:
    if rect.x + rect.width > info.width or rect.y + rect.height > info.height:
        raise OutsideVideoError(
            t("error.crop.outside", rect=rect, width=info.width, height=info.height)
        )


def align_crop_for_nvdec(rect: CropRect, info: VideoInfo) -> CropRect:
    """Move the edges inward so that NVDEC crops exactly the returned rectangle.

    Left/top are rounded up to a multiple of 4 (at most 3 px), right/bottom down
    to even (at most 1 px); the result never leaves the chosen rectangle.
    """
    check_inside(rect, info)
    right = rect.x + rect.width
    bottom = rect.y + rect.height
    left = -(-rect.x // NVDEC_ORIGIN_ALIGN) * NVDEC_ORIGIN_ALIGN
    top = -(-rect.y // NVDEC_ORIGIN_ALIGN) * NVDEC_ORIGIN_ALIGN
    right -= right % NVDEC_EDGE_ALIGN
    bottom -= bottom % NVDEC_EDGE_ALIGN
    if right <= left or bottom <= top:
        raise CropError(f"{rect} is too small")
    return CropRect(right - left, bottom - top, left, top)


def resized_size(width: int, height: int, resize_width: int) -> tuple[int, int]:
    """Size after resizing to ``resize_width``, keeping the aspect ratio; both even."""
    out_width = max(2, resize_width - resize_width % 2)
    out_height = max(2, round(height * out_width / width / 2) * 2)
    return out_width, out_height


def _encode_args(job: CropJob) -> list[str]:
    return [
        # Keep each frame's timestamp. Recorders write variable frame rate video, and a
        # long recording can report r_frame_rate 90000/1 (its time base); the default
        # constant-rate output then repeats frames up to 90000 per second (issue #7: a
        # 64 min recording became 345 million frames, about a day of encoding).
        "-fps_mode",
        "passthrough",
        "-c:v",
        "h264_nvenc",
        "-preset",
        job.nvenc_preset,
        "-rc",
        "vbr",
        "-cq",
        str(job.crf),
        "-b:v",
        "0",
    ]


def gpu_command(job: CropJob, info: VideoInfo, ffmpeg: str = "ffmpeg") -> list[str]:
    """Command that decodes, crops and/or resizes, and encodes without leaving the GPU."""
    decoder = CUVID_DECODERS.get(info.codec)
    if decoder is None:
        raise CropError(f"no GPU decoder for codec {info.codec!r}")
    command = [
        ffmpeg,
        "-y",  # overwriting was decided before this point
        "-hide_banner",
        "-hwaccel",
        "cuda",
        "-hwaccel_output_format",
        "cuda",
        "-c:v",
        decoder,
    ]
    if job.rect is not None:
        rect = align_crop_for_nvdec(job.rect, info)
        bottom = info.height - rect.y - rect.height
        right = info.width - rect.x - rect.width
        # Pixels to cut from each side: top x bottom x left x right.
        command += ["-crop", f"{rect.y}x{bottom}x{rect.x}x{right}"]
    else:
        rect = CropRect(info.width, info.height, 0, 0)
    if job.resize_width:
        size = resized_size(rect.width, rect.height, job.resize_width)
        if size != (rect.width, rect.height):
            command += ["-resize", f"{size[0]}x{size[1]}"]
    return [
        *command,
        "-i",
        str(job.source),
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        *_encode_args(job),
        "-c:a",
        "copy",
        str(job.output),
    ]


def legacy_command(job: CropJob, ffmpeg: str = "ffmpeg") -> list[str]:
    """Command that crops and/or scales on the CPU between GPU decode and NVENC."""
    rect = job.rect
    filters = [f"crop={rect.width}:{rect.height}:{rect.x}:{rect.y}"] if rect is not None else []
    if job.resize_width:
        filters.append(f"scale={job.resize_width}:-2")
    filters += ["format=nv12", "hwupload_cuda"]
    return [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-hwaccel",
        "cuda",
        "-i",
        str(job.source),
        "-vf",
        ",".join(filters),
        *_encode_args(job),
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        str(job.output),
    ]


def _on_mac() -> bool:
    from recslot import config  # it imports this module

    return config.on_mac()


def _may_lack_nvidia() -> bool:
    """Whether recslot also runs without an NVIDIA GPU here, so that the CPU has to do it all."""
    from recslot import config  # it imports this module

    return not config.with_hotkey()


def videotoolbox_quality(crf: int) -> int:
    """The quality for VideoToolbox (1 to 100, higher is better) that looks like ``crf``.

    Measured with VMAF against libx264: 18, 23 and 28 are close to 65, 55 and 45.
    """
    return max(1, min(100, 55 - 2 * (crf - DEFAULT_CRF)))


def _even_filters(job: CropJob, info: VideoInfo | None) -> tuple[str, int | None]:
    """The filters, and the width they give if it is known."""
    filters = []
    rect = job.rect
    if rect is not None:
        # Even edges, moved inward: the colors have half the resolution.
        left, top = rect.x + rect.x % 2, rect.y + rect.y % 2
        width = (rect.x + rect.width - left) // 2 * 2
        height = (rect.y + rect.height - top) // 2 * 2
        if width <= 0 or height <= 0:
            raise CropError(f"{rect} is too small")
        filters.append(f"crop={width}:{height}:{left}:{top}")
        size: tuple[int, int] | None = (width, height)
    else:
        size = (info.width, info.height) if info is not None else None
    if job.resize_width:
        if size is None:
            filters.append(f"scale={job.resize_width - job.resize_width % 2}:-2")
        else:
            resized = resized_size(*size, job.resize_width)
            if resized != size:
                filters.append(f"scale={resized[0]}:{resized[1]}")
            size = resized
    return ",".join([*filters, "format=nv12"]), size[0] if size is not None else None


def mac_command(job: CropJob, info: VideoInfo, ffmpeg: str = "ffmpeg") -> list[str]:
    """Command that decodes and encodes with VideoToolbox, on a Mac."""
    filters, width = _even_filters(job, info)
    wide = width is not None and width > MAC_H264_MAX_WIDTH
    return [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-hwaccel",
        "videotoolbox",
        "-i",
        str(job.source),
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-vf",
        filters,
        *_FRAME_TIMES,
        "-c:v",
        # QuickTime plays H.265 only with this tag.
        *(["hevc_videotoolbox", "-tag:v", "hvc1"] if wide else ["h264_videotoolbox"]),
        "-q:v",
        str(videotoolbox_quality(job.crf)),
        "-c:a",
        "copy",
        str(job.output),
    ]


def cpu_command(job: CropJob, info: VideoInfo | None = None, ffmpeg: str = "ffmpeg") -> list[str]:
    """Command that does everything on the CPU, on a Mac or Linux."""
    return [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-i",
        str(job.source),
        "-vf",
        _even_filters(job, info)[0],
        *_FRAME_TIMES,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(job.crf),
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        str(job.output),
    ]


def probe(path: Path, ffprobe: str | None = None) -> VideoInfo | None:
    """Codec and size of the first video stream, or ``None`` if ffprobe cannot tell."""
    ffprobe = ffprobe or shutil.which("ffprobe")
    if ffprobe is None:
        return None
    command = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height:format=duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", check=False
        )
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        return VideoInfo(
            str(stream["codec_name"]),
            int(stream["width"]),
            int(stream["height"]),
            _duration(data.get("format", {}).get("duration")),
        )
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def _duration(value: object) -> float | None:
    try:
        seconds = float(str(value))
    except ValueError:
        return None
    return seconds if seconds > 0 else None


def run_process(command: Sequence[str]) -> int:
    # A list, never a shell string: no cmd.exe and no quoting problems.
    return subprocess.run(list(command), check=False).returncode


# Background crops must not slow down a recording that may be running at the same
# time, and must not open a console window from the GUI.
BACKGROUND_FLAGS = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(
    subprocess, "CREATE_NO_WINDOW", 0
)
ERROR_TAIL_LINES = 3
# Errors only, and machine-readable progress on stdout instead of the stats line.
BACKGROUND_OPTIONS: tuple[str, ...] = ("-loglevel", "error", "-nostats", "-progress", "pipe:1")
PROGRESS_INTERVAL = 30.0  # seconds between progress lines
# A job running slower than real time after this long gets one warning (issue #7 ran
# at about 0.04x and looked like any other job).
SLOW_AFTER = 60.0
SLOW_SPEED = 1.0
# Exit codes of an ffmpeg ended from outside without an error message of its own:
# Task Manager's "End task" and Python's kill() give 1, Stop-Process gives 0xFFFFFFFF.
_STOP_EXIT_CODES = frozenset({1, -1, 0xFFFFFFFF})


class JobStopped(CropError):
    """The ffmpeg of a job was ended: cancelled by recslot, or ended from outside."""

    def __init__(self, cancelled: bool) -> None:
        self.cancelled = cancelled
        super().__init__("cancelled" if cancelled else "ffmpeg was ended from outside")


def format_duration(seconds: float) -> str:
    """``m:ss``, or ``h:mm:ss`` from one hour."""
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


class JobControl:
    """One job's ffmpeg, seen from other threads: cancel it, and report its progress.

    ``attach`` / ``finish`` are called by the runner around each ffmpeg run;
    ``cancel`` may come from any thread (the GUI, Ctrl+C, interpreter exit).
    """

    def __init__(
        self,
        echo: Printer,
        clock: Callable[[], float] = time.monotonic,
        interval: float = PROGRESS_INTERVAL,
    ) -> None:
        self._echo = echo
        self._clock = clock
        self._interval = interval
        self._lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self.cancelled = False
        self.stopped = False  # the last run was ended without an error of its own
        self._label = ""
        self._duration: float | None = None
        self._started = 0.0
        self._last_report = 0.0
        self._warned_slow = False
        # The latest position, for the GUI: replaced as a whole, so reading needs no lock.
        self.position: tuple[int | None, float | None] = (None, None)

    def begin(self, label: str, duration: float | None) -> None:
        """Called before each ffmpeg run of the job (the GPU one, then maybe legacy)."""
        self._label = label
        self._duration = duration
        self._started = self._last_report = self._clock()
        self._warned_slow = False
        self.position = (None, None)
        self.stopped = False

    def attach(self, process: "subprocess.Popen[str]") -> None:
        with self._lock:
            self._process = process
            cancelled = self.cancelled
        if cancelled:  # cancelled between starting ffmpeg and getting here
            _kill(process)

    def finish(self, returncode: int, had_errors: bool) -> None:
        with self._lock:
            self._process = None
        self.stopped = self.cancelled or (returncode in _STOP_EXIT_CODES and not had_errors)

    def cancel(self) -> None:
        with self._lock:
            self.cancelled = True
            process = self._process
        if process is not None:
            _kill(process)

    def progress(self, done: float, speed: float | None) -> None:
        """``done`` seconds of the video are written, at ``speed`` times real time."""
        now = self._clock()
        self.position = (self._percent(done), self._seconds_left(done, speed))
        if (
            not self._warned_slow
            and speed is not None
            and speed < SLOW_SPEED
            and now - self._started >= SLOW_AFTER
        ):
            self._warned_slow = True
            self._echo(
                f"[{self._label}] slow: {speed:g}x, slower than real time{self._left(done, speed)}"
            )
        if now - self._last_report < self._interval:
            return
        self._last_report = now
        if self._duration:
            percent = self._percent(done)
            position = f"{format_duration(done)} / {format_duration(self._duration)} ({percent} %"
        else:
            position = f"{format_duration(done)} ("
        rate = f"{speed:g}x" if speed is not None else "speed unknown"
        sep = ", " if self._duration else ""
        self._echo(f"[{self._label}] progress {position}{sep}{rate}{self._left(done, speed)})")

    def _percent(self, done: float) -> int | None:
        return min(100, int(done * 100 / self._duration)) if self._duration else None

    def _seconds_left(self, done: float, speed: float | None) -> float | None:
        if not self._duration or not speed:
            return None
        return max(0.0, (self._duration - done) / speed)

    def _left(self, done: float, speed: float | None) -> str:
        seconds = self._seconds_left(done, speed)
        return "" if seconds is None else f", about {format_duration(seconds)} left"


def _kill(process: "subprocess.Popen[str]") -> None:
    with contextlib.suppress(OSError):  # it has already exited
        process.kill()


def _parse_speed(value: str) -> float | None:
    try:
        return float(value.strip().removesuffix("x"))
    except ValueError:
        return None  # "N/A" at the start


def background_runner(echo: Printer, control: JobControl | None = None) -> Runner:
    """A runner for background jobs: low priority, no window, ffmpeg's output captured.

    Only the last lines of ffmpeg's errors are shown, and only when it fails.
    ffmpeg's ``-progress`` output goes to ``control``, which logs it at intervals
    and can end the process.
    """

    def run(command: Sequence[str]) -> int:
        process = subprocess.Popen(
            [*command[:1], *BACKGROUND_OPTIONS, *command[1:]],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=BACKGROUND_FLAGS,
        )
        errors: deque[str] = deque(maxlen=ERROR_TAIL_LINES)
        reader = threading.Thread(
            target=_collect, args=(process.stderr, errors), name="recslot-ffmpeg-err", daemon=True
        )
        reader.start()
        if control is not None:
            control.attach(process)
        _read_progress(process.stdout, control)
        code = process.wait()
        reader.join()
        if control is not None:
            control.finish(code, bool(errors))
        if code != 0:
            for line in errors:
                echo(f"ffmpeg: {line}")
        return code

    return run


def _collect(stream: object, lines: "deque[str]") -> None:
    for line in stream:  # type: ignore[attr-defined]
        if line.strip():
            lines.append(line.strip())


def _read_progress(stream: object, control: JobControl | None) -> None:
    """Read ffmpeg's ``key=value`` progress blocks; each ends with ``progress=...``."""
    done: float | None = None
    speed: float | None = None
    for raw in stream:  # type: ignore[attr-defined]
        key, _, value = raw.strip().partition("=")
        if key == "out_time_us" and value.strip().lstrip("-").isdigit():
            done = max(0, int(value)) / 1_000_000
        elif key == "speed":
            speed = _parse_speed(value)
        elif key == "progress" and control is not None and done is not None:
            control.progress(done, speed)


@dataclass
class Cropper:
    """Runs crop jobs; the collaborators are injectable for tests."""

    ffmpeg: str | None = None
    prober: Callable[[Path], VideoInfo | None] = probe
    runner: Runner = run_process
    echo: Printer = show
    clock: Callable[[], float] = time.perf_counter
    show_commands: bool = True
    detector: Detector = detect_rect
    # Set by CropQueue for background jobs: cancelling, progress, and telling an ffmpeg
    # ended from outside from a failed one (no legacy fallback after it, issue #10).
    control: JobControl | None = None
    # How long the last run() took, and what it detected (auto crop only), for reports.
    last_seconds: float = field(default=0.0, init=False)
    last_detected: DetectedCrop | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.ffmpeg is None:
            self.ffmpeg = shutil.which("ffmpeg")

    def run(self, job: CropJob, method: str = "auto") -> bool:
        if method not in METHODS:
            raise CropError(f"method must be one of {', '.join(METHODS)}, got {method!r}")
        if self.ffmpeg is None:
            raise CropError(t("error.ffmpeg_missing"))
        started = self.clock()
        self.last_detected = None
        try:
            if job.detect and job.rect is None:
                detected = self.detector(job.source, self.echo)
                self.last_detected = detected
                self.echo(f"auto crop: {detected.rect}")
                job = replace(job, rect=detected.rect)
            job.output.parent.mkdir(parents=True, exist_ok=True)
            return self._run_methods(job, method)
        finally:
            self.last_seconds = self.clock() - started

    def _run_methods(self, job: CropJob, method: str) -> bool:
        info = self.prober(job.source)
        if info is not None and job.rect is not None:
            # Neither method can crop outside the video; stop with the reason instead
            # of falling back to a legacy run that fails with an ffmpeg error.
            check_inside(job.rect, info)
        duration = info.duration if info is not None else None
        if method != "legacy":
            command = self._gpu_command(job, info)
            if command is not None and self._run(command, "gpu", duration):
                return True
            if method == "gpu":
                return False
            self.echo("falling back to the legacy method")
        ffmpeg = self.ffmpeg or "ffmpeg"
        command = (
            cpu_command(job, info, ffmpeg) if _may_lack_nvidia() else legacy_command(job, ffmpeg)
        )
        return self._run(command, "legacy", duration)

    def _gpu_command(self, job: CropJob, info: VideoInfo | None) -> list[str] | None:
        if info is None:
            self.echo("gpu: cannot read the video stream with ffprobe")
            return None
        try:
            make = mac_command if _on_mac() else gpu_command
            return make(job, info, self.ffmpeg or "ffmpeg")
        except CropError as exc:
            self.echo(f"gpu: {exc}")
            return None

    def _run(self, command: list[str], label: str, duration: float | None = None) -> bool:
        control = self.control
        if control is not None:
            if control.cancelled:
                raise JobStopped(cancelled=True)
            control.begin(label, duration)
        if self.show_commands:
            self.echo(f"[{label}] {subprocess.list2cmdline(command)}")
        started = self.clock()
        code = self.runner(command)
        elapsed = self.clock() - started
        if code != 0 and control is not None and control.stopped:
            stopped = JobStopped(control.cancelled)
            self.echo(f"[{label}] {stopped} after {elapsed:.1f} s")
            raise stopped
        result = "done" if code == 0 else f"failed (exit code {code})"
        self.echo(f"[{label}] {result} in {elapsed:.1f} s")
        return code == 0


def find_videos(folder: Path) -> list[Path]:
    """Videos directly inside ``folder`` (not in subfolders), by name."""
    return sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    )


def unique_path(path: Path, taken: Container[Path] = ()) -> Path:
    """``path``, or the first free ``name_2``, ``name_3``, ... next to it.

    ``taken`` holds paths that are not there yet but will be.
    """
    if not path.exists() and path not in taken:
        return path
    counter = 2
    while True:
        candidate = path.with_stem(f"{path.stem}_{counter}")
        if not candidate.exists() and candidate not in taken:
            return candidate
        counter += 1


def plan_outputs(
    source: Path,
    output: Path | None,
    overwrite: bool,
    suffix: str = CROP_SUFFIX,
    batch_folder: str = BATCH_FOLDER,
    file_in_folder: bool = False,
) -> list[tuple[Path, Path]]:
    """Pair each input video with its output path.

    A file goes next to itself as ``name<suffix>.ext`` (or into ``<its folder>/<batch_folder>``
    with ``file_in_folder``) unless ``output`` is given.
    A folder's videos go to ``output`` or ``<folder>/<batch_folder>``: keeping them
    out of the folder means a second run does not process its own results again.
    """
    if not source.exists():
        raise CropError(t("error.crop.input_missing", path=source))
    if source.is_dir():
        videos = find_videos(source)
        if not videos:
            raise CropError(t("error.crop.no_videos", path=source))
        folder = output or source / batch_folder
        pairs = []
        for video in videos:
            target = folder / f"{video.stem}{suffix}{video.suffix}"
            pairs.append((video, target if overwrite else unique_path(target)))
        return pairs
    if output is not None:
        if output.exists() and not overwrite:
            raise CropError(t("error.crop.output_exists", path=output))
        return [(source, output)]
    folder = source.parent / batch_folder if file_in_folder else source.parent
    return [(source, unique_path(folder / f"{source.stem}{suffix}{source.suffix}"))]


# ------------------------------------------------------------ after recording


@dataclass(frozen=True)
class CropPlan:
    """How ``recslot run`` processes each finished recording.

    ``rect`` comes from a crop preset in config.toml, or is detected in each
    recording when ``auto`` is set; without either the plan only resizes.
    """

    preset: str = ""
    rect: CropRect | None = None
    width: int | None = None
    crf: int = DEFAULT_CRF
    nvenc_preset: str = DEFAULT_NVENC_PRESET
    auto: bool = False

    @property
    def cropping(self) -> bool:
        return self.rect is not None or self.auto

    @property
    def suffix(self) -> str:
        return output_suffix(self.cropping, self.width)

    @property
    def action(self) -> str:
        """Name of what is done, for notifications."""
        if self.cropping and self.width:
            return t("crop.action.crop_resize")
        return t("crop.action.crop") if self.cropping else t("crop.action.resize")

    def describe(self) -> str:
        if self.rect is not None:
            parts = [f"crop preset {self.preset} ({self.rect})"]
        else:
            parts = ["crop auto (detected in each recording)"] if self.auto else []
        if self.width:
            parts.append(f"resize to width {self.width}")
        return ", ".join(parts)

    def job_for(self, source: Path) -> CropJob:
        """A job writing ``name_crop.ext`` next to ``source``, or ``resized/name_resize.ext``."""
        folder = source.parent if self.cropping else source.parent / RESIZE_FOLDER
        output = unique_path(folder / f"{source.stem}{self.suffix}{source.suffix}")
        return CropJob(
            source, output, self.rect, self.width, self.crf, self.nvenc_preset, self.auto
        )


@dataclass(frozen=True)
class CropResult:
    job: CropJob
    ok: bool
    seconds: float
    error: str = ""
    # The rectangle automatic detection chose, for `auto` jobs that got that far.
    detected: DetectedCrop | None = None
    # Cancelled by recslot or its ffmpeg ended from outside: not a failure to warn about.
    cancelled: bool = False

    def detected_fields(self) -> tuple[tuple[str, str], ...]:
        """The notification field naming the detected rectangle, if there is one."""
        if self.detected is None:
            return ()
        return ((t("notify.field.range"), str(self.detected)),)


ResultHandler = Callable[[CropResult], None]


class JobState(Enum):
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def finished(self) -> bool:
        return self not in (JobState.WAITING, JobState.RUNNING)


@dataclass(frozen=True)
class JobStatus:
    """One job of a CropQueue at one moment."""

    number: int  # unique in the queue, in the order the jobs were submitted
    job: CropJob
    state: JobState
    # None while unknown: waiting, detecting the crop area, or a video of unknown length.
    percent: int | None = None
    seconds_left: float | None = None
    result: CropResult | None = None


class CropQueue:
    """Crops recordings one at a time on a background thread.

    Jobs outlive the run that queued them: the next reservation can start
    while earlier recordings are still being cropped.
    """

    def __init__(self, cropper_factory: Callable[[Printer], Cropper] | None = None) -> None:
        self._factory = cropper_factory  # None: low-priority ffmpeg with progress and cancel
        self._jobs: queue.Queue[tuple[int, CropJob, Printer, ResultHandler]] = queue.Queue()
        self._worker: threading.Thread | None = None
        self._lock = threading.Lock()
        self._submitted = 0
        self._cancel_upto = 0  # jobs numbered up to this are cancelled before they run
        # Waiting jobs cancelled one by one; the worker still has to pass them.
        self._cancelled: set[int] = set()
        self._control: JobControl | None = None
        self._statuses: dict[int, JobStatus] = {}
        # The worker is a daemon thread: without this, a closed GUI or a Ctrl+C at exit
        # left its ffmpeg running on its own (issue #11).
        atexit.register(self.cancel_all)

    def with_free_output(self, job: CropJob) -> CropJob:
        """``job``, with another output name if an unfinished job will write the same file.

        A waiting job has no file yet, so a video processed twice got the same name twice
        and the second result replaced the first.
        """
        with self._lock:
            taken = {s.job.output for s in self._statuses.values() if not s.state.finished}
        return replace(job, output=unique_path(job.output, taken)) if job.output in taken else job

    def submit(self, job: CropJob, log: Printer, on_result: ResultHandler) -> None:
        with self._lock:
            self._submitted += 1
            self._statuses[self._submitted] = JobStatus(self._submitted, job, JobState.WAITING)
            self._jobs.put((self._submitted, job, log, on_result))
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, name="recslot-crop", daemon=True)
                self._worker.start()

    @property
    def pending(self) -> int:
        """Jobs that are running or still going to run."""
        return self._jobs.unfinished_tasks - len(self._cancelled)

    def snapshot(self) -> list[JobStatus]:
        """Every job in the order it was submitted, with the running one's progress."""
        with self._lock:
            statuses = list(self._statuses.values())
            control = self._control
        if control is None:
            return statuses
        percent, seconds_left = control.position
        return [
            replace(status, percent=percent, seconds_left=seconds_left)
            if status.state is JobState.RUNNING
            else status
            for status in statuses
        ]

    def forget_finished(self) -> None:
        """Leave the jobs that have ended out of later snapshots."""
        with self._lock:
            self._statuses = {
                number: status
                for number, status in self._statuses.items()
                if not status.state.finished
            }

    def cancel_all(self) -> int:
        """Cancel the running job and every queued one; return how many were cancelled.

        The running ffmpeg is ended and its unfinished output removed; queued jobs are
        reported as cancelled without running. Jobs submitted later run normally.
        """
        with self._lock:
            count = self.pending
            self._cancel_upto = self._submitted
            control = self._control
        if control is not None:
            control.cancel()
        return count

    def cancel(self, number: int) -> bool:
        """Cancel one job; return False if it has ended already.

        As with ``cancel_all``, a running ffmpeg is ended and its unfinished output removed.
        A waiting job shows as cancelled at once. The worker reports it when its turn comes,
        so that results still arrive one at a time, from one thread.
        """
        with self._lock:
            status = self._statuses.get(number)
            if status is None or status.state.finished:
                return False
            if status.state is JobState.WAITING:
                self._cancelled.add(number)
                self._statuses[number] = replace(status, state=JobState.CANCELLED)
                return True
            control = self._control
        if control is not None:
            control.cancel()
        return True

    def wait(self, timeout: float | None = None, poll: float = 0.2) -> bool:
        """Wait until every job is done; return False if ``timeout`` ran out first."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while self._jobs.unfinished_tasks:
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(poll)
        return True

    def _work(self) -> None:
        while True:
            try:
                number, job, log, on_result = self._jobs.get(timeout=1.0)
            except queue.Empty:
                with self._lock:
                    if self._jobs.empty():
                        self._worker = None
                        return
                continue
            control = JobControl(log)
            with self._lock:
                cancelled = number in self._cancelled or number <= self._cancel_upto
                self._cancelled.discard(number)
                self._control = None if cancelled else control
                if not cancelled:
                    self._statuses[number] = JobStatus(number, job, JobState.RUNNING)
            try:
                if cancelled:
                    log(f"cancelled {job.source.name} (not started)")
                    result = CropResult(job, False, 0.0, "cancelled", cancelled=True)
                else:
                    result = self._run(job, log, control)
                with self._lock:
                    if number in self._statuses:  # not when cancelled and cleared from the list
                        self._statuses[number] = JobStatus(
                            number, job, _final_state(result), result=result
                        )
                on_result(result)
            except Exception as exc:  # keep the worker alive for the next job
                log(f"crop report failed: {type(exc).__name__}: {exc}")
            finally:
                with self._lock:
                    self._control = None
                self._jobs.task_done()

    def _run(self, job: CropJob, log: Printer, control: JobControl) -> CropResult:
        if self._factory is None:
            cropper = _background_cropper(log, control)
        else:
            cropper = self._factory(log)
            if cropper.control is None:
                cropper.control = control
        log(f"processing {job.source.name} -> {job.output.name} ({job.describe()})")
        try:
            ok = cropper.run(job)
        except JobStopped as exc:
            _remove_unfinished(job.output, log)
            return CropResult(
                job, False, cropper.last_seconds, str(exc), cropper.last_detected, cancelled=True
            )
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            return CropResult(job, False, cropper.last_seconds, error, cropper.last_detected)
        error = "" if ok else "ffmpeg failed"
        return CropResult(job, ok, cropper.last_seconds, error, cropper.last_detected)


def _final_state(result: CropResult) -> JobState:
    if result.ok:
        return JobState.DONE
    return JobState.CANCELLED if result.cancelled else JobState.FAILED


def _remove_unfinished(output: Path, log: Printer) -> None:
    """Remove what a stopped ffmpeg wrote: an MP4 without its index cannot be played."""
    try:
        output.unlink(missing_ok=True)
    except OSError as exc:
        log(f"could not remove the unfinished {output.name}: {exc}")
        return
    log(f"removed the unfinished {output.name}")


def _background_cropper(log: Printer, control: JobControl) -> Cropper:
    return Cropper(
        runner=background_runner(log, control), echo=log, show_commands=False, control=control
    )
