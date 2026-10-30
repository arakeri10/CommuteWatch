"""Build app/datamanagement/stops.json: the stops of every line known by CommuteWatch, with their names.

PRIM gives stops as identifiers only, in two formats:
- trains (RER, Transilien): STIF:StopArea:SP:<stop area>:  (one per station)
- metro and tram:           STIF:StopPoint:Q:<quay>:       (one per direction; BP instead of
                                                           Q on some tram lines)

Both are grouped by stop area ("zone d'arrêt") using the Île-de-France Mobilités open datamanagement:
- arrets-lignes: the stops of each line, with their name;
- arrets: the quays of each stop area. Every quay of a station is kept, because arrets-lignes
  does not list all of them.

Each stop is written as {"id": stop area, "name": ..., "quays": [quay ids]}.

Run it again when lines or stations change:

    python -m scripts.build_stops
"""

import json
from pathlib import Path

import httpx

from app.config.config import Config

DATASETS = "https://data.iledefrance-mobilites.fr/api/explore/v2.1/catalog/datasets"
OUTPUT = Path(__file__).parent.parent / "app" / "data" / "stops.json"


def export(client: httpx.Client, dataset: str, where: str, select: str) -> list[dict]:
    """Every record of a dataset matching `where` (the export endpoint has no 100-record limit)."""
    response = client.get(
        f"{DATASETS}/{dataset}/exports/json", params={"where": where, "select": select}
    )
    response.raise_for_status()
    return response.json()


def quays(client: httpx.Client) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Metro and tram quays: quay -> stop area, and stop area -> its quays."""
    area_of, quays_of = {}, {}
    for mode in ("metro", "tram"):
        for row in export(client, "arrets", f'arrtype="{mode}"', "arrid,zdaid"):
            area_of[row["arrid"]] = row["zdaid"]
            quays_of.setdefault(row["zdaid"], []).append(row["arrid"])
    return area_of, quays_of


def line_stops(
    client: httpx.Client,
    line_ref: str,
    area_of: dict[str, str],
    quays_of: dict[str, list[str]],
) -> list[dict]:
    """Stops of one line, one entry per stop area, sorted by name."""
    line_id = "IDFM:" + line_ref.split("::")[1].rstrip(":")  # STIF:Line::C01742: -> IDFM:C01742
    stops: dict[str, dict] = {}

    for row in export(client, "arrets-lignes", f'id="{line_id}"', "stop_id,stop_name"):
        number = row["stop_id"].rsplit(":", 1)[1]
        if "monomodalStopPlace" in row["stop_id"]:  # train station: no quays in PRIM
            area, station_quays = number, []
        elif number in area_of:  # metro or tram quay
            area = area_of[number]
            station_quays = quays_of[area]
        else:
            print(f"  skipped unknown stop {row['stop_id']} ({row['stop_name']})")
            continue

        stops.setdefault(
            area, {"id": area, "name": row["stop_name"], "quays": sorted(station_quays)}
        )

    return sorted(stops.values(), key=lambda stop: stop["name"])


def main() -> None:
    config = Config()
    with httpx.Client(timeout=60) as client:
        area_of, quays_of = quays(client)
        lines = {}
        for line in config.get_lines():
            lines[line["id"]] = line_stops(client, line["reference"], area_of, quays_of)
            print(f"{line['id']}: {len(lines[line['id']])} stops")

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(
        json.dumps(lines, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Written {OUTPUT}")


if __name__ == "__main__":
    main()
