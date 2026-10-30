import json
from pathlib import Path

import pytest

from app.datamanagement.passes import parse_passes, summarize

FIXTURE = Path(__file__).parent / "fixtures" / "estimated_timetable_rer_a.json"


def siri(calls: list[dict], now: str = "2026-10-07T08:00:00.000Z") -> dict:
    """Smallest Estimated Timetable PRIM can send, with one journey."""
    journey = {
        "DatedVehicleJourneyRef": {"value": "journey-1"},
        "DirectionRef": {"value": "Aller"},
        "DestinationName": [{"value": "Boissy-Saint-Léger"}],
        "EstimatedCalls": {"EstimatedCall": calls},
    }
    return {
        "Siri": {
            "ServiceDelivery": {
                "ResponseTimestamp": now,
                "EstimatedTimetableDelivery": [
                    {"EstimatedJourneyVersionFrame": [{"EstimatedVehicleJourney": [journey]}]}
                ],
            }
        }
    }


def call(aimed: str, expected: str, stop: str = "stop-1", **extra) -> dict:
    return {
        "StopPointRef": {"value": stop},
        "AimedDepartureTime": aimed,
        "ExpectedDepartureTime": expected,
        **extra,
    }


def test_pass_fields():
    result = parse_passes(
        siri([call("2026-10-07T08:42:00.000Z", "2026-10-07T08:47:00.000Z",
                   DeparturePlatformName={"value": "2B"})])
    )

    assert result["updatedAt"] == "2026-10-07T08:00:00.000Z"
    assert result["passes"] == [
        {
            "journey": "journey-1",
            "direction": "Aller",
            "destination": "Boissy-Saint-Léger",
            "stop": "stop-1",
            "platform": "2B",
            "scheduledTime": "2026-10-07T08:42:00.000Z",
            "expectedTime": "2026-10-07T08:47:00.000Z",
            "delayMinutes": 5,
            "status": "delayed",
        }
    ]


@pytest.mark.parametrize(
    ("expected", "extra", "status"),
    [
        ("2026-10-07T08:42:00.000Z", {}, "on_time"),
        ("2026-10-07T08:42:59.000Z", {}, "on_time"),
        ("2026-10-07T08:43:00.000Z", {}, "delayed"),
        ("2026-10-07T08:41:00.000Z", {}, "early"),
        ("2026-10-07T08:50:00.000Z", {"DepartureStatus": "CANCELLED"}, "cancelled"),
        ("2026-10-07T08:42:00.000Z", {"ArrivalStatus": "CANCELLED"}, "cancelled"),
        # Our own delay wins over PRIM's status, which often says ON_TIME when late.
        ("2026-10-07T08:47:00.000Z", {"DepartureStatus": "ON_TIME"}, "delayed"),
    ],
    ids=["on_time", "late_59_sec", "late_1_min", "early", "cancelled_departure",
         "cancelled_arrival", "prim_says_on_time_but_late"],
)
def test_status(expected, extra, status):
    result = parse_passes(siri([call("2026-10-07T08:42:00.000Z", expected, **extra)]))
    assert result["passes"][0]["status"] == status


def test_unknown_delay_when_expected_time_is_missing():
    item = parse_passes(siri([call("2026-10-07T08:42:00.000Z", None)]))["passes"][0]

    assert item["delayMinutes"] is None
    assert item["status"] == "unknown"


def test_pass_without_any_time_is_dropped():
    assert parse_passes(siri([call(None, None)]))["passes"] == []


def test_terminus_uses_arrival_times():
    terminus = {
        "StopPointRef": {"value": "terminus"},
        "AimedArrivalTime": "2026-10-07T09:00:00.000Z",
        "ExpectedArrivalTime": "2026-10-07T09:03:00.000Z",
        "ArrivalPlatformName": {"value": "1"},
    }
    item = parse_passes(siri([terminus]))["passes"][0]

    assert item["scheduledTime"] == "2026-10-07T09:00:00.000Z"
    assert item["delayMinutes"] == 3
    assert item["platform"] == "1"


def test_passes_already_gone_are_dropped():
    result = parse_passes(
        siri(
            [
                call("2026-10-07T07:50:00.000Z", "2026-10-07T07:55:00.000Z", stop="gone"),
                call("2026-10-07T08:10:00.000Z", "2026-10-07T08:10:00.000Z", stop="next"),
            ]
        )
    )
    assert [p["stop"] for p in result["passes"]] == ["next"]


def test_late_train_scheduled_in_the_past_is_still_upcoming():
    # Scheduled 07:55 but expected 08:05: it has not left yet at 08:00.
    result = parse_passes(siri([call("2026-10-07T07:55:00.000Z", "2026-10-07T08:05:00.000Z")]))
    assert len(result["passes"]) == 1


def test_passes_are_sorted_by_expected_time():
    result = parse_passes(
        siri(
            [
                call("2026-10-07T08:30:00.000Z", "2026-10-07T08:30:00.000Z", stop="third"),
                call("2026-10-07T08:10:00.000Z", "2026-10-07T08:10:00.000Z", stop="first"),
                call("2026-10-07T08:05:00.000Z", "2026-10-07T08:20:00.000Z", stop="second"),
            ]
        )
    )
    assert [p["stop"] for p in result["passes"]] == ["first", "second", "third"]


def test_filter_by_stop():
    result = parse_passes(
        siri(
            [
                call("2026-10-07T08:10:00.000Z", "2026-10-07T08:10:00.000Z", stop="A"),
                call("2026-10-07T08:20:00.000Z", "2026-10-07T08:20:00.000Z", stop="B"),
            ]
        ),
        stops={"B"},
    )
    assert [p["stop"] for p in result["passes"]] == ["B"]


def test_filter_keeps_every_quay_of_a_station():
    result = parse_passes(
        siri(
            [
                call("2026-10-07T08:10:00.000Z", "2026-10-07T08:10:00.000Z", stop="Q1"),
                call("2026-10-07T08:20:00.000Z", "2026-10-07T08:20:00.000Z", stop="Q2"),
                call("2026-10-07T08:30:00.000Z", "2026-10-07T08:30:00.000Z", stop="other"),
            ]
        ),
        stops=["Q1", "Q2"],
    )
    assert [p["stop"] for p in result["passes"]] == ["Q1", "Q2"]


def test_empty_response():
    empty = {"Siri": {"ServiceDelivery": {"ResponseTimestamp": "2026-10-07T08:00:00.000Z"}}}
    assert parse_passes(empty) == {"updatedAt": "2026-10-07T08:00:00.000Z", "passes": []}


def test_real_rer_a_response():
    result = parse_passes(json.loads(FIXTURE.read_text(encoding="utf-8")))
    passes = result["passes"]

    assert len(passes) > 1000
    assert all(p["expectedTime"] >= result["updatedAt"] for p in passes)
    assert {p["status"] for p in passes} <= {"on_time", "delayed", "early"}
    # PRIM flags almost everything ON_TIME, but some trains are minutes late.
    assert sum(p["status"] == "delayed" for p in passes) > 0


def test_summary():
    def item(status, delay):
        return {"status": status, "delayMinutes": delay}

    passes = [item("on_time", 0), item("delayed", 5), item("delayed", 2),
              item("early", -1), item("cancelled", None), item("unknown", None)]

    assert summarize(passes) == {
        "total": 6,
        "on_time": 1,
        "delayed": 2,
        "early": 1,
        "cancelled": 1,
        "unknown": 1,
        "averageDelayMinutes": 1.5,
        "maxDelayMinutes": 5,
    }


def test_summary_without_passes():
    summary = summarize([])
    assert summary["total"] == 0
    assert summary["averageDelayMinutes"] is None
    assert summary["maxDelayMinutes"] is None
