"""Turn a PRIM Estimated Timetable (SIRI) response into a flat list of passes."""

from collections.abc import Collection
from datetime import datetime

from app.datamanagement.delay import compute_delay

# A pass is shown as delayed from this many minutes late, as on station displays.
DELAYED_FROM_MINUTES = 1


def _value(field) -> str | None:
    """SIRI wraps text as {"value": ...} or [{"value": ...}]."""
    if isinstance(field, list):
        field = field[0] if field else None
    if isinstance(field, dict):
        return field.get("value")
    return None


def _status(call: dict, delay: int | None) -> str:
    prim_statuses = {call.get("DepartureStatus"), call.get("ArrivalStatus")}
    if "CANCELLED" in prim_statuses:
        return "cancelled"
    if delay is None:
        return "unknown"
    if delay >= DELAYED_FROM_MINUTES:
        return "delayed"
    if delay <= -DELAYED_FROM_MINUTES:
        return "early"
    return "on_time"


def _to_pass(journey: dict, call: dict) -> dict:
    # Use the departure time, or the arrival time at a terminus (no departure).
    aimed = call.get("AimedDepartureTime") or call.get("AimedArrivalTime")
    expected = call.get("ExpectedDepartureTime") or call.get("ExpectedArrivalTime")
    delay = compute_delay(aimed, expected)

    return {
        "journey": _value(journey.get("DatedVehicleJourneyRef")),
        "direction": _value(journey.get("DirectionRef")),
        "destination": _value(call.get("DestinationDisplay"))
        or _value(journey.get("DestinationName")),
        "stop": _value(call.get("StopPointRef")),
        "platform": _value(call.get("DeparturePlatformName"))
        or _value(call.get("ArrivalPlatformName")),
        "scheduledTime": aimed,
        "expectedTime": expected,
        "delayMinutes": delay,
        "status": _status(call, delay),
    }


def _sort_key(item: dict) -> datetime:
    return datetime.fromisoformat(item["expectedTime"] or item["scheduledTime"])


def parse_passes(siri: dict, stops: Collection[str] | None = None) -> dict:
    """Upcoming passes, soonest first.

    Passes before the response time (already gone) and passes without any
    time are dropped. `stops` keeps only these StopPointRefs (the quays of one station).
    """
    delivery = siri["Siri"]["ServiceDelivery"]
    now = datetime.fromisoformat(delivery["ResponseTimestamp"])

    passes = []
    for timetable in delivery.get("EstimatedTimetableDelivery", []):
        for frame in timetable.get("EstimatedJourneyVersionFrame", []):
            for journey in frame.get("EstimatedVehicleJourney", []):
                calls = journey.get("EstimatedCalls", {}).get("EstimatedCall", [])
                for call in calls:
                    item = _to_pass(journey, call)
                    if stops and item["stop"] not in stops:
                        continue
                    if not (item["expectedTime"] or item["scheduledTime"]):
                        continue
                    if _sort_key(item) < now:
                        continue
                    passes.append(item)

    passes.sort(key=_sort_key)
    return {"updatedAt": delivery["ResponseTimestamp"], "passes": passes}


def summarize(passes: list[dict]) -> dict:
    """Counts per status and the average delay of the passes that have one."""
    delays = [p["delayMinutes"] for p in passes if p["delayMinutes"] is not None]
    counts = {"on_time": 0, "delayed": 0, "early": 0, "cancelled": 0, "unknown": 0}
    for item in passes:
        counts[item["status"]] += 1

    return {
        "total": len(passes),
        **counts,
        "averageDelayMinutes": round(sum(delays) / len(delays), 1) if delays else None,
        "maxDelayMinutes": max(delays) if delays else None,
    }
