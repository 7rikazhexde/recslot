# ruff: noqa: RUF001 - full-width text as a Japanese IME types it
"""The marks on the typed times agree with what the start button accepts."""

from datetime import datetime, timedelta, timezone

import pytest

from recslot.gui.timecheck import Mark, check_duration, check_end, check_start
from recslot.schedule import ScheduleError, parse_time_of_day, resolve_schedule

NOW = datetime(2026, 12, 19, 22, 20, 30, tzinfo=timezone(timedelta(hours=9)))
BAD_TIMES = [
    "24:00",
    "24:01",
    "24:00900",
    "9:60",
    "001:00",
    "1:000",
    "-1:00",
    "8-00",
    "abc",
    "１：００",
    "１:００",
    "1：00",
    "１",
    "1:00:60",
]


@pytest.mark.parametrize("typing", [True, False])
@pytest.mark.parametrize("text", BAD_TIMES)
def test_no_time_is_an_error_even_while_typing(text: str, typing: bool) -> None:
    """Checks: each text in BAD_TIMES (hour 24, minute 60, too many digits, a sign, other
        separators, full-width digits) as the start and the end, while typing and after leaving the
        field.
    Expected: an error mark in both cases, and the start's reason quotes the text.
    """
    assert check_end(NOW, None, text, typing=typing).mark is Mark.ERROR
    start = check_start(NOW, text, typing=typing)
    assert start.mark is Mark.ERROR
    assert text in start.reason


@pytest.mark.parametrize("text", ["2", "23", "23:", "23:5", "23:59:", "23:59:5"])
def test_the_beginning_of_a_time_is_an_error_only_after_leaving(text: str) -> None:
    """Checks: the beginnings of "23:59:59" (such as "23:" and "23:5") as the end.
    Expected: no mark while typing; an error after leaving the field.
    """
    assert check_end(NOW, None, text, typing=True).mark is Mark.NONE
    assert check_end(NOW, None, text, typing=False).mark is Mark.ERROR


@pytest.mark.parametrize(
    ("start", "end", "mark"),
    [
        (None, "8:00", Mark.NEXT_DAY),
        (None, "22:20", Mark.NEXT_DAY),  # 30 seconds ago
        (None, "22:21", Mark.NONE),
        ("23:30", "1:00", Mark.NEXT_DAY),
        ("22:30", "23:00", Mark.NONE),
        ("21:00", "8:00", Mark.NONE),  # the start is the wrong one
        ("24:01", "8:00", Mark.NONE),
        (None, "", Mark.NONE),
    ],
)
def test_the_end_is_compared_with_the_start(start: str | None, end: str, mark: Mark) -> None:
    """Checks: the end time with no start (now is 22:20:30), with a start before and after it, and
        with a start that is itself wrong or empty.
    Expected: "next day" when the end comes before the start (or before now); no mark otherwise, nor
        when the start is the wrong field.
    """
    assert check_end(NOW, start, end, typing=False).mark is mark


def test_a_start_that_has_passed() -> None:
    """Checks: a start 30 seconds ago, one an hour ago, and an empty start.
    Expected: no mark within the grace period, "passed" for the hour ago, and no mark when empty.
    """
    assert check_start(NOW, "22:20", typing=False).mark is Mark.NONE  # within the grace
    assert check_start(NOW, "21:00", typing=False).mark is Mark.PAST
    assert check_start(NOW, "", typing=False).mark is Mark.NONE


def test_durations() -> None:
    """Checks: valid durations, invalid ones (over 24 hours, zero, clock form, letters, full-width),
        and a bare number while typing and after leaving.
    Expected: no mark for the valid ones; an error for the invalid; a bare number is an error only
        after leaving the field.
    """
    for text in ("1h30m", "90m", "24h", ""):
        assert check_duration(text, typing=False).mark is Mark.NONE
    for text in ("25h", "0m", "1:30", "abc", "１ｈ", "９０m", "9" * 12 + "h"):
        assert check_duration(text, typing=True).mark is Mark.ERROR
    assert check_duration("90", typing=True).mark is Mark.NONE
    assert check_duration("90", typing=False).mark is Mark.ERROR


@pytest.mark.parametrize(
    ("start", "end", "short"),
    [
        (None, "22:20:33", True),
        (None, "22:20:39", True),
        (None, "22:20:40", False),  # exactly 10 seconds
        (None, "22:20:30", False),  # the next day
        ("23:00", "23:00:05", True),
        ("23:59:58", "0:00:03", True),
        ("23:00", "23:30", False),
    ],
)
def test_a_short_time_until_the_end(start: str | None, end: str, short: bool) -> None:
    """Checks: ends 3 to 10 seconds after now or after the start, across midnight, and 30 minutes
        after.
    Expected: "short" for less than 10 seconds; not for 10 seconds exactly, the next day, or 30
        minutes.
    Notes: a very short recording may stop before the recorder has started.
    """
    assert check_end(NOW, start, end, typing=False).short is short


def test_a_short_duration() -> None:
    """Checks: durations of 9, 10 and 0 seconds.
    Expected: only 9 seconds is short; 0 is an error, not short.
    """
    assert check_duration("9s", typing=True).short
    assert not check_duration("10s", typing=True).short
    assert not check_duration("0s", typing=True).short  # an error already


def test_every_minute_is_judged_like_the_start_button() -> None:
    """Checks: end times from 0:00 to 29:63 in steps of 7 minutes, compared with resolve_schedule.
    Expected: the field's mark (error, next day, none) agrees with what the start button would do
        for every time.
    """
    for hour in range(30):
        for minute in range(0, 70, 7):
            text = f"{hour}:{minute:02d}"
            try:
                schedule = resolve_schedule(NOW, start_now=True, end=parse_time_of_day(text))
            except ScheduleError:
                expected = Mark.ERROR
            else:
                assert schedule.end_at is not None
                tomorrow = schedule.end_at.date() > NOW.date()
                expected = Mark.NEXT_DAY if tomorrow else Mark.NONE
            assert check_end(NOW, None, text, typing=False).mark is expected, text
