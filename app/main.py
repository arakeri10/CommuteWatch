import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import JSONResponse

from app.config import Config
from app.db import Base, check_database, get_engine
from app.disruptions import parse_disruptions
from app.passes import parse_passes, summarize
from app.prim_api import PRIMAPI, PRIMUnavailableError
from app.repository import get_history, save_disruptions, save_passes

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create the tables at startup (does nothing if they already exist)."""
    try:
        Base.metadata.create_all(get_engine())
    except (SQLAlchemyError, ValueError) as error:
        logger.warning("Database unavailable, history disabled: %s", error)
    yield


app = FastAPI(title="CommuteWatch", lifespan=lifespan)

config = Config()
api = PRIMAPI()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def _line_or_404(line_id: str) -> dict:
    if not config.has_line(line_id):
        raise HTTPException(status_code=404, detail=f"Unknown line '{line_id}'")
    return config.get_line(line_id)


def _call_prim(fetch: Callable[[str], dict], line_ref: str) -> dict:
    """Call PRIM and turn its failures into clean HTTP errors."""
    try:
        return fetch(line_ref)
    except ValueError as error:  # PRIM_API_KEY missing
        raise HTTPException(status_code=503, detail=str(error)) from error
    except PRIMUnavailableError as error:
        raise HTTPException(status_code=502, detail="PRIM is unavailable") from error

def _store(save: Callable[[str, list[dict]], int], line_id: str, items: list[dict]) -> None:
    """History is a bonus: a database failure must not break the live answer."""
    try:
        save(line_id, items)
    except (SQLAlchemyError, ValueError) as error:
        logger.warning("Could not save history for line %s: %s", line_id, error)


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(request, "index.html", config.get_information())


@app.get("/health")
def health():
    if check_database():
        return {"status": "healthy", "database": "up"}
    return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "down"})


@app.get("/info")
def info():
    return config.get_information()


@app.get("/estimated-timetable", response_class=JSONResponse)
def estimated_timetable(request: Request):
    """Raw PRIM response, kept for debugging. Prefer /api/lines/{id}/passes."""
    request_data = request.query_params
    if "line" not in request_data:
        return JSONResponse(content="BAD REQUEST, 'line=' param is missing ", status_code=400)

    line = _line_or_404(request_data["line"])
    return _call_prim(api.get_estimated_timetable, line["reference"])


@app.get("/api/lines")
def list_lines(mode: str | None = None):
    lines = config.get_lines()
    if mode:
        lines = [line for line in lines if line["mode"] == mode]
    return lines


@app.get("/api/lines/{line_id}")
def get_line(line_id: str):
    return _line_or_404(line_id)


@app.get("/api/lines/{line_id}/passes")
def get_passes(
    line_id: str,
    stop: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
):
    line = _line_or_404(line_id)
    result = parse_passes(_call_prim(api.get_estimated_timetable, line["reference"]), stop)
    passes = result["passes"]
    _store(save_passes, line_id, passes)  

    return {
        "line": line_id,
        "updatedAt": result["updatedAt"],
        "summary": summarize(passes),
        "passes": passes[:limit],
    }


@app.get("/api/lines/{line_id}/status")
def get_status(line_id: str):
    line = _line_or_404(line_id)
    result = parse_disruptions(_call_prim(api.get_general_message, line["reference"]))
    _store(save_disruptions, line_id, result["disruptions"])
    return {"line": line_id, **result}

@app.get("/api/lines/{line_id}/history")
def get_line_history(
    line_id: str,
    days: int = Query(default=7, ge=1, le=90),
    stop: str | None = None,
):
    _line_or_404(line_id)
    try:
        history = get_history(line_id, days, stop)
    except (SQLAlchemyError, ValueError) as error:
        logger.warning("Could not read history for line %s: %s", line_id, error)
        raise HTTPException(status_code=503, detail="History is unavailable") from error

    return {"line": line_id, "days": days, "stop": stop, **history}
