from datetime import datetime


def compute_delay(aimed: str | None, expected: str | None) -> int | None:
    """Delay in whole minutes between the aimed and expected SIRI times.

    Positive when late, negative when early, None when a time is missing.
    Partial minutes are truncated toward zero. Raises ValueError on an
    unreadable timestamp.
    """
    if not aimed or not expected:
        return None

    seconds = (datetime.fromisoformat(expected) - datetime.fromisoformat(aimed)).total_seconds()
    return int(seconds / 60)
