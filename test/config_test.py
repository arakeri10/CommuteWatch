import pytest

from app.config import Config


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
    references = list(Config._lign_number.values())

    assert len(references) == len(set(references))


@pytest.mark.parametrize(
    ("line", "reference"),
    [
        ("A", "STIF:Line::C01742:"),
        ("H", "STIF:Line::C01737:"),
        ("T3b", "STIF:Line::C01679:"),
        ("1", "STIF:Line::C01371:"),
        ("3bis", "STIF:Line::C01386:"),
        ("6", "STIF:Line::C01376:"),
        ("14", "STIF:Line::C01384:"),
    ],
)
def test_get_ligne_reference(line, reference):
    assert Config().get_ligne_reference(line) == reference
