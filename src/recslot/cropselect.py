"""Choosing a crop rectangle by hand: frames from the video and the geometry.

The GUI shows a frame scaled down to fit and lets the user drag a rectangle on
it. Everything here is kept in the video's own pixels; the GUI converts to and
from its display size with ``Scale``. Frames are extracted with ffmpeg, so this
needs nothing beyond the standard library.
"""

import json
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from recslot.crop import CropRect
from recslot.cropdetect import CommandRunner, DetectError, run_capture
from recslot.i18n import t

DEFAULT_FPS = 30.0


@dataclass(frozen=True)
class VideoFacts:
    width: int
    height: int
    duration: float
    fps: float

    @property
    def frame_seconds(self) -> float:
        return 1 / self.fps if self.fps > 0 else 1 / DEFAULT_FPS


@dataclass(frozen=True)
class Scale:
    """Display size of a frame shown at ``display_width`` pixels wide."""

    video_width: int
    video_height: int
    display_width: float

    @property
    def factor(self) -> float:
        return self.display_width / self.video_width

    @property
    def display_height(self) -> float:
        return self.video_height * self.factor

    def to_video(self, x: float, y: float) -> tuple[int, int]:
        """A display position as video pixels, clamped to the video."""
        vx = round(x / self.factor)
        vy = round(y / self.factor)
        return min(max(vx, 0), self.video_width), min(max(vy, 0), self.video_height)

    def to_display(self, rect: CropRect) -> tuple[float, float, float, float]:
        """(left, top, width, height) of ``rect`` on the display."""
        f = self.factor
        return rect.x * f, rect.y * f, rect.width * f, rect.height * f


def rect_between(a: tuple[int, int], b: tuple[int, int]) -> CropRect | None:
    """The rectangle with corners ``a`` and ``b`` (any order), or None if it is empty."""
    left, right = sorted((a[0], b[0]))
    top, bottom = sorted((a[1], b[1]))
    if right - left < 2 or bottom - top < 2:
        return None
    return CropRect(right - left, bottom - top, left, top)


def clamp_rect(rect: CropRect, width: int, height: int) -> CropRect | None:
    """``rect`` cut to the video, or None if nothing of it is left."""
    left = min(max(rect.x, 0), width)
    top = min(max(rect.y, 0), height)
    right = min(rect.x + rect.width, width)
    bottom = min(rect.y + rect.height, height)
    return rect_between((left, top), (right, bottom))


def rect_text(rect: CropRect) -> str:
    """The ``W:H:X:Y`` form used for presets."""
    return f"{rect.width}:{rect.height}:{rect.x}:{rect.y}"


@dataclass(frozen=True)
class Lens:
    """Where to place an enlarged copy of the frame so ``center`` sits in a square view."""

    zoom: int
    size: int

    def placement(
        self, center: tuple[int, int], video_width: int, video_height: int
    ) -> tuple[float, float, float, float]:
        """(left, top, width, height) of the enlarged frame inside the view."""
        x, y = center
        half = self.size / 2
        return (
            half - (x + 0.5) * self.zoom,
            half - (y + 0.5) * self.zoom,
            video_width * self.zoom,
            video_height * self.zoom,
        )


def _fps(text: str) -> float:
    try:
        value = Fraction(text)
    except (ValueError, ZeroDivisionError):
        return DEFAULT_FPS
    return float(value) if value > 0 else DEFAULT_FPS


@dataclass
class FrameSource:
    """Reads facts and single frames of one video with ffprobe/ffmpeg."""

    path: Path
    ffmpeg: str | None = None
    ffprobe: str | None = None
    run: CommandRunner = run_capture

    def __post_init__(self) -> None:
        self.ffmpeg = self.ffmpeg or shutil.which("ffmpeg")
        self.ffprobe = self.ffprobe or shutil.which("ffprobe")

    def facts(self) -> VideoFacts:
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
                "stream=width,height,avg_frame_rate:format=duration",
                "-of",
                "json",
                str(self.path),
            ]
        )
        try:
            info = json.loads(out.decode("utf-8"))
            stream = info["streams"][0]
            return VideoFacts(
                int(stream["width"]),
                int(stream["height"]),
                float(info["format"]["duration"]),
                _fps(str(stream.get("avg_frame_rate", ""))),
            )
        except (ValueError, KeyError, IndexError, TypeError):
            reason = err.strip().splitlines()[-1] if err.strip() else f"exit code {code}"
            raise DetectError(t("error.video_unreadable", path=self.path, reason=reason)) from None

    def frame_command(self, seconds: float) -> list[str]:
        return [
            self.ffmpeg or "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{max(0.0, seconds):.3f}",
            "-i",
            str(self.path),
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-",
        ]

    def frame(self, seconds: float) -> bytes:
        """The frame at ``seconds`` as PNG bytes, in the video's own size."""
        if self.ffmpeg is None:
            raise DetectError(t("error.ffmpeg_missing"))
        code, out, err = self.run(self.frame_command(seconds))
        if code != 0 or not out:
            lines: Sequence[str] = err.strip().splitlines() or [f"exit code {code}"]
            raise DetectError(
                t("error.detect.frame_unreadable", seconds=f"{seconds:.2f}", reason=lines[-1])
            )
        return out
