"""Save PRIM observations in PostgreSQL to build each line's history."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.database.db import get_session
from app.database.models import Disruption, PassObservation

PARIS = "Europe/Paris"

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


def _stats():
    """Columns computed for a group of passes (whole period or one hour)."""
    status = PassObservation.status
    not_cancelled = status != "cancelled"
    return (
        func.count().label("passes"),
        func.avg(PassObservation.delay_minutes).filter(not_cancelled).label("average_delay"),
        func.max(PassObservation.delay_minutes).filter(not_cancelled).label("max_delay"),
        func.count().filter(status == "on_time").label("on_time"),
        func.count().filter(status == "delayed").label("delayed"),
        func.count().filter(status == "cancelled").label("cancelled"),
        func.count().filter(status != "unknown").label("known"),
    )


def _format(row) -> dict:
    average = row.average_delay
    return {
        "passes": row.passes,
        "averageDelayMinutes": round(float(average), 1) if average is not None else None,
        "maxDelayMinutes": row.max_delay,
        "onTimeRate": round(100 * row.on_time / row.known, 1) if row.known else None,
        "delayed": row.delayed,
        "cancelled": row.cancelled,
    }


def get_history(line_id: str, days: int, stops: list[str] | None = None) -> dict:
    """Reliability of a line over the last `days` days, from stored passes.

    `stops` keeps only these StopPointRefs (the quays of one station).
    """
    now = datetime.now(UTC)
    since = now - timedelta(days=days)

    filters = [
        PassObservation.line_id == line_id,
        PassObservation.scheduled_time >= since,
        # Only passes that are over. A late train stays in the PRIM feed until it has left,
        # so filtering on the scheduled time would count late trains and miss on-time ones.
        func.coalesce(PassObservation.expected_time, PassObservation.scheduled_time) < now,
    ]
    if stops:
        filters.append(PassObservation.stop.in_(stops))

    hour = func.extract("hour", func.timezone(PARIS, PassObservation.scheduled_time))

    with get_session() as session:
        summary = session.execute(select(*_stats()).where(*filters)).one()
        by_hour = session.execute(
            select(hour.label("hour"), *_stats()).where(*filters).group_by(hour).order_by(hour)
        ).all()
        disruptions = session.scalar(
            select(func.count())
            .select_from(Disruption)
            .where(Disruption.line_id == line_id, Disruption.observed_at >= since)
        )

    return {
        "summary": _format(summary),
        "byHour": [{"hour": int(row.hour), **_format(row)} for row in by_hour],
        "disruptions": disruptions,
    }
