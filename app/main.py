import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import JSONResponse

from app.api.helpers import api, call_prim, config, line_or_404, stop_or_404, store
from app.database.db import check_database, lifespan
from app.database.repository import get_history, save_disruptions, save_passes
from app.datamanagement.disruptions import parse_disruptions
from app.datamanagement.passes import parse_passes, summarize
from app.datamanagement.stops import get_stops, with_stop_names

logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
app = FastAPI(title="CommuteWatch", lifespan=lifespan)

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(
        request, "index.html", {**config.get_information(), "lines": config.get_lines()}
    )


@app.get("/health")
def health():
    if check_database():
        return {"status": "healthy", "database": "up"}
    return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "down"})


@app.get("/info")
def info():
    return config.get_information()


@app.get("/api/lines")
def list_lines(mode: str | None = None):
    lines = config.get_lines()
    if mode:
        lines = [line for line in lines if line["mode"] == mode]
    return lines


@app.get("/api/lines/{line_id}")
def get_line(line_id: str):
    return line_or_404(line_id)


@app.get("/api/lines/{line_id}/stops")
def list_stops(line_id: str):
    line_or_404(line_id)
    return get_stops(line_id)


@app.get("/api/lines/{line_id}/passes")
def get_passes(
    line_id: str,
    stop: str | None = Query(default=None, description="Stop id, name or PRIM identifier"),
    limit: int = Query(default=50, ge=1, le=500),
):
    line = line_or_404(line_id)
    wanted = stop_or_404(line_id, stop)
    siri = call_prim(api.get_estimated_timetable, line["reference"])
    result = parse_passes(siri, wanted["refs"] if wanted else None)
    passes = result["passes"]
    store(save_passes, line_id, passes)  # the history keeps the PRIM identifiers

    return {
        "line": line_id,
        "stop": wanted["name"] if wanted else None,
        "updatedAt": result["updatedAt"],
        "summary": summarize(passes),
        "passes": with_stop_names(line_id, passes[:limit]),
    }


@app.get("/api/lines/{line_id}/status")
def get_status(line_id: str):
    line = line_or_404(line_id)
    result = parse_disruptions(call_prim(api.get_general_message, line["reference"]))
    store(save_disruptions, line_id, result["disruptions"])
    return {"line": line_id, **result}

@app.get("/api/lines/{line_id}/history")
def get_line_history(
    line_id: str,
    days: int = Query(default=7, ge=1, le=90),
    stop: str | None = Query(default=None, description="Stop id, name or PRIM identifier"),
):
    line_or_404(line_id)
    wanted = stop_or_404(line_id, stop)
    try:
        history = get_history(line_id, days, wanted["refs"] if wanted else None)
    except (SQLAlchemyError, ValueError) as error:
        logger.warning("Could not read history for line %s: %s", line_id, error)
        raise HTTPException(status_code=503, detail="History is unavailable") from error

    return {"line": line_id, "days": days, "stop": wanted["name"] if wanted else None, **history}
