"""Find the crop rectangle of a recording: the part of the screen that changes.

The recording is assumed to show one video window on an otherwise still screen.
ffmpeg does the image work (picking frames, frame differences, a threshold and
an opening that removes specks) and hands back black-and-white masks: 255 where
the picture changed. This module only reads those masks, so it needs nothing
beyond the standard library.

Methods, tried in this order by ``detect_crop``:

1. ``frames``: three frames far apart (25 %, 50 %, 75 % of the recording);
   the pixels that differ in all three pairs.
2. ``interval``: differences of nearby frames, sampled across an interval.
3. ``motion``: ffmpeg's ``cropdetect=mode=mvedges`` (motion vectors; only for
   codecs whose decoder exports them, so not AV1).
"""

import json
import re
import shutil
import struct
import subprocess
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from recslot.crop import BACKGROUND_FLAGS, CropRect
from recslot.i18n import t

METHODS = ("frames", "interval", "motion")
# A luma difference above this counts as a change (compression noise stays below).
CHANGE_THRESHOLD = 32
# Opening (erosion then dilation) removes specks up to about twice this size.
OPENING = 2
FRAME_POINTS = (0.25, 0.5, 0.75)
INTERVAL_POINTS = 8
INTERVAL_SECONDS = 1.5  # read at each point
INTERVAL_FPS = 2  # frames per second taken from it
MOTION_SECONDS = 20.0
# A row or column belongs to the changing area if this share of it changed.
LINE_SHARE = 0.02
# Inactive lines allowed inside the area (a still part of the video).
LINE_GAP = 16
# Results outside these shares of the frame are rejected.
MIN_CHANGED_SHARE = 0.002
MIN_AREA_SHARE = 0.01
MAX_AREA_SHARE = 0.95
# A video window changes most of its area; less than this is only part of it.
MIN_FILL_SHARE = 0.5

# (command) -> (exit code, stdout, stderr)
CommandRunner = Callable[[Sequence[str]], tuple[int, bytes, str]]


class DetectError(Exception):
    """ffmpeg/ffprobe is missing or the video cannot be read."""


@dataclass(frozen=True)
class VideoSize:
    width: int
    height: int
    duration: float


@dataclass(frozen=True)
class Attempt:
    """What one method found, and whether the result was accepted."""

    method: str
    rect: CropRect | None
    accepted: bool
    reason: str
    # The combined mask it looked at (none for the motion method).
    mask: "Mask | None" = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class Detection:
    size: VideoSize
    attempts: tuple[Attempt, ...] = ()

    @property
    def rect(self) -> CropRect | None:
        return next((a.rect for a in self.attempts if a.accepted), None)

    @property
    def method(self) -> str | None:
        return next((a.method for a in self.attempts if a.accepted), None)


@dataclass(frozen=True)
class Mask:
    """A black-and-white image: 255 where the picture changed, 0 elsewhere."""

    width: int
    height: int
    data: bytes = field(repr=False)

    def changed_share(self) -> float:
        return self.data.count(255) / max(1, len(self.data))

    def png(self) -> bytes:
        """The mask as a grayscale PNG, to see what each method saw."""
        rows = b"".join(
            b"\x00" + self.data[y * self.width : (y + 1) * self.width] for y in range(self.height)
        )

        def chunk(kind: bytes, body: bytes) -> bytes:
            crc = zlib.crc32(kind + body)
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 0, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows, 6))
            + chunk(b"IEND", b"")
        )


# ------------------------------------------------------------ mask analysis


def combine(masks: Sequence[Mask]) -> Mask:
    """The union of masks of the same size (changed in any of them)."""
    first = masks[0]
    total = 0
    for mask in masks:
        total |= int.from_bytes(mask.data, "big")
    return Mask(first.width, first.height, total.to_bytes(len(first.data), "big"))


def _span(counts: Sequence[int], minimum: float, gap: int) -> tuple[int, int] | None:
    """The run of active lines with the most changed pixels; short gaps are bridged."""
    spans: list[tuple[int, int]] = []
    start = last = -1
    for index, count in enumerate(counts):
        if count < minimum:
            continue
        if start < 0:
            start = index
        elif index - last - 1 > gap:
            spans.append((start, last))
            start = index
        last = index
    if start >= 0:
        spans.append((start, last))
    if not spans:
        return None
    return max(spans, key=lambda span: sum(counts[span[0] : span[1] + 1]))


def changed_area(mask: Mask) -> CropRect | None:
    """The rectangle of the largest changing block, or None if nothing changed.

    Rows and columns are narrowed in turn, so a separate small change (a mouse
    cursor, a clock) next to the video does not widen the rectangle.
    """
    w, h, data = mask.width, mask.height, mask.data
    left, right, top, bottom = 0, w - 1, 0, h - 1
    for _ in range(3):
        rows = [data[y * w + left : y * w + right + 1].count(255) for y in range(h)]
        row_span = _span(rows, max(2, LINE_SHARE * (right - left + 1)), LINE_GAP)
        if row_span is None:
            return None
        top, bottom = row_span
        block = data[top * w : (bottom + 1) * w]
        columns = [block[x::w].count(255) for x in range(w)]
        column_span = _span(columns, max(2, LINE_SHARE * (bottom - top + 1)), LINE_GAP)
        if column_span is None:
            return None
        if column_span == (left, right):
            break
        left, right = column_span
    return CropRect(right - left + 1, bottom - top + 1, left, top)


def fill_share(mask: Mask, rect: CropRect) -> float:
    """The share of the pixels inside ``rect`` that changed."""
    changed = sum(
        mask.data[y * mask.width + rect.x : y * mask.width + rect.x + rect.width].count(255)
        for y in range(rect.y, rect.y + rect.height)
    )
    return changed / max(1, rect.width * rect.height)


def judge(
    rect: CropRect | None, size: VideoSize, changed_share: float, fill: float = 1.0
) -> tuple[bool, str]:
    """Accept a rectangle only if it looks like one video window.

    ``fill`` is the share of the rectangle that changed: a playing video changes
    most of its window, while a person moving inside it changes only a part.
    """
    if changed_share < MIN_CHANGED_SHARE:
        return False, f"almost nothing changed ({changed_share:.2%} of the frame)"
    if rect is None:
        return False, "no changing area"
    area = rect.width * rect.height / (size.width * size.height)
    if area > MAX_AREA_SHARE:
        return False, f"the change covers {area:.0%} of the frame (more than one area moves?)"
    if area < MIN_AREA_SHARE:
        return False, f"the changing area is only {area:.2%} of the frame"
    if fill < MIN_FILL_SHARE:
        return False, f"only {fill:.0%} of the {area:.0%} area changed (a part of the video?)"
    return True, f"{area:.0%} of the frame, {fill:.0%} of the area changed"


# ---------------------------------------------------------------- ffmpeg


_MASK_FILTER = ",".join(
    [f"lut=c0='if(gt(val,{CHANGE_THRESHOLD}),255,0)'"]
    + ["erosion"] * OPENING
    + ["dilation"] * OPENING
)


def _timestamp(seconds: float) -> str:
    return f"{max(0.0, seconds):.3f}"


def frames_command(ffmpeg: str, path: Path, times: Sequence[float]) -> list[str]:
    """One mask: where each of the three frames at ``times`` differs from both others.

    The pairwise differences are intersected (darken = minimum), not combined:
    a window that opened or closed once on the desktop differs in only two of
    the three pairs, while a playing video keeps changing in all three.
    """
    a, b, c = times
    graph = (
        "[0:v]format=gray,split[a0][a1];"
        "[1:v]format=gray,split[b0][b1];"
        "[2:v]format=gray,split[c0][c1];"
        "[a0][b0]blend=all_mode=difference[d1];"
        "[b1][c0]blend=all_mode=difference[d2];"
        "[a1][c1]blend=all_mode=difference[d3];"
        "[d1][d2]blend=all_mode=darken[e];"
        f"[e][d3]blend=all_mode=darken,{_MASK_FILTER}[out]"
    )
    inputs: list[str] = []
    for time in (a, b, c):
        inputs += ["-ss", _timestamp(time), "-i", str(path)]
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        *inputs,
        "-filter_complex",
        graph,
        "-map",
        "[out]",
        "-frames:v",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]


def interval_command(ffmpeg: str, path: Path, start: float) -> list[str]:
    """Masks of the differences between frames shortly after ``start``."""
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        _timestamp(start),
        "-t",
        f"{INTERVAL_SECONDS}",
        "-i",
        str(path),
        "-vf",
        f"fps={INTERVAL_FPS},format=gray,tblend=all_mode=difference,{_MASK_FILTER}",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]


def motion_command(ffmpeg: str, path: Path, start: float, seconds: float) -> list[str]:
    """ffmpeg's own detection from motion vectors; the result is in the log."""
    return [
        ffmpeg,
        "-hide_banner",
        "-flags2",
        "+export_mvs",
        "-ss",
        _timestamp(start),
        "-t",
        f"{seconds:.3f}",
        "-i",
        str(path),
        "-vf",
        "cropdetect=mode=mvedges:reset=0",
        "-f",
        "null",
        "-",
    ]


_CROP_IN_LOG = re.compile(r"crop=(\d+):(\d+):(\d+):(\d+)")


def crop_from_log(log: str) -> CropRect | None:
    """The last rectangle cropdetect printed (reset=0: it only grows)."""
    found = _CROP_IN_LOG.findall(log)
    if not found:
        return None
    width, height, x, y = (int(value) for value in found[-1])
    return CropRect(width, height, x, y) if width > 0 and height > 0 else None


def preview_command(ffmpeg: str, path: Path, rect: CropRect, at: float, output: Path) -> list[str]:
    """A still frame with the rectangle drawn on it, to check the result by eye."""
    box = f"drawbox=x={rect.x}:y={rect.y}:w={rect.width}:h={rect.height}:color=red@0.9:t=4"
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        _timestamp(at),
        "-i",
        str(path),
        "-frames:v",
        "1",
        "-vf",
        box,
        str(output),
    ]


def run_capture(command: Sequence[str]) -> tuple[int, bytes, str]:
    """Run quietly in the background (no window, low priority) and capture the output."""
    result = subprocess.run(
        list(command),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        creationflags=BACKGROUND_FLAGS,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr.decode("utf-8", "replace")


def _split_masks(data: bytes, width: int, height: int) -> list[Mask]:
    frame = width * height
    return [
        Mask(width, height, data[offset : offset + frame])
        for offset in range(0, len(data) - frame + 1, frame)
    ]


# ------------------------------------------------------------------ detector


@dataclass
class CropDetector:
    """Runs the methods; ffmpeg, ffprobe and the command runner are injectable."""

    ffmpeg: str | None = None
    ffprobe: str | None = None
    run: CommandRunner = run_capture

    def __post_init__(self) -> None:
        self.ffmpeg = self.ffmpeg or shutil.which("ffmpeg")
        self.ffprobe = self.ffprobe or shutil.which("ffprobe")

    def size(self, path: Path) -> VideoSize:
        if self.ffprobe is None:
            raise DetectError(t("error.ffprobe_missing"))
        code, out, err = self.run(
            [
                self.ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height:format=duration",
                "-of",
                "json",
                str(path),
            ]
        )
        try:
            info = json.loads(out.decode("utf-8"))
            stream = info["streams"][0]
            return VideoSize(
                int(stream["width"]), int(stream["height"]), float(info["format"]["duration"])
            )
        except (ValueError, KeyError, IndexError, TypeError):
            reason = err.strip().splitlines()[-1] if err.strip() else f"exit code {code}"
            raise DetectError(t("error.video_unreadable", path=path, reason=reason)) from None

    def detect(
        self,
        path: Path,
        methods: Sequence[str] = METHODS,
        start: float | None = None,
        end: float | None = None,
    ) -> Detection:
        """Try ``methods`` in order and stop at the first accepted rectangle.

        ``start``/``end`` (seconds) limit the interval and motion methods; the
        frames method always looks at the whole recording.
        """
        if self.ffmpeg is None:
            raise DetectError(t("error.ffmpeg_missing"))
        size = self.size(path)
        begin = max(0.0, start or 0.0)
        finish = min(size.duration, end) if end is not None else size.duration
        if finish <= begin:
            raise DetectError(
                t("error.detect.empty_interval", begin=f"{begin:g}", end=f"{finish:g}")
            )
        attempts: list[Attempt] = []
        for method in methods:
            if method == "frames":
                attempt = self._frames(path, size)
            elif method == "interval":
                attempt = self._interval(path, size, begin, finish)
            elif method == "motion":
                attempt = self._motion(path, size, begin, finish)
            else:
                raise DetectError(
                    t(
                        "error.detect.unknown_method",
                        method=repr(method),
                        choices=", ".join(METHODS),
                    )
                )
            attempts.append(attempt)
            if attempt.accepted:
                break
        return Detection(size, tuple(attempts))

    def _masks(self, command: Sequence[str], size: VideoSize) -> tuple[list[Mask], str]:
        code, out, err = self.run(command)
        if code != 0:
            return [], (err.strip().splitlines() or [f"exit code {code}"])[-1]
        return _split_masks(out, size.width, size.height), ""

    def _from_masks(self, method: str, masks: list[Mask], size: VideoSize, error: str) -> Attempt:
        if not masks:
            return Attempt(method, None, False, f"ffmpeg gave no frames ({error or 'empty'})")
        mask = combine(masks)
        rect = changed_area(mask)
        fill = fill_share(mask, rect) if rect is not None else 0.0
        accepted, reason = judge(rect, size, mask.changed_share(), fill)
        return Attempt(method, rect, accepted, reason, mask)

    def _frames(self, path: Path, size: VideoSize) -> Attempt:
        times = [size.duration * point for point in FRAME_POINTS]
        masks, error = self._masks(frames_command(self.ffmpeg or "", path, times), size)
        return self._from_masks("frames", masks, size, error)

    def _interval(self, path: Path, size: VideoSize, begin: float, finish: float) -> Attempt:
        length = max(0.0, finish - begin - INTERVAL_SECONDS)
        points = [begin + length * (i + 0.5) / INTERVAL_POINTS for i in range(INTERVAL_POINTS)]
        masks: list[Mask] = []
        error = ""
        for point in points:
            found, error = self._masks(interval_command(self.ffmpeg or "", path, point), size)
            masks += found
        return self._from_masks("interval", masks, size, error)

    def _motion(self, path: Path, size: VideoSize, begin: float, finish: float) -> Attempt:
        seconds = min(MOTION_SECONDS, finish - begin)
        middle = (begin + finish - seconds) / 2
        code, _, log = self.run(motion_command(self.ffmpeg or "", path, middle, seconds))
        rect = crop_from_log(log) if code == 0 else None
        if rect is None:
            return Attempt(
                "motion", None, False, "no motion vectors found (the codec may not export them)"
            )
        # cropdetect gives no changed-pixel share; judge the area only.
        accepted, reason = judge(rect, size, 1.0)
        return Attempt("motion", rect, accepted, reason.split(",")[0])

    def preview(self, path: Path, rect: CropRect, output: Path, size: VideoSize) -> bool:
        """Write a frame from the middle with the rectangle drawn on it."""
        command = preview_command(self.ffmpeg or "", path, rect, size.duration / 2, output)
        code, _, _ = self.run(command)
        return code == 0 and output.is_file()
