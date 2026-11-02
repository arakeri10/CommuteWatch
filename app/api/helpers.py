import logging
from collections.abc import Callable

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.config.config import Config
from app.datamanagement.stops import resolve_stop, stop_refs
from app.prim.prim_api import PRIMAPI, PRIMUnavailableError

logger = logging.getLogger(__name__)

config = Config()
api = PRIMAPI()


def line_or_404(line_id: str) -> dict:
    if not config.has_line(line_id):
        raise HTTPException(status_code=404, detail=f"Unknown line '{line_id}'")
    return config.get_line(line_id)


def stop_or_404(line_id: str, stop: str | None) -> dict | None:
    """The stop asked for (id, name or PRIM identifier), None when no stop is asked."""
    if stop is None:
        return None
    found = resolve_stop(line_id, stop)
    if not found:
        raise HTTPException(status_code=404, detail=f"Unknown stop '{stop}' on line {line_id}")
    return {"id": found["id"], "name": found["name"], "refs": stop_refs(found)}


def call_prim(fetch: Callable[[str], dict], line_ref: str) -> dict:
    """Call PRIM and turn its failures into clean HTTP errors."""
    try:
        return fetch(line_ref)
    except ValueError as error:  # PRIM_API_KEY missing
        raise HTTPException(status_code=503, detail=str(error)) from error
    except PRIMUnavailableError as error:
        raise HTTPException(status_code=502, detail="PRIM is unavailable") from error

def store(save: Callable[[str, list[dict]], int], line_id: str, items: list[dict]) -> None:
    """History is a bonus: a database failure must not break the live answer."""
    try:
        save(line_id, items)
    except (SQLAlchemyError, ValueError) as error:
        logger.warning("Could not save history for line %s: %s", line_id, error)
