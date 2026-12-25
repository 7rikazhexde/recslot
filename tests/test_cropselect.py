"""The parts of the crop selection dialog that do not need a window: scaling, rectangles, the lens
and the frames read with ffmpeg.
"""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from recslot.crop import CropRect
from recslot.cropdetect import DetectError
from recslot.cropselect import (
    WHOLE,
    FrameSource,
    Grip,
    Lens,
    Scale,
    clamp_rect,
    grip_at,
    grip_point,
    move_rect,
    rect_between,
    rect_text,
)

SCALE = Scale(1920, 1080, 800)


def test_scale_round_trip() -> None:
    """Checks: Scale for a 1920x1080 video shown 800 wide.
    Expected: 450 high; a display point and a rectangle convert to the video and back.
    """
    assert SCALE.display_height == pytest.approx(450)
    assert SCALE.to_video(400, 225) == (960, 540)
    assert SCALE.to_display(CropRect(960, 540, 480, 270)) == pytest.approx((200, 112.5, 400, 225))


def test_scale_clamps_to_the_video() -> None:
    """Checks: to_video with a point outside the shown frame.
    Expected: the point is moved to the nearest edge of the video.
    """
    assert SCALE.to_video(-10, 900) == (0, 1080)


def test_rect_between_any_corner_order() -> None:
    """Checks: rect_between with the corners in reverse order, and with two points close together.
    Expected: the same rectangle whatever the order; None for a click that did not drag.
    """
    assert rect_between((900, 600), (100, 50)) == CropRect(800, 550, 100, 50)
    assert rect_between((5, 5), (6, 100)) is None  # a click, not a drag


def test_clamp_rect() -> None:
    """Checks: clamp_rect with a rectangle that runs past the video, and one with no height.
    Expected: the first is moved inside the video with its size kept; the second gives None.
    """
    assert clamp_rect(CropRect(500, 500, 1700, 900), 1920, 1080) == CropRect(220, 180, 1700, 900)
    assert clamp_rect(CropRect(10, 10, 1920, 0), 1920, 1080) is None


# Shown at half its size: the frame is at (200, 100) to (600, 300) on the display.
HALF = Scale(1600, 900, 800)
FRAME = CropRect(800, 400, 400, 200)


@pytest.mark.parametrize(
    ("position", "expected"),
    [
        ((200, 200), Grip(-1, 0)),
        ((608, 200), Grip(1, 0)),  # 8 px outside still counts
        ((400, 107), Grip(0, -1)),
        ((400, 300), Grip(0, 1)),
        ((195, 95), Grip(-1, -1)),
        ((600, 300), Grip(1, 1)),
        ((400, 200), WHOLE),
        ((609, 200), None),
        ((400, 50), None),
    ],
)
def test_what_a_drag_takes(position: tuple[float, float], expected: Grip | None) -> None:
    """Checks: grip_at on and near the edges and corners of a frame, inside it and outside.
    Expected: the edge or corner within 8 px of the display, the whole frame inside, and None
        (a new frame) outside.
    """
    assert grip_at(HALF, FRAME, *position) == expected


def test_only_adjusting_never_draws() -> None:
    """Checks: grip_at with adjust_only outside the frame, and inside one that fills the video.
    Expected: the edge or corner on that side; the whole frame.
    """
    assert grip_at(HALF, FRAME, 700, 200, adjust_only=True) == Grip(1, 0)
    assert grip_at(HALF, FRAME, 10, 440, adjust_only=True) == Grip(-1, 1)
    assert grip_at(HALF, CropRect(1600, 900, 0, 0), 400, 200, adjust_only=True) == WHOLE


def test_a_frame_that_fills_the_video_leaves_room_to_draw() -> None:
    """Checks: grip_at inside and at the edge of a frame as large as the video.
    Expected: a new frame inside, as this one cannot be moved; its edge can be taken.
    """
    full = CropRect(1600, 900, 0, 0)
    assert grip_at(HALF, full, 400, 200) is None
    assert grip_at(HALF, full, 2, 200) == Grip(-1, 0)


def test_a_small_frame_can_be_moved() -> None:
    """Checks: grip_at in the middle of a frame that is 10 px wide and high on the display.
    Expected: the whole frame, not an edge.
    """
    assert grip_at(HALF, CropRect(20, 20, 400, 200), 205, 105) == WHOLE


@pytest.mark.parametrize(
    ("grip", "by", "expected"),
    [
        (Grip(-1, 0), (10, 99), CropRect(790, 400, 410, 200)),
        (Grip(1, 1), (10, -20), CropRect(810, 380, 400, 200)),
        (WHOLE, (10, -20), CropRect(800, 400, 410, 180)),
        (WHOLE, (9999, -9999), CropRect(800, 400, 800, 0)),
        (Grip(-1, -1), (-9999, -9999), CropRect(1200, 600, 0, 0)),
        (Grip(1, 0), (9999, 0), CropRect(1200, 400, 400, 200)),
        (Grip(-1, 0), (9999, 0), CropRect(2, 400, 1198, 200)),
        (Grip(0, 1), (0, -9999), CropRect(800, 2, 400, 200)),
    ],
)
def test_move_rect(grip: Grip, by: tuple[int, int], expected: CropRect) -> None:
    """Checks: move_rect for an edge, a corner and the whole frame, also much too far.
    Expected: only the grip moves; nothing leaves the video, the whole frame keeps its size, and
        an edge stops 2 px before the opposite one.
    """
    assert move_rect(FRAME, grip, by, 1600, 900) == expected


def test_grip_point_is_on_the_moved_edge() -> None:
    """Checks: grip_point for the left edge, the lower right corner and the whole frame.
    Expected: the first or last pixel inside the frame at a moved edge; otherwise the given
        point, kept inside the frame.
    """
    assert grip_point(FRAME, Grip(-1, 0), (0, 300)) == (400, 300)
    assert grip_point(FRAME, Grip(1, 1), (0, 0)) == (1199, 599)
    assert grip_point(FRAME, WHOLE, (500, 9999)) == (500, 599)


def test_rect_text_is_a_preset_value() -> None:
    """Checks: rect_text for a rectangle.
    Expected: "x:y:width:height", the form a crop preset uses.
    """
    assert rect_text(CropRect(917, 516, 42, 311)) == "917:516:42:311"


def test_lens_centers_the_pixel() -> None:
    """Checks: Lens.placement at four times zoom for pixel (10, 20).
    Expected: the middle of the enlarged pixel is at the middle of the lens, and the enlarged frame
        is 7680x4320.
    """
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
    """Checks: FrameSource.facts from ffprobe's JSON for a 120 fps, 60 second video.
    Expected: width, height, duration and the length of one frame (1/120 s).
    """
    info = {
        "streams": [{"width": 1920, "height": 1080, "avg_frame_rate": "120/1"}],
        "format": {"duration": "60.0"},
    }
    facts = source(probe=(0, json.dumps(info).encode(), "")).facts()
    assert (facts.width, facts.height, facts.duration) == (1920, 1080, 60.0)
    assert facts.frame_seconds == pytest.approx(1 / 120)


def test_facts_with_an_unknown_frame_rate() -> None:
    """Checks: facts when ffprobe gives the frame rate "0/0".
    Expected: 30 fps is assumed.
    """
    info = {
        "streams": [{"width": 640, "height": 360, "avg_frame_rate": "0/0"}],
        "format": {"duration": "5"},
    }
    assert source(probe=(0, json.dumps(info).encode(), "")).facts().fps == 30.0


def test_frame_is_png_bytes() -> None:
    """Checks: FrameSource.frame when ffmpeg succeeds.
    Expected: the PNG bytes ffmpeg wrote.
    """
    assert source(frame=(0, b"\x89PNG...", "")).frame(12.5) == b"\x89PNG..."


@pytest.mark.lang("en")  # the message is checked in English
def test_frame_failure_is_an_error() -> None:
    """Checks: FrameSource.frame when ffmpeg fails.
    Expected: DetectError naming the time (12.50 s) and ffmpeg's message.
    Notes: checked in English.
    """
    with pytest.raises(DetectError, match=r"12\.50 s: broken"):
        source(frame=(1, b"", "broken\n")).frame(12.5)


def test_frame_command_seeks_before_the_input() -> None:
    """Checks: the ffmpeg command for the frame at 3 seconds.
    Expected: -ss 3.000 comes before -i (a fast seek), and the frame goes to standard output.
    """
    command = FrameSource(Path("a.mp4"), ffmpeg="ffmpeg", ffprobe="ffprobe").frame_command(3)
    assert command[command.index("-ss") + 1] == "3.000"
    assert command.index("-ss") < command.index("-i")
    assert command[-1] == "-"
