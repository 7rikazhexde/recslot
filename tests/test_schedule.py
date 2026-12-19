# ruff: noqa: RUF001 - full-width text as a Japanese IME types it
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
        assert parse_margin(text) == timedelta(seconds=seconds)

    @pytest.mark.lang("en")  # the message is checked in English
    @pytest.mark.parametrize("text", ["", "abc", "-1", "1.", "2 s", "1,5"])
    def test_invalid_names_the_margin(self, text: str) -> None:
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
        assert parse_time_of_day(text) == expected

    @pytest.mark.parametrize("text", ["24:00", "21:60", "21:00:60", "2100", "21:0", "abc", ""])
    def test_invalid(self, text: str) -> None:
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
        assert parse_duration(text) == expected

    @pytest.mark.parametrize("text", ["", "90", "m", "1.5h", "30m1h", "-5m", "1d"])
    def test_invalid(self, text: str) -> None:
        with pytest.raises(ScheduleError):
            parse_duration(text)


class TestResolveSchedule:
    def test_start_and_end(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 30))
        assert schedule.start_at == NOW.replace(hour=21)
        assert schedule.planned_stop_at == NOW.replace(hour=22, minute=30)

    def test_end_before_start_is_next_day(self) -> None:
        schedule = resolve_schedule(NOW, start=time(23, 30), end=time(1, 0))
        assert schedule.start_at == NOW.replace(hour=23, minute=30)
        assert schedule.planned_stop_at == datetime(2026, 12, 12, 1, 0, tzinfo=JST)

    def test_end_equal_to_start_is_next_day(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(21, 0))
        assert schedule.planned_stop_at - schedule.start_at == timedelta(hours=24)

    @pytest.mark.lang("en")  # the message is checked in English
    def test_start_in_past_is_error(self) -> None:
        with pytest.raises(ScheduleError, match="past"):
            resolve_schedule(NOW, start=time(19, 58), duration=timedelta(minutes=5))

    def test_start_within_grace_period_starts_now(self) -> None:
        now = NOW.replace(second=59)  # 20:00:59, start 20:00:00 is 59 s ago
        schedule = resolve_schedule(now, start=time(20, 0), duration=timedelta(minutes=5))
        assert schedule.start_at == now

    def test_start_just_beyond_grace_period_is_error(self) -> None:
        now = NOW.replace(minute=1, second=1)  # 61 s after 20:00:00
        with pytest.raises(ScheduleError):
            resolve_schedule(now, start=time(20, 0), duration=timedelta(minutes=5))

    def test_now_with_duration(self) -> None:
        schedule = resolve_schedule(NOW, start_now=True, duration=timedelta(seconds=10))
        assert schedule.start_at == NOW
        assert schedule.planned_stop_at == NOW + timedelta(seconds=10)

    def test_duration_is_measured_from_actual_start(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), duration=timedelta(minutes=30))
        late = NOW.replace(hour=21, minute=1)
        assert schedule.stop_at_for(late) == late + timedelta(minutes=30)

    def test_end_time_is_fixed_even_if_start_is_late(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 0))
        assert schedule.stop_at_for(NOW.replace(hour=21, minute=5)) == NOW.replace(hour=22)

    @pytest.mark.parametrize(
        "duration", [timedelta(0), timedelta(hours=24, seconds=1), timedelta(seconds=-1)]
    )
    def test_invalid_duration(self, duration: timedelta) -> None:
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True, duration=duration)

    def test_24_hours_is_allowed(self) -> None:
        resolve_schedule(NOW, start_now=True, duration=timedelta(hours=24))

    def test_requires_exactly_one_start(self) -> None:
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, duration=timedelta(minutes=1))
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start=time(21), start_now=True, duration=timedelta(minutes=1))

    def test_requires_exactly_one_stop(self) -> None:
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True)
        with pytest.raises(ScheduleError):
            resolve_schedule(NOW, start_now=True, end=time(21), duration=timedelta(minutes=1))


def test_format_timedelta() -> None:
    assert format_timedelta(timedelta(hours=1, minutes=2, seconds=3)) == "1:02:03"
    assert format_timedelta(timedelta(seconds=-5)) == "0:00:00"
    assert format_timedelta(timedelta(seconds=0.2)) == "0:00:01"


class TestMargin:
    MARGIN = timedelta(seconds=2)

    def test_start_key_is_sent_early_and_stop_key_late_with_end(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), end=time(22, 0), margin=self.MARGIN)
        assert schedule.start_key_at == NOW.replace(hour=20, minute=59, second=58)
        assert schedule.planned_stop_at == NOW.replace(hour=22, second=2)

    def test_duration_window_keeps_requested_start(self) -> None:
        schedule = resolve_schedule(
            NOW, start=time(21, 0), duration=timedelta(minutes=30), margin=self.MARGIN
        )
        # Sent on time (2 s early): recording runs 30 min + 2 s on each side.
        assert schedule.stop_at_for(schedule.start_key_at) == NOW.replace(
            hour=21, minute=30, second=2
        )

    def test_duration_after_late_start_is_measured_from_actual_start(self) -> None:
        schedule = resolve_schedule(
            NOW, start=time(21, 0), duration=timedelta(minutes=30), margin=self.MARGIN
        )
        late = NOW.replace(hour=21, minute=1)
        assert schedule.stop_at_for(late) == late + timedelta(minutes=30, seconds=2)

    def test_now_only_extends_the_end(self) -> None:
        schedule = resolve_schedule(
            NOW, start_now=True, duration=timedelta(minutes=1), margin=self.MARGIN
        )
        assert schedule.stop_at_for(NOW) == NOW + timedelta(minutes=1, seconds=2)

    def test_default_margin_is_zero(self) -> None:
        schedule = resolve_schedule(NOW, start=time(21, 0), duration=timedelta(minutes=1))
        assert schedule.start_key_at == schedule.start_at

    @pytest.mark.parametrize("margin", [timedelta(seconds=-1), timedelta(minutes=10, seconds=1)])
    def test_invalid_margin(self, margin: timedelta) -> None:
        with pytest.raises(ScheduleError, match="margin"):
            resolve_schedule(NOW, start_now=True, duration=timedelta(minutes=1), margin=margin)


@pytest.mark.parametrize("text", ["１：００", "１:００", "1：00", "\u30001:00"])
def test_a_full_width_time_is_an_error(text: str) -> None:
    with pytest.raises(ScheduleError):
        parse_time_of_day(text)


@pytest.mark.parametrize("text", ["１ｈ", "９０m", "2．5"])
def test_a_full_width_duration_or_margin_is_an_error(text: str) -> None:
    with pytest.raises(ScheduleError):
        parse_duration(text)
    with pytest.raises(ScheduleError):
        parse_margin(text)


@pytest.mark.parametrize("text", ["9" * 12 + "h", "9" * 20 + "s"])
def test_a_huge_duration_is_an_error_of_its_own(text: str) -> None:
    with pytest.raises(ScheduleError):
        parse_duration(text)


@pytest.mark.parametrize("text", ["9" * 20, "9" * 400])
def test_a_huge_margin_is_an_error_of_its_own(text: str) -> None:
    with pytest.raises(ScheduleError):
        parse_margin(text)
