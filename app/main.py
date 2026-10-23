from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.responses import JSONResponse

from app.config import Config
from app.disruptions import parse_disruptions
from app.passes import parse_passes, summarize
from app.prim_api import PRIMAPI, PRIMUnavailableError

app = FastAPI(title="CommuteWatch")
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


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(request, "index.html", config.get_information())


@app.get("/health")
def health():
    return {"status": "healthy"}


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
    return {"line": line_id, **result}
