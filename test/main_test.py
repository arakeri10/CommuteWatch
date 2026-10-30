import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config.config import Config
from app.main import app
from app.prim.prim_api import PRIMUnavailableError

client = TestClient(app)
config = Config()
FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def fake_prim(monkeypatch, method: str, result=None, error=None, expected_ref=None):
    def _fetch(line_ref):
        if expected_ref:
            assert line_ref == expected_ref
        if error:
            raise error
        return result

    monkeypatch.setattr(main.api, method, _fetch)

@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    """API tests must not need PostgreSQL; the repository has its own tests."""
    monkeypatch.setattr(main, "save_passes", lambda line_id, items: len(items))
    monkeypatch.setattr(main, "save_disruptions", lambda line_id, items: len(items))
    monkeypatch.setattr(main, "check_database", lambda: True)



def test_info():
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json() == config.get_information()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "up"}

def test_health_returns_503_when_database_is_down(monkeypatch):
    monkeypatch.setattr(main, "check_database", lambda: False)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "down"}


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    info = config.get_information()
    assert f"<title>{info['name']}</title>" in response.text
    assert f"v{info['version']}" in response.text


def test_estimated_timetable_without_line_returns_400():
    response = client.get("/estimated-timetable")
    assert response.status_code == 400


def test_estimated_timetable_unknown_line_returns_404():
    response = client.get("/estimated-timetable?line=Z")
    assert response.status_code == 404


def test_estimated_timetable(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", {"EstimatedTimetable": []},
              expected_ref="STIF:Line::C01371:")

    response = client.get("/estimated-timetable?line=1")
    assert response.status_code == 200
    assert "EstimatedTimetable" in response.json()



def test_list_lines():
    response = client.get("/api/lines")
    assert response.status_code == 200
    lines = response.json()
    assert len(lines) == len(Config._line_number)
    assert {"id": "A", "mode": "rer", "reference": "STIF:Line::C01742:"} in lines


@pytest.mark.parametrize(
    ("mode", "count"),
    [("rer", 5), ("transilien", 9), ("tram", 15), ("metro", 16), ("bus", 0)],
)
def test_list_lines_by_mode(mode, count):
    lines = client.get(f"/api/lines?mode={mode}").json()
    assert len(lines) == count
    assert all(line["mode"] == mode for line in lines)


def test_get_line():
    response = client.get("/api/lines/T3b")
    assert response.status_code == 200
    assert response.json() == {"id": "T3b", "mode": "tram", "reference": "STIF:Line::C01679:"}


@pytest.mark.parametrize("path", ["", "/passes", "/status"])
def test_unknown_line_returns_404(path):
    response = client.get(f"/api/lines/Z{path}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown line 'Z'"}


def test_passes(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"),
              expected_ref="STIF:Line::C01742:")

    response = client.get("/api/lines/A/passes")
    assert response.status_code == 200
    body = response.json()
    assert body["line"] == "A"
    assert body["updatedAt"] == "2026-10-07T09:58:44.366Z"
    assert len(body["passes"]) == 50  # default limit
    assert body["summary"]["total"] > 50  # the summary covers every pass, not only the page
    assert {"scheduledTime", "expectedTime", "delayMinutes", "status"} <= body["passes"][0].keys()
    assert body["stop"] is None


def test_passes_have_stop_names(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"))

    passes = client.get("/api/lines/A/passes?limit=500").json()["passes"]
    stops = {p["stop"] for p in passes}
    assert "Maisons-Laffitte" in stops
    assert not any(stop.startswith("STIF:") for stop in stops)  # every stop of the fixture is known
    assert not {"stopId", "stopName"} & passes[0].keys()


@pytest.mark.parametrize("stop", ["Maisons-Laffitte", "maisons laffitte", "473109"])
def test_passes_filtered_by_stop_name_or_id(monkeypatch, stop):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"))

    body = client.get(f"/api/lines/A/passes?stop={stop}").json()
    assert body["stop"] == "Maisons-Laffitte"
    assert body["passes"]
    assert all(p["stop"] == "Maisons-Laffitte" for p in body["passes"])
    assert body["summary"]["total"] == len(body["passes"])


def test_passes_unknown_stop_returns_404(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"))
    response = client.get("/api/lines/A/passes?stop=Gentilly")  # RER B, not RER A
    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown stop 'Gentilly' on line A"}


def test_stops():
    response = client.get("/api/lines/B/stops")
    assert response.status_code == 200
    assert {"id": "45877", "name": "Gentilly"} in response.json()


def test_stops_unknown_line_returns_404():
    assert client.get("/api/lines/Z/stops").status_code == 404


def test_passes_limit_and_stop(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"))

    body = client.get("/api/lines/A/passes?stop=STIF:StopArea:SP:473109:&limit=3").json()
    assert len(body["passes"]) == 3
    assert all(p["stop"] == "Maisons-Laffitte" for p in body["passes"])


@pytest.mark.parametrize("limit", [0, 501, "abc"])
def test_passes_invalid_limit_returns_422(limit):
    assert client.get(f"/api/lines/A/passes?limit={limit}").status_code == 422


def test_status(monkeypatch):
    fake_prim(monkeypatch, "get_general_message", load("general_message_rer_a.json"),
              expected_ref="STIF:Line::C01742:")

    response = client.get("/api/lines/A/status")
    assert response.status_code == 200
    body = response.json()
    assert body["line"] == "A"
    assert body["status"] == "disrupted"
    assert len(body["disruptions"]) == 8


# Resilience: PRIM down or not configured


@pytest.mark.parametrize(
    ("path", "method"),
    [("/api/lines/A/passes", "get_estimated_timetable"),
     ("/api/lines/A/status", "get_general_message"),
     ("/estimated-timetable?line=A", "get_estimated_timetable")],
)
def test_prim_down_returns_502(monkeypatch, path, method):
    fake_prim(monkeypatch, method, error=PRIMUnavailableError("boom"))

    response = client.get(path)
    assert response.status_code == 502
    assert response.json() == {"detail": "PRIM is unavailable"}


@pytest.mark.parametrize(
    "path", ["/api/lines/A/passes", "/api/lines/A/status", "/estimated-timetable?line=A"]
)
def test_missing_api_key_returns_503(monkeypatch, path):
    monkeypatch.delenv("PRIM_API_KEY", raising=False)

    response = client.get(path)
    assert response.status_code == 503


def test_health_does_not_depend_on_prim(monkeypatch):
    monkeypatch.delenv("PRIM_API_KEY", raising=False)
    assert client.get("/health").status_code == 200

def test_passes_still_work_when_database_is_down(monkeypatch):
    fake_prim(monkeypatch, "get_estimated_timetable", load("estimated_timetable_rer_a.json"))

    def broken_save(line_id, items):
        raise ValueError("POSTGRES_PASSWORD is not set")

    monkeypatch.setattr(main, "save_passes", broken_save)
    response = client.get("/api/lines/A/passes")
    assert response.status_code == 200

FAKE_HISTORY = {
    "summary": {
        "passes": 10,
        "averageDelayMinutes": 2.5,
        "maxDelayMinutes": 9,
        "onTimeRate": 80.0,
        "delayed": 2,
        "cancelled": 0,
    },
    "byHour": [],
    "disruptions": 1,
}


def test_history(monkeypatch):
    calls = []

    def fake_history(line_id, days, stop):
        calls.append((line_id, days, stop))
        return FAKE_HISTORY

    monkeypatch.setattr(main, "get_history", fake_history)
    response = client.get("/api/lines/A/history?days=3")

    assert response.status_code == 200
    assert response.json() == {"line": "A", "days": 3, "stop": None, **FAKE_HISTORY}
    assert calls == [("A", 3, None)]


def test_history_filtered_by_stop(monkeypatch):
    calls = []

    def fake_history(line_id, days, stops):
        calls.append(stops)
        return FAKE_HISTORY

    monkeypatch.setattr(main, "get_history", fake_history)
    body = client.get("/api/lines/B/history?stop=gentilly").json()

    assert body["stop"] == "Gentilly"
    assert "STIF:StopArea:SP:45877:" in calls[0]


def test_history_unknown_stop_returns_404():
    assert client.get("/api/lines/A/history?stop=Gentilly").status_code == 404


def test_history_unknown_line_returns_404():
    assert client.get("/api/lines/Z/history").status_code == 404


@pytest.mark.parametrize("days", [0, 91])
def test_history_rejects_invalid_days(days):
    assert client.get(f"/api/lines/A/history?days={days}").status_code == 422


def test_history_returns_503_when_database_is_down(monkeypatch):
    def broken_history(line_id, days, stop):
        raise ValueError("POSTGRES_PASSWORD is not set")

    monkeypatch.setattr(main, "get_history", broken_history)
    assert client.get("/api/lines/A/history").status_code == 503
