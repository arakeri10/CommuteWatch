import pytest

from app.datamanagement.delay import compute_delay

# Rules tested here:
# - inputs are SIRI timestamps (ISO 8601) as returned by PRIM, e.g. "2026-10-07T08:42:00.000Z"
# - result is a whole number of minutes: positive = late, negative = early
# - partial minutes are truncated toward zero (4 min 59 s late -> 4)
# - a missing timestamp (None or "") means the delay is unknown -> None
# - an unreadable timestamp is a bug in the datamanagement -> ValueError


@pytest.mark.parametrize(
    ("aimed", "expected", "delay"),
    [
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:47:00.000Z", 5),
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:42:00.000Z", 0),
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:40:00.000Z", -2),
        ("2026-10-07T08:00:00.000Z", "2026-10-07T10:00:00.000Z", 120),
    ],
    ids=["late_5_min", "on_time", "early_2_min", "late_2_hours"],
)
def test_delay_in_whole_minutes(aimed, expected, delay):
    assert compute_delay(aimed, expected) == delay


@pytest.mark.parametrize(
    ("aimed", "expected", "delay"),
    [
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:46:59.000Z", 4),
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:42:59.000Z", 0),
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:41:30.000Z", 0),
        ("2026-10-07T08:42:00.000Z", "2026-10-07T08:40:30.000Z", -1),
    ],
    ids=["late_4_min_59", "late_59_sec", "early_30_sec", "early_1_min_30"],
)
def test_partial_minutes_are_truncated_toward_zero(aimed, expected, delay):
    assert compute_delay(aimed, expected) == delay


@pytest.mark.parametrize(
    ("aimed", "expected", "delay"),
    [
        ("2026-10-07T09:45:40.000Z", "2026-10-07T09:49:28.000Z", 3),
        ("2026-10-07T09:35:40.000Z", "2026-10-07T09:37:34.000Z", 1),
    ],
    ids=["rer_a_3_min_48", "rer_a_1_min_54"],
)
def test_real_prim_delays(aimed, expected, delay):
    assert compute_delay(aimed, expected) == delay


def test_delay_across_midnight():
    assert compute_delay("2026-10-07T23:58:00.000Z", "2026-10-08T00:03:00.000Z") == 5


def test_same_instant_in_different_timezones_is_on_time():
    assert compute_delay("2026-10-07T08:42:00.000Z", "2026-10-07T10:42:00.000+02:00") == 0


def test_timestamp_without_milliseconds():
    assert compute_delay("2026-10-07T08:42:00Z", "2026-10-07T08:47:00Z") == 5


@pytest.mark.parametrize(
    ("aimed", "expected"),
    [
        (None, "2026-10-07T08:47:00.000Z"),
        ("2026-10-07T08:42:00.000Z", None),
        (None, None),
        ("", "2026-10-07T08:47:00.000Z"),
        ("2026-10-07T08:42:00.000Z", ""),
    ],
    ids=["no_aimed", "no_expected", "nothing", "empty_aimed", "empty_expected"],
)
def test_missing_time_gives_unknown_delay(aimed, expected):
    assert compute_delay(aimed, expected) is None


@pytest.mark.parametrize(
    ("aimed", "expected"),
    [
        ("not-a-date", "2026-10-07T08:47:00.000Z"),
        ("2026-10-07T08:42:00.000Z", "08:47"),
    ],
    ids=["invalid_aimed", "invalid_expected"],
)
def test_invalid_time_raises(aimed, expected):
    with pytest.raises(ValueError):
        compute_delay(aimed, expected)
