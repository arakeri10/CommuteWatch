from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_info():
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json() == {"name": "CommuteWatch", "version": "1.0.0"}

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"name": "CommuteWatch", "version": "1.0.0"}

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"name": "CommuteWatch", "version": "1.0.0"}
