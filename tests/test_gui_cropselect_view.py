"""The crop selection dialog is sized so that nothing of it is cut off."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import flet as ft
import pytest

from recslot.config import Config
from recslot.crop import CropRect
from recslot.cropselect import WHOLE, Grip, Scale, VideoFacts
from recslot.gui.app import MIN_WIDTH
from recslot.gui.cropselect_view import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    MIN_CONTENT_WIDTH,
    NOTE_HEIGHT,
    OUTER_WIDTH,
    CropSelectDialog,
    box_border,
    content_size,
    corner_note,
    frame_size,
    is_adjust_key,
    pointer_for,
)
from recslot.i18n import t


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


@pytest.mark.usefixtures("mac")
def test_a_mac_explains_the_black_corners() -> None:
    """Checks: corner_note and content_size on a Mac.
    Expected: there is a note with the text about the corners; the dialog is taller by the note.
    """
    note = corner_note()
    assert note is not None
    text = note.controls[1]
    assert isinstance(text, ft.Text)
    assert text.value == t("select.corners")
    assert content_size(800, 450, NOTE_HEIGHT)[1] == content_size(800, 450)[1] + NOTE_HEIGHT


def test_windows_does_not_show_the_note() -> None:
    """Checks: corner_note on Windows.
    Expected: there is none, so the dialog stays as it was.
    """
    assert corner_note() is None


class FakePage:
    """Takes the place of the Flet page: it only counts as shown."""

    def __init__(self) -> None:
        self.window = SimpleNamespace()

    def update(self) -> None:
        """Nothing is drawn."""

    def show_dialog(self, dialog: ft.AlertDialog) -> None:
        """The dialog stays closed."""

    def run_task(self, handler: Any, *args: Any) -> None:
        """Loading the video and moving the focus are left out."""


@pytest.fixture
def dialog() -> CropSelectDialog:
    """A dialog for a 1600x900 video shown at half its size, with a frame in the middle."""
    made = CropSelectDialog(
        cast(ft.Page, FakePage()),
        Path("a.mp4"),
        Config(),
        Path("config.toml"),
        on_saved=lambda config, name: None,
        log=lambda line: None,
        initial=CropRect(800, 400, 400, 200),
    )
    made.open()
    made.facts = VideoFacts(1600, 900, 10.0, 30.0)
    made.scale = Scale(1600, 900, 800)
    made._show_rect()
    made.keys_ready = True
    return made


def event(**values: Any) -> Any:
    """What a handler reads of a Flet event."""
    return SimpleNamespace(**values)


def drag(dialog: CropSelectDialog, start: tuple[int, int], end: tuple[int, int]) -> None:
    """Press the mouse button at a display position, move to another and release it."""
    dialog._on_pan_down(event(local_position=ft.Offset(*start)))
    dialog._on_pan_update(event(local_position=ft.Offset(*end)))
    dialog._on_pan_end(event())


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ((203, 200), (213, 230), CropRect(780, 400, 420, 200)),  # the left edge
        ((600, 300), (610, 290), CropRect(820, 380, 400, 200)),  # the lower right corner
        ((400, 200), (410, 210), CropRect(800, 400, 420, 220)),  # the whole frame
        ((700, 350), (750, 400), CropRect(100, 100, 1400, 700)),  # a new frame
        ((700, 350), (702, 352), CropRect(800, 400, 400, 200)),  # a click
        ((200, 200), (202, 200), CropRect(800, 400, 400, 200)),  # a click on an edge
    ],
)
def test_drag(
    dialog: CropSelectDialog, start: tuple[int, int], end: tuple[int, int], expected: CropRect
) -> None:
    """Checks: a drag on an edge, a corner, inside and outside the frame, and tiny ones.
    Expected: the edge, the corner or the frame moves by the way of the mouse, a new frame is
        drawn outside, and a click changes nothing.
    """
    drag(dialog, start, end)
    assert dialog.rect == expected


def test_drag_with_ctrl_held(dialog: CropSelectDialog) -> None:
    """Checks: a drag outside the frame while Ctrl is held, and after it was released.
    Expected: the right edge moves; then a new frame is drawn.
    """
    dialog._on_adjust_key("Control Left", held=True)
    drag(dialog, (700, 200), (710, 200))
    assert dialog.rect == CropRect(820, 400, 400, 200)
    dialog._on_adjust_key("Control Left", held=False)
    drag(dialog, (700, 350), (750, 400))
    assert dialog.rect == CropRect(100, 100, 1400, 700)


def test_no_frame_is_drawn_with_ctrl_held(dialog: CropSelectDialog) -> None:
    """Checks: a drag with Ctrl held when there is no frame yet.
    Expected: there is still none.
    """
    dialog.rect = None
    for field in dialog.fields.values():
        field.value = ""
    dialog._on_adjust_key("Control Left", held=True)
    drag(dialog, (100, 100), (200, 200))
    assert dialog.rect is None


def test_leaving_the_window_releases_ctrl(dialog: CropSelectDialog) -> None:
    """Checks: release_keys while Ctrl is held.
    Expected: a drag outside the frame draws again.
    """
    dialog._on_adjust_key("Control Left", held=True)
    dialog.release_keys()
    drag(dialog, (700, 350), (750, 400))
    assert dialog.rect == CropRect(100, 100, 1400, 700)


def test_arrow_keys_move_what_was_clicked(dialog: CropSelectDialog) -> None:
    """Checks: arrow keys after a click on the right edge, and after one inside the frame.
    Expected: only the edge moves by 1 px, and the magnifier is on it; then the whole frame.
    """
    drag(dialog, (600, 200), (600, 200))
    dialog._on_arrow(event(key="Arrow Left"))
    dialog._on_arrow(event(key="Arrow Up"))
    assert dialog.rect == CropRect(799, 400, 400, 200)
    assert dialog.lens_center[0] == 1198
    drag(dialog, (400, 200), (400, 200))
    dialog._on_arrow(event(key="Arrow Up"))
    assert dialog.rect == CropRect(799, 400, 400, 199)


def test_arrow_keys_of_other_fields_do_not_move_the_frame(dialog: CropSelectDialog) -> None:
    """Checks: an arrow key while the unseen field does not have the focus.
    Expected: the frame stays.
    """
    dialog._on_keys_gone(event())
    dialog._on_arrow(event(key="Arrow Left"))
    assert dialog.rect == CropRect(800, 400, 400, 200)


def test_typed_numbers_count_before_a_drag(dialog: CropSelectDialog) -> None:
    """Checks: a width typed without Enter, then a drag inside the frame.
    Expected: the frame has the typed width and moved.
    """
    dialog.fields["w"].value = "700"
    drag(dialog, (400, 200), (410, 200))
    assert dialog.rect == CropRect(700, 400, 420, 200)


def test_the_pointer_and_the_border_show_the_grip() -> None:
    """Checks: pointer_for a new frame, the whole one, an edge and two corners; box_border.
    Expected: a different pointer for each; only the chosen edge has another color.
    """
    grips = [None, WHOLE, Grip(-1, 0), Grip(0, 1), Grip(1, 1), Grip(1, -1)]
    assert len({pointer_for(grip) for grip in grips}) == len(grips)
    border = box_border(Grip(-1, 0))
    assert border.left != border.right == border.top == border.bottom


def test_ctrl_only_adjusts_on_windows() -> None:
    """Checks: is_adjust_key on Windows.
    Expected: Ctrl counts, the Windows key does not.
    """
    assert is_adjust_key("Control Right") and not is_adjust_key("Meta Left")


@pytest.mark.usefixtures("mac")
def test_command_only_adjusts_on_a_mac() -> None:
    """Checks: is_adjust_key on a Mac.
    Expected: Command counts, Ctrl does not, as Ctrl and a click are a right click.
    """
    assert is_adjust_key("Meta Left") and not is_adjust_key("Control Left")
