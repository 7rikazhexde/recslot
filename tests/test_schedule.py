# ruff: noqa: RUF001 - full-width text as a Japanese IME types it
"""Reading times, durations and margins, and turning them into a reservation's start and stop. Now
is 20:00:00 on 2026-12-11 (JST).
"""

from datetime import datetime, time, timedelta

import pytest

from recslot.schedule import (
    ScheduleError,
    format_timedelta,
    parse_duration,
    parse_margin,
    parse_time_of_day,
    resolve_schedule,
)
from tests.conftest import JST

NOW = datetime(2026, 12, 11, 20, 0, 0, tzinfo=JST)


class TestParseMargin:
    @pytest.mark.parametrize(
        ("text", "seconds"),
        [("2", 2), (" 1.5 ", 1.5), ("0", 0), ("2s", 2), ("1m", 60), ("1m30s", 90)],
    )
    def test_valid(self, text: str, seconds: float) -> None:
        """Checks: margins as seconds, with spaces, zero, and with s and m units.
        Expected: the margin as a timedelta.
        """
        assert parse_margin(text) == timedelta(seconds=seconds)

    @pytest.mark.lang("en")  # the message is checked in English
    @pytest.mark.parametrize("text", ["", "abc", "-1", "1.", "2 s", "1,5"])
    def test_invalid_names_the_margin(self, text: str) -> None:
        """Checks: an empty margin, letters, a negative number, "1.", a space before the unit, and a
            comma.
        Expected: ScheduleError saying the margin is invalid.
        Notes: checked in English.
        """
        with pytest.raises(ScheduleError, match="invalid margin"):
            parse_margin(text)


class TestParseTimeOfDay:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("21:00", time(21, 0)),
            ("9:05", time(9, 5)),
            ("23:59:59", time(23, 59, 59)),
            ("00:00", time(0, 0)),
            (" 21:30 ", time(21, 30)),
        ],
    )
    def test_valid(self, text: str, expected: time) -> None:
        """Checks: times with and without seconds, a one-digit hour, midnight and spaces around.
        Expected: the time of day.
        """
        assert parse_time_of_day(text) == expected

    @pytest.mark.parametrize("text", ["24:00", "21:60", "21:00:60", "2100", "21:0", "abc", ""])
    def test_invalid(self, text: str) -> None:
        """Checks: hour 24, minute 60, second 60, no colon, a one-digit minute, letters and an empty
            text.
        Expected: ScheduleError for each.
        """
        with pytest.raises(ScheduleError):
            parse_time_of_day(text)


class TestParseDuration:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("90m", timedelta(minutes=90)),
            ("1h30m", timedelta(hours=1, minutes=30)),
            ("45s", timedelta(seconds=45)),
            ("2h", timedelta(hours=2)),
            ("1H2M3S", timedelta(hours=1, minutes=2, seconds=3)),
        ],
    )
    def test_valid(self, text: str, expected: timedelta) -> None:
        """Checks: durations in minutes, hours and minutes, seconds, hours, and capital units.
        Expected: the duration as a timedelta.
        """
        assert parse_duration(text) == expected

    @pytest.mark.parametrize("text", ["", "90", "m", "1.5h", "30m1h", "-5m", "1d"])
    def test_invalid(self, text: str) -> None:
        """Checks: an empty text, a bare number, a unit alone, a decimal, units in the wrong order,
            a negative value and days.
        Expected: ScheduleError for each.
        """
        with pytest.raises(ScheduleError):
            parse_duration(text)


class TestResolveSchedule:
    def test_start_and_end(self) -> None:
        """Checks: a start at 21:00 and an end at 22:30.
        Expected: both on today's date.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 30))
        assert schedule.start_at == NOW.replace(hour=21)
        assert schedule.planned_stop_at == NOW.replace(hour=22, minute=30)

    def test_end_before_start_is_next_day(self) -> None:
        """Checks: a start at 23:30 and an end at 1:00.
        Expected: the end is on the next day.
        """
        schedule = resolve_schedule(NOW, start=time(23, 30), end=time(1, 0))
        assert schedule.start_at == NOW.replace(hour=23, minute=30)
        assert schedule.planned_stop_at == datetime(2026, 12, 12, 1, 0, tzinfo=JST)

    def test_end_equal_to_start_is_next_day(self) -> None:
        """Checks: the same time as start and end.
        Expected: a 24 hour reservation.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(21, 0))
        assert schedule.planned_stop_at - schedule.start_at == timedelta(hours=24)

    @pytest.mark.lang("en")  # the message is checked in English
    def test_start_in_past_is_error(self) -> None:
        """Checks: a start two minutes ago.
        Expected: ScheduleError saying the start is in the past.
        Notes: checked in English.
        """
        with pytest.raises(ScheduleError, match="past"):
            resolve_schedule(NOW, start=time(19, 58), duration=timedelta(minutes=5))

    def test_start_within_grace_period_starts_now(self) -> None:
        """Checks: a start 59 seconds ago.
        Expected: the reservation starts now.
        Notes: the grace period lets a time typed a moment ago still start.
        """
        now = NOW.replace(second=59)  # 20:00:59, start 20:00:00 is 59 s ago
        schedule = resolve_schedule(now, start=time(20, 0), duration=timedelta(minutes=5))
        assert schedule.start_at == now

    def test_start_just_beyond_grace_period_is_error(self) -> None:
        """Checks: a start 61 seconds ago.
        Expected: ScheduleError.
        """
        now = NOW.replace(minute=1, second=1)  # 61 s after 20:00:00
        with pytest.raises(ScheduleError):
            resolve_schedule(now, start=time(20, 0), duration=timedelta(minutes=5))

    def test_now_with_duration(self) -> None:
        """Checks: start now with a 10 second duration.
        Expected: it starts now and stops 10 seconds later.
        """
        schedule = resolve_schedule(NOW, start_now=True, duration=timedelta(seconds=10))
        assert schedule.start_at == NOW
        assert schedule.planned_stop_at == NOW + timedelta(seconds=10)

    def test_duration_is_measured_from_actual_start(self) -> None:
        """Checks: a 30 minute duration whose start key is sent a minute late.
        Expected: the stop is 30 minutes after the real start.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), duration=timedelta(minutes=30))
        late = NOW.replace(hour=21, minute=1)
        assert schedule.stop_at_for(late) == late + timedelta(minutes=30)

    def test_end_time_is_fixed_even_if_start_is_late(self) -> None:
        """Checks: an end time whose start key is sent 5 minutes late.
        Expected: the stop stays at the end time.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 0))
        assert schedule.stop_at_for(NOW.replace(hour=21, minute=5)) == NOW.replace(hour=22)

    @pytest.mark.parametrize(
        "duration", [timedelta(0), timedelta(hours=24, seconds=1), timedelta(seconds=-1)]
    )
    def test_invalid_duration(self, duration: timedelta) -> None:
        """Checks: durations of zero, over 24 hours and negative.
        Expected: ScheduleError for each.
        """
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True, duration=duration)

    def test_24_hours_is_allowed(self) -> None:
        """Checks: a duration of exactly 24 hours.
        Expected: no error.
        """
        resolve_schedule(NOW, start_now=True, duration=timedelta(hours=24))

    def test_requires_exactly_one_start(self) -> None:
        """Checks: no start, and both a start time and start now.
        Expected: ScheduleError for both.
        """
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, duration=timedelta(minutes=1))
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start=time(21), start_now=True, duration=timedelta(minutes=1))

    def test_requires_exactly_one_stop(self) -> None:
        """Checks: no stop, and both an end time and a duration.
        Expected: ScheduleError for both.
        """
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True)
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True, end=time(21), duration=timedelta(minutes=1))


def test_format_timedelta() -> None:
    """Checks: format_timedelta for 1:02:03, a negative time and a fraction of a second.
    Expected: "1:02:03"; negative as "0:00:00"; a fraction rounded up to a second.
    """
    assert format_timedelta(timedelta(hours=1, minutes=2, seconds=3)) == "1:02:03"
    assert format_timedelta(timedelta(seconds=-5)) == "0:00:00"
    assert format_timedelta(timedelta(seconds=0.2)) == "0:00:01"


class TestMargin:
    MARGIN = timedelta(seconds=2)

    def test_start_key_is_sent_early_and_stop_key_late_with_end(self) -> None:
        """Checks: a 2 second margin with a start and an end time.
        Expected: the start key 2 seconds before the start, and the stop 2 seconds after the end.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 0), margin=self.MARGIN)
        assert schedule.start_key_at == NOW.replace(hour=20, minute=59, second=58)
        assert schedule.planned_stop_at == NOW.replace(hour=22, second=2)

    def test_duration_window_keeps_requested_start(self) -> None:
        """Checks: a 2 second margin with a 30 minute duration, sent on time.
        Expected: the stop is 30 minutes and 2 seconds after the requested start, so the recording
            has 2 seconds on each side.
        """
        schedule = resolve_schedule(
            NOW, start=time(21, 0), duration=timedelta(minutes=30), margin=self.MARGIN
        )
        # Sent on time (2 s early): recording runs 30 min + 2 s on each side.
        assert schedule.stop_at_for(schedule.start_key_at) == NOW.replace(
            hour=21, minute=30, second=2
        )

    def test_duration_after_late_start_is_measured_from_actual_start(self) -> None:
        """Checks: a 2 second margin with a 30 minute duration, sent a minute late.
        Expected: the stop is 30 minutes and 2 seconds after the real start.
        """
        schedule = resolve_schedule(
            NOW, start=time(21, 0), duration=timedelta(minutes=30), margin=self.MARGIN
        )
        late = NOW.replace(hour=21, minute=1)
        assert schedule.stop_at_for(late) == late + timedelta(minutes=30, seconds=2)

    def test_now_only_extends_the_end(self) -> None:
        """Checks: a 2 second margin when starting now.
        Expected: only the end moves, by 2 seconds.
        """
        schedule = resolve_schedule(
            NOW, start_now=True, duration=timedelta(minutes=1), margin=self.MARGIN
        )
        assert schedule.stop_at_for(NOW) == NOW + timedelta(minutes=1, seconds=2)

    def test_default_margin_is_zero(self) -> None:
        """Checks: no margin given.
        Expected: the start key is sent at the start.
        """
        schedule = resolve_schedule(NOW, start=time(21, 0), duration=timedelta(minutes=1))
        assert schedule.start_key_at == schedule.start_at

    @pytest.mark.parametrize("margin", [timedelta(seconds=-1), timedelta(minutes=10, seconds=1)])
    def test_invalid_margin(self, margin: timedelta) -> None:
        """Checks: a negative margin and one over 10 minutes.
        Expected: ScheduleError naming the margin.
        """
        with pytest.raises(ScheduleError, match="margin"):
            resolve_schedule(NOW, start_now=True, duration=timedelta(minutes=1), margin=margin)


@pytest.mark.parametrize("text", ["１：００", "１:００", "1：00", "\u30001:00"])
def test_a_full_width_time(text: str) -> None:
    """Checks: times with full-width digits, a full-width colon, and a full-width space before.
    Expected: 1:00 for each, as a Japanese input method types them.
    """
    assert parse_time_of_day(text) == time(1, 0)


def test_a_full_width_duration_or_margin() -> None:
    """Checks: a duration and a margin with full-width digits, units or a full-width point.
    Expected: read like the plain ones.
    """
    assert parse_duration("１ｈ３０ｍ") == timedelta(minutes=90)
    assert parse_duration("９０m") == timedelta(minutes=90)
    assert parse_margin("2．5") == timedelta(seconds=2.5)


@pytest.mark.parametrize("text", ["①：00", "一：00", "٣:00", "２４：０１"])
def test_other_digits_are_an_error(text: str) -> None:
    """Checks: a circled, a Chinese and an Arabic digit, and a full-width time that does not exist.
    Expected: ScheduleError for each: only the full-width form of a plain character is read.
    """
    with pytest.raises(ScheduleError):
        parse_time_of_day(text)


@pytest.mark.parametrize("text", ["9" * 12 + "h", "9" * 20 + "s"])
def test_a_huge_duration_is_an_error_of_its_own(text: str) -> None:
    """Checks: durations of 12 and 20 digits.
    Expected: ScheduleError, not an overflow from timedelta.
    """
    with pytest.raises(ScheduleError):
        parse_duration(text)


@pytest.mark.parametrize("text", ["9" * 20, "9" * 400])
def test_a_huge_margin_is_an_error_of_its_own(text: str) -> None:
    """Checks: margins of 20 and 400 digits.
    Expected: ScheduleError, not an overflow.
    """
    with pytest.raises(ScheduleError):
        parse_margin(text)
