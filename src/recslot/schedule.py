"""Parsing of times of day and durations, and resolution of the recording schedule."""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from recslot.i18n import t

MAX_DURATION = timedelta(hours=24)
MAX_MARGIN = timedelta(minutes=10)
# A start time this far in the past is still accepted and treated as "start now",
# so that a command typed right at the scheduled minute is not rejected.
PAST_START_GRACE = timedelta(seconds=60)

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
_DURATION_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$", re.IGNORECASE)


class ScheduleError(ValueError):
    pass


def parse_time_of_day(text: str) -> time:
    """Parse ``HH:MM`` or ``HH:MM:SS`` into a :class:`datetime.time`."""
    match = _TIME_RE.match(text.strip())
    if not match:
        raise ScheduleError(t("error.schedule.time", text=repr(text)))
    hour, minute = int(match.group(1)), int(match.group(2))
    second = int(match.group(3)) if match.group(3) is not None else 0
    if hour > 23 or minute > 59 or second > 59:
        raise ScheduleError(t("error.schedule.time_range", text=repr(text)))
    return time(hour, minute, second)


def parse_duration(text: str) -> timedelta:
    """Parse durations such as ``90m``, ``1h30m``, ``45s`` or ``2h``."""
    stripped = text.strip()
    match = _DURATION_RE.match(stripped)
    if not stripped or not match or not any(match.groups()):
        raise ScheduleError(t("error.schedule.duration", text=repr(text)))
    hours, minutes, seconds = (int(g) if g else 0 for g in match.groups())
    return timedelta(hours=hours, minutes=minutes, seconds=seconds)


_SECONDS_RE = re.compile(r"^\d+(?:\.\d+)?$")


def parse_margin(text: str) -> timedelta:
    """Parse a margin: a plain number of seconds (``2``, ``1.5``) or a duration (``2s``)."""
    stripped = text.strip()
    if _SECONDS_RE.match(stripped):
        return timedelta(seconds=float(stripped))
    try:
        return parse_duration(stripped)
    except ScheduleError:
        raise ScheduleError(t("error.schedule.margin", text=repr(text))) from None


def validate_duration(duration: timedelta) -> None:
    if duration <= timedelta(0):
        raise ScheduleError(t("error.schedule.duration_zero"))
    if duration > MAX_DURATION:
        raise ScheduleError(t("error.schedule.duration_long"))


def validate_margin(margin: timedelta) -> None:
    if margin < timedelta(0):
        raise ScheduleError(t("error.schedule.margin_negative"))
    if margin > MAX_MARGIN:
        raise ScheduleError(t("error.schedule.margin_long"))


@dataclass(frozen=True)
class Schedule:
    """The recording window requested by the user, plus a safety margin.

    ``start_at`` / ``end_at`` / ``duration`` describe the window the user asked
    for. Recorders take a moment to react to the hotkey, so the start key is sent
    ``margin`` earlier and the stop key ``margin`` later than that window.
    """

    start_at: datetime
    # Exactly one of end_at / duration is set. A duration is measured from the
    # moment recording actually starts, so a delayed start does not shorten it.
    end_at: datetime | None = None
    duration: timedelta | None = None
    margin: timedelta = timedelta(0)

    @property
    def start_key_at(self) -> datetime:
        return self.start_at - self.margin

    def stop_at_for(self, actual_start: datetime) -> datetime:
        """Return when to send the stop key, given when the start key was sent."""
        if self.end_at is not None:
            return self.end_at + self.margin
        assert self.duration is not None
        # Sent early (on time with a margin): the window still begins at start_at.
        # Sent late (confirmation, --now): the window begins when recording began.
        return max(self.start_at, actual_start) + self.duration + self.margin

    @property
    def planned_stop_at(self) -> datetime:
        return self.stop_at_for(self.start_key_at)


def resolve_schedule(
    now: datetime,
    *,
    start: time | None = None,
    start_now: bool = False,
    end: time | None = None,
    duration: timedelta | None = None,
    margin: timedelta = timedelta(0),
) -> Schedule:
    """Turn command-line time specifications into absolute datetimes.

    ``now`` must be timezone-aware; the result uses the same timezone.
    """
    validate_margin(margin)
    if start_now == (start is not None):
        raise ScheduleError(t("error.schedule.start_or_now"))
    if (end is None) == (duration is None):
        raise ScheduleError(t("error.schedule.end_or_duration"))

    if start_now:
        start_at = now
    else:
        assert start is not None
        candidate = datetime.combine(now.date(), start, tzinfo=now.tzinfo)
        if candidate < now - PAST_START_GRACE:
            raise ScheduleError(
                t("error.schedule.past", start=start.isoformat(), now=now.strftime("%H:%M:%S"))
            )
        start_at = max(candidate, now)

    if duration is not None:
        validate_duration(duration)
        return Schedule(start_at=start_at, duration=duration, margin=margin)

    assert end is not None
    end_at = datetime.combine(start_at.date(), end, tzinfo=start_at.tzinfo)
    if end_at <= start_at:
        end_at += timedelta(days=1)
    validate_duration(end_at - start_at)
    return Schedule(start_at=start_at, end_at=end_at, margin=margin)


def ends_next_day(now: datetime, start: str | None, end: str) -> bool:
    """Tell whether the end time typed in a form falls on the day after the start.

    ``start`` is the typed start time, or None to start now. Text that is no valid
    time yet gives False.
    """
    try:
        schedule = resolve_schedule(
            now,
            start=None if start is None else parse_time_of_day(start),
            start_now=start is None,
            end=parse_time_of_day(end),
        )
    except ScheduleError:
        return False
    assert schedule.end_at is not None
    return schedule.end_at.date() > schedule.start_at.date()


def format_timedelta(delta: timedelta) -> str:
    """Format as ``H:MM:SS`` (negative values are clamped to zero)."""
    total = max(0, int(delta.total_seconds() + 0.999))
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}"
