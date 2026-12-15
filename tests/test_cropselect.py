import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from recslot.crop import CropRect
from recslot.cropdetect import DetectError
from recslot.cropselect import (
    FrameSource,
    Lens,
    Scale,
    clamp_rect,
    rect_between,
    rect_text,
)

SCALE = Scale(1920, 1080, 800)


def test_scale_round_trip() -> None:
    assert SCALE.display_height == pytest.approx(450)
    assert SCALE.to_video(400, 225) == (960, 540)
    assert SCALE.to_display(CropRect(960, 540, 480, 270)) == pytest.approx((200, 112.5, 400, 225))


def test_scale_clamps_to_the_video() -> None:
    assert SCALE.to_video(-10, 900) == (0, 1080)


def test_rect_between_any_corner_order() -> None:
    assert rect_between((900, 600), (100, 50)) == CropRect(800, 550, 100, 50)
    assert rect_between((5, 5), (6, 100)) is None  # a click, not a drag


def test_clamp_rect() -> None:
    assert clamp_rect(CropRect(500, 500, 1700, 900), 1920, 1080) == CropRect(220, 180, 1700, 900)
    assert clamp_rect(CropRect(10, 10, 1920, 0), 1920, 1080) is None


def test_rect_text_is_a_preset_value() -> None:
    assert rect_text(CropRect(917, 516, 42, 311)) == "917:516:42:311"


def test_lens_centers_the_pixel() -> None:
    lens = Lens(zoom=4, size=176)
    left, top, width, height = lens.placement((10, 20), 1920, 1080)
    # Pixel (10, 20) spans 40..44 x 80..84 when enlarged; its middle lands on 88.
    assert (left + 42, top + 82) == (88, 88)
    assert (width, height) == (7680, 4320)


def source(**answers: tuple[int, bytes, str]) -> FrameSource:
    """A FrameSource whose ffprobe/ffmpeg give the ``probe``/``frame`` answers."""

    def run(command: Sequence[str]) -> tuple[int, bytes, str]:
        return answers["probe" if command[0] == "ffprobe" else "frame"]

    return FrameSource(Path("a.mp4"), ffmpeg="ffmpeg", ffprobe="ffprobe", run=run)


def test_facts() -> None:
    info = {
        "streams": [{"width": 1920, "height": 1080, "avg_frame_rate": "120/1"}],
        "format": {"duration": "60.0"},
    }
    facts = source(probe=(0, json.dumps(info).encode(), "")).facts()
    assert (facts.width, facts.height, facts.duration) == (1920, 1080, 60.0)
    assert facts.frame_seconds == pytest.approx(1 / 120)


def test_facts_with_an_unknown_frame_rate() -> None:
    info = {
        "streams": [{"width": 640, "height": 360, "avg_frame_rate": "0/0"}],
        "format": {"duration": "5"},
    }
    assert source(probe=(0, json.dumps(info).encode(), "")).facts().fps == 30.0


def test_frame_is_png_bytes() -> None:
    assert source(frame=(0, b"\x89PNG...", "")).frame(12.5) == b"\x89PNG..."


@pytest.mark.lang("en")  # the message is checked in English
def test_frame_failure_is_an_error() -> None:
    with pytest.raises(DetectError, match=r"12\.50 s: broken"):
        source(frame=(1, b"", "broken\n")).frame(12.5)


def test_frame_command_seeks_before_the_input() -> None:
    command = FrameSource(Path("a.mp4"), ffmpeg="ffmpeg", ffprobe="ffprobe").frame_command(3)
    assert command[command.index("-ss") + 1] == "3.000"
    assert command.index("-ss") < command.index("-i")
    assert command[-1] == "-"
