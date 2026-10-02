from fastapi.testclient import TestClient

from app.main import app
from app.config import Config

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
    assert response.json() == config.get_information()
