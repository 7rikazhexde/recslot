"""Finding a large black rectangle in a picture, with pictures made up here.

A picture is a list of light dots on black, or of black rectangles on a light one, four bytes a
dot as ffmpeg and macOS give them.
"""

import pytest

from recslot.blackpart import COLUMNS, ROWS, Cells, black_cells, black_share, in_both

Box = tuple[int, int, int, int]  # left, top, width, height in cells


def cells(*black: Box) -> Cells:
    """A light grid with these black rectangles."""

    def inside(column: int, row: int) -> bool:
        return any(x <= column < x + w and y <= row < y + h for x, y, w, h in black)

    return tuple(tuple(inside(c, r) for c in range(COLUMNS)) for r in range(ROWS))


@pytest.mark.parametrize(
    ("black", "expected"),
    [
        ([(30, 20, 80, 45)], 25),  # a video inside a page
        ([(0, 20, 160, 60)], 67),  # a video as wide as the window
        ([(0, 0, 160, 90)], 100),
        ([(30, 20, 40, 45), (70, 20, 40, 45), (0, 80, 20, 10)], 25),
        ([], None),
        ([(30, 20, 40, 30)], None),  # 8 percent
        ([(0, 30, 160, 17)], None),  # wide, but too low
        ([(0, 0, 160, 20), (0, 70, 160, 20)], None),  # bars around a wide film
        ([(0, 0, 50, 90), (110, 0, 50, 90)], None),  # bars beside an upright video
    ],
)
def test_black_share(black: list[Box], expected: int | None) -> None:
    """Checks: black_share for videos in a page, small and flat parts, and the bars of films.
    Expected: the share of the largest rectangle; None for what is too small and for bars.
    """
    assert black_share(cells(*black)) == expected


def test_text_on_black_is_not_a_black_part() -> None:
    """Checks: a black page with lines of text all over it.
    Expected: None, as no large rectangle is free of text.
    """
    lines = tuple(tuple(r % 6 != 0 for _ in range(COLUMNS)) for r in range(ROWS))
    assert black_share(lines) is None


def test_only_what_stays_black_counts() -> None:
    """Checks: in_both for a black part that moves away, and one that stays.
    Expected: None for the first, the part for the second.
    """
    here, there, both = (10, 10, 60, 40), (90, 45, 60, 40), (20, 20, 50, 30)
    assert black_share(in_both(cells(here), cells(there))) is None
    assert black_share(in_both(cells(here), cells(both))) == 10


def test_cells_of_a_part_of_a_large_picture() -> None:
    """Checks: black_cells of an area of a 700x500 picture whose rows have 12 more bytes; a
        rectangle in it is black, and one value of it is 2, as close to black as rounding gets.
    Expected: the cells of the rectangle are black, the others are not, and the bytes that are
        no dots do not matter.
    """
    width, height, row = 700, 500, 700 * 4 + 12
    data = bytearray(b"\x50\x50\x50\xff" * width + b"\xff" * 12) * height
    for y in range(100, 325):  # black from (150, 100) to (550, 325)
        data[y * row + 150 * 4 : y * row + 550 * 4] = b"\x00\x00\x02\xff" * 400
    found = black_cells(bytes(data), row, 30, 10, 640, 450)
    # (120, 90, 400, 225) of 640x450 is 30, 18, 100, 45 in cells.
    assert found == cells((30, 18, 100, 45))
    assert black_share(found) == 31
