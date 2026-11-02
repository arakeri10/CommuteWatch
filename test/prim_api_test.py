import httpx
import pytest

from app.prim import prim_api
from app.prim.prim_api import PRIMAPI, PRIMUnavailableError


def fake_get(response=None, error=None, seen=None):
    def _get(url, headers, params, timeout):
        if seen is not None:
            seen.update(url=url, headers=headers, params=params)
        if error:
            raise error
        response.request = httpx.Request("GET", url)
        return response

    return _get


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("PRIM_API_KEY", "fake-key")


@pytest.mark.parametrize(
    ("method", "path"),
    [("get_estimated_timetable", "estimated-timetable"),
     ("get_general_message", "general-message")],
)
def test_request_sent_to_prim(monkeypatch, method, path):
    seen = {}
    response = httpx.Response(200, json={"ok": 1})
    monkeypatch.setattr(prim_api.httpx, "get", fake_get(response, seen=seen))

    assert getattr(PRIMAPI(), method)("STIF:Line::C01742:") == {"ok": 1}
    assert seen["url"].endswith(f"/marketplace/{path}")
    assert seen["headers"]["apikey"] == "fake-key"
    assert seen["params"] == {"LineRef": "STIF:Line::C01742:"}


def test_missing_key_raises_value_error(monkeypatch):
    monkeypatch.delenv("PRIM_API_KEY")
    with pytest.raises(ValueError):
        PRIMAPI().get_general_message("STIF:Line::C01742:")


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(500), None),
        (httpx.Response(401), None),
        (httpx.Response(200, text="<html>maintenance</html>"), None),
        (None, httpx.ConnectTimeout("timeout")),
        (None, httpx.ConnectError("no network")),
    ],
    ids=["server_error", "bad_key", "not_json", "timeout", "no_network"],
)
def test_prim_failures_raise_unavailable(monkeypatch, response, error):
    monkeypatch.setattr(prim_api.httpx, "get", fake_get(response, error))
    with pytest.raises(PRIMUnavailableError):
        PRIMAPI().get_estimated_timetable("STIF:Line::C01742:")
