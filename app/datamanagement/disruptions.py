"""Turn a PRIM General Message (SIRI) response into a list of disruptions."""


def _text(messages: list[dict], message_type: str) -> str | None:
    for message in messages:
        if message.get("MessageType") == message_type:
            text = (message.get("MessageText") or {}).get("value")
            return text.strip() if text else None
    return None


def parse_disruptions(siri: dict) -> dict:
    delivery = siri["Siri"]["ServiceDelivery"]

    disruptions = []
    for general_message in delivery.get("GeneralMessageDelivery", []):
        for info in general_message.get("InfoMessage", []):
            messages = info.get("Content", {}).get("Message", [])
            short = _text(messages, "SHORT_MESSAGE")
            full = _text(messages, "TEXT_ONLY") or short
            disruptions.append(
                {
                    "id": (info.get("InfoMessageIdentifier") or {}).get("value"),
                    "channel": (info.get("InfoChannelRef") or {}).get("value"),
                    "message": full,
                    "shortMessage": short or full,
                    "recordedAt": info.get("RecordedAtTime"),
                    "validUntil": info.get("ValidUntilTime"),
                }
            )

    return {
        "updatedAt": delivery["ResponseTimestamp"],
        # PRIM also publishes planned works here, so "disrupted" can mean
        # "works announced" and not only "incident right now".
        "status": "disrupted" if disruptions else "normal",
        "disruptions": disruptions,
    }
