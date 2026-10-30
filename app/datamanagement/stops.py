"""Stop names, from the PRIM stop identifiers.

PRIM identifies a stop by its stop area for trains (STIF:StopArea:SP:<area>:) and by its quay
for metro and tram (STIF:StopPoint:Q:<quay>:, one quay per direction). Both are turned into the
stop area, so a station has one id and one name whatever the direction.

The datamanagement comes from app/datamanagement/stops.json, built by scripts/build_stops.py.
"""

import json
import unicodedata
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "datamanagement" / "stops.json"


def _normalize(name: str) -> str:
    """Compare names without case, accents, dashes or extra spaces: "chatelet les halles"."""
    name = unicodedata.normalize("NFKD", name.casefold())
    name = "".join(char for char in name if not unicodedata.combining(char))
    return " ".join(name.replace("-", " ").replace("'", " ").split())


@cache
def _load() -> dict[str, list[dict]]:
    return json.loads(DATA.read_text(encoding="utf-8"))


@cache
def _quay_index(line_id: str) -> dict[str, dict]:
    """Quay number -> stop, for one line."""
    return {quay: stop for stop in _load().get(line_id, []) for quay in stop["quays"]}


@cache
def _area_index(line_id: str) -> dict[str, dict]:
    """Stop area number -> stop, for one line."""
    return {stop["id"]: stop for stop in _load().get(line_id, [])}


def get_stops(line_id: str) -> list[dict]:
    """Stops of a line, sorted by name: [{"id": "45877", "name": "Gentilly"}, ...]."""
    return [{"id": stop["id"], "name": stop["name"]} for stop in _load().get(line_id, [])]


def find_stop(line_id: str, ref: str | None) -> dict | None:
    """The stop of a PRIM identifier, or None when it is unknown."""
    if not ref:
        return None
    parts = ref.rstrip(":").split(":")  # STIF:StopArea:SP:45877 or STIF:StopPoint:Q:22074
    if len(parts) < 2:
        return None
    number = parts[-1]
    if parts[1] == "StopArea":
        return _area_index(line_id).get(number)
    return _quay_index(line_id).get(number)


def resolve_stop(line_id: str, query: str) -> dict | None:
    """The stop a user asked for: a stop id ("45877"), a name ("Gentilly") or a PRIM identifier."""
    by_id = _area_index(line_id).get(query) or find_stop(line_id, query)
    if by_id:
        return by_id
    wanted = _normalize(query)
    return next(
        (stop for stop in _load().get(line_id, []) if _normalize(stop["name"]) == wanted), None
    )


def with_stop_names(line_id: str, passes: list[dict]) -> list[dict]:
    """Copies of the passes where `stop` is the station name (the PRIM identifier if unknown)."""
    named = []
    for item in passes:
        stop = find_stop(line_id, item["stop"])
        named.append({**item, "stop": stop["name"] if stop else item["stop"]})
    return named


def stop_refs(stop: dict) -> list[str]:
    """Every PRIM identifier of a stop, to look it up in the history."""
    refs = [f"STIF:StopArea:SP:{stop['id']}:"]
    for quay in stop["quays"]:
        refs += [f"STIF:StopPoint:Q:{quay}:", f"STIF:StopPoint:BP:{quay}:"]
    return refs
