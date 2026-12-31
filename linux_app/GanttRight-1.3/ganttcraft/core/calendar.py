"""Working-time calendar arithmetic supporting base/resource calendars and exceptions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class TimeRange:
    """Inclusive-start, exclusive-end daily working shift."""

    start: time
    end: time

    def start_minutes(self) -> int:
        return self.start.hour * 60 + self.start.minute

    def end_minutes(self) -> int:
        return self.end.hour * 60 + self.end.minute

    def duration_minutes(self) -> int:
        return max(0, self.end_minutes() - self.start_minutes())


@dataclass
class CalendarException:
    """Holiday or custom working-hour override for a date or inclusive date range."""

    name: str
    start_date: date
    end_date: date
    working: bool = False
    ranges: List[TimeRange] = field(default_factory=list)

    def covers(self, target: date) -> bool:
        return self.start_date <= target <= self.end_date


STANDARD_SHIFTS = (
    TimeRange(time(9, 0), time(12, 0)),
    TimeRange(time(13, 0), time(18, 0)),
)


@dataclass
class Calendar:
    """Project or resource working-time calendar."""

    calendar_id: str
    name: str
    parent: Optional["Calendar"] = None
    # weekday: 0=Monday .. 6=Sunday
    weekly_ranges: Dict[int, List[TimeRange]] = field(default_factory=dict)
    exceptions: List[CalendarException] = field(default_factory=list)

    def day_ranges(self, day: date) -> List[Tuple[datetime, datetime]]:
        """Return sorted working datetime intervals for the given date."""
        for exc in reversed(self.exceptions):
            if exc.covers(day):
                if not exc.working:
                    return []
                src = exc.ranges if exc.ranges else list(STANDARD_SHIFTS)
                return self._materialize(day, src)

        weekday = day.weekday()
        if weekday in self.weekly_ranges:
            return self._materialize(day, self.weekly_ranges[weekday])
        if self.parent is not None:
            return self.parent.day_ranges(day)
        return []

    @staticmethod
    def _materialize(day: date, ranges: List[TimeRange]) -> List[Tuple[datetime, datetime]]:
        result = []
        for rng in sorted(ranges, key=lambda r: r.start):
            s = datetime.combine(day, rng.start)
            e = datetime.combine(day, rng.end)
            if e > s:
                result.append((s, e))
        return result

    def is_working_day(self, day: date) -> bool:
        return bool(self.day_ranges(day))

    def next_working_moment(self, dt: datetime) -> datetime:
        """Advance dt to the start of the nearest working interval if outside working hours."""
        current_day = dt.date()
        for _ in range(3660):
            ranges = self.day_ranges(current_day)
            for s, e in ranges:
                if dt <= s:
                    return s
                if s <= dt < e:
                    return dt
            current_day += timedelta(days=1)
        raise ValueError("Calendar has no working days within 10 years forward")

    def prev_working_moment(self, dt: datetime) -> datetime:
        """Move dt backward to the end of the nearest working interval if outside working hours."""
        current_day = dt.date()
        for _ in range(3660):
            ranges = self.day_ranges(current_day)
            for s, e in reversed(ranges):
                if dt >= e:
                    return e
                if s < dt <= e:
                    return dt
            current_day -= timedelta(days=1)
        raise ValueError("Calendar has no working days within 10 years backward")

    def add_working_minutes(self, start: datetime, minutes: int) -> datetime:
        """Add (or subtract when negative) working minutes using calendar rules."""
        if minutes == 0:
            return start
        if minutes < 0:
            return self.subtract_working_minutes(start, -minutes)

        remaining = minutes
        cursor = self.next_working_moment(start)
        current_day = cursor.date()
        for _ in range(3660):
            for s, e in self.day_ranges(current_day):
                if e <= cursor:
                    continue
                seg_start = max(s, cursor)
                avail = int((e - seg_start).total_seconds() // 60)
                if remaining <= avail:
                    return seg_start + timedelta(minutes=remaining)
                remaining -= avail
                cursor = e
            current_day += timedelta(days=1)
            cursor = datetime.combine(current_day, time(0, 0))
        raise ValueError("Exceeded 10-year calendar horizon adding working minutes")

    def subtract_working_minutes(self, finish: datetime, minutes: int) -> datetime:
        """Subtract working minutes from finish datetime."""
        if minutes == 0:
            return finish
        if minutes < 0:
            return self.add_working_minutes(finish, -minutes)

        remaining = minutes
        cursor = self.prev_working_moment(finish)
        current_day = cursor.date()
        for _ in range(3660):
            for s, e in reversed(self.day_ranges(current_day)):
                if s >= cursor:
                    continue
                seg_end = min(e, cursor)
                avail = int((seg_end - s).total_seconds() // 60)
                if remaining <= avail:
                    return seg_end - timedelta(minutes=remaining)
                remaining -= avail
                cursor = s
            current_day -= timedelta(days=1)
            cursor = datetime.combine(current_day, time(23, 59, 59))
        raise ValueError("Exceeded 10-year calendar horizon subtracting working minutes")

    def working_minutes_between(self, start: datetime, end: datetime) -> int:
        """Signed working minutes between start and end."""
        if end == start:
            return 0
        if end < start:
            return -self.working_minutes_between(end, start)

        total = 0
        current_day = start.date()
        end_day = end.date()
        while current_day <= end_day:
            for s, e in self.day_ranges(current_day):
                lo = max(s, start)
                hi = min(e, end)
                if hi > lo:
                    total += int((hi - lo).total_seconds() // 60)
            current_day += timedelta(days=1)
        return total

    def add_holiday(self, name: str, day: date, end_day: Optional[date] = None) -> None:
        self.exceptions.append(
            CalendarException(
                name=name,
                start_date=day,
                end_date=end_day or day,
                working=False,
            )
        )


def default_standard_calendar() -> Calendar:
    """Monday–Friday, 09:00–12:00 and 13:00–18:00 (8 working hours/day)."""
    weekly = {d: list(STANDARD_SHIFTS) for d in range(5)}
    weekly[5] = []
    weekly[6] = []
    return Calendar(calendar_id="standard", name="Standard (Mon–Fri, 8h)", weekly_ranges=weekly)


def default_24h_calendar() -> Calendar:
    """24x7 continuous operations calendar."""
    weekly = {d: [TimeRange(time(0, 0), time(23, 59))] for d in range(7)}
    return Calendar(calendar_id="24h", name="24 Hours", weekly_ranges=weekly)
