import pytest

from app.config.config import Config
from app.datamanagement.stops import find_stop, get_stops, resolve_stop, stop_refs, with_stop_names


def test_every_line_has_stops():
    for line in Config().get_lines():
        assert get_stops(line["id"]), line["id"]


def test_stops_are_sorted_by_name_and_public():
    stops = get_stops("A")
    assert [stop["name"] for stop in stops] == sorted(stop["name"] for stop in stops)
    assert stops[0].keys() == {"id", "name"}


def test_unknown_line_has_no_stops():
    assert get_stops("Z") == []


@pytest.mark.parametrize(
    "line, ref, name",
    [
        ("B", "STIF:StopArea:SP:45877:", "Gentilly"),  # train: stop area
        ("1", "STIF:StopPoint:Q:22074:", "Saint-Paul (Le Marais)"),  # metro: one quay
        ("1", "STIF:StopPoint:Q:463307:", "Saint-Paul (Le Marais)"),  # the other direction
        ("T9", "STIF:StopPoint:BP:478974:", "Orly - Gaston Viens"),  # tram with BP quays
    ],
)
def test_find_stop_from_a_prim_identifier(line, ref, name):
    assert find_stop(line, ref)["name"] == name


@pytest.mark.parametrize("ref", [None, "", "nonsense", "STIF:StopArea:SP:1:"])
def test_unknown_prim_identifier_gives_none(ref):
    assert find_stop("B", ref) is None


def test_stop_of_another_line_is_not_found():
    assert find_stop("A", "STIF:StopArea:SP:45877:") is None  # Gentilly is on the RER B


@pytest.mark.parametrize(
    "query",
    ["45102", "Châtelet - Les Halles", "chatelet les halles", "  CHÂTELET-LES  HALLES "],
)
def test_resolve_stop_by_id_or_name(query):
    assert resolve_stop("A", query)["id"] == "45102"


def test_resolve_stop_by_prim_identifier():
    assert resolve_stop("1", "STIF:StopPoint:Q:22074:")["id"] == "44881"


def test_resolve_unknown_stop_gives_none():
    assert resolve_stop("A", "Gare de nulle part") is None


def test_stop_refs_cover_every_format():
    refs = stop_refs(resolve_stop("1", "Saint-Paul (Le Marais)"))
    assert "STIF:StopPoint:Q:22074:" in refs
    assert "STIF:StopPoint:Q:463307:" in refs
    assert "STIF:StopPoint:BP:22074:" in refs
    assert "STIF:StopArea:SP:44881:" in refs


def test_with_stop_names_replaces_the_identifier_in_place():
    original = [{"journey": "J1", "stop": "STIF:StopArea:SP:45877:", "platform": "2"}]
    passes = with_stop_names("B", original)

    assert passes == [{"journey": "J1", "stop": "Gentilly", "platform": "2"}]
    assert list(passes[0]) == ["journey", "stop", "platform"]  # same place in the answer
    assert original[0]["stop"] == "STIF:StopArea:SP:45877:"  # the history keeps the identifier


def test_with_stop_names_keeps_unknown_identifiers():
    assert with_stop_names("B", [{"stop": "STIF:StopArea:SP:1:"}]) == [
        {"stop": "STIF:StopArea:SP:1:"}
    ]
