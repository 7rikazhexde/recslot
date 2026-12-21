"""The window grows for a dialog of a fixed size and gets its old size back."""

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from recslot.gui import window as module
from recslot.gui.window import WindowRoom


def make(**values: object) -> Any:
    window: Any = SimpleNamespace(
        width=960, height=700, left=900, top=300, min_width=960, min_height=600,
        maximized=False, full_screen=False,
    )  # fmt: skip
    window.page = SimpleNamespace(update=lambda: None)
    vars(window).update(values)
    return window


def room(window: Any) -> WindowRoom:
    return WindowRoom(SimpleNamespace(window=window))  # type: ignore[arg-type]


@pytest.fixture(autouse=True)
def screen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "work_area", lambda x, y: (0, 0, 1920, 1032))
    monkeypatch.setattr(module, "SETTLE_SECONDS", 0)


def test_it_grows_inside_the_screen_and_shrinks_back() -> None:
    """Checks: enlarge(1130, 960) on a 960x700 window near the lower right of a 1920x1032 work area,
        then restore().
    Expected: the window and its minimum size become 1130x960, moved left and up to stay on the
        screen; restore() brings back every value it had.
    """
    window = make()
    before = dict(vars(window))
    opened = room(window)
    assert opened.enlarge(1130, 960) == (1130, 960)
    assert (window.width, window.height, window.min_width, window.min_height) == (
        1130, 960, 1130, 960,
    )  # fmt: skip
    assert (window.left, window.top) == (1920 - 1130, 1032 - 960)
    asyncio.run(opened.restore())
    assert vars(window) == before


def test_a_large_window_keeps_its_size() -> None:
    """Checks: enlarge(1130, 960) on a window that is already 1400x1000.
    Expected: the size and position do not change.
    """
    window = make(width=1400, height=1000, left=100, top=10)
    assert room(window).enlarge(1130, 960) == (1400, 1000)
    assert (window.width, window.height, window.left, window.top) == (1400, 1000, 100, 10)


def test_a_small_screen_limits_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: enlarge(1130, 960) on a 1024x728 work area.
    Expected: the window gets the whole work area, at (0, 0).
    """
    monkeypatch.setattr(module, "work_area", lambda x, y: (0, 0, 1024, 728))
    window = make(left=10, top=10)
    assert room(window).enlarge(1130, 960) == (1024, 728)
    assert (window.left, window.top) == (0, 0)


def test_a_maximized_window_is_left_alone() -> None:
    """Checks: enlarge and restore on a maximized window.
    Expected: the window's size is returned and none of its values change.
    """
    window = make(maximized=True, width=1920, height=1032)
    before = dict(vars(window))
    opened = room(window)
    assert opened.enlarge(1130, 960) == (1920, 1032)
    asyncio.run(opened.restore())
    assert vars(window) == before
