from app.database import db


def test_check_database_is_false_without_password(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    db.get_engine.cache_clear()  # forget an engine built by another test
    assert db.check_database() is False
