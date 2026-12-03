from app.services.rules import (
    capacity_shortfall,
    faculty_allowed,
    merged_minutes,
    overlaps,
    rank_key,
    within_teaching_hours,
)
from tests.factories import t


def test_overlap_examples_from_srs():
    # SRS 5.3
    assert overlaps(t("09:00"), t("10:00"), t("09:30"), t("10:30"))
    assert not overlaps(t("09:00"), t("10:00"), t("10:00"), t("11:00"))
    assert not overlaps(t("10:00"), t("11:00"), t("09:00"), t("10:00"))


def test_overlap_containment_and_identity():
    assert overlaps(t("09:00"), t("12:00"), t("10:00"), t("11:00"))
    assert overlaps(t("10:00"), t("11:00"), t("09:00"), t("12:00"))
    assert overlaps(t("09:00"), t("10:00"), t("09:00"), t("10:00"))
    assert not overlaps(t("08:30"), t("09:00"), t("09:01"), t("10:00"))


def test_teaching_hours():
    assert within_teaching_hours(t("08:30"), t("17:35"))
    assert not within_teaching_hours(t("08:29"), t("09:00"))
    assert not within_teaching_hours(t("17:00"), t("17:36"))


def test_faculty_rule():
    assert faculty_allowed(None, 1)  # shared
    assert faculty_allowed(1, 1)
    assert not faculty_allowed(2, 1)


def test_capacity_shortfall():
    assert capacity_shortfall(40, 30) == 0
    assert capacity_shortfall(40, 40) == 0
    assert capacity_shortfall(40, 45) == 5


def test_ranking_own_faculty_then_smallest_then_name():
    rooms = [
        (None, 30, "Shared-30"),
        (1, 60, "Own-60"),
        (1, 35, "Own-35b"),
        (1, 35, "Own-35a"),
        (None, 32, "Shared-32"),
    ]
    ranked = sorted(rooms, key=lambda r: rank_key(r[0], 1, r[1], r[2]))
    assert [r[2] for r in ranked] == ["Own-35a", "Own-35b", "Own-60", "Shared-30", "Shared-32"]


def test_merged_minutes_counts_overlaps_once():
    assert merged_minutes([]) == 0
    assert merged_minutes([(t("09:00"), t("10:00"))]) == 60
    assert merged_minutes([(t("09:00"), t("10:00")), (t("09:30"), t("10:30"))]) == 90
    assert merged_minutes([(t("09:00"), t("10:00")), (t("10:00"), t("11:00"))]) == 120
    assert merged_minutes([(t("09:00"), t("12:00")), (t("10:00"), t("11:00")), (t("13:00"), t("13:30"))]) == 210
