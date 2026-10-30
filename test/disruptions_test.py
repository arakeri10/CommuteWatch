import json
from pathlib import Path

from app.datamanagement.disruptions import parse_disruptions

FIXTURE = Path(__file__).parent / "fixtures" / "general_message_rer_a.json"


def siri(infos: list[dict]) -> dict:
    return {
        "Siri": {
            "ServiceDelivery": {
                "ResponseTimestamp": "2026-10-23T13:43:33.807Z",
                "GeneralMessageDelivery": [{"InfoMessage": infos}],
            }
        }
    }


def info(*messages: tuple[str, str]) -> dict:
    return {
        "InfoMessageIdentifier": {"value": "msg-1"},
        "InfoChannelRef": {"value": "Perturbation"},
        "RecordedAtTime": "2026-10-20T08:00:00.000Z",
        "ValidUntilTime": "2026-10-31T04:00:00.000Z",
        "Content": {
            "Message": [
                {"MessageType": kind, "MessageText": {"value": text}} for kind, text in messages
            ]
        },
    }


def test_disruption_fields():
    result = parse_disruptions(
        siri([info(("SHORT_MESSAGE", "Trafic interrompu (tvx)."),
                   ("TEXT_ONLY", "Trafic interrompu en raison de travaux. "))])
    )

    assert result == {
        "updatedAt": "2026-10-23T13:43:33.807Z",
        "status": "disrupted",
        "disruptions": [
            {
                "id": "msg-1",
                "channel": "Perturbation",
                "message": "Trafic interrompu en raison de travaux.",
                "shortMessage": "Trafic interrompu (tvx).",
                "recordedAt": "2026-10-20T08:00:00.000Z",
                "validUntil": "2026-10-31T04:00:00.000Z",
            }
        ],
    }


def test_only_one_message_type_fills_both_texts():
    only_short = parse_disruptions(siri([info(("SHORT_MESSAGE", "Court"))]))["disruptions"][0]
    only_long = parse_disruptions(siri([info(("TEXT_ONLY", "Long"))]))["disruptions"][0]

    assert (only_short["message"], only_short["shortMessage"]) == ("Court", "Court")
    assert (only_long["message"], only_long["shortMessage"]) == ("Long", "Long")


def test_no_message_means_normal_traffic():
    result = parse_disruptions(siri([]))
    assert result["status"] == "normal"
    assert result["disruptions"] == []


def test_response_without_delivery():
    empty = {"Siri": {"ServiceDelivery": {"ResponseTimestamp": "2026-10-23T13:43:33.807Z"}}}
    assert parse_disruptions(empty)["status"] == "normal"


def test_real_rer_a_response():
    result = parse_disruptions(json.loads(FIXTURE.read_text(encoding="utf-8")))

    assert result["status"] == "disrupted"
    assert len(result["disruptions"]) == 8
    assert all(d["message"] and d["shortMessage"] for d in result["disruptions"])
