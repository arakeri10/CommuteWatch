from fastapi.testclient import TestClient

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

def test_estimated_timetable():
    response = client.get("/estimated-timetable")
    assert response.status_code == 200
    data = response.json()
    assert "EstimatedTimetable" in data
