import pytest

from app.config.config import Config


def test_prim_api_key_is_read_from_env(monkeypatch):
    monkeypatch.setenv("PRIM_API_KEY", "fake-key")

    config = Config()

    assert config.prim_api_key == "fake-key"


def test_missing_prim_api_key_raises(monkeypatch):
    monkeypatch.delenv("PRIM_API_KEY", raising=False)

    config = Config()

    with pytest.raises(ValueError):
        _ = config.prim_api_key


def test_empty_prim_api_key_raises(monkeypatch):
    monkeypatch.setenv("PRIM_API_KEY", "")

    config = Config()

    with pytest.raises(ValueError):
        _ = config.prim_api_key


def test_prim_api_key_reads_current_environment_value(monkeypatch):
    monkeypatch.setenv("PRIM_API_KEY", "first-key")
    config = Config()

    monkeypatch.setenv("PRIM_API_KEY", "second-key")

    assert config.prim_api_key == "second-key"

def test_line_references_are_unique():
    references = list(Config._line_number.values())

    assert len(references) == len(set(references))


@pytest.mark.parametrize(
    ("line", "reference"),
    [
        ("A", "STIF:Line::C01742:"),
        ("H", "STIF:Line::C01737:"),
        ("T3b", "STIF:Line::C01679:"),
        ("T9", "STIF:Line::C02317:"),
        ("T14", "STIF:Line::C02732:"),
        ("V", "STIF:Line::C02711:"),
        ("1", "STIF:Line::C01371:"),
        ("3bis", "STIF:Line::C01386:"),
        ("6", "STIF:Line::C01376:"),
        ("14", "STIF:Line::C01384:"),
    ],
)
def test_get_ligne_reference(line, reference):
    assert Config().get_line_reference(line) == reference


def test_database_url_rejects_special_characters(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss")

    config = Config()

    with pytest.raises(ValueError):
        _ = config.database_url


def test_database_url_is_built_from_env(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setenv("POSTGRES_HOST", "postgres")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "db")

    config = Config()

    assert config.database_url == "postgresql+psycopg://user:secret@postgres:5433/db"


def test_missing_postgres_password_raises(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    config = Config()

    with pytest.raises(ValueError):
        _ = config.database_url


@pytest.mark.parametrize(
    ("line", "mode"),
    [("A", "rer"), ("E", "rer"), ("H", "transilien"), ("U", "transilien"),
     ("T1", "tram"), ("T3b", "tram"), ("1", "metro"), ("7bis", "metro"), ("14", "metro")],
)
def test_line_mode(line, mode):
    assert Config().get_line(line)["mode"] == mode


def test_every_line_has_a_mode():
    assert set(Config._line_mode) == set(Config._line_number)


def test_get_lines_lists_every_line_once():
    ids = [line["id"] for line in Config().get_lines()]
    assert sorted(ids) == sorted(Config._line_number)


def test_has_line():
    assert Config().has_line("A")
    assert not Config().has_line("Z")
    assert not Config().has_line("a")  # line ids are case sensitive


def test_unknown_line_raises_key_error():
    with pytest.raises(KeyError):
        Config().get_line("Z")

def test_database_url_uses_default_user(monkeypatch):
    monkeypatch.delenv("POSTGRES_USER", raising=False)
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")

    config = Config()

    assert config.database_url.startswith("postgresql+psycopg://commutewatch:")