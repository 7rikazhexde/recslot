"""The crop selection dialog is sized so that nothing of it is cut off."""

import pytest

from recslot.gui.app import MIN_WIDTH
from recslot.gui.cropselect_view import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    MIN_CONTENT_WIDTH,
    OUTER_WIDTH,
    content_size,
    frame_size,
)


@pytest.mark.parametrize(
    ("video", "shown"),
    [
        ((1920, 1080), (800, 450)),
        ((7680, 4320), (800, 450)),
        ((5120, 1440), (800, 225)),
        ((1080, 1920), (292.5, 520)),
        ((320, 180), (640, 360)),  # magnified twice at most
    ],
)
def test_the_whole_frame_is_shown(video: tuple[int, int], shown: tuple[float, float]) -> None:
    """Checks: frame_size for 16:9, 8K, 32:9, portrait and very small videos.
    Expected: the frame fits the display area with its aspect ratio kept; a small video is magnified
        twice at most.
    """
    assert frame_size(*video) == pytest.approx(shown)


def test_a_small_screen_shows_a_smaller_frame() -> None:
    """Checks: frame_size for a 1920x1080 video when only 694x370 is free on the screen.
    Expected: the frame is 370 high and keeps 16:9.
    """
    assert frame_size(1920, 1080, 694, 370) == pytest.approx((370 * 16 / 9, 370))


def test_the_dialog_is_as_small_as_the_video_allows() -> None:
    """Checks: content_size for a small video, a full-size one and a tiny one.
    Expected: the small video gives a smaller dialog than the full one; the narrowest dialog is
        MIN_CONTENT_WIDTH, which fits the main window's minimum width.
    """
    small, large = content_size(*frame_size(320, 180)), content_size(DISPLAY_WIDTH, DISPLAY_HEIGHT)
    assert small[0] < large[0] and small[1] < large[1]
    assert content_size(100, 100)[0] == MIN_CONTENT_WIDTH == MIN_WIDTH - OUTER_WIDTH
