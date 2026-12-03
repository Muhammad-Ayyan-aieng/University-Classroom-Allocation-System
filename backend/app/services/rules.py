"""Pure scheduling rules (no database). Easy to unit-test and reason about."""

from datetime import time

from app.config import DAY_END, DAY_START


def overlaps(a_start: time, a_end: time, b_start: time, b_end: time) -> bool:
    """SRS 5.3: touching intervals (one ends when the other starts) do NOT overlap."""
    return a_start < b_end and b_start < a_end


def within_teaching_hours(start: time, end: time) -> bool:
    return DAY_START <= start and end <= DAY_END


def faculty_allowed(room_faculty_id: int | None, lecture_faculty_id: int) -> bool:
    """SRS 5.4: shared rooms (no faculty) accept any lecture; dedicated rooms only their own faculty."""
    return room_faculty_id is None or room_faculty_id == lecture_faculty_id


def capacity_shortfall(capacity: int, students: int) -> int:
    return max(0, students - capacity)


def rank_key(room_faculty_id: int | None, lecture_faculty_id: int, capacity: int, name: str) -> tuple:
    """D7: own-faculty rooms first, then shared; smallest sufficient capacity; then name."""
    return (0 if room_faculty_id == lecture_faculty_id else 1, capacity, name.lower())


def minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def merged_minutes(intervals: list[tuple[time, time]]) -> int:
    """Total minutes covered by intervals, counting overlaps once (utilization, SRS section 9)."""
    total = 0
    cur_start = cur_end = None
    for s, e in sorted((minutes(s), minutes(e)) for s, e in intervals):
        if cur_end is None or s > cur_end:
            if cur_end is not None:
                total += cur_end - cur_start
            cur_start, cur_end = s, e
        else:
            cur_end = max(cur_end, e)
    if cur_end is not None:
        total += cur_end - cur_start
    return total
