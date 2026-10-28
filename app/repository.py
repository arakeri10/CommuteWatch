"""Save PRIM observations in PostgreSQL to build each line's history."""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.db import get_session
from app.models import Disruption, PassObservation


def _to_datetime(value: str | None) -> datetime | None:
    """PRIM sends times as ISO text, e.g. "2026-10-27T08:42:00+01:00"."""
    return datetime.fromisoformat(value) if value else None


def save_passes(line_id: str, passes: list[dict]) -> int:
    """Insert new passes, update the ones already stored. Returns the row count."""
    rows = {}
    for item in passes:
        # Without these fields a pass cannot be identified, so it cannot be deduplicated.
        if not (item["journey"] and item["stop"] and item["scheduledTime"]):
            continue
        key = (item["journey"], item["stop"], item["scheduledTime"])
        rows[key] = {
            "line_id": line_id,
            "journey": item["journey"],
            "stop": item["stop"],
            "destination": item["destination"],
            "scheduled_time": _to_datetime(item["scheduledTime"]),
            "expected_time": _to_datetime(item["expectedTime"]),
            "delay_minutes": item["delayMinutes"],
            "status": item["status"],
        }

    if not rows:
        return 0

    statement = insert(PassObservation).values(list(rows.values()))
    statement = statement.on_conflict_do_update(
        constraint="uq_pass",
        set_={
            "expected_time": statement.excluded.expected_time,
            "delay_minutes": statement.excluded.delay_minutes,
            "status": statement.excluded.status,
            "destination": statement.excluded.destination,
            "observed_at": func.now(),
        },
    )
    with get_session() as session:
        session.execute(statement)
        session.commit()
    return len(rows)


def save_disruptions(line_id: str, disruptions: list[dict]) -> int:
    rows = {}
    for item in disruptions:
        if not item["id"]:
            continue
        rows[item["id"]] = {
            "line_id": line_id,
            "prim_id": item["id"],
            "message": item["message"],
            "short_message": item["shortMessage"],
            "recorded_at": _to_datetime(item["recordedAt"]),
            "valid_until": _to_datetime(item["validUntil"]),
        }

    if not rows:
        return 0

    statement = insert(Disruption).values(list(rows.values()))
    statement = statement.on_conflict_do_update(
        constraint="uq_disruption",
        set_={
            "message": statement.excluded.message,
            "short_message": statement.excluded.short_message,
            "valid_until": statement.excluded.valid_until,
            "observed_at": func.now(),
        },
    )
    with get_session() as session:
        session.execute(statement)
        session.commit()
    return len(rows)
