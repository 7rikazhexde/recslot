"""A large black rectangle in a picture: a protected video often leaves one in its page.

A black background or a dark scene looks the same, so this is only good for a warning. The
picture is judged as a coarse grid, and only what is black in several pictures counts.
"""

COLUMNS = 160
ROWS = 90
# The brightest value of a black dot, of 255.
BLACK_LEVEL = 2
# A smaller rectangle is not reported: a share of the picture, and of its width and height.
MIN_AREA = 0.1
MIN_SIDE = 0.2
# How many dots are looked at in a cell, across and down.
SAMPLES = 4

Cells = tuple[tuple[bool, ...], ...]


def black_cells(data: bytes, row_bytes: int, left: int, top: int, width: int, height: int) -> Cells:
    """Which cells of this part of a picture are black (four bytes a dot; the last is ignored)."""

    def places(start: int, size: int, cells: int) -> list[int]:
        count = cells * (1 if size <= cells else SAMPLES)
        return [start + (2 * i + 1) * size // (2 * count) for i in range(count)]

    columns, rows = places(left, width, COLUMNS), places(top, height, ROWS)
    across, down = len(columns) // COLUMNS, len(rows) // ROWS
    cells = []
    for row in range(ROWS):
        black = [True] * COLUMNS
        for y in rows[row * down : (row + 1) * down]:
            begin = y * row_bytes
            for index, x in enumerate(columns):
                dot = begin + x * 4
                if max(data[dot : dot + 3]) > BLACK_LEVEL:
                    black[index // across] = False
        cells.append(tuple(black))
    return tuple(cells)


def in_both(one: Cells, other: Cells) -> Cells:
    """The cells that are black in both pictures."""
    return tuple(
        tuple(a and b for a, b in zip(*rows, strict=True)) for rows in zip(one, other, strict=True)
    )


def _is_bar(start: int, size: int, whole: int, spans: bool) -> bool:
    """Whether it is a bar beside a film or an upright video, along one side of the picture."""
    return spans and size * 2 < whole and (start == 0 or start + size == whole)


def _counts(x: int, y: int, width: int, height: int) -> bool:
    if width < MIN_SIDE * COLUMNS or height < MIN_SIDE * ROWS:
        return False
    if width * height < MIN_AREA * COLUMNS * ROWS:
        return False
    return not (
        _is_bar(y, height, ROWS, width == COLUMNS) or _is_bar(x, width, COLUMNS, height == ROWS)
    )


def black_share(cells: Cells) -> int | None:
    """The size of the largest black rectangle in percent of the picture, or None without one."""
    largest = 0
    heights = [0] * COLUMNS  # the black cells above and in this row, for each column
    for row, line in enumerate(cells):
        below = cells[row + 1] if row + 1 < ROWS else (False,) * COLUMNS
        heights = [height + 1 if black else 0 for height, black in zip(heights, line, strict=True)]
        open_from: list[tuple[int, int]] = []  # (first column, height), growing in height
        for column, height in enumerate([*heights, 0]):
            first = column
            while open_from and open_from[-1][1] > height:
                first, tall = open_from.pop()
                # Part of a larger one below: a bar must be judged as a whole.
                if all(below[first:column]):
                    continue
                if _counts(first, row - tall + 1, column - first, tall):
                    largest = max(largest, (column - first) * tall)
            if height and (not open_from or open_from[-1][1] < height):
                open_from.append((first, height))
    return round(100 * largest / (COLUMNS * ROWS)) if largest else None
