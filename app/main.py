from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.responses import JSONResponse

from app.config import Config
from app.prim_api import PRIMAPI

app = FastAPI()
config = Config()
api = PRIMAPI()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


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
    request_data = request.query_params
    if not request_data or not request_data.get("line"):
        return JSONResponse(content="BAD REQUEST, 'line=' param is missing ", status_code=400)

    return api.get_estimated_timetable(config.get_line_reference(request_data["line"]))
