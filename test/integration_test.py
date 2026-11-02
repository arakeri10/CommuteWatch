"""Integration tests on a real PostgreSQL. Skipped when no database is reachable."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select

from app.database import db
from app.database.models import Disruption, PassObservation
from app.database.repository import get_history, save_disruptions, save_passes

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not db.check_database(), reason="PostgreSQL is not reachable"),
]


@pytest.fixture(autouse=True)
def clean_tables():
    """Each test starts with empty tables."""
    db.Base.metadata.create_all(db.get_engine())
    with db.get_session() as session:
        session.execute(delete(PassObservation))
        session.execute(delete(Disruption))
        session.commit()


def a_pass(
    minutes_ago: int, delay: int, status: str = "on_time", journey: str = "J1", stop: str = "S1"
) -> dict:
    """A pass shaped like parse_passes() output."""
    scheduled = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    return {
        "journey": journey,
        "stop": stop,
        "destination": "Boissy",
        "scheduledTime": scheduled.isoformat(),
        "expectedTime": (scheduled + timedelta(minutes=delay)).isoformat(),
        "delayMinutes": delay,
        "status": status,
    }


def count_passes() -> int:
    with db.get_session() as session:
        return session.scalar(select(func.count()).select_from(PassObservation))


def test_check_database_is_true_with_a_real_database():
    assert db.check_database() is True


def test_save_passes_inserts_rows():
    assert save_passes("A", [a_pass(30, 0, journey="J1"), a_pass(20, 5, "delayed", "J2")]) == 2
    assert count_passes() == 2


def test_saving_the_same_pass_twice_updates_it():
    first = a_pass(30, 2, "delayed")
    save_passes("A", [first])
    save_passes("A", [{**first, "delayMinutes": 7}])

    assert count_passes() == 1
    with db.get_session() as session:
        assert session.scalar(select(PassObservation.delay_minutes)) == 7


def test_passes_without_identity_are_skipped():
    assert save_passes("A", [{**a_pass(10, 0), "journey": None}]) == 0
    assert count_passes() == 0


def test_history_computes_reliability():
    save_passes(
        "A",
        [
            a_pass(50, 0, "on_time", "J1"),
            a_pass(40, 4, "delayed", "J2"),
            a_pass(30, 0, "on_time", "J3"),
            a_pass(20, 0, "cancelled", "J4"),
            a_pass(-30, 9, "delayed", "J5"),  # still to come: not counted
        ],
    )
    summary = get_history("A", days=1)["summary"]

    assert summary["passes"] == 4
    assert summary["onTimeRate"] == 50.0  # 2 on time out of 4
    assert summary["averageDelayMinutes"] == 1.3  # (0 + 4 + 0) / 3, cancelled excluded
    assert summary["maxDelayMinutes"] == 4
    assert summary["cancelled"] == 1


def test_late_train_not_yet_departed_is_not_counted():
    save_passes(
        "A",
        [
            a_pass(30, 0, "on_time", "J1"),
            a_pass(5, 10, "delayed", "J2"),  # scheduled 5 min ago, leaves in 5 min
        ],
    )
    summary = get_history("A", days=1)["summary"]

    assert summary["passes"] == 1
    assert summary["onTimeRate"] == 100.0


def test_history_of_one_station_keeps_all_its_quays():
    save_passes(
        "1",
        [
            a_pass(30, 0, "on_time", "J1", stop="Q1"),  # one direction
            a_pass(30, 6, "delayed", "J2", stop="Q2"),  # the other direction
            a_pass(30, 9, "delayed", "J3", stop="elsewhere"),
        ],
    )
    summary = get_history("1", days=1, stops=["Q1", "Q2"])["summary"]

    assert summary["passes"] == 2
    assert summary["maxDelayMinutes"] == 6


def test_history_of_another_line_is_empty():
    save_passes("A", [a_pass(30, 3, "delayed")])
    summary = get_history("B", days=1)["summary"]

    assert summary["passes"] == 0
    assert summary["onTimeRate"] is None


def test_same_disruption_is_stored_once():
    item = {
        "id": "D1",
        "message": "Travaux",
        "shortMessage": "Travaux",
        "recordedAt": None,
        "validUntil": None,
    }
    save_disruptions("A", [item])
    save_disruptions("A", [item])

    assert get_history("A", days=1)["disruptions"] == 1
