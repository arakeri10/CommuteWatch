from fastapi.testclient import TestClient

from app import main
from app.config import Config
from app.main import app

client = TestClient(app)
config = Config()


def test_info():
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json() == config.get_information()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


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


def test_estimated_timetable(monkeypatch):
    def fake_get_estimated_timetable(line_ref):
        assert line_ref == "STIF:Line::C01371:"
        return {"EstimatedTimetable": []}

    monkeypatch.setattr(main.api, "get_estimated_timetable", fake_get_estimated_timetable)

    response = client.get("/estimated-timetable?line=1")
    assert response.status_code == 200
    assert "EstimatedTimetable" in response.json()