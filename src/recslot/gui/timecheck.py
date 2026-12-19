"""Judge the times typed in the form with the rules the start button uses."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum, auto

from recslot.schedule import (
    ScheduleError,
    parse_duration,
    parse_time_of_day,
    resolve_schedule,
    strip_spaces,
    validate_duration,
)

# The beginning of a valid HH:MM[:SS] or duration: no error while it is being typed.
_TIME_START = re.compile(r"(?:[01]?[0-9]|2[0-3])(?::(?:[0-5][0-9]?(?::(?:[0-5][0-9]?)?)?)?)?")
_DURATION_START = re.compile(r"(?:[0-9]{1,5}h)?(?:[0-9]{1,5}m)?(?:[0-9]{1,5})?", re.IGNORECASE)


class Mark(Enum):
    NONE = auto()
    NEXT_DAY = auto()
    PAST = auto()
    ERROR = auto()


@dataclass(frozen=True)
class Check:
    mark: Mark = Mark.NONE
    reason: str = ""


def _bad_text(error: ScheduleError, text: str, beginning: re.Pattern[str], typing: bool) -> Check:
    if typing and beginning.fullmatch(strip_spaces(text)):
        return Check()
    return Check(Mark.ERROR, str(error))


def check_start(now: datetime, text: str, *, typing: bool) -> Check:
    if not text.strip():
        return Check()
    try:
        start = parse_time_of_day(text)
    except ScheduleError as exc:
        return _bad_text(exc, text, _TIME_START, typing)
    try:
        resolve_schedule(now, start=start, duration=timedelta(seconds=1))
    except ScheduleError as exc:
        return Check(Mark.PAST, str(exc))
    return Check()


def check_end(now: datetime, start: str | None, text: str, *, typing: bool) -> Check:
    """``start`` is the typed start time, or None to start now."""
    if not text.strip():
        return Check()
    try:
        end = parse_time_of_day(text)
    except ScheduleError as exc:
        return _bad_text(exc, text, _TIME_START, typing)
    try:
        schedule = resolve_schedule(
            now,
            start=None if start is None else parse_time_of_day(start),
            start_now=start is None,
            end=end,
        )
    except ScheduleError:
        return Check()  # the start time is the wrong one, and is marked itself
    assert schedule.end_at is not None
    next_day = schedule.end_at.date() > schedule.start_at.date()
    return Check(Mark.NEXT_DAY if next_day else Mark.NONE)


def check_duration(text: str, *, typing: bool) -> Check:
    if not text.strip():
        return Check()
    try:
        duration = parse_duration(text)
    except ScheduleError as exc:
        return _bad_text(exc, text, _DURATION_START, typing)
    try:
        validate_duration(duration)
    except ScheduleError as exc:
        return Check(Mark.ERROR, str(exc))
    return Check()
